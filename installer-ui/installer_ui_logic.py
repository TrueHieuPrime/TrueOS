"""Pure helpers for the TrueOS installer UI.

This module intentionally imports **no GTK** so the logic can be unit-tested on
any machine (including CI) without a display or the `gi` bindings.

It owns three things:
  * mapping backend progress stages to a progress-bar fraction,
  * the timeout policy (idle timeout + hard cap) used by the socket client,
  * the user-facing failure text, which must be honest about a partially
    written disk.
"""
from __future__ import annotations


import json
import os
import shutil
import socket
import time
from pathlib import Path
from typing import Any, Callable

SOCKET_PATH = "/run/trueos-installer.sock"

# Where the installer UI writes its log, and where a saved copy may go.
INSTALLER_LOG_PATH = Path("/tmp/trueos-installer.log")
MEDIA_ROOTS = (
    "/media",
    "/run/media",
)
# AF_UNIX exists on Linux (production). Windows builds of Python may omit it;
# the fallback keeps this module importable so the pure logic stays testable.
DEFAULT_SOCKET_FAMILY = getattr(socket, "AF_UNIX", socket.AF_INET)

# Backend stages, in the order trueos_installer_helper.py emits them.
STAGE_ORDER = (
    "preflight",
    "disk",
    "mount",
    "copy",
    "cleanup",
    "kernel",
    "accounts",
    "bootloader",
    "complete",
)

# Fraction shown when a stage starts. The copy stage dominates wall-clock time,
# so it gets a wide span and is interpolated over time instead of jumping.
STAGE_FRACTIONS = {
    "preflight": 0.02,
    "disk": 0.06,
    "mount": 0.10,
    "copy": 0.18,
    "cleanup": 0.60,
    "kernel": 0.84,
    "accounts": 0.90,
    "bootloader": 0.96,
    "complete": 1.0,
}

# Stages after which the target disk has already been erased/partitioned.
DISK_TOUCHED_STAGES = frozenset({"disk", "mount", "copy", "kernel", "accounts", "bootloader"})

# No event for this long means the backend is wedged, not merely slow. The copy
# stage streams percentages every couple of seconds, and the longest genuinely
# silent step (update-initramfs) is capped at 600 s in the helper, so 900 s of
# total silence is a real problem rather than a slow machine.
IDLE_TIMEOUT_SECONDS = 900
# Absolute ceiling so a backend that keeps emitting events forever still ends.
HARD_TIMEOUT_SECONDS = 3 * 60 * 60

# Expected duration of the copy stage, used to interpolate its fraction.
COPY_ESTIMATE_SECONDS = 900.0


class InstallerTimeout(RuntimeError):
    """Raised when the backend stops making progress or exceeds the hard cap."""

    def __init__(self, message: str, *, kind: str, stage: str | None, seconds: float) -> None:
        super().__init__(message)
        self.kind = kind  # "idle" | "hard"
        self.stage = stage
        self.seconds = seconds


