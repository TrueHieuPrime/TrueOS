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
import time
from pathlib import Path
from typing import Any, Callable

INSTALLER_FLAG = "trueos.installer=1"
SOCKET_PATH = "/run/trueos-installer.sock"
TARGET_ROOT = Path("/mnt/trueos-target")
USERNAME_RE = re.compile(r"^[a-z_][a-z0-9_-]{0,31}$")
RESERVED_NAMES = {"root", "bin", "daemon", "sys", "sync", "games", "man", "lp", "mail", "news", "uucp", "proxy", "www-data", "backup", "list", "irc", "gnats", "nobody", "systemd-network", "systemd-resolve", "messagebus", "trueos", "trueos-live", "trueos-installer", "hocsinh", "giaovien"}
REQUIRED_TOOLS = ("lsblk", "findmnt", "sgdisk", "partprobe", "mkfs.vfat", "mkfs.ext4", "mount", "umount", "rsync", "chroot", "grub-install", "grub-mkconfig", "useradd", "chpasswd", "update-initramfs")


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


def preflight() -> dict[str, Any]:
    missing = [tool for tool in REQUIRED_TOOLS if command_path(tool) is None]
    media = live_media_root()
    kernel = media / "live/vmlinuz-6.6"
    initrd = media / "live/initrd-6.6"
    if missing:
        raise RuntimeError("Thiếu công cụ installer: " + ", ".join(missing))
    if not kernel.is_file() or not initrd.is_file():
        raise RuntimeError("Live media thiếu kernel/initramfs 6.6.")
    return {"media": str(media), "kernel": str(kernel), "initrd": str(initrd), "tools": True}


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


def run_checked(argv: list[str], *, timeout: int = 120) -> str:
    result = run_command(argv, timeout=timeout)
    return result.stdout.strip()


def write_text(path: Path, content: str, mode: int = 0o644) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    os.chmod(path, mode)


def chroot_run(root: Path, argv: list[str], *, timeout: int = 120, input_text: str | None = None) -> str:
    mounts = [("proc", root / "proc", "proc"), ("sysfs", root / "sys", "sysfs")]
    for source, target, fstype in mounts:
        target.mkdir(parents=True, exist_ok=True)
        run_command(["mount", "-t", fstype, source, str(target)], timeout=15)
    (root / "dev").mkdir(exist_ok=True)
    run_command(["mount", "--rbind", "/dev", str(root / "dev")], timeout=15)
    try:
        return run_command(["chroot", str(root), *argv], timeout=timeout, input_text=input_text).stdout.strip()
    finally:
        for target in (root / "dev", root / "sys", root / "proc"):
            run_command(["umount", "-Rlf", str(target)], timeout=20, check=False)


