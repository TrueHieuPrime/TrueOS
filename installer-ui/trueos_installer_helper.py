#!/usr/bin/env python3
"""TrueOS native offline installer backend.

This process is root-only and is reachable only through a systemd UNIX socket
that is enabled by the explicit `trueos.installer=1` kernel command-line flag.
It accepts a small JSON protocol; it never accepts arbitrary shell commands.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import socket
import subprocess
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

INSTALLER_FLAG = "trueos.installer=1"
SOCKET_PATH = "/run/trueos-installer.sock"
TARGET_ROOT = Path("/mnt/trueos-target")
USERNAME_RE = re.compile(r"^[a-z_][a-z0-9_-]{0,31}$")
RESERVED_NAMES = {"root", "bin", "daemon", "sys", "sync", "games", "man", "lp", "mail", "news", "uucp", "proxy", "www-data", "backup", "list", "irc", "gnats", "nobody", "systemd-network", "systemd-resolve", "systemd-timesync", "messagebus", "trueos", "trueos-live", "trueos-installer", "hocsinh", "giaovien", "lightdm", "deepin-anything", "deepin-sound-player", "deepin-linglong", "dde-dconfig-daemon", "dnsmasq", "usbmux", "avahi", "pulse", "geoclue", "polkitd", "_apt", "sstpc", "strongswan", "tss", "nm-openvpn", "nm-openconnect", "uuidd", "tcpdump", "_rpc", "statd"}
REQUIRED_TOOLS = ("lsblk", "findmnt", "sgdisk", "partprobe", "mkfs.vfat", "mkfs.ext4", "mount", "umount", "rsync", "chroot", "grub-install", "grub-mkconfig", "useradd", "chpasswd", "update-initramfs")
KERNEL_RELEASE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]*$")

# Paths the image copy must never touch: kernel filesystems, runtime state and
# the ESP (mounted separately).
COPY_EXCLUDES = (
    "--exclude=/dev/*",
    "--exclude=/proc/*",
    "--exclude=/sys/*",
    "--exclude=/run/*",
    "--exclude=/tmp/*",
    "--exclude=/mnt/*",
    "--exclude=/media/*",
    "--exclude=/boot/efi/*",
)


def installer_mode() -> bool:
    try:
        return INSTALLER_FLAG in Path("/proc/cmdline").read_text(encoding="utf-8", errors="replace").split()
    except OSError:
        return False


def command_path(name: str) -> str | None:
    return shutil.which(name)


def run_command(argv: list[str], *, timeout: int = 60, input_text: str | None = None, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(argv, input=input_text, text=True, capture_output=True, timeout=timeout, check=check)


def validate_username(value: str) -> str:
    username = value.strip().lower()
    if not USERNAME_RE.fullmatch(username):
        raise ValueError("Tên đăng nhập phải bắt đầu bằng chữ thường hoặc _, chỉ gồm a-z, 0-9, _ và - (tối đa 32 ký tự).")
    if username in RESERVED_NAMES:
        raise ValueError("Tên đăng nhập này dành cho hệ thống, hãy chọn tên khác.")
    return username


def validate_display_name(value: str) -> str:
    name = " ".join(value.strip().split())
    if not name or len(name) > 80:
        raise ValueError("Tên hiển thị phải có từ 1 đến 80 ký tự.")
    if ":" in name or any(ord(ch) < 32 or ord(ch) == 127 for ch in name):
        raise ValueError("Tên hiển thị không được chứa dấu hai chấm hoặc ký tự điều khiển.")
    return name


def validate_password(password: str, confirmation: str) -> str:
    if len(password) < 8:
        raise ValueError("Mật khẩu phải có ít nhất 8 ký tự.")
    if password != confirmation:
        raise ValueError("Hai lần nhập mật khẩu không giống nhau.")
    if "\n" in password or "\r" in password or ":" in password:
        raise ValueError("Mật khẩu chứa ký tự không hợp lệ.")
    return password


def disk_rows() -> list[dict[str, Any]]:
    raw = run_command(["lsblk", "-J", "-b", "-o", "NAME,PATH,SIZE,MODEL,TYPE,RM,RO,FSTYPE,MOUNTPOINTS"], timeout=15).stdout
    data = json.loads(raw)
    root_source = ""
    try:
        root_source = run_command(["findmnt", "-no", "SOURCE", "/"], timeout=5).stdout.strip()
    except Exception:
        pass
    rows: list[dict[str, Any]] = []
    for item in data.get("blockdevices", []):
        path = str(item.get("path") or "")
        typ = str(item.get("type") or "")
        mounts = item.get("mountpoints") or []
        mounts = [str(x) for x in mounts if x]
        if typ != "disk" or not path.startswith("/dev/"):
            continue
        if bool(item.get("rm")) or bool(item.get("ro")):
            continue
        if path.startswith(("/dev/loop", "/dev/sr", "/dev/zram", "/dev/ram")):
            continue
        if path == root_source or any(m.startswith(("/run/live", "/cdrom", "/media", "/mnt")) for m in mounts):
            continue
        size = int(item.get("size") or 0)
        if size <= 0:
            continue
        rows.append({"path": path, "name": item.get("name") or path, "size": size, "model": (item.get("model") or "Unknown disk").strip(), "type": typ})
    return rows


def format_size(size: int) -> str:
    value = float(size)
    for suffix in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or suffix == "TB":
            return f"{value:.1f} {suffix}"
        value /= 1024
    return f"{size} B"


def live_media_root() -> Path:
    for candidate in (Path("/run/live/medium"), Path("/cdrom"), Path("/media/trueos")):
        if (candidate / "live/filesystem.squashfs").is_file():
            return candidate
    raise RuntimeError("Không tìm thấy live media TrueOS đang chạy.")


def live_kernel_release() -> str:
    """Kernel release of the running live image.

    The ISO names its kernel/initrd ``vmlinuz-6.6`` / ``initrd-6.6`` for the
    6.6 LTS series, but the modules inside the rootfs are installed under the
    full upstream release (for example ``6.6.84-amd64-desktop-hwe``).
    update-initramfs needs that full release, otherwise it builds nothing.
    """
    try:
        release = Path("/proc/sys/kernel/osrelease").read_text(encoding="utf-8").strip()
    except OSError as exc:
        raise RuntimeError("Không đọc được phiên bản nhân live (/proc/sys/kernel/osrelease).") from exc
    if not KERNEL_RELEASE_RE.fullmatch(release):
        raise RuntimeError(f"Phiên bản nhân live không hợp lệ: {release!r}")
    if not (Path("/lib/modules") / release).is_dir():
        raise RuntimeError(f"Live rootfs thiếu module cho nhân đang chạy: /lib/modules/{release}")
    if not (Path("/boot") / f"config-{release}").is_file():
        raise RuntimeError(f"Live rootfs thiếu cấu hình nhân /boot/config-{release}; không thể tạo initramfs đúng.")
    return release


def installed_desktop_session(root: Path) -> str:
    """Desktop file ID that LightDM must launch on the installed system.

    The base image's Deepin greeter config mentions ``user-session=deepin``,
    but the only X session shipped in the rootfs is ``dde-x11.desktop``
    (its Name= field is "deepin"). LightDM selects sessions by the desktop file
    ID, so the installed autologin config must say ``dde-x11``. A missing or
    wrong ID makes autologin fail after the first reboot.
    """
    xsessions = root / "usr/share/xsessions"
    available = {path.stem for path in xsessions.glob("*.desktop")} if xsessions.is_dir() else set()
    for preferred in ("dde-x11", "deepin"):
        if preferred in available:
            return preferred
    if len(available) == 1:
        return next(iter(available))
    raise RuntimeError("Không xác định được phiên đồ họa DDE trong /usr/share/xsessions.")


def quarantine_stock_kernels(root: Path, release: str) -> None:
    """Keep only the live 6.6 LTS kernel visible to grub-mkconfig.

    The base rootfs also carries Deepin's rolling 6.12 kernel. GRUB's
    version_find_latest would put that newer stock kernel at the top of the
    menu, so the installer's 6.6.84 HWE entry would only be a fallback.
    Move the other kernel images/initrds/configs to a non-scanned backup
    directory, leaving only the release that matches the copied modules.
    """
    boot_dir = root / "boot"
    keep = {f"vmlinuz-{release}", f"initrd.img-{release}", f"config-{release}", f"System.map-{release}"}
    backup_dir = boot_dir / "stock-kernels-disabled"
    for pattern in ("vmlinuz-*", "initrd.img-*", "config-*", "System.map-*"):
        for path in sorted(boot_dir.glob(pattern)):
            if path.name in keep or not path.is_file():
                continue
            backup_dir.mkdir(parents=True, exist_ok=True)
            shutil.move(str(path), str(backup_dir / path.name))


def preflight() -> dict[str, Any]:
    missing = [tool for tool in REQUIRED_TOOLS if command_path(tool) is None]
    media = live_media_root()
    kernel = media / "live/vmlinuz-6.6"
    initrd = media / "live/initrd-6.6"
    if missing:
        raise RuntimeError("Thiếu công cụ installer: " + ", ".join(missing))
    if not kernel.is_file() or not initrd.is_file():
        raise RuntimeError("Live media thiếu kernel/initramfs 6.6.")
    return {"media": str(media), "kernel": str(kernel), "initrd": str(initrd), "tools": True, "release": live_kernel_release()}


def disk_partitions(device: str) -> dict[str, str]:
    raw = run_command(["lsblk", "-J", "-o", "PATH,PARTN,TYPE"], timeout=15).stdout
    rows = json.loads(raw).get("blockdevices", [])
    found: dict[str, str] = {}
    for row in rows:
        if row.get("type") == "part" and str(row.get("path", "")).startswith(device):
            partn = str(row.get("partn") or "")
            if partn in {"1", "2", "3"}:
                found[partn] = str(row["path"])
        for child in row.get("children") or []:
            if child.get("type") == "part" and str(child.get("path", "")).startswith(device):
                partn = str(child.get("partn") or "")
                if partn in {"1", "2", "3"}:
                    found[partn] = str(child["path"])
    return found


def emit(send: Callable[[dict[str, Any]], None], event: str, **payload: Any) -> None:
    send({"event": event, **payload})


class ProgressBeacon:
    """Keep the installer UI alive during long steps that emit nothing.

    ``update-initramfs`` and ``grub-install`` can run for minutes without a
    single message. Rather than relying on a generous socket timeout, the beacon
    re-sends the last progress payload (same stage/message) as a heartbeat every
    ``interval`` seconds, so the UI knows the backend is still working.

    Writes are serialised because the heartbeat thread and the main thread share
    the same socket.
    """

    def __init__(
        self,
        send: Callable[[dict[str, Any]], None],
        *,
        interval: float = 60.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._send_raw = send
        self._interval = interval
        self._clock = clock
        self._lock = threading.Lock()
        self._last_at = clock()
        self._last_payload: dict[str, Any] = {}
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def stage(self) -> str | None:
        return self._last_payload.get("stage")

    def send(self, payload: dict[str, Any]) -> None:
        # ``event`` payloads are progress; the final result has no "stage" and
        # must not become the base of future heartbeats.
        if payload.get("event") and payload.get("stage"):
            self._last_payload = dict(payload)
        self._last_at = self._clock()
        with self._lock:
            self._send_raw(payload)

    def maybe_heartbeat(self) -> bool:
        """Emit a heartbeat if the backend has been silent long enough."""
        if not self._last_payload:
            return False
        if self._clock() - self._last_at < self._interval:
            return False
        self._last_at = self._clock()
        heartbeat = {**self._last_payload, "event": "progress", "heartbeat": True}
        with self._lock:
            self._send_raw(heartbeat)
        return True

    def _run(self) -> None:
        tick = max(0.05, self._interval / 4.0)
        while not self._stop.wait(tick):
            try:
                self.maybe_heartbeat()
            except OSError:
                return

    def start(self) -> "ProgressBeacon":
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2)
            self._thread = None

    def __enter__(self) -> "ProgressBeacon":
        return self.start()

    def __exit__(self, *_exc: object) -> None:
        self.stop()


def run_checked(argv: list[str], *, timeout: int = 120) -> str:
    result = run_command(argv, timeout=timeout)
    return result.stdout.strip()


RSYNC_PERCENT_RE = re.compile(r"(\d{1,3})%")
# A full copy is ~11 GiB; on a healthy HDD that is minutes, but a dying disk can
# take far longer. This is a last-resort guard, not the primary safety net.
RSYNC_TIMEOUT_SECONDS = 4 * 60 * 60


def parse_progress_percent(text: str) -> int | None:
    """Return the percentage from an rsync ``--info=progress2`` line."""
    match = RSYNC_PERCENT_RE.search(text or "")
    if not match:
        return None
    try:
        value = int(match.group(1))
    except ValueError:
        return None
    if value < 0 or value > 100:
        return None
    return value


def run_rsync_with_progress(
    argv: list[str],
    send: Callable[[dict[str, Any]], None],
    *,
    timeout: int = RSYNC_TIMEOUT_SECONDS,
    interval: float = 2.0,
) -> None:
    """Run rsync and forward its progress percentage to the installer UI.

    ``--info=progress2`` rewrites a single line using carriage returns, so the
    stream is split on both ``\\r`` and ``\\n`` instead of read line by line.
    Emitting an event at least every couple of seconds also keeps the UI's
    progress-aware socket timeout satisfied during a long copy.
    """
    proc = subprocess.Popen(  # noqa: S603 - fixed argv, no shell
        argv,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    if proc.stdout is None:  # pragma: no cover - PIPE always provides stdout
        raise RuntimeError("Không đọc được tiến độ sao chép.")

    # read1() blocks while the child is silent, so the deadline is enforced by a
    # watchdog thread rather than by checking the clock between reads.
    timed_out = threading.Event()

    def _kill_on_timeout() -> None:
        timed_out.set()
        proc.kill()

    watchdog = threading.Timer(timeout, _kill_on_timeout)
    watchdog.daemon = True
    watchdog.start()

    buffer = b""
    last_emit = 0.0
    last_percent = -1
    # rsync merges stderr into stdout; keep the last non-progress lines so a
    # failure reports *why* it failed instead of only the argv.
    tail: list[str] = []
    try:
        while True:
            chunk = proc.stdout.read1(512)
            if not chunk:
                break
            buffer += chunk
            pieces = re.split(rb"[\r\n]", buffer)
            buffer = pieces.pop()
            for raw in pieces:
                text = raw.decode("utf-8", "replace").strip()
                percent = parse_progress_percent(text)
                if percent is None:
                    if text:
                        tail.append(text)
                        del tail[:-6]
                    continue
                now = time.monotonic()
                if percent == last_percent and now - last_emit < interval:
                    continue
                if now - last_emit < interval and percent < 100:
                    continue
                last_emit, last_percent = now, percent
                emit(
                    send,
                    "progress",
                    stage="copy",
                    percent=percent,
                    message=f"Đang sao chép hệ thống TrueOS offline… {percent}%",
                )
        code = proc.wait()
    finally:
        watchdog.cancel()
        if proc.poll() is None:
            proc.kill()
            proc.wait()
        try:
            proc.stdout.close()
        except OSError:  # pragma: no cover - already closed
            pass
    if timed_out.is_set():
        raise subprocess.TimeoutExpired(argv, timeout)
    if code != 0:
        detail = " / ".join(tail[-3:]) if tail else "rsync không in ra thông báo nào"
        raise RuntimeError(f"Không sao chép được hệ thống lên ổ đích (rsync mã {code}): {detail}")


def unmount_path(path: Path, attempts: int = 3) -> bool:
    """Detach a mount point, tolerating busy-loop races after rsync/chroot.

    Do not use run_checked(..., check=False): run_checked has no ``check``
    parameter. Try a normal unmount first, then lazy detach, then recursive
    lazy force; confirm the path is no longer a mount before reporting success.
    """
    candidates = (["umount", str(path)], ["umount", "-l", str(path)], ["umount", "-Rlf", str(path)])
    for _attempt in range(attempts):
        for argv in candidates:
            try:
                run_checked(argv, timeout=30)
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError):
                continue
            try:
                if not os.path.ismount(path):
                    return True
            except OSError:
                return True
        time.sleep(0.5)
    return False


def write_text(path: Path, content: str, mode: int = 0o644) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    os.chmod(path, mode)


def chroot_run(root: Path, argv: list[str], *, timeout: int = 120, input_text: str | None = None, check: bool = True) -> str:
    mounts = [("proc", root / "proc", "proc"), ("sysfs", root / "sys", "sysfs")]
    for source, target, fstype in mounts:
        target.mkdir(parents=True, exist_ok=True)
        run_command(["mount", "-t", fstype, source, str(target)], timeout=15)
    (root / "dev").mkdir(exist_ok=True)
    run_command(["mount", "--rbind", "/dev", str(root / "dev")], timeout=15)
    try:
        return run_command(["chroot", str(root), *argv], timeout=timeout, input_text=input_text, check=check).stdout.strip()
    finally:
        for target in (root / "dev", root / "sys", root / "proc"):
            run_command(["umount", "-Rlf", str(target)], timeout=20, check=False)


# The installed rootfs is ~13 GiB; leave headroom for updates and student files.
MIN_TARGET_BYTES = 20 * 1024**3


def copy_excludes(keep_data: bool) -> list[str]:
    """rsync excludes for the image copy.

    With keep_data the user's home is added: rsync never deletes an excluded
    path, so --delete refreshes the system while /home keeps its files.
    """
    excludes = list(COPY_EXCLUDES)
    if keep_data:
        excludes.append("--exclude=/home/")
    return excludes


def keep_data_flags(keep_data: bool) -> list[str]:
    """Extra rsync flags for a reinstall over an existing system.

    Observed on real hardware: rsync exited 23 with
    "cannot delete non-empty directory: var/lib/deepin/developer-mode" — twice,
    and --force alone did not help, so the directory itself cannot be removed
    (mounted subdirectory or immutable entries).

    -x (--one-file-system) keeps rsync out of anything mounted below the target
    root, so it never tries to delete a mount point; the immutable flags are
    cleared separately in the mount stage. --force still helps for plain
    non-empty directories that are replaced by the image.
    """
    return ["-x", "--force"] if keep_data else []


def mount_is_read_only(path: Path) -> bool:
    """True when the filesystem mounted exactly at ``path`` is read-only.

    A previous power loss leaves ext4 dirty; the kernel then mounts it read-only
    and the reinstall copy fails at the first write *after* rsync has spent
    minutes building its file list — which is exactly how the first keep-data
    attempt failed in testing.
    """
    try:
        lines = Path("/proc/self/mounts").read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return False
    for line in lines:
        fields = line.split()
        if len(fields) < 4:
            continue
        mountpoint = fields[1].replace("\\040", " ")
        if mountpoint == str(path):
            return "ro" in fields[3].split(",")
    return False


def keep_data_problem(root: Path) -> str | None:
    """Why this partition cannot be reused for a keep-data reinstall, if it cannot."""
    osrel = root / "etc/os-release"
    text = osrel.read_text(encoding="utf-8", errors="replace") if osrel.is_file() else ""
    if "TrueOS" not in text:
        return (
            "Phân vùng này không chứa hệ thống TrueOS nên không thể giữ dữ liệu. "
            "Hãy chọn “Xoá toàn bộ ổ đĩa” nếu muốn cài mới."
        )
    if not (root / "home").is_dir():
        return "Bản cài cũ không có /home nên không có gì để giữ; hãy chọn “Xoá toàn bộ ổ đĩa”."
    return None


def reset_home_contents(root: Path) -> dict[str, int]:
    """Delete the files inside every user's home, keeping the home directories.

    This is the lab "reset" mode (idea #32): the system and the installed
    software stay exactly as they are, the students' work does not. The home
    directories themselves (and their owner/permissions) are preserved so the
    desktop still logs in normally.
    """
    home = root / "home"
    if not home.is_dir():
        raise ValueError(
            "Bản cài này không có /home nên không có dữ liệu người dùng để xoá."
        )
    skel = root / "etc/skel"
    users = 0
    entries = 0
    for user_dir in sorted(home.iterdir()):
        if user_dir.is_symlink() or not user_dir.is_dir():
            continue
        users += 1
        for child in sorted(user_dir.iterdir()):
            try:
                if child.is_dir() and not child.is_symlink():
                    shutil.rmtree(child)
                else:
                    child.unlink()
                entries += 1
            except OSError as exc:
                raise RuntimeError(
                    f"Không xoá được {child} ({exc.strerror or exc}). "
                    "Hãy kiểm tra ổ đĩa rồi thử lại."
                ) from exc
        # Give the account its shell defaults back (.bashrc, .profile, ...),
        # exactly like `useradd -m` would on a fresh install.
        if skel.is_dir():
            try:
                info = user_dir.stat()
            except OSError:
                continue
            for entry in sorted(skel.iterdir()):
                target = user_dir / entry.name
                try:
                    if entry.is_dir() and not entry.is_symlink():
                        shutil.copytree(entry, target, symlinks=True, dirs_exist_ok=True)
                        for copied in [target, *target.rglob("*")]:
                            os.chown(copied, info.st_uid, info.st_gid)
                    else:
                        shutil.copy2(entry, target, follow_symlinks=False)
                        os.chown(target, info.st_uid, info.st_gid, follow_symlinks=False)
                except (OSError, NotImplementedError, AttributeError):
                    continue
    return {"users": users, "entries": entries}


# ---------------------------------------------------------------------------
# Disk health (idea #24): school laptops often run a tired HDD. Installing onto
# a disk that is already reallocating sectors wastes an afternoon and the data.
# This is advisory only — the installer never refuses on a health warning.
# ---------------------------------------------------------------------------

SMART_ATTRIBUTES = {
    "5": ("reallocated", "Sector đã được cấp lại"),
    "197": ("pending", "Sector chờ cấp lại"),
    "198": ("uncorrectable", "Sector không sửa được"),
}


def parse_smart_output(text: str) -> dict[str, Any]:
    """Turn ``smartctl -H -A`` text into a small verdict.

    Only what the installer needs: the overall health word and the three
    attributes that predict failure. Unknown output never raises.
    """
    verdict: dict[str, Any] = {
        "available": True,
        "health": "unknown",
        "reallocated": None,
        "pending": None,
        "uncorrectable": None,
    }
    for line in text.splitlines():
        stripped = line.strip()
        lowered = stripped.lower()
        if lowered.startswith("smart overall-health self-assessment test result:"):
            value = stripped.split(":", 1)[1].strip().upper()
            verdict["health"] = "passed" if value.startswith("PASSED") else "failed"
            continue
        # Attribute rows look like: "  5 Reallocated_Sector_Ct   0x0033   100   100   010    Pre-fail  Always  -   0"
        parts = stripped.split()
        if len(parts) >= 10 and parts[0].isdigit():
            key = SMART_ATTRIBUTES.get(parts[0])
            if key and parts[-1].isdigit():
                verdict[key[0]] = int(parts[-1])
    return verdict


def smart_health_message(verdict: dict[str, Any]) -> tuple[str, str]:
    """(level, message) where level is ok | warn | unknown."""
    if not verdict.get("available"):
        return "unknown", str(verdict.get("reason") or "Không đọc được tình trạng ổ đĩa.")
    reallocated = verdict.get("reallocated") or 0
    pending = verdict.get("pending") or 0
    uncorrectable = verdict.get("uncorrectable") or 0
    if verdict.get("health") == "failed":
        return "warn", "Ổ đĩa báo hỏng (SMART FAILED). Nên thay ổ trước khi cài đặt."
    if pending or uncorrectable:
        return (
            "warn",
            f"Ổ đĩa có {pending} sector chờ cấp lại và {uncorrectable} sector không sửa được — "
            "nguy cơ mất dữ liệu. Hãy sao lưu và cân nhắc thay ổ.",
        )
    if reallocated:
        return (
            "warn",
            f"Ổ đĩa đã cấp lại {reallocated} sector — ổ đang già đi, nên sao lưu dữ liệu quan trọng.",
        )
    if verdict.get("health") == "passed":
        return "ok", "Ổ đĩa báo tình trạng tốt (SMART PASSED)."
    return "unknown", "Ổ đĩa không cung cấp chỉ số SMART."


def smart_check(device: str) -> dict[str, Any]:
    """Ask smartctl about one disk; never fail the wizard when it cannot."""
    tool = command_path("smartctl")
    if not tool:
        return {
            "available": False,
            "reason": "Máy cài đặt không có smartctl nên không kiểm tra được tình trạng ổ đĩa.",
        }
    try:
        result = run_command([tool, "-H", "-A", device], timeout=30, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        return {"available": False, "reason": f"Không chạy được smartctl: {exc}"}
    # smartctl uses bit-coded exit statuses; 0 and 4 still carry usable output.
    if result.returncode not in (0, 4):
        return {
            "available": False,
            "reason": "Ổ đĩa hoặc trình điều khiển không hỗ trợ SMART.",
        }
    return parse_smart_output(result.stdout or "")


def target_size_error(size_bytes: int | float | None) -> str | None:
    """Return a user-facing message when the target disk is too small.

    Checked *before* the first write so an undersized disk is never erased.
    """
    try:
        size = int(size_bytes)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return "Không xác định được dung lượng ổ đĩa; chưa có dữ liệu nào bị xóa."
    if size <= 0:
        return "Không xác định được dung lượng ổ đĩa; chưa có dữ liệu nào bị xóa."
    if size < MIN_TARGET_BYTES:
        return (
            f"Ổ đĩa chỉ có {format_size(size)}, trong khi TrueOS cần tối thiểu "
            f"{format_size(MIN_TARGET_BYTES)}. Chưa có dữ liệu nào bị xóa — hãy chọn ổ lớn hơn."
        )
    return None


def boot_readiness_errors(root: Path, release: str) -> list[str]:
    """Return the reasons the freshly written system might not boot.

    "Installation complete" must mean the machine can actually start, so the
    final gate checks the pieces GRUB/the kernel read at boot: the initramfs,
    the fstab root entry, os-release, grub.cfg and an EFI loader.
    """
    issues: list[str] = []
    if not (root / "etc/os-release").is_file():
        issues.append("thiếu /etc/os-release")
    initrd = root / "boot" / f"initrd.img-{release}"
    if not initrd.is_file() or initrd.stat().st_size == 0:
        issues.append(f"thiếu hoặc rỗng /boot/initrd.img-{release}")
    grub_cfg = root / "boot/grub/grub.cfg"
    if not grub_cfg.is_file() or not grub_cfg.read_text(encoding="utf-8", errors="replace").strip():
        issues.append("thiếu /boot/grub/grub.cfg")
    fstab = root / "etc/fstab"
    fstab_text = fstab.read_text(encoding="utf-8", errors="replace") if fstab.is_file() else ""
    if "TRUEOS_ROOT" not in fstab_text:
        issues.append("thiếu mục root (TRUEOS_ROOT) trong /etc/fstab")
    efi_dir = root / "boot/efi/EFI"
    has_efi = efi_dir.is_dir() and any(p.suffix.lower() == ".efi" for p in efi_dir.rglob("*"))
    if not has_efi:
        issues.append("không thấy EFI loader trong /boot/efi/EFI")
    return issues


def usability_warnings(root: Path, username: str, autologin: bool) -> list[str]:
    """Advisory checks for a system that boots but may not be pleasant to use.

    These never block the install: a missing store unit or autologin entry is
    worth telling the user about, but the machine still starts.
    """
    warnings: list[str] = []
    wants = root / "etc/systemd/system/multi-user.target.wants/trueos-store.service"
    if not (wants.is_file() or wants.is_symlink()):
        warnings.append("TrueOS Store chưa được bật (thiếu wants/trueos-store.service)")
    passwd = root / "etc/passwd"
    passwd_text = passwd.read_text(encoding="utf-8", errors="replace") if passwd.is_file() else ""
    if not re.search(rf"^{re.escape(username)}:", passwd_text, re.MULTILINE):
        warnings.append(f"không thấy tài khoản “{username}” trong /etc/passwd")
    home = root / "home" / username
    if not home.is_dir():
        warnings.append(f"thiếu thư mục /home/{username}")
    if autologin:
        cfg = root / "etc/lightdm/lightdm.conf.d/99-trueos-installed.conf"
        cfg_text = cfg.read_text(encoding="utf-8", errors="replace") if cfg.is_file() else ""
        if f"autologin-user={username}" not in cfg_text:
            warnings.append(f"autologin chưa trỏ tới “{username}”")
    return warnings


def install_target(request: dict[str, Any], send: Callable[[dict[str, Any]], None]) -> dict[str, Any]:
    if not installer_mode():
        raise PermissionError("Installer chỉ được phép chạy với trueos.installer=1.")
    device = str(request.get("device") or "")
    display = validate_display_name(str(request.get("display_name") or ""))
    username = validate_username(str(request.get("username") or ""))
    password = validate_password(str(request.get("password") or ""), str(request.get("password_confirmation") or ""))
    admin = bool(request.get("admin", True))
    autologin = bool(request.get("autologin", True))
    keep_data = bool(request.get("keep_data", False))
    reset_data = bool(request.get("reset_data", False))
    confirmation = str(request.get("confirmation") or "")
    available = {row["path"]: row for row in disk_rows()}
    if device not in available:
        raise ValueError("Ổ đĩa không hợp lệ hoặc là live media.")
    # A reinstall keeps the disk: asking for "ERASE" there would be a lie.
    if keep_data and reset_data:
        raise ValueError("Chỉ được chọn một trong hai: giữ dữ liệu hoặc xoá dữ liệu người dùng.")
    if reset_data:
        expected_confirmation = f"RESET {device}"
    elif keep_data:
        expected_confirmation = f"REINSTALL {device}"
    else:
        expected_confirmation = f"ERASE {device}"
    if confirmation != expected_confirmation:
        raise ValueError(f"Xác nhận phải chính xác là: {expected_confirmation}")
    info = available[device]
    size_problem = target_size_error(info["size"])
    if size_problem:
        # Refuse before the first write: a disk that cannot hold the system
        # must never be erased just to fail half way through.
        raise ValueError(size_problem)
    emit(send, "progress", stage="preflight", message="Đang kiểm tra công cụ và live media…")
    pf = preflight()
    release = str(pf.get("release") or "").strip()
    if not KERNEL_RELEASE_RE.fullmatch(release):
        raise RuntimeError("Không xác định được phiên bản nhân cài đặt (release).")
    fresh = {row["path"]: row for row in disk_rows()}
    if device not in fresh or fresh[device]["size"] != info["size"] or fresh[device]["model"] != info["model"]:
        raise RuntimeError("Thông tin ổ đĩa đã thay đổi; không thực hiện xóa.")
    root = TARGET_ROOT
    target_mounts: list[Path] = []
    source_mount: Path | None = None
    try:
        if reset_data:
            # "Xoá dữ liệu người dùng": the system, the installed software and
            # the boot setup are left untouched; only the files inside each
            # home directory are removed.
            emit(send, "progress", stage="disk", message="Đang kiểm tra bản cài để xoá dữ liệu người dùng…")
            parts = disk_partitions(device)
            if not all(key in parts for key in ("2", "3")):
                raise ValueError(
                    "Ổ này chưa có bản cài TrueOS nên không có dữ liệu người dùng để xoá. "
                    "Hãy chọn “Xoá toàn bộ ổ đĩa”."
                )
            emit(send, "progress", stage="mount", message="Đang mount phân vùng hệ thống…")
            root.mkdir(parents=True, exist_ok=True)
            run_command(["e2fsck", "-p", parts["3"]], timeout=900, check=False)
            run_checked(["mount", parts["3"], str(root)], timeout=30)
            target_mounts.append(root)
            if mount_is_read_only(root):
                raise RuntimeError(
                    "Phân vùng hệ thống đang ở chế độ chỉ đọc (hệ thống tệp có lỗi). "
                    "Hãy khởi động lại máy cài đặt rồi thử lại."
                )
            problem = keep_data_problem(root)
            if problem:
                raise ValueError(problem)
            emit(send, "progress", stage="cleanup", message="Đang xoá dữ liệu trong /home…")
            summary = reset_home_contents(root)
            emit(
                send,
                "progress",
                stage="complete",
                percent=100,
                message=f"Đã xoá dữ liệu của {summary['users']} tài khoản.",
            )
            return {
                "ok": True,
                "device": device,
                "mode": "reset-data",
                "users": summary["users"],
                "entries": summary["entries"],
                "verified": [],
                "warnings": [],
            }
        if keep_data:
            # "Cài lại hệ thống, giữ dữ liệu": the partition table and the root
            # filesystem are kept. rsync then refreshes every system directory
            # with --delete while /home is excluded (rsync never deletes
            # excluded paths), so user files survive a reinstall.
            emit(send, "progress", stage="disk", message="Đang kiểm tra bản cài cũ để giữ dữ liệu…")
            parts = disk_partitions(device)
            if not all(key in parts for key in ("2", "3")):
                raise ValueError(
                    "Ổ này chưa có bản cài TrueOS nên không có gì để giữ. "
                    "Hãy chọn “Xoá toàn bộ ổ đĩa”."
                )
            emit(send, "progress", stage="mount", message="Đang mount phân vùng hệ thống cũ…")
            root.mkdir(parents=True, exist_ok=True)
            # If the machine was powered off mid-install the ext4 may be dirty;
            # -p repairs only obvious problems and is a no-op on a clean volume.
            run_command(["e2fsck", "-p", parts["3"]], timeout=900, check=False)
            run_checked(["mount", parts["3"], str(root)], timeout=30)
            target_mounts.append(root)
            if mount_is_read_only(root):
                raise RuntimeError(
                    "Phân vùng hệ thống cũ đang ở chế độ chỉ đọc (hệ thống tệp có lỗi, "
                    "thường do lần tắt máy trước). Hãy chọn “Xoá toàn bộ ổ đĩa” hoặc khởi "
                    "động lại máy cài đặt rồi thử lại."
                )
            problem = keep_data_problem(root)
            if problem:
                raise ValueError(problem)
            # Immutable files (Deepin marks some state as immutable) make
            # --delete fail with "cannot delete non-empty directory". Clear the
            # flag on the system directories; user data under /home is left
            # untouched on purpose.
            for system_dir in ("var", "etc", "usr", "opt", "boot"):
                candidate = root / system_dir
                if candidate.is_dir():
                    run_command(["chattr", "-R", "-i", str(candidate)], timeout=300, check=False)
            # The ESP holds no user data, so rebuilding it is safe and avoids
            # carrying a broken loader from the previous install.
            run_checked(["mkfs.vfat", "-F32", "-n", "TRUEOS_EFI", parts["2"]], timeout=90)
        else:
            emit(send, "progress", stage="disk", message=f"Đang xóa và tạo phân vùng trên {device} ({format_size(info['size'])})…")
            run_checked(["sgdisk", "--zap-all", device], timeout=90)
            run_checked(["sgdisk", "-o", "-n", "1:2048:+1M", "-t", "1:ef02", "-n", "2:0:+512M", "-t", "2:ef00", "-n", "3:0:0", "-t", "3:8300", device], timeout=90)
            run_checked(["partprobe", device], timeout=30)
            time.sleep(2)
            parts = disk_partitions(device)
            if not all(key in parts for key in ("1", "2", "3")):
                raise RuntimeError("Không nhận diện đủ phân vùng mới tạo.")
            run_checked(["mkfs.vfat", "-F32", "-n", "TRUEOS_EFI", parts["2"]], timeout=90)
            run_checked(["mkfs.ext4", "-F", "-L", "TRUEOS_ROOT", parts["3"]], timeout=180)
            emit(send, "progress", stage="mount", message="Đang mount phân vùng hệ thống…")
            root.mkdir(parents=True, exist_ok=True)
            run_checked(["mount", parts["3"], str(root)], timeout=30)
            target_mounts.append(root)
        # A previous (interrupted) install may have left the completion marker;
        # drop it so a failed retry can never look complete.
        (root / "etc/trueos-install-complete").unlink(missing_ok=True)
        (root / "boot/efi").mkdir(parents=True, exist_ok=True)
        emit(send, "progress", stage="copy", message="Đang sao chép hệ thống TrueOS offline…")
        source_tmp = Path(tempfile.mkdtemp(prefix="trueos-installer-source-"))
        source_mount = source_tmp / "rootfs"
        source_mounted = False
        cleanup_error: RuntimeError | None = None
        try:
            source_mount.mkdir()
            run_checked(["mount", "-o", "loop,ro", str(Path(pf["media"]) / "live/filesystem.squashfs"), str(source_mount)], timeout=60)
            source_mounted = True
            rsync_args = [
                "rsync",
                "-aHAX",
                "--numeric-ids",
                "--delete",
                "--info=progress2",
                # Without this, --info=progress2 keeps re-scaling its
                # denominator while the file list grows, so the percentage
                # jumps backwards (observed 88% -> 76% -> 99% -> 93%).
                "--no-inc-recursive",
            ] + copy_excludes(keep_data) + keep_data_flags(keep_data)
            run_rsync_with_progress(rsync_args + [f"{source_mount}/", f"{root}/"], send)
        finally:
            # Never let TemporaryDirectory.rmtree() run against a still-mounted
            # read-only SquashFS: that raises Errno 30 and masks the real error.
            if source_mounted:
                if unmount_path(source_mount):
                    source_mount = None
                else:
                    cleanup_error = RuntimeError("Không thể unmount SquashFS nguồn sau khi sao chép hệ thống.")
            if source_mount is None:
                shutil.rmtree(source_tmp, ignore_errors=True)
        if cleanup_error is not None:
            raise cleanup_error
        (root / "boot/efi").mkdir(parents=True, exist_ok=True)
        run_checked(["mount", parts["2"], str(root / "boot/efi")], timeout=30)
        target_mounts.append(root / "boot/efi")
        emit(send, "progress", stage="kernel", message="Đang tạo kernel/initramfs native…")
        (root / "boot").mkdir(exist_ok=True)
        # Install the live kernel under its real release name and only build an
        # initramfs for a module tree that actually exists in the target.
        modules_dir = root / "lib/modules" / release
        if not modules_dir.is_dir():
            raise RuntimeError(f"Rootfs thiếu /lib/modules/{release} tương ứng nhân live; từ chối tạo initramfs không khớp.")
        if not (root / "boot" / f"config-{release}").is_file():
            raise RuntimeError(f"Rootfs thiếu /boot/config-{release}; mkinitramfs sẽ không tạo được initrd cho nhân này.")
        shutil.copy2(pf["kernel"], root / "boot" / f"vmlinuz-{release}")
        chroot_run(root, ["update-initramfs", "-c", "-k", release], timeout=600)
        initrd_path = root / "boot" / f"initrd.img-{release}"
        if not initrd_path.is_file() or initrd_path.stat().st_size == 0:
            raise RuntimeError(f"update-initramfs không tạo được /boot/initrd.img-{release}.")
        write_text(root / "etc/fstab", f"LABEL=TRUEOS_ROOT / ext4 noatime,commit=60 0 1\nLABEL=TRUEOS_EFI /boot/efi vfat umask=0077 0 1\n")
        write_text(root / "etc/hostname", str(request.get("hostname") or "trueos" ).strip() + "\n")
        emit(send, "progress", stage="accounts", message="Đang tạo tài khoản người dùng…")
        # hocsinh/giaovien are historical lab accounts; trueos-live is the
        # installer's temporary live account and must not survive on the target.
        for old in ("hocsinh", "giaovien", "trueos-live"):
            if old != username:
                chroot_run(root, ["userdel", "-r", old], timeout=60, check=False)
        passwd_after = (root / "etc/passwd").read_text(encoding="utf-8", errors="replace").splitlines()
        if any(line.startswith("trueos-live:") for line in passwd_after):
            raise RuntimeError("Không xóa được tài khoản live trueos-live khỏi hệ thống đích.")
        chroot_run(root, ["useradd", "-m", "-s", "/bin/bash", "-c", display, "-G", "audio,video,plugdev,netdev,dip", username], timeout=60)
        chroot_run(root, ["chpasswd"], timeout=30, input_text=f"{username}:{password}\n")
        if admin:
            chroot_run(root, ["usermod", "-aG", "sudo", username], timeout=30)
        chroot_run(root, ["passwd", "-l", "root"], timeout=30, check=False)
        (root / "root/trueos-accounts.txt").unlink(missing_ok=True)
        write_text(root / "etc/hostname", str(request.get("hostname") or "trueos").strip() + "\n")
        session_id = installed_desktop_session(root)
        write_text(root / "etc/lightdm/lightdm.conf.d/99-trueos-installed.conf", f"[Seat:*]\nuser-session={session_id}\nautologin-guest=false\n" + (f"autologin-user={username}\nautologin-user-timeout=0\nautologin-session={session_id}\n" if autologin else ""))
        for stale in ("50-trueos-autologin.conf", "99-trueos-live.conf"):
            (root / "etc/lightdm/lightdm.conf.d" / stale).unlink(missing_ok=True)
        emit(send, "progress", stage="bootloader", message="Đang cài bootloader UEFI/BIOS…")
        # Installed TrueOS must boot the same 6.6.84 HWE kernel whose initramfs
        # was just rebuilt, with a branded quiet menu. The base image's rolling
        # 6.12 kernel is kept under boot/stock-kernels-disabled but is not
        # offered to grub-mkconfig. The orphan increment/bli helpers come from
        # newer GRUB scripts and reference modules absent in bookworm 2.06;
        # the Deepin upgrade boot-kit is a live-only vendor hook.
        quarantine_stock_kernels(root, release)
        write_text(root / "etc/default/grub", (
            'GRUB_DEFAULT=0\n'
            'GRUB_TIMEOUT=5\n'
            'GRUB_TIMEOUT_STYLE=menu\n'
            'GRUB_DISTRIBUTOR="TrueOS"\n'
            'GRUB_CMDLINE_LINUX_DEFAULT="quiet splash"\n'
            'GRUB_CMDLINE_LINUX=""\n'
            'GRUB_DISABLE_OS_PROBER=true\n'
        ))
        for obsolete in ("08_fallback_counting", "25_bli", "99_deepin-boot-kit"):
            (root / "etc/grub.d" / obsolete).unlink(missing_ok=True)
        chroot_run(root, ["grub-install", "--target=x86_64-efi", "--efi-directory=/boot/efi", "--bootloader-id=TrueOS", "--removable", "--recheck"], timeout=180)
        chroot_run(root, ["grub-install", "--target=i386-pc", "--recheck", device], timeout=180)
        chroot_run(root, ["grub-mkconfig", "-o", "/boot/grub/grub.cfg"], timeout=120)
        for stale in ("trueos-installer.socket", "trueos-installer.service"):
            (root / "etc/systemd/system" / stale).unlink(missing_ok=True)
        (root / "etc/systemd/system/sockets.target.wants/trueos-installer.socket").unlink(missing_ok=True)
        shutil.rmtree(root / "usr/lib/trueos-installer", ignore_errors=True)
        (root / "usr/local/sbin/trueos-installer-helper").unlink(missing_ok=True)
        grub_cfg = root / "boot/grub/grub.cfg"
        grub_text = grub_cfg.read_text(encoding="utf-8", errors="replace") if grub_cfg.is_file() else ""
        if f"/boot/vmlinuz-{release}" not in grub_text or "6.12.20-amd64-desktop-rolling" in grub_text:
            raise RuntimeError("grub.cfg không trỏ đúng nhân 6.6 LTS đã cài hoặc còn menu nhân stock 6.12.")
        issues = boot_readiness_errors(root, release)
        if issues:
            # Never report success for a system that cannot start.
            raise RuntimeError(
                "Cài đặt đã ghi xong nhưng hệ thống có thể không khởi động được: "
                + "; ".join(issues)
                + ". Hãy chạy lại trình cài đặt."
            )
        warnings = usability_warnings(root, username, autologin)
        for warning in warnings:
            emit(send, "progress", stage="complete", message=f"Cảnh báo: {warning}")
        # Positive marker so support can tell a fully installed system from one
        # that was interrupted: /etc/trueos-install-complete only exists after
        # every readiness check passed.
        write_text(
            root / "etc/trueos-install-complete",
            "device=%s\nrelease=%s\nuser=%s\nat=%s\n"
            % (device, release, username, datetime.now(timezone.utc).isoformat()),
        )
        emit(send, "progress", stage="complete", message="Cài đặt hoàn tất.")
        return {
            "ok": True,
            "device": device,
            "username": username,
            "display_name": display,
            "admin": admin,
            "autologin": autologin,
            "verified": ["os-release", "initramfs", "grub.cfg", "fstab", "efi-loader"],
            "warnings": warnings,
        }
    finally:
        if source_mount:
            unmount_path(source_mount)
        for mount in reversed(target_mounts):
            unmount_path(mount)


def handle(req: dict[str, Any], send: Callable[[dict[str, Any]], None]) -> dict[str, Any]:
    command = req.get("command")
    if command == "check":
        return {"ok": True, "installer_mode": installer_mode(), "preflight": preflight()}
    if command == "list_disks":
        return {"ok": True, "disks": disk_rows()}
    if command == "smart":
        device = str(req.get("device") or "")
        available = {row["path"]: row for row in disk_rows()}
        if device not in available:
            raise ValueError("Ổ đĩa không hợp lệ hoặc là live media.")
        verdict = smart_check(device)
        level, message = smart_health_message(verdict)
        return {"ok": True, "device": device, "level": level, "message": message, "smart": verdict}
    if command == "install":
        return install_target(req, send)
    raise ValueError("Lệnh installer không được hỗ trợ.")


def serve_socket(sock: socket.socket) -> None:
    while True:
        try:
            conn, _ = sock.accept()
        except OSError:
            # The listener was closed (shutdown/reload): leave quietly instead
            # of letting a traceback escape from the service thread.
            return
        with conn:
            def send(payload: dict[str, Any]) -> None:
                conn.sendall((json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8"))
            try:
                raw = conn.makefile("rb").readline(65536)
                if not raw:
                    continue
                payload = json.loads(raw.decode("utf-8"))
                beacon = ProgressBeacon(send)
                beacon.start()
                try:
                    result = handle(payload, beacon.send)
                finally:
                    beacon.stop()
                send(result)
            except Exception as exc:
                send({"ok": False, "error": str(exc)})


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--socket-activated", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        print(json.dumps({"ok": True, "installer_mode": installer_mode(), "preflight": preflight()}, ensure_ascii=False))
        return 0
    if not args.socket_activated:
        raise SystemExit("Chỉ được chạy qua systemd socket activation.")
    sock = socket.fromfd(3, socket.AF_UNIX, socket.SOCK_STREAM)
    serve_socket(sock)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