class InstallerClient:
    """Talks to the privileged backend over the installer-only socket.

    The install request can legitimately run for a long time on slow disks, so
    the timeout is *progress aware*: every event the backend emits keeps the
    session alive, and only a genuinely wedged backend (or the hard ceiling)
    makes the UI give up.
    """

    def __init__(
        self,
        socket_path: str | tuple[str, int] = SOCKET_PATH,
        *,
        family: int = DEFAULT_SOCKET_FAMILY,
        idle_timeout: float = IDLE_TIMEOUT_SECONDS,
        hard_timeout: float = HARD_TIMEOUT_SECONDS,
    ) -> None:
        self.socket_path = socket_path
        self.family = family
        self.idle_timeout = idle_timeout
        self.hard_timeout = hard_timeout
        self.last_stage: str | None = None

    def request(
        self,
        payload: dict[str, Any],
        on_event: Callable[[dict[str, Any]], None] | None = None,
    ) -> dict[str, Any]:
        self.last_stage = None
        with socket.socket(self.family, socket.SOCK_STREAM) as sock:
            sock.settimeout(self.idle_timeout)
            sock.connect(self.socket_path)
            sock.sendall((json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8"))
            final: dict[str, Any] | None = None
            started = time.monotonic()
            with sock.makefile("r", encoding="utf-8") as stream:
                while True:
                    elapsed = time.monotonic() - started
                    if elapsed > self.hard_timeout:
                        raise InstallerTimeout(
                            "vượt thời gian cài đặt tối đa",
                            kind="hard",
                            stage=self.last_stage,
                            seconds=elapsed,
                        )
                    try:
                        line = stream.readline()
                    except socket.timeout:
                        raise InstallerTimeout(
                            "backend không gửi tiến độ mới",
                            kind="idle",
                            stage=self.last_stage,
                            seconds=self.idle_timeout,
                        ) from None
                    if not line:
                        break
                    if not line.strip():
                        continue
                    item = json.loads(line)
                    if item.get("stage"):
                        self.last_stage = str(item["stage"])
                    if item.get("event"):
                        # Progress events are never the result, even when no
                        # callback was supplied.
                        if on_event:
                            on_event(item)
                        continue
                    final = item
            if final is None:
                raise RuntimeError("Installer backend không trả kết quả.")
            return final


def stage_fraction(
    stage: str | None,
    *,
    copy_elapsed: float | None = None,
    copy_percent: int | float | None = None,
) -> float | None:
    """Return the progress fraction for *stage*.

    Returns ``None`` for an unknown stage so callers can leave the bar alone.
    During the long copy stage the fraction ramps with elapsed time, capped at
    the start of the next stage.
    """
    if stage is None:
        return None
    base = STAGE_FRACTIONS.get(stage)
    if base is None:
        return None
    if stage == "copy" and copy_percent is not None:
        span_end = STAGE_FRACTIONS["kernel"]
        ratio = max(0.0, min(1.0, float(copy_percent) / 100.0))
        if ratio <= 0.0:
            return base
        if ratio >= 1.0:
            return span_end
        return base + (span_end - base) * ratio
    if stage == "copy" and copy_elapsed is not None:
        span_end = STAGE_FRACTIONS["kernel"]
        ratio = max(0.0, min(1.0, copy_elapsed / COPY_ESTIMATE_SECONDS))
        if ratio <= 0.0:
            return base
        if ratio >= 1.0:
            return span_end
        return base + (span_end - base) * ratio
    return base


def stage_label(stage: str | None) -> str:
    return {
        "preflight": "kiểm tra môi trường",
        "disk": "phân vùng ổ đĩa",
        "mount": "mount phân vùng",
        "copy": "sao chép hệ thống",
        "kernel": "tạo kernel/initramfs",
        "accounts": "tạo tài khoản",
        "bootloader": "cài bootloader",
        "complete": "hoàn tất",
    }.get(stage or "", stage or "không rõ")


def disk_is_touched(stage: str | None) -> bool:
    return (stage or "") in DISK_TOUCHED_STAGES


def failure_message(exc: BaseException, *, stage: str | None = None, keep_data: bool = False) -> str:
    """Build the message shown when installation does not finish.

    The text must never imply the machine is safe to reboot into: once the
    disk stage has run, the target disk is partially written and unbootable.
    """
    if stage is None:
        stage = getattr(exc, "stage", None)
    touched = disk_is_touched(stage)
    where = f" ở bước “{stage_label(stage)}”" if stage else ""

    if isinstance(exc, InstallerTimeout):
        if exc.kind == "idle":
            head = (
                f"Trình cài đặt không nhận được tiến độ mới trong "
                f"{int(exc.seconds)} giây{where}."
            )
        else:
            head = (
                f"Quá thời gian cài đặt tối đa ({int(exc.seconds // 60)} phút){where}."
            )
    else:
        detail = str(exc).strip() or exc.__class__.__name__
        head = f"Cài đặt thất bại{where}: {detail}"

    if keep_data:
        # A keep-data run never partitions or formats the disk, so it must not
        # tell the user their disk was erased: /home is still there.
        tail = (
            " Ổ đĩa đã KHÔNG bị định dạng lại và /home vẫn còn nguyên, nhưng hệ thống "
            "có thể chưa hoàn tất. Hãy chạy lại trình cài đặt ở chế độ “Giữ dữ liệu”. "
            "Nếu lỗi lặp lại, xem /tmp/trueos-installer.log và báo lại bước bị lỗi."
        )
    elif touched:
        tail = (
            " Ổ đĩa đích đã bị xóa/ghi một phần và KHÔNG khởi động được. "
            "Hãy chạy lại trình cài đặt trên cùng ổ đĩa để hoàn tất (dữ liệu cũ trên ổ đã mất). "
            "Nếu lỗi lặp lại, xem /tmp/trueos-installer.log và báo lại bước bị lỗi."
        )
    else:
        tail = " Chưa có dữ liệu nào bị ghi lên ổ đĩa; bạn có thể sửa lỗi rồi thử lại."
    return head + tail


def completion_message(result: dict[str, Any]) -> str:
    """Success text for each mode — a reset is not an installation."""
    if str(result.get("mode") or "") == "reset-data":
        users = int(result.get("users") or 0)
        entries = int(result.get("entries") or 0)
        return (
            f"Đã xoá dữ liệu của {users} tài khoản ({entries} mục). "
            "Hệ thống và phần mềm đã cài vẫn nguyên; học sinh có thể đăng nhập lại."
        )
    verified = result.get("verified") or []
    detail = f" Đã kiểm tra: {', '.join(verified)}." if verified else ""
    warnings = result.get("warnings") or []
    warn = (" Lưu ý: " + "; ".join(warnings) + ".") if warnings else ""
    return "Cài đặt hoàn tất. Bạn có thể khởi động lại máy." + detail + warn


class ProgressTracker:
    """Tracks the current stage so failures can name the step that broke."""

    def __init__(self) -> None:
        self.stage: str | None = None
        self.copy_started_at: float | None = None
        self.events = 0

    def on_event(self, event: dict, *, now: float) -> tuple[str, float | None, str | None]:
        """Consume a backend event and return (message, fraction, stage)."""
        stage = event.get("stage")
        message = event.get("message") or "Đang xử lý…"
        if stage:
            self.stage = stage
            if stage == "copy" and self.copy_started_at is None:
                self.copy_started_at = now
        self.events += 1

        elapsed = None
        if self.stage == "copy" and self.copy_started_at is not None:
            elapsed = max(0.0, now - self.copy_started_at)
        percent = event.get("percent")
        if not isinstance(percent, (int, float)):
            percent = None
        return (
            str(message),
            stage_fraction(self.stage, copy_elapsed=elapsed, copy_percent=percent),
            self.stage,
        )


# ---------------------------------------------------------------------------
# Saving the install log (idea #21)
#
# After a failure the only useful thing left is the log, and the person holding
# the machine may have to send it to support. The UI can copy it to a USB stick
# that the desktop already mounted, or to the home folder as a fallback.
# ---------------------------------------------------------------------------

def log_file_name(now: float | None = None) -> str:
    """A copy that cannot overwrite yesterday's log."""
    stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime(now if now is not None else time.time()))
    return f"trueos-install-{stamp}.log"


def export_candidates(home: Path | None, media_roots: list[Path] | None = None) -> list[Path]:
    """Directories where the log can be written, home first, then mounted USB sticks.

    Only directories that exist and are writable are returned, because offering
    a target that fails halfway is worse than offering none.
    """
    candidates: list[Path] = []

    def add(path: Path | None) -> None:
        if path is None:
            return
        try:
            if path.is_dir() and os.access(path, os.W_OK) and path not in candidates:
                candidates.append(path)
        except OSError:
            return

    add(home)
    roots = [Path(r) for r in MEDIA_ROOTS] if media_roots is None else list(media_roots)
    user = os.environ.get("USER") or os.environ.get("LOGNAME") or ""
    for root in roots:
        try:
            if not root.is_dir():
                continue
        except OSError:
            continue
        # udisks mounts sticks either at /media/<label> or /media/<user>/<label>.
        named = [root / user] if user else []
        bases = [root, *named]
        for base in bases:
            try:
                for child in sorted(base.iterdir()):
                    if child.is_dir():
                        add(child)
            except OSError:
                continue
    return candidates


def export_log(log_path: Path, destination: Path, *, now: float | None = None) -> Path:
    """Copy the installer log into ``destination`` and return the written path."""
    if not log_path.is_file() or log_path.stat().st_size == 0:
        raise RuntimeError("Chưa có nhật ký để lưu: trình cài đặt chưa ghi được dòng nào.")
    target = destination / log_file_name(now)
    try:
        shutil.copyfile(log_path, target)
    except OSError as exc:
        raise RuntimeError(f"Không ghi được nhật ký vào {destination}: {exc.strerror or exc}") from exc
    return target


def save_log_anywhere(
    log_path: Path, home: Path | None, media_roots: list[Path] | None = None, *, now: float | None = None
) -> Path:
    """Write the log to the first usable place, or explain why nothing was saved."""
    candidates = export_candidates(home, media_roots)
    if not candidates:
        raise RuntimeError(
            "Không tìm thấy nơi nào để lưu nhật ký. Hãy cắm USB (máy sẽ tự nhận) rồi thử lại, "
            "hoặc chụp ảnh màn hình thông báo lỗi để gửi hỗ trợ."
        )
    last_error: RuntimeError | None = None
    for destination in candidates:
        try:
            return export_log(log_path, destination, now=now)
        except RuntimeError as exc:  # try the next candidate
            last_error = exc
    raise last_error or RuntimeError("Không lưu được nhật ký.")