def install_target(request: dict[str, Any], send: Callable[[dict[str, Any]], None]) -> dict[str, Any]:
    if not installer_mode():
        raise PermissionError("Installer chỉ được phép chạy với trueos.installer=1.")
    device = str(request.get("device") or "")
    display = validate_display_name(str(request.get("display_name") or ""))
    username = validate_username(str(request.get("username") or ""))
    password = validate_password(str(request.get("password") or ""), str(request.get("password_confirmation") or ""))
    admin = bool(request.get("admin", True))
    autologin = bool(request.get("autologin", True))
    confirmation = str(request.get("confirmation") or "")
    available = {row["path"]: row for row in disk_rows()}
    if device not in available:
        raise ValueError("Ổ đĩa không hợp lệ hoặc là live media.")
    if confirmation != f"ERASE {device}":
        raise ValueError(f"Xác nhận phải chính xác là: ERASE {device}")
    info = available[device]
    emit(send, "progress", stage="preflight", message="Đang kiểm tra công cụ và live media…")
    pf = preflight()
    fresh = {row["path"]: row for row in disk_rows()}
    if device not in fresh or fresh[device]["size"] != info["size"] or fresh[device]["model"] != info["model"]:
        raise RuntimeError("Thông tin ổ đĩa đã thay đổi; không thực hiện xóa.")
    root = TARGET_ROOT
    target_mounts: list[Path] = []
    source_mount: Path | None = None
    try:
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
        (root / "boot/efi").mkdir(parents=True, exist_ok=True)
        emit(send, "progress", stage="copy", message="Đang sao chép hệ thống TrueOS offline…")
        with tempfile.TemporaryDirectory(prefix="trueos-installer-source-") as source_tmp:
            source_mount = Path(source_tmp) / "rootfs"
            source_mount.mkdir()
            run_checked(["mount", "-o", "loop,ro", str(Path(pf["media"]) / "live/filesystem.squashfs"), str(source_mount)], timeout=60)
            run_checked(["rsync", "-aHAX", "--numeric-ids", "--delete", "--exclude=/dev/*", "--exclude=/proc/*", "--exclude=/sys/*", "--exclude=/run/*", "--exclude=/tmp/*", "--exclude=/mnt/*", "--exclude=/media/*", "--exclude=/boot/efi/*", f"{source_mount}/", f"{root}/"], timeout=900)
            run_checked(["umount", "-Rlf", str(source_mount)], timeout=30, check=False)
            source_mount = None
        (root / "boot/efi").mkdir(parents=True, exist_ok=True)
        run_checked(["mount", parts["2"], str(root / "boot/efi")], timeout=30)
        target_mounts.append(root / "boot/efi")
        emit(send, "progress", stage="kernel", message="Đang tạo kernel/initramfs native…")
        (root / "boot").mkdir(exist_ok=True)
        shutil.copy2(pf["kernel"], root / "boot/vmlinuz-6.6")
        if not (root / "lib/modules").exists():
            raise RuntimeError("Rootfs không có /lib/modules; từ chối cài native boot để tránh hệ thống không khởi động.")
        chroot_run(root, ["update-initramfs", "-c", "-k", "6.6"], timeout=300)
        write_text(root / "etc/fstab", f"LABEL=TRUEOS_ROOT / ext4 noatime,commit=60 0 1\nLABEL=TRUEOS_EFI /boot/efi vfat umask=0077 0 1\n")
        write_text(root / "etc/hostname", str(request.get("hostname") or "trueos" ).strip() + "\n")
        emit(send, "progress", stage="accounts", message="Đang tạo tài khoản người dùng…")
        for old in ("hocsinh", "giaovien"):
            if old != username:
                chroot_run(root, ["userdel", "-r", old], timeout=60, check=False)
        chroot_run(root, ["useradd", "-m", "-s", "/bin/bash", "-c", display, "-G", "audio,video,plugdev,netdev,dip", username], timeout=60)
        chroot_run(root, ["chpasswd"], timeout=30, input_text=f"{username}:{password}\n")
        if admin:
            chroot_run(root, ["usermod", "-aG", "sudo", username], timeout=30)
        chroot_run(root, ["passwd", "-l", "root"], timeout=30, check=False)
        (root / "root/trueos-accounts.txt").unlink(missing_ok=True)
        write_text(root / "etc/hostname", str(request.get("hostname") or "trueos").strip() + "\n")
        write_text(root / "etc/lightdm/lightdm.conf.d/99-trueos-installed.conf", f"[Seat:*]\nuser-session=deepin\nautologin-guest=false\n" + (f"autologin-user={username}\nautologin-user-timeout=0\nautologin-session=deepin\n" if autologin else ""))
        for stale in ("50-trueos-autologin.conf", "99-trueos-live.conf"):
            (root / "etc/lightdm/lightdm.conf.d" / stale).unlink(missing_ok=True)
        emit(send, "progress", stage="bootloader", message="Đang cài bootloader UEFI/BIOS…")
        chroot_run(root, ["grub-install", "--target=x86_64-efi", "--efi-directory=/boot/efi", "--bootloader-id=TrueOS", "--removable", "--recheck"], timeout=180)
        chroot_run(root, ["grub-install", "--target=i386-pc", "--recheck", device], timeout=180)
        chroot_run(root, ["grub-mkconfig", "-o", "/boot/grub/grub.cfg"], timeout=120)
        for stale in ("trueos-installer.socket", "trueos-installer.service"):
            (root / "etc/systemd/system" / stale).unlink(missing_ok=True)
        shutil.rmtree(root / "usr/lib/trueos-installer", ignore_errors=True)
        (root / "usr/local/sbin/trueos-installer-helper").unlink(missing_ok=True)
        emit(send, "progress", stage="complete", message="Cài đặt hoàn tất.")
        return {"ok": True, "device": device, "username": username, "display_name": display, "admin": admin, "autologin": autologin}
    finally:
        if source_mount:
            run_command(["umount", "-Rlf", str(source_mount)], timeout=30, check=False)
        for mount in reversed(target_mounts):
            run_command(["umount", "-Rlf", str(mount)], timeout=30, check=False)


def handle(req: dict[str, Any], send: Callable[[dict[str, Any]], None]) -> dict[str, Any]:
    command = req.get("command")
    if command == "check":
        return {"ok": True, "installer_mode": installer_mode(), "preflight": preflight()}
    if command == "list_disks":
        return {"ok": True, "disks": disk_rows()}
    if command == "install":
        return install_target(req, send)
    raise ValueError("Lệnh installer không được hỗ trợ.")


def serve_socket(sock: socket.socket) -> None:
    while True:
        conn, _ = sock.accept()
        with conn:
            def send(payload: dict[str, Any]) -> None:
                conn.sendall((json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8"))
            try:
                raw = conn.makefile("rb").readline(65536)
                if not raw:
                    continue
                result = handle(json.loads(raw.decode("utf-8")), send)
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
