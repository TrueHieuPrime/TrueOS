#!/usr/bin/env python3
"""Verify an offline TrueOS update package (idea #35, part 1).

A package is a directory:

    update.json          manifest: version, created, files[{path, sha256, size}]
    update.json.sig      detached RSA/SHA-256 signature over update.json
    payload/...          the files listed in the manifest

Verification is two independent steps and both must pass:

  1. authenticity — `openssl dgst -sha256 -verify <pubkey> -signature <sig> update.json`
     proves the manifest came from the holder of the private key, which never
     ships inside the image;
  2. integrity — every payload file must hash to the sha256 recorded in that
     (now trusted) manifest, so a corrupted or edited payload is rejected.

Nothing here applies an update yet: this module only answers "is this package
safe to apply?". Keeping it separate means the dangerous half can be built and
reviewed on top of a verifier that is already tested.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
from datetime import datetime, timezone
import sys
from pathlib import Path
from typing import Any

MANIFEST_NAME = "update.json"
SIGNATURE_NAME = "update.json.sig"
PAYLOAD_DIR = "payload"
# Shipped paths: the public key is placed by the maintainer, never generated here.
DEFAULT_PUBKEY = Path("/etc/trueos/update-pubkey.pem")
LAST_UPDATE_STATE = Path("/var/lib/trueos/last-update.json")

REQUIRED_KEYS = ("version", "created", "files")


class VerificationError(RuntimeError):
    """A package that must not be applied."""


def find_openssl() -> str | None:
    found = shutil.which("openssl")
    if found:
        return found
    for candidate in (
        r"C:\Program Files\Git\usr\bin\openssl.exe",
        r"C:\Program Files\Git\mingw64\bin\openssl.exe",
        "/usr/bin/openssl",
    ):
        if Path(candidate).is_file():
            return candidate
    return None


def load_manifest(package: Path) -> dict[str, Any]:
    """Read update.json and check its shape before anything else."""
    path = package / MANIFEST_NAME
    if not path.is_file():
        raise VerificationError(f"Thiếu {MANIFEST_NAME} trong {package}.")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise VerificationError(f"Không đọc được {MANIFEST_NAME}: {exc}") from exc
    if not isinstance(data, dict):
        raise VerificationError(f"{MANIFEST_NAME} phải là một object JSON.")
    for key in REQUIRED_KEYS:
        if key not in data:
            raise VerificationError(f"{MANIFEST_NAME} thiếu trường “{key}”.")
    files = data.get("files")
    if not isinstance(files, list) or not files:
        raise VerificationError("Manifest không có tệp nào để cập nhật.")
    seen: set[str] = set()
    for entry in files:
        if not isinstance(entry, dict):
            raise VerificationError("Mỗi mục trong “files” phải là object.")
        rel = str(entry.get("path") or "").strip()
        digest = str(entry.get("sha256") or "").strip().lower()
        if not rel or rel.startswith("/") or ".." in Path(rel).parts:
            raise VerificationError(f"Đường dẫn không hợp lệ trong manifest: {rel!r}")
        if rel in seen:
            raise VerificationError(f"Tệp bị khai báo hai lần: {rel}")
        seen.add(rel)
        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise VerificationError(f"sha256 không hợp lệ cho {rel}.")
    return data


def verify_signature(package: Path, public_key: Path, *, openssl: str | None = None) -> None:
    """Raise VerificationError unless update.json carries a valid signature."""
    manifest = package / MANIFEST_NAME
    signature = package / SIGNATURE_NAME
    if not signature.is_file():
        raise VerificationError(f"Thiếu chữ ký {SIGNATURE_NAME}; từ chối áp dụng.")
    if not public_key.is_file():
        raise VerificationError(f"Không thấy khoá công khai: {public_key}.")
    tool = openssl or find_openssl()
    if not tool:
        raise VerificationError(
            "Máy không có openssl nên không kiểm tra được chữ ký; từ chối áp dụng."
        )
    result = subprocess.run(
        [tool, "dgst", "-sha256", "-verify", str(public_key), "-signature", str(signature), str(manifest)],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    if result.returncode != 0:
        detail = (result.stdout + result.stderr).strip().splitlines()
        raise VerificationError(
            "Chữ ký không hợp lệ: " + (detail[-1] if detail else "openssl từ chối")
        )


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            block = handle.read(chunk)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def verify_payload(package: Path, manifest: dict[str, Any]) -> list[str]:
    """Return the list of files that do not match the manifest."""
    problems: list[str] = []
    for entry in manifest["files"]:
        rel = str(entry["path"])
        target = package / PAYLOAD_DIR / rel
        if not target.is_file():
            problems.append(f"thiếu tệp: {rel}")
            continue
        if target.stat().st_size != int(entry.get("size", target.stat().st_size)):
            problems.append(f"sai kích thước: {rel}")
            continue
        if sha256_file(target) != str(entry["sha256"]).lower():
            problems.append(f"sai sha256: {rel}")
    return problems


def verify_package(package: Path, public_key: Path, *, openssl: str | None = None) -> dict[str, Any]:
    """Full check; raises VerificationError on the first class of problem."""
    manifest = load_manifest(package)
    verify_signature(package, public_key, openssl=openssl)
    problems = verify_payload(package, manifest)
    if problems:
        raise VerificationError("Gói không khớp manifest: " + "; ".join(problems[:5]))
    return {
        "ok": True,
        "version": str(manifest.get("version")),
        "created": str(manifest.get("created")),
        "files": len(manifest["files"]),
    }


# ---------------------------------------------------------------------------
# Applying a verified package (idea #35, part 2)
#
# Rules, in order of importance:
#   1. never apply anything that has not passed verify_package() in this call;
#   2. never write outside the target root, never through a symlink;
#   3. write next to the destination and rename, so a crash leaves the old file;
#   4. keep a backup of every replaced file so the whole update can be undone.
# ---------------------------------------------------------------------------

BACKUP_STATE = "backup.json"


def _safe_target(root: Path, rel: str) -> Path:
    """Resolve rel under root, refusing escapes and symlinked parents."""
    root_real = root.resolve()
    target = (root / rel).resolve()
    try:
        target.relative_to(root_real)
    except ValueError:
        raise VerificationError(f"Tệp nằm ngoài thư mục đích: {rel}") from None
    # Walk the components we are about to touch: a symlinked directory could
    # point anywhere even though the final path looks fine.
    current = root_real
    for part in Path(rel).parts[:-1]:
        current = current / part
        if current.is_symlink():
            raise VerificationError(f"Không ghi qua thư mục liên kết: {rel}")
    if target.is_symlink():
        raise VerificationError(f"Không ghi đè lên tệp liên kết: {rel}")
    return target


def apply_package(
    package: Path,
    root: Path,
    public_key: Path,
    backup_dir: Path,
    *,
    openssl: str | None = None,
    state_path: Path | None = None,
) -> dict[str, Any]:
    """Verify then apply; raises VerificationError and changes nothing if it fails."""
    # 1. Trust nothing: verification happens here, not at the caller's word.
    info = verify_package(package, public_key, openssl=openssl)
    manifest = load_manifest(package)
    root = root.resolve()
    if not root.is_dir():
        raise VerificationError(f"Thư mục đích không tồn tại: {root}")

    # 2. Check every destination before writing anything.
    targets: list[tuple[str, Path]] = []
    for entry in manifest["files"]:
        rel = str(entry["path"])
        targets.append((rel, _safe_target(root, rel)))

    backup_dir.mkdir(parents=True, exist_ok=True)
    state: list[dict[str, Any]] = []
    applied: list[str] = []
    for rel, target in targets:
        source = package / PAYLOAD_DIR / rel
        backup_path = backup_dir / rel
        existed = target.is_file()
        if existed:
            backup_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, backup_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        temp = target.with_name(target.name + ".trueos-new")
        try:
            shutil.copy2(source, temp)
            if existed:
                shutil.copymode(target, temp)
            os.replace(temp, target)
        finally:
            if temp.exists():
                temp.unlink(missing_ok=True)
        state.append({"path": rel, "existed": existed})
        applied.append(rel)

    (backup_dir / BACKUP_STATE).write_text(
        json.dumps({"version": info["version"], "files": state}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    # Record what was applied so the health page can show it. Inside a test root
    # this lands in the temporary tree, never in the real /var.
    record = state_path if state_path is not None else root / LAST_UPDATE_STATE.relative_to("/")
    try:
        record.parent.mkdir(parents=True, exist_ok=True)
        record.write_text(
            json.dumps(
                {
                    "version": info["version"],
                    "applied_at": datetime.now(timezone.utc).isoformat(),
                    "files": len(applied),
                    "backup": str(backup_dir),
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
    except OSError:
        # The update itself succeeded; a missing breadcrumb must not undo it.
        pass
    return {"ok": True, "applied": applied, "backup": str(backup_dir), "version": info["version"]}


def rollback(backup_dir: Path, root: Path) -> dict[str, Any]:
    """Undo apply_package(): restore replaced files, delete newly created ones."""
    state_path = backup_dir / BACKUP_STATE
    if not state_path.is_file():
        raise VerificationError(f"Không thấy {BACKUP_STATE} trong {backup_dir}.")
    state = json.loads(state_path.read_text(encoding="utf-8"))
    root = root.resolve()
    restored: list[str] = []
    removed: list[str] = []
    for entry in state.get("files") or []:
        rel = str(entry.get("path"))
        target = _safe_target(root, rel)
        if entry.get("existed"):
            source = backup_dir / rel
            if not source.is_file():
                raise VerificationError(f"Bản lùi thiếu tệp: {rel}")
            target.parent.mkdir(parents=True, exist_ok=True)
            temp = target.with_name(target.name + ".trueos-old")
            shutil.copy2(source, temp)
            os.replace(temp, target)
            restored.append(rel)
        elif target.exists():
            target.unlink()
            removed.append(rel)
    return {"ok": True, "restored": restored, "removed": removed}


def echo(text: str, *, err: bool = False) -> None:
    """Print without dying on a terminal whose encoding lacks Vietnamese."""
    stream = sys.stderr if err else sys.stdout
    try:
        print(text, file=stream)
    except UnicodeEncodeError:
        buffer = getattr(stream, "buffer", None)
        if buffer is None:
            raise
        buffer.write((text + "\n").encode("utf-8", "replace"))
        buffer.flush()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Kiểm tra / áp dụng gói cập nhật offline của TrueOS.")
    parser.add_argument("package", help="thư mục gói cập nhật")
    parser.add_argument("--pubkey", required=True, help="khoá công khai PEM dùng để kiểm chữ ký")
    parser.add_argument("--json", action="store_true", help="in kết quả dạng JSON")
    parser.add_argument("--apply", metavar="ROOT", help="áp dụng gói vào thư mục gốc ROOT (đã xác minh)")
    parser.add_argument("--backup", metavar="DIR", help="thư mục lưu bản lùi (mặc định: <ROOT>.trueos-backup)")
    parser.add_argument("--rollback", metavar="DIR", help="hoàn tác bằng thư mục bản lùi DIR")
    args = parser.parse_args(argv)
    try:
        if args.rollback:
            result = rollback(Path(args.rollback), Path(args.apply or "/"))
        elif args.apply:
            root = Path(args.apply)
            backup = Path(args.backup) if args.backup else root.with_name(root.name + ".trueos-backup")
            result = apply_package(Path(args.package), root, Path(args.pubkey), backup)
        else:
            result = verify_package(Path(args.package), Path(args.pubkey))
    except VerificationError as exc:
        if args.json:
            echo(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        else:
            echo(f"KHÔNG HỢP LỆ: {exc}", err=True)
        return 1
    if args.json:
        echo(json.dumps(result, ensure_ascii=False))
    elif args.rollback:
        echo(
            f"Đã hoàn tác: khôi phục {len(result['restored'])} tệp, "
            f"xoá {len(result['removed'])} tệp mới."
        )
    elif args.apply:
        echo(f"Đã áp dụng {len(result['applied'])} tệp (phiên bản {result['version']}).")
    else:
        echo(
            f"Gói hợp lệ: phiên bản {result['version']}, "
            f"{result['files']} tệp, tạo lúc {result['created']}."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
