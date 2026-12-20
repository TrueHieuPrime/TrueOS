#!/usr/bin/env python3
"""Weekly reminder to back up student work (idea #42).

Teachers lose a term of files because nobody told them it was time to copy the
lab machines. This runs from a systemd user timer once a week: if the last
backup marker is missing or older than the interval, it shows one desktop
notification. It never copies anything itself — it only remembers the date.

Marker: ~/.trueos-last-backup containing an ISO date (YYYY-MM-DD). Clicking the
notification is not required; the store's help page explains how to copy.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

MARKER_NAME = ".trueos-last-backup"
DEFAULT_INTERVAL_DAYS = 14
TITLE = "Sao lưu bài học sinh"


def read_last_backup(marker: Path) -> date | None:
    try:
        raw = marker.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    if not raw:
        return None
    try:
        return datetime.strptime(raw[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def write_last_backup(marker: Path, when: date) -> None:
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(when.isoformat() + "\n", encoding="utf-8")


def is_due(last: date | None, today: date, interval_days: int = DEFAULT_INTERVAL_DAYS) -> bool:
    """A machine that never recorded a backup is always due."""
    if last is None:
        return True
    return (today - last) >= timedelta(days=interval_days)


def reminder_text(last: date | None, today: date) -> str:
    if last is None:
        return (
            "Máy này chưa ghi lần sao lưu nào. Hãy chép thư mục bài làm của học sinh "
            "ra USB, rồi mở kho ứng dụng → Trợ giúp để xem cách đánh dấu đã sao lưu."
        )
    days = (today - last).days
    return (
        f"Đã {days} ngày kể từ lần sao lưu gần nhất. Hãy chép bài làm của học sinh ra USB "
        "trước khi dọn máy cho lớp khác."
    )


def notify(text: str) -> bool:
    """Show a desktop notification; silently false when there is no notifier."""
    for command in (
        ["notify-send", "-a", "TrueOS", "-i", "document-save", TITLE, text],
        ["zenity", "--info", f"--title={TITLE}", f"--text={text}"],
    ):
        if not shutil.which(command[0]):
            continue
        try:
            subprocess.run(command, check=False, timeout=15)
            return True
        except (OSError, subprocess.SubprocessError):
            continue
    return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Nhắc sao lưu bài học sinh.")
    parser.add_argument("--mark", action="store_true", help="ghi hôm nay là đã sao lưu")
    parser.add_argument("--interval-days", type=int, default=DEFAULT_INTERVAL_DAYS)
    parser.add_argument("--dry-run", action="store_true", help="chỉ in, không hiện thông báo")
    args = parser.parse_args(argv)

    home = Path.home()
    marker = home / MARKER_NAME
    today = date.today()
    if args.mark:
        write_last_backup(marker, today)
        print(f"Đã ghi nhận sao lưu ngày {today.isoformat()}.")
        return 0

    last = read_last_backup(marker)
    if not is_due(last, today, args.interval_days):
        return 0
    text = reminder_text(last, today)
    if args.dry_run:
        print(f"{TITLE}: {text}")
        return 0
    notify(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
