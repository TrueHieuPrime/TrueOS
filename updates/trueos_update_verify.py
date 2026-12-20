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
import sys
from pathlib import Path
from typing import Any

MANIFEST_NAME = "update.json"
SIGNATURE_NAME = "update.json.sig"
PAYLOAD_DIR = "payload"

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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Kiểm tra gói cập nhật offline của TrueOS.")
    parser.add_argument("package", help="thư mục gói cập nhật")
    parser.add_argument("--pubkey", required=True, help="khoá công khai PEM dùng để kiểm chữ ký")
    parser.add_argument("--json", action="store_true", help="in kết quả dạng JSON")
    args = parser.parse_args(argv)
    try:
        result = verify_package(Path(args.package), Path(args.pubkey))
    except VerificationError as exc:
        if args.json:
            print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        else:
            print(f"KHÔNG HỢP LỆ: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        print(
            f"Gói hợp lệ: phiên bản {result['version']}, "
            f"{result['files']} tệp, tạo lúc {result['created']}."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
