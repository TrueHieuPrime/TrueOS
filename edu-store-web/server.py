#!/usr/bin/env python3
"""Edu Store Web — Lightweight standalone App Store & Desktop Preview Server.

Designed for Intel i3-7100 / 4GB RAM / 1TB HDD: zero third-party Python dependencies,
minimal RAM footprint, single compact state.json to avoid HDD file fragmentation.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import re
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from typing import Any
from urllib.parse import parse_qs, urlparse
import urllib.error
import urllib.request
import webbrowser


# ---------------------------------------------------------------------------
# System health (idea #19): what a teacher or a technician needs to know when
# the machine feels wrong, readable from the browser without a terminal.
# ---------------------------------------------------------------------------

HEALTH_MARKER = Path("/etc/trueos-install-complete")
BUILD_INFO = Path("/etc/trueos-build-info")
LAST_UPDATE = Path("/var/lib/trueos/last-update.json")


def _read_text(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _format_uptime(seconds: float) -> str:
    minutes = int(seconds // 60)
    days, minutes = divmod(minutes, 60 * 24)
    hours, minutes = divmod(minutes, 60)
    if days:
        return f"{days} ngày {hours} giờ"
    if hours:
        return f"{hours} giờ {minutes} phút"
    return f"{minutes} phút"


def _service_state(name: str) -> str:
    """Best effort: the store runs sandboxed, so systemctl may be unavailable."""
    try:
        result = subprocess.run(
            ["systemctl", "is-active", name],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return "không đọc được"
    return (result.stdout or result.stderr or "").strip() or "không đọc được"


def parse_build_info(text: str) -> dict[str, str]:
    """Read the key=value build provenance written into the image."""
    info: dict[str, str] = {}
    for line in text.splitlines():
        key, sep, value = line.partition("=")
        if sep and key.strip():
            info[key.strip()] = value.strip()
    return info


def _uptime_seconds() -> float | None:
    """Seconds since boot, readable even when /proc is restricted.

    The store service runs with ProcSubset=pid, which hides /proc/uptime and
    /proc/meminfo; CLOCK_BOOTTIME is a syscall and keeps working there.
    """
    clock = getattr(time, "CLOCK_BOOTTIME", None)
    if clock is not None:
        try:
            return time.clock_gettime(clock)
        except OSError:
            pass
    line = _read_text("/proc/uptime").split()
    if line:
        try:
            return float(line[0])
        except ValueError:
            return None
    return None


def _memory_usage() -> tuple[int, int] | None:
    """(total_kb, available_kb) using /proc when readable, sysconf as fallback."""
    meminfo: dict[str, int] = {}
    for line in _read_text("/proc/meminfo").splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[1].isdigit():
            meminfo[parts[0].rstrip(":")] = int(parts[1])
    total_kb = meminfo.get("MemTotal", 0)
    if total_kb:
        return total_kb, meminfo.get("MemAvailable", meminfo.get("MemFree", 0))
    # Fallback: sysconf reads the same numbers through sysinfo(2), which the
    # service sandbox does not restrict.
    try:
        page = os.sysconf("SC_PAGE_SIZE")
        total = os.sysconf("SC_PHYS_PAGES") * page // 1024
        available = os.sysconf("SC_AVPHYS_PAGES") * page // 1024
    except (AttributeError, ValueError, OSError):
        return None
    if total <= 0:
        return None
    return total, available


def system_health() -> dict[str, Any]:
    """Snapshot of the machine: kernel, uptime, RAM, disk, services, install state."""
    checks: list[dict[str, Any]] = []

    def add(name: str, label: str, value: str, ok: bool = True) -> None:
        checks.append({"name": name, "label": label, "value": value, "ok": ok})

    kernel = os.uname().release if hasattr(os, "uname") else ""
    add("kernel", "Nhân (kernel)", kernel or "không đọc được", ok=bool(kernel))

    uptime = _uptime_seconds()
    if uptime is None:
        add("uptime", "Thời gian đã chạy", "không đọc được", ok=False)
    else:
        add("uptime", "Thời gian đã chạy", _format_uptime(uptime))

    memory = _memory_usage()
    if memory is None:
        add("memory", "Bộ nhớ RAM", "không đọc được", ok=False)
    else:
        total_kb, available_kb = memory
        used_pct = round(100 * (total_kb - available_kb) / total_kb)
        add(
            "memory",
            "Bộ nhớ RAM",
            f"{round(total_kb / 1048576, 1)} GB, đang dùng {used_pct}%",
            ok=used_pct < 92,
        )

    try:
        usage = shutil.disk_usage("/")
        free_gb = round(usage.free / 1024**3, 1)
        total_gb = round(usage.total / 1024**3, 1)
        disk_numbers = {
            "free_mb": int(usage.free // (1024 * 1024)),
            "total_mb": int(usage.total // (1024 * 1024)),
        }
        add(
            "disk",
            "Dung lượng trống",
            f"{free_gb} GB / {total_gb} GB",
            ok=usage.free > 2 * 1024**3,
        )
    except OSError:
        disk_numbers = None
        add("disk", "Dung lượng trống", "không đọc được", ok=False)

    for unit, label in (("trueos-store", "TrueOS Store"), ("lightdm", "Màn hình đăng nhập")):
        state = _service_state(unit)
        add(unit, label, state, ok=state == "active")

    if HEALTH_MARKER.is_file():
        add("install", "Bản cài đặt", "đã cài hoàn tất", ok=True)
    else:
        add("install", "Bản cài đặt", "chưa hoàn tất (thiếu dấu hoàn tất)", ok=False)

    build = parse_build_info(_read_text(str(BUILD_INFO)))
    commit = build.get("build_commit") or ""
    if commit and commit != "unknown":
        when = build.get("build_date", "")[:10]
        add("build", "Bản dựng (ISO)", f"{commit[:12]}" + (f", {when}" if when else ""), ok=True)
    else:
        add("build", "Bản dựng (ISO)", "không rõ (ảnh không có /etc/trueos-build-info)", ok=False)

    try:
        update = json.loads(_read_text(str(LAST_UPDATE)) or "{}")
        if not isinstance(update, dict):
            update = {}
    except json.JSONDecodeError:
        update = {}
    if update.get("version"):
        when = str(update.get("applied_at", ""))[:16].replace("T", " ")
        add("update", "Cập nhật gần nhất", f"phiên bản {update['version']}" + (f", {when}" if when else ""), ok=True)
    else:
        add("update", "Cập nhật gần nhất", "chưa có bản cập nhật nào", ok=True)

    problems = [c for c in checks if not c["ok"]]
    return {
        "ok": not problems,
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "problems": len(problems),
        "checks": checks,
        # Machine-readable space, so the store can warn before a teacher picks
        # more software than the disk can hold (idea #33).
        "disk": disk_numbers,
    }


def health_page(health: dict[str, Any]) -> str:
    """Small self-contained page in the same palette as the Store."""
    rows = []
    for check in health["checks"]:
        state = "Đạt" if check["ok"] else "Cần chú ý"
        rows.append(
            "<tr>"
            f'<td class="label">{check["label"]}</td>'
            f'<td class="value">{check["value"]}</td>'
            f'<td class="state {"ok" if check["ok"] else "warn"}">{state}</td>'
            "</tr>"
        )
    status = (
        "Máy đang hoạt động bình thường."
        if health["ok"]
        else f"Có {health['problems']} mục cần chú ý."
    )
    return (
        "<!DOCTYPE html><html lang=\"vi\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        "<title>Kiểm tra hệ thống — TrueOS</title><style>"
        "body{margin:0;background:#17181b;color:#f3f5f8;"
        "font-family:'Google Sans','Be Vietnam Pro',system-ui,sans-serif;font-size:14px;line-height:1.55}"
        ".wrap{max-width:720px;margin:0 auto;padding:40px 24px}"
        "h1{font-size:26px;line-height:1.2;margin:0 0 8px;letter-spacing:-0.01em}"
        ".sub{color:#9ca3b0;margin:0 0 24px}"
        "table{width:100%;border-collapse:collapse;margin:24px 0}"
        "td,th{padding:12px 8px;border-bottom:1px solid #2d3038;text-align:left}"
        "th{font-size:12px;color:#8a919e;font-weight:600}"
        ".label{width:38%;color:#9ca3b0}"
        ".state{width:120px;font-weight:600;font-size:12px}"
        ".state.ok{color:#34d399}.state.warn{color:#f4b740}"
        "a{color:#2ca7f8;text-decoration:none}"
        ".foot{margin-top:24px;color:#8a919e;font-size:12px}"
        "</style></head><body><div class=\"wrap\">"
        "<h1>Kiểm tra hệ thống</h1>"
        f"<p class=\"sub\">{status} Số liệu lúc {health['checked_at'][:19].replace('T', ' ')} UTC.</p>"
        "<table><thead><tr><th>Mục</th><th>Giá trị</th><th>Trạng thái</th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table>"
        "<p class=\"foot\">Trang này chỉ đọc thông tin cục bộ, không gửi dữ liệu đi đâu. "
        "<a href=\"/health/report.txt\" download>Tải báo cáo (.txt)</a> · "
        "<a href=\"/\">Quay lại kho ứng dụng</a></p>"
        "</div></body></html>"
    )


# ---------------------------------------------------------------------------
# Plain-text health report (idea #26): the teacher copies this one file to a USB
# stick or a chat message instead of describing the machine over the phone.
# ---------------------------------------------------------------------------

def health_report_text(health: dict[str, Any]) -> str:
    """A self-contained report: verdict, every reading, and what it means."""
    lines = [
        "TrueOS — Báo cáo tình trạng máy",
        f"Thời điểm: {health.get('checked_at', '')}",
        "Kết luận: " + ("máy hoạt động bình thường" if health.get("ok") else f"{health.get('problems', 0)} mục cần chú ý"),
        "",
        "Chi tiết:",
    ]
    for check in health.get("checks") or []:
        mark = "Đạt      " if check.get("ok") else "Cần chú ý"
        lines.append(f"  [{mark}] {check.get('label')}: {check.get('value')}")
    lines += [
        "",
        "Ghi chú: báo cáo này chỉ đọc thông tin cục bộ trên máy, không gửi dữ liệu đi đâu.",
        "Nếu cần hỗ trợ, hãy gửi tệp này kèm mô tả hiện tượng.",
    ]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Printable catalogue (idea #25): the lab wall needs a paper list, and a dark
# page would waste toner, so this one is deliberately light and print-first.
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Help page (idea #29): the features added in this cycle (health, printable
# list, keep-data reinstall, log export) are useless if nobody knows they exist.
# One offline page in plain Vietnamese, linked from the sidebar and the hero.
# ---------------------------------------------------------------------------

HELP_SECTIONS = (
    (
        "Cài phần mềm",
        "Chọn phần mềm trong kho → “+ Chọn” → mở thanh giỏ ở đáy → “Cài đặt tất cả”. "
        "Phần mềm chưa có gói cài sẽ hiện là mô phỏng, không giả vờ đã cài.",
    ),
    (
        "Kiểm tra máy",
        "Mở “Kiểm tra hệ thống” để xem nhân, RAM, dung lượng, dịch vụ và bản dựng của máy. "
        "Nếu cần gửi hỗ trợ, bấm “Tải báo cáo (.txt)” ở cuối trang đó.",
    ),
    (
        "In danh sách phần mềm",
        "Mở “In danh sách phần mềm” để có bản in gọn (nền sáng, tiết kiệm mực) dán ở phòng máy. "
        "Danh sách lấy từ chính kho ứng dụng trên máy nên luôn khớp.",
    ),
    (
        "Cài lại mà giữ dữ liệu",
        "Khi khởi động từ USB cài đặt, chọn “Giữ dữ liệu: chỉ cài lại hệ thống, giữ nguyên /home” "
        "rồi gõ xác nhận REINSTALL. Ổ đĩa không bị định dạng lại; tệp của học sinh vẫn còn. "
        "Nếu chỉ muốn dọn máy cho lớp khác, chọn “Chỉ xoá dữ liệu người dùng” và gõ RESET: "
        "hệ thống và phần mềm đã cài giữ nguyên, chỉ dữ liệu trong /home bị xoá.",
    ),
    (
        "Khi cài đặt gặp lỗi",
        "Màn hình cài đặt có nút “Lưu nhật ký”: cắm USB rồi bấm, tệp nhật ký sẽ được chép sang để gửi hỗ trợ. "
        "Thông báo lỗi luôn nói rõ đĩa đã bị ghi hay chưa.",
    ),
    (
        "Cỡ chữ và tương phản",
        "Trong thanh bên của kho ứng dụng có “Cỡ chữ” và “Tương phản” cho lớp học dùng máy chiếu. "
        "Lựa chọn được nhớ cho lần mở sau.",
    ),
    (
        "Nhắc sao lưu bài học sinh",
        "Máy tự hiện thông báo vào sáng thứ Hai nếu đã 14 ngày chưa sao lưu. Sau khi chép bài làm "
        "ra USB, mở Trợ giúp hoặc chạy “trueos-backup-reminder --mark” để tạm hoãn thêm 14 ngày.",
    ),
    (
        "Kiểm kê nhiều máy bằng USB",
        "Cắm USB vào từng máy và chạy “trueos-report --out /media/$USER/<tên USB>”, mỗi máy ghi một "
        "tệp. Về máy của tổ trưởng, chạy “trueos-report --summarize <thư mục USB>” để có bảng tổng hợp.",
    ),
)


# ---------------------------------------------------------------------------
# Install log page (idea #38): "what was put on this machine, and when?".
# The state file already keeps the last 25 installs; this page makes them
# readable (and printable) instead of hiding them in JSON.
# ---------------------------------------------------------------------------

def log_page(state: dict[str, Any]) -> str:
    """Newest-first table of recent installs, honest about simulations."""
    history = [h for h in (state.get("history") or []) if isinstance(h, dict)]
    rows = []
    for entry in reversed(history):
        kind = "Windows .exe" if entry.get("install_type") == "wine_exe" else "Linux APT"
        result = "Mô phỏng" if entry.get("simulated") else "Đã cài"
        css = "warn" if entry.get("simulated") else "ok"
        stamp = str(entry.get("timestamp") or "")[:19].replace("T", " ")
        rows.append(
            "<tr>"
            f'<td class="num">{_html_escape(stamp)}</td>'
            f'<td>{_html_escape(entry.get("name"))}</td>'
            f'<td class="num">{_html_escape(entry.get("version"))}</td>'
            f"<td>{kind}</td>"
            f'<td class="{css}">{result}</td>'
            "</tr>"
        )
    body = "".join(rows) or '<tr><td colspan="5">Chưa có lần cài nào trên máy này.</td></tr>'
    return (
        "<!DOCTYPE html><html lang=\"vi\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        "<title>Nhật ký cài đặt — TrueOS</title><style>"
        "body{margin:0;background:#ffffff;color:#101418;"
        "font-family:'Google Sans','Be Vietnam Pro',system-ui,sans-serif;font-size:13px}"
        ".wrap{max-width:820px;margin:0 auto;padding:32px 28px}"
        "h1{font-size:22px;margin:0 0 2px}"
        ".sub{color:#5b6470;margin:0 0 18px}"
        "table{width:100%;border-collapse:collapse}"
        "th,td{text-align:left;padding:6px 8px;border-bottom:1px solid #eceff2}"
        "th{font-size:11px;text-transform:uppercase;color:#5b6470}"
        ".num{font-variant-numeric:tabular-nums;white-space:nowrap}"
        ".ok{color:#0b7a4b;font-weight:600}.warn{color:#a8620a;font-weight:600}"
        ".foot{margin-top:22px;color:#5b6470;font-size:11px}"
        "@media print{.wrap{padding:0}}"
        "</style></head><body><div class=\"wrap\">"
        "<h1>Nhật ký cài đặt</h1>"
        f"<p class=\"sub\">{len(history)} lần gần nhất. Mô phỏng nghĩa là máy chưa thực sự cài gói đó.</p>"
        "<table><thead><tr><th>Thời điểm</th><th>Phần mềm</th><th>Phiên bản</th>"
        "<th>Cách cài</th><th>Kết quả</th></tr></thead><tbody>"
        + body
        + "</tbody></table>"
        "<p class=\"foot\">Trang này đọc từ nhật ký cục bộ của kho ứng dụng; không gửi dữ liệu đi đâu. "
        "<a href=\"/\">Quay lại kho ứng dụng</a></p>"
        "</div></body></html>"
    )


# ---------------------------------------------------------------------------
# Handover sheet (idea #36): one printable page per machine. When a lab changes
# hands between shifts, "what is on this PC and is it healthy?" should not need
# a phone call. Same light palette as the catalogue print to save ink.
# ---------------------------------------------------------------------------

def handover_page(health: dict[str, Any], state: dict[str, Any], catalog: dict[str, Any]) -> str:
    """Printable summary: identity, build, last update, health, installed apps."""
    build = parse_build_info(_read_text(str(BUILD_INFO)))
    try:
        last = json.loads(_read_text(str(LAST_UPDATE)) or "{}")
        if not isinstance(last, dict):
            last = {}
    except json.JSONDecodeError:
        last = {}
    commit = str(build.get("build_commit") or "")[:12]
    built = str(build.get("build_date") or "")[:10]
    names = {
        str(a.get("id")): str(a.get("name"))
        for a in (catalog.get("apps") or [])
        if isinstance(a, dict)
    }
    installed = [names.get(str(i), str(i)) for i in (state.get("installed") or {})]

    rows = []
    for check in health.get("checks") or []:
        rows.append(
            "<tr>"
            f'<td>{_html_escape(check.get("label"))}</td>'
            f'<td>{_html_escape(check.get("value"))}</td>'
            f'<td class="{"ok" if check.get("ok") else "warn"}">'
            f'{"Đạt" if check.get("ok") else "Cần chú ý"}</td>'
            "</tr>"
        )
    apps_html = "".join(f"<li>{_html_escape(name)}</li>" for name in sorted(installed))
    apps_html = apps_html or "<li>(chưa cài phần mềm nào)</li>"
    when = _html_escape(str(health.get("checked_at", ""))[:19].replace("T", " "))
    last_version = _html_escape(str(last.get("version") or "chưa có"))
    last_date = str(last.get("applied_at") or "")[:10]
    identity = _html_escape(commit or "không rõ")
    if built:
        identity += " · " + _html_escape(built)
    if last_date:
        last_version += " · " + _html_escape(last_date)
    return (
        "<!DOCTYPE html><html lang=\"vi\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        "<title>Phiếu bàn giao — TrueOS</title><style>"
        "body{margin:0;background:#ffffff;color:#101418;"
        "font-family:'Google Sans','Be Vietnam Pro',system-ui,sans-serif;font-size:13px;line-height:1.5}"
        ".wrap{max-width:760px;margin:0 auto;padding:32px 28px}"
        "h1{font-size:22px;margin:0 0 2px}"
        ".sub{color:#5b6470;margin:0 0 20px}"
        "h2{font-size:14px;margin:22px 0 8px;border-bottom:1px solid #d7dbe0;padding-bottom:4px}"
        "table{width:100%;border-collapse:collapse}"
        "th,td{text-align:left;padding:5px 8px;border-bottom:1px solid #eceff2}"
        "th{font-size:11px;text-transform:uppercase;color:#5b6470}"
        ".ok{color:#0b7a4b;font-weight:600}.warn{color:#a8620a;font-weight:600}"
        "ul{margin:0;padding-left:18px}li{margin:2px 0}"
        ".meta{display:flex;gap:24px;flex-wrap:wrap;margin:8px 0 0}"
        ".meta div{min-width:180px}"
        ".meta b{display:block;font-size:11px;text-transform:uppercase;color:#5b6470}"
        ".sign{display:flex;gap:40px;margin-top:32px}"
        ".sign div{flex:1;border-top:1px solid #101418;padding-top:6px;color:#5b6470;font-size:11px}"
        ".foot{margin-top:24px;color:#5b6470;font-size:11px}"
        "@media print{body{font-size:12px}.wrap{padding:0}}"
        "</style></head><body><div class=\"wrap\">"
        "<h1>Phiếu bàn giao máy TrueOS</h1>"
        "<p class=\"sub\">In ra và dán lên máy để ca sau biết máy đang ở trạng thái nào.</p>"
        "<div class=\"meta\">"
        f"<div><b>Thời điểm in</b>{when}</div>"
        f"<div><b>Bản dựng</b>{identity}</div>"
        f"<div><b>Cập nhật gần nhất</b>{last_version}</div>"
        "</div>"
        "<h2>Tình trạng máy</h2>"
        "<table><thead><tr><th>Mục</th><th>Giá trị</th><th>Trạng thái</th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table>"
        f"<h2>Phần mềm đã cài ({len(installed)})</h2><ul>{apps_html}</ul>"
        "<div class=\"sign\"><div>Người bàn giao (ký, ghi rõ họ tên)</div>"
        "<div>Người nhận (ký, ghi rõ họ tên)</div></div>"
        "<p class=\"foot\">Phiếu này do máy tự tạo từ thông tin cục bộ; không gửi dữ liệu đi đâu. "
        "<a href=\"/\">Quay lại kho ứng dụng</a></p>"
        "</div></body></html>"
    )


def help_page() -> str:
    """Offline help: the six things a teacher actually needs to know."""
    sections = []
    for index, (title, body) in enumerate(HELP_SECTIONS, start=1):
        sections.append(
            f'<section><h2><span class="num">{index}</span>{_html_escape(title)}</h2>'
            f"<p>{_html_escape(body)}</p></section>"
        )
    return (
        "<!DOCTYPE html><html lang=\"vi\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        "<title>Trợ giúp — TrueOS</title><style>"
        "body{margin:0;background:#17181b;color:#f3f5f8;"
        "font-family:'Google Sans','Be Vietnam Pro',system-ui,sans-serif;font-size:14px;line-height:1.6}"
        ".wrap{max-width:720px;margin:0 auto;padding:40px 24px}"
        "h1{font-size:26px;line-height:1.2;margin:0 0 6px;letter-spacing:-0.01em}"
        ".sub{color:#9ca3b0;margin:0 0 28px}"
        "section{margin:0 0 22px;padding:16px 18px;border:1px solid #2d3038;border-radius:12px;background:#202226}"
        "h2{display:flex;gap:10px;align-items:baseline;font-size:16px;margin:0 0 6px}"
        ".num{color:#8a919e;font-size:12px;font-variant-numeric:tabular-nums}"
        "p{margin:0;color:#9ca3b0}"
        "a{color:#2ca7f8;text-decoration:none}"
        ".foot{margin-top:28px;color:#8a919e;font-size:12px;display:flex;gap:12px;flex-wrap:wrap}"
        # Print: teachers tape this page to the lab wall, so drop the dark theme.
        "@media print{body{background:#fff;color:#111}"
        ".wrap{padding:0}h1{color:#111}.sub{color:#444}"
        "section{background:#fff;border-color:#d7dbe0}"
        "h2{color:#111}.num{color:#666}p{color:#333}"
        "a{color:#111}.no-print{display:none}}"
        "</style></head><body><div class=\"wrap\">"
        "<h1>Trợ giúp nhanh</h1>"
        f"<p class=\"sub\">{len(HELP_SECTIONS)} việc thường gặp trên máy TrueOS. "
        "Trang này không cần mạng và in ra được.</p>"
        "<p class=\"sub no-print\"><a href=\"#\" onclick=\"window.print();return false\">"
        "In trang trợ giúp</a></p>"
        + "".join(sections)
        + "<p class=\"foot\"><a href=\"/health\">Kiểm tra hệ thống</a>"
        "<a href=\"/print\">In danh sách phần mềm</a>"
        "<a href=\"/\">Quay lại kho ứng dụng</a></p>"
        "</div></body></html>"
    )


# ---------------------------------------------------------------------------
# Selected apps as a plain list (idea #30): the teacher ticks what the class
# needs, then hands the technician one file instead of a chat screenshot.
# ---------------------------------------------------------------------------

def selection_report_text(catalog: dict[str, Any], selected_ids: list[str]) -> str:
    """Checklist of the selected apps, grouped by subject."""
    apps = {str(a.get("id")): a for a in (catalog.get("apps") or []) if isinstance(a, dict)}
    chosen = [apps[app_id] for app_id in selected_ids if app_id in apps]
    total_mb = sum(int(a.get("size_mb") or 0) for a in chosen)
    lines = [
        "TrueOS — Danh sách phần mềm đã chọn",
        f"Thời điểm: {now_iso()}",
        f"Tổng cộng: {len(chosen)} phần mềm, khoảng {total_mb} MB",
        "",
    ]
    if not chosen:
        lines.append("(Chưa chọn phần mềm nào.)")
    else:
        grouped: dict[str, list[dict[str, Any]]] = {}
        for app in chosen:
            grouped.setdefault(str(app.get("subject") or "Khác"), []).append(app)
        for subject in sorted(grouped):
            lines.append(f"{subject}:")
            for app in sorted(grouped[subject], key=lambda a: str(a.get("name") or "")):
                install_type = "Windows .exe" if app.get("install_type") == "wine_exe" else "Linux APT"
                lines.append(
                    f"  [ ] {app.get('name')} — khối {app.get('grades')} — "
                    f"{int(app.get('size_mb') or 0)} MB — {install_type}"
                )
            lines.append("")
    lines += [
        "Ghi chú: danh sách này lấy từ kho ứng dụng trên máy, không gửi dữ liệu đi đâu.",
        "Mở kho ứng dụng để cài đặt, hoặc chuyển tệp này cho kỹ thuật viên phòng máy.",
    ]
    return "\n".join(lines) + "\n"

def _html_escape(value: Any) -> str:
    text = "" if value is None else str(value)
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def print_page(catalog: dict[str, Any]) -> str:
    """A printable inventory of the catalogue, grouped by subject.

    Ideas #25/#40: the wall sheet can be narrowed to one grade or one subject,
    because a lab usually needs "what does grade 11 install?" rather than all 16.
    """
    return print_page_filtered(catalog, grade=None, subject=None)


def app_matches_grade_value(app: dict[str, Any], grade: str) -> bool:
    """True when an app serves that grade ("Tất cả" serves every grade)."""
    raw = str(app.get("grades") or "")
    lowered = raw.lower()
    if "tất cả" in lowered or "tat ca" in lowered:
        return True
    parts = [p.strip() for p in raw.replace(";", ",").split(",") if p.strip()]
    return grade in parts


def print_page_filtered(
    catalog: dict[str, Any], *, grade: str | None = None, subject: str | None = None
) -> str:
    """Printable inventory, optionally narrowed to one grade or subject."""
    everything = [a for a in (catalog.get("apps") or []) if isinstance(a, dict)]
    apps = everything
    if grade and grade != "all":
        apps = [a for a in apps if app_matches_grade_value(a, grade)]
    if subject:
        apps = [a for a in apps if str(a.get("subject") or "") == subject]
    if not apps:
        apps = []
    grouped: dict[str, list[dict[str, Any]]] = {}
    for app in apps:
        # Not "subject": that would overwrite the filter argument (bug caught by
        # the print tests — the heading showed the last subject instead of the
        # requested filter).
        subject_name = str(app.get("subject") or "Khác")
        grouped.setdefault(subject_name, []).append(app)
    total_mb = sum(int(app.get("size_mb") or 0) for app in apps)
    hardware = str(catalog.get("target_hardware") or "")

    sections = []
    for subject_name in sorted(grouped):
        rows = []
        for app in sorted(grouped[subject_name], key=lambda a: str(a.get("name") or "")):
            install_type = "Windows .exe" if app.get("install_type") == "wine_exe" else "Linux APT"
            rows.append(
                "<tr>"
                f'<td>{_html_escape(app.get("name"))}</td>'
                f'<td class="num">{_html_escape(app.get("grades"))}</td>'
                f'<td class="num">{int(app.get("size_mb") or 0)} MB</td>'
                f'<td class="num">{install_type}</td>'
                "</tr>"
            )
        sections.append(
            f"<h2>{_html_escape(subject_name)}</h2>"
            '<table><thead><tr><th>Phần mềm</th><th>Khối</th><th>Dung lượng</th>'
            "<th>Định dạng</th></tr></thead><tbody>"
            + "".join(rows)
            + "</tbody></table>"
        )

    return (
        "<!DOCTYPE html><html lang=\"vi\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        "<title>Danh sách phần mềm — TrueOS</title><style>"
        "body{margin:0;background:#ffffff;color:#111318;"
        "font-family:'Google Sans','Be Vietnam Pro',system-ui,sans-serif;font-size:13px;line-height:1.5}"
        ".wrap{max-width:760px;margin:0 auto;padding:32px 24px}"
        "h1{font-size:24px;margin:0 0 4px;letter-spacing:-0.01em}"
        ".sub{color:#4b5260;margin:0 0 8px}"
        "h2{font-size:15px;margin:24px 0 6px;padding-bottom:4px;border-bottom:1px solid #c9ced6}"
        "table{width:100%;border-collapse:collapse}"
        "th,td{padding:5px 6px;border-bottom:1px solid #e3e6eb;text-align:left}"
        "th{font-size:11px;text-transform:uppercase;letter-spacing:0.04em;color:#4b5260}"
        "td.num{white-space:nowrap;font-variant-numeric:tabular-nums}"
        ".foot{margin-top:24px;color:#4b5260;font-size:12px}"
        "@media print{@page{margin:12mm}.no-print{display:none}"
        "h2{break-after:avoid}tr{break-inside:avoid}}"
        "</style></head><body><div class=\"wrap\">"
        f"<h1>Danh sách phần mềm học tập TrueOS{(' — khối ' + _html_escape(grade)) if grade and grade != 'all' else ''}"
        f"{(' — ' + _html_escape(subject)) if subject else ''}</h1>"
        f"<p class=\"sub\">{len(apps)} phần mềm · tổng dung lượng khoảng {total_mb} MB"
        + (f" · { _html_escape(hardware)}" if hardware else "")
        + "</p>"
        # Filter bar: only on screen, never on paper.
        + '<p class="sub no-print">In theo: '
        + '<a href="/print">Tất cả</a>'
        + " · "
        + " · ".join(
            f'<a href="/print?grade={g}">Khối {g}</a>' for g in ("10", "11", "12")
        )
        + "</p>"
        + "".join(sections)
        + "<p class=\"foot\">Danh sách lấy từ kho ứng dụng cục bộ trên máy này, "
        "không gửi dữ liệu đi đâu.</p>"
        "</div></body></html>"
    )
    return (
        "<!DOCTYPE html><html lang=\"vi\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        "<title>Kiểm tra hệ thống — TrueOS</title><style>"
        "body{margin:0;background:#17181b;color:#f3f5f8;"
        "font-family:'Google Sans','Be Vietnam Pro',system-ui,sans-serif;font-size:14px;line-height:1.55}"
        ".wrap{max-width:720px;margin:0 auto;padding:40px 24px}"
        "h1{font-size:26px;line-height:1.2;margin:0 0 8px;letter-spacing:-0.01em}"
        ".sub{color:#9ca3b0;margin:0 0 24px}"
        ".badge{display:inline-block;padding:2px 10px;border-radius:8px;font-size:12px;font-weight:600}"
        ".badge.ok{background:#173324;color:#34d399}.badge.warn{background:#382c16;color:#f4b740}"
        "table{width:100%;border-collapse:collapse;margin:24px 0}"
        "td,th{padding:12px 8px;border-bottom:1px solid #2d3038;text-align:left}"
        "th{font-size:12px;color:#8a919e;font-weight:600}"
        ".label{width:38%;color:#9ca3b0}"
        ".state{width:120px;font-weight:600;font-size:12px}"
        ".state.ok{color:#34d399}.state.warn{color:#f4b740}"
        "a{color:#2ca7f8;text-decoration:none}"
        ".foot{margin-top:24px;color:#8a919e;font-size:12px}"
        "</style></head><body><div class=\"wrap\">"
        "<h1>Kiểm tra hệ thống</h1>"
        f"<p class=\"sub\">{status} Số liệu lúc {health['checked_at'][:19].replace('T', ' ')} UTC.</p>"
        "<table><thead><tr><th>Mục</th><th>Giá trị</th><th>Trạng thái</th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table>"
        "<p class=\"foot\">Trang này chỉ đọc thông tin cục bộ, không gửi dữ liệu đi đâu. "
        "<a href=\"/\">Quay lại kho ứng dụng</a></p>"
        "</div></body></html>"
    )

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent


@dataclass
class StorePaths:
    repo_root: Path
    catalog_path: Path
    public_dir: Path
    desktop_preview_path: Path
    hw_profile_path: Path
    policy_path: Path
    sample_exe: Path
    runtime_dir: Path
    state_path: Path
    focus_state_dir: Path
    prefix_root: Path
    desktop_dir: Path


def default_paths() -> StorePaths:
    runtime_dir = SCRIPT_DIR / ".runtime"
    return StorePaths(
        repo_root=REPO_ROOT,
        catalog_path=SCRIPT_DIR / "data" / "catalog.json",
        public_dir=SCRIPT_DIR / "public",
        desktop_preview_path=REPO_ROOT / "desktop-winlike" / "desktop-shell" / "eduos_desktop_preview.html",
        hw_profile_path=REPO_ROOT / "desktop-winlike" / "profiles" / "hardware_i3_4gb_hdd.toml",
        policy_path=REPO_ROOT / "config" / "focus_policy.toml",
        sample_exe=REPO_ROOT / "demo-kit" / "assets" / "sample_app" / "GeoGebra_VN_Setup.exe",
        runtime_dir=runtime_dir,
        state_path=runtime_dir / "state.json",
        focus_state_dir=runtime_dir / "focus_state",
        prefix_root=runtime_dir / "prefixes",
        desktop_dir=runtime_dir / "applications",
    )


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def find_rust_binary(name: str, repo_root: Path = REPO_ROOT) -> Path:
    env_key = "EDUOS_FOCUS_BIN" if name == "focus-guard" else "EDUOS_RUNNER_BIN"
    if os.environ.get(env_key):
        cand = Path(os.environ[env_key])
        if cand.exists():
            return cand

    exe_suffix = ".exe" if os.name == "nt" else ""
    for profile in ("release", "debug"):
        cand = repo_root / "target" / profile / f"{name}{exe_suffix}"
        if cand.exists():
            return cand

    for sys_cand in (Path("/usr/local/bin") / name, Path("/usr/bin") / name):
        if sys_cand.exists():
            return sys_cand

    found = shutil.which(name) or shutil.which(f"{name}{exe_suffix}")
    if found:
        return Path(found)
    raise FileNotFoundError(f"Khong tim thay binary '{name}'. Hay chay 'cargo build --workspace'.")


def run_rust_json_full(argv: list[str]) -> tuple[int, Any, str, str]:
    """Chạy helper Rust, trả về (exit_code, data, stdout, stderr).

    data là JSON đã parse nếu stdout/stderr hợp lệ, ngược lại là
    {"raw": <text>, "exit_code": code}. Không ném ngoại lệ.
    """
    proc = subprocess.run(
        argv,
        shell=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    stdout = proc.stdout or ""
    stderr = proc.stderr or ""
    text = stdout.strip() or stderr.strip()
    try:
        data: Any = json.loads(text)
    except json.JSONDecodeError:
        data = {"raw": text, "exit_code": proc.returncode}
    return proc.returncode, data, stdout, stderr


def run_rust_json(argv: list[str]) -> tuple[int, Any]:
    code, data, _stdout, _stderr = run_rust_json_full(argv)
    return code, data


def last_nonempty_line(text: str) -> str:
    """Dòng nội dung cuối cùng (bỏ dòng trống) — dùng làm `error` ngắn gọn."""
    lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
    return lines[-1] if lines else ""


def parse_focus_minutes(raw: Any) -> tuple[int | None, str | None]:
    """Kiểm tra số phút cho /api/focus/start.

    Chỉ chấp nhận số nguyên 1..480. Từ chối bool, số thập phân, chuỗi rỗng,
    0, số âm và giá trị > 480. Trả về (minutes, None) khi hợp lệ,
    ngược lại (None, thông báo lỗi tiếng Việt).
    """
    if isinstance(raw, bool):
        return None, "Số phút phải là số nguyên từ 1 đến 480 (không chấp nhận true/false)."
    if isinstance(raw, int):
        minutes = raw
    elif isinstance(raw, float):
        if not raw.is_integer():
            return None, "Số phút phải là số nguyên, không chấp nhận số thập phân."
        minutes = int(raw)
    elif isinstance(raw, str):
        s = raw.strip()
        if not s:
            return None, "Số phút không được để trống."
        if not re.fullmatch(r"[0-9]+", s):
            return None, "Số phút phải là số nguyên từ 1 đến 480."
        minutes = int(s)
    else:
        return None, "Số phút phải là số nguyên từ 1 đến 480."
    if minutes < 1 or minutes > 480:
        return None, f"Số phút phải nằm trong khoảng 1 đến 480 (nhận được {minutes})."
    return minutes, None


def is_fixture_exe(path: Path) -> bool:
    """Nhận diện file installer giả lập (fixture 128 byte / chữ ký demo)."""
    try:
        size = path.stat().st_size
    except OSError:
        return True
    if size <= 1024:
        return True
    try:
        with path.open("rb") as fh:
            head = fh.read(256)
    except OSError:
        return True
    return b"Harmless Test Fixture" in head


def load_catalog(paths: StorePaths) -> dict[str, Any]:
    return json.loads(paths.catalog_path.read_text(encoding="utf-8"))


def load_state(paths: StorePaths) -> dict[str, Any]:
    if not paths.state_path.exists():
        return {"selected_ids": [], "installed": {}, "history": []}
    return json.loads(paths.state_path.read_text(encoding="utf-8"))


def save_state(paths: StorePaths, state: dict[str, Any]) -> None:
    paths.state_path.parent.mkdir(parents=True, exist_ok=True)
    paths.state_path.write_text(
        json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def ensure_sample_exe(exe_path: Path) -> None:
    if exe_path.exists():
        return
    exe_path.parent.mkdir(parents=True, exist_ok=True)
    payload = b"MZ\x90\x00EduOS Harmless Test Fixture (Not Executable Code)\r\n"
    exe_path.write_bytes(payload.ljust(128, b"\x00"))


def install_app(paths: StorePaths, app_id: str, allow_live_apt: bool = False) -> dict[str, Any]:
    catalog = load_catalog(paths)
    app = next((a for a in catalog.get("apps", []) if a["id"] == app_id), None)
    if app is None:
        raise ValueError(f"Khong tim thay ung dung co ma '{app_id}'")

    install_type = app["install_type"]
    pkg_or_exe = app["package_or_exe"]

    simulated = False

    if install_type == "wine_exe":
        bundled = paths.repo_root / "demo-kit" / "assets" / "sample_app" / Path(pkg_or_exe).name
        if bundled.exists():
            exe_target = bundled
        else:
            exe_target = paths.runtime_dir / "staged_exes" / Path(pkg_or_exe).name
            ensure_sample_exe(exe_target)

        runner_bin = str(find_rust_binary("edu-exe-runner", paths.repo_root))
        # Fixture 128 byte va may thieu wine64 deu KHONG the cai that:
        # chi chay che do mo phong (dry-run) va bao ro cho client.
        fixture = is_fixture_exe(exe_target)
        wine_ok = bool(shutil.which("wine64"))
        if fixture or not wine_ok:
            simulated = True
        argv = [
            runner_bin,
            str(exe_target),
            "--low-ram",
            "--prefix-root",
            str(paths.prefix_root),
            "--desktop-dir",
            str(paths.desktop_dir),
            "--json",
        ]
        if simulated:
            argv.append("--dry-run")
        code, detail = run_rust_json(argv)
        if code != 0:
            raise RuntimeError(f"edu-exe-runner failed: {detail}")
        if simulated:
            detail = dict(detail) if isinstance(detail, dict) else {"raw": detail}
            detail["mode"] = "dry_run_exe"
            detail["simulated"] = True
            reasons = []
            if fixture:
                reasons.append("tệp installer là fixture thử nghiệm (128 byte)")
            if not wine_ok:
                reasons.append("máy không có wine64")
            detail["note"] = (
                "CHỈ MÔ PHỎNG, KHÔNG CÀI ĐẶT THẬT (" + ", ".join(reasons) + "). "
                "Không có ứng dụng nào được cài vào hệ thống."
            )
    elif install_type == "apt":
        if allow_live_apt and os.name == "posix" and shutil.which("apt-get"):
            cmd = ["apt-get", "install", "-y", "--no-install-recommends", pkg_or_exe]
            if hasattr(os, "geteuid") and os.geteuid() != 0:
                cmd = ["sudo", "-n"] + cmd
            proc = subprocess.run(cmd, shell=False, capture_output=True, text=True, check=False)
            detail = {
                "mode": "live_apt",
                "command": " ".join(cmd),
                "exit_code": proc.returncode,
                "stdout": proc.stdout[-600:],
                "stderr": proc.stderr[-600:],
            }
            if proc.returncode != 0:
                raise RuntimeError(f"apt-get that bai: {proc.stderr[-300:]}")
            # apt exit 0 van chua chac goi da nam trong he thong: xac minh bang dpkg-query.
            verify = subprocess.run(
                ["dpkg-query", "-W", "-f=${Status}", pkg_or_exe],
                shell=False, capture_output=True, text=True, check=False,
            )
            if "install ok installed" not in verify.stdout:
                raise RuntimeError(
                    f"apt-get ket thuc 0 nhung goi '{pkg_or_exe}' chua duoc cai "
                    f"(dpkg-query: {verify.stdout.strip() or verify.stderr.strip()})"
                )
            detail["verified"] = True
        else:
            simulated = True
            detail = {
                "mode": "dry_run_apt",
                "command": f"sudo apt-get install -y --no-install-recommends {pkg_or_exe}",
                "simulated": True,
                "note": "CHỈ MÔ PHỎNG: không chạy apt-get, hệ thống không thay đổi. "
                        "Để cài thật cần build service với quyền root/privileged helper và bật --allow-live-apt.",
            }
    else:
        simulated = True
        detail = {"mode": "web", "target": pkg_or_exe, "simulated": True}

    if simulated:
        # Mo phong KHONG duoc ghi vao danh sach "da cai" - tranh tuyen bo sai.
        state = load_state(paths)
        state.setdefault("history", []).append(
            {
                "timestamp": now_iso(),
                "id": app_id,
                "name": app["name"],
                "version": app["version"],
                "install_type": install_type,
                "simulated": True,
            }
        )
        state["history"] = state["history"][-25:]
        save_state(paths, state)
        return {
            "ok": True,
            "simulated": True,
            "id": app_id,
            "version": app["version"],
            "installed": state.get("installed", {}),
            "detail": detail,
        }

    state = load_state(paths)
    state.setdefault("installed", {})[app_id] = {
        "version": app["version"],
        "installed_at": now_iso(),
    }
    hist = state.setdefault("history", [])
    hist.append(
        {
            "timestamp": now_iso(),
            "id": app_id,
            "name": app["name"],
            "version": app["version"],
            "install_type": install_type,
        }
    )
    state["history"] = hist[-25:]
    save_state(paths, state)

    return {
        "ok": True,
        "simulated": False,
        "id": app_id,
        "version": app["version"],
        "installed": state["installed"],
        "detail": detail,
    }


def sandbox_env(sandbox_dir: str) -> dict[str, str]:
    """Minimal environment for student code.

    Do not inherit the service environment: a compromised service user should not
    be able to read unrelated credentials from PYTHON*, proxy or SSH variables.
    """
    if os.name == "nt":
        keep = ("PATH", "SYSTEMROOT", "SYSTEMDRIVE", "TEMP", "TMP", "USERPROFILE", "WINDIR")
        return {key: os.environ[key] for key in keep if key in os.environ}
    return {
        "PATH": "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
        "LANG": "vi_VN.UTF-8",
        "LC_ALL": "vi_VN.UTF-8",
        "HOME": sandbox_dir,
        "TMPDIR": sandbox_dir,
        "PYTHONIOENCODING": "utf-8",
        "PYTHONUTF8": "1",
    }


def sandbox_preexec() -> None:
    """POSIX-only limits for student code (defense in depth, not a jail).

    The service itself already runs as the unprivileged `trueos` user; these
    limits only stop accidental fork bombs / runaway allocations in class.
    """
    import resource

    resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024, 256 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024, 1024 * 1024))
    try:
        resource.setrlimit(resource.RLIMIT_NPROC, (128, 128))
    except (ValueError, OSError):
        pass
    os.setsid()


def run_student_code(code: str, sandbox_dir: str) -> tuple[int, str, str]:
    """Run TrueCode IDE Python with a hard timeout and a killable process group."""
    proc = subprocess.Popen(
        # -I ignores PYTHON* environment variables. Use the command-line UTF-8
        # switch so Vietnamese output also works on Windows (cp1252).
        [sys.executable, "-I", "-X", "utf8", "-c", code],
        cwd=sandbox_dir,
        env=sandbox_env(sandbox_dir),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        preexec_fn=sandbox_preexec if os.name == "posix" else None,
    )
    try:
        out, err = proc.communicate(timeout=5)
    except subprocess.TimeoutExpired:
        # subprocess.run() only kills the direct child; kill the whole group so
        # `while True: fork()` cannot outlive the 5s classroom limit.
        try:
            if os.name == "posix":
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            else:
                proc.kill()
        except OSError:
            proc.kill()
        out, err = proc.communicate()
        raise subprocess.TimeoutExpired(proc.args, 5, output=out, stderr=err)
    return proc.returncode, out or "", err or ""


def create_handler(paths: StorePaths, allow_live_apt: bool = False):
    class StoreHandler(BaseHTTPRequestHandler):
        # The store is a local desktop component: it only ever needs to be
        # reached as http://127.0.0.1:8090. Accepting other Host values would
        # also make DNS-rebinding attacks against the IDE endpoint possible.
        ALLOWED_HOSTNAMES = frozenset({"127.0.0.1", "localhost", "::1"})
        CLIENT_MARKER = "store"

        def log_message(self, format: str, *args: Any) -> None:
            pass

        def _host_is_local(self) -> bool:
            host = self.headers.get("Host", "")
            try:
                hostname = urlparse("//" + host).hostname
            except ValueError:
                return False
            return hostname in self.ALLOWED_HOSTNAMES

        def _origin_is_local(self) -> bool:
            origin = self.headers.get("Origin")
            if not origin:
                return True
            try:
                hostname = urlparse(origin).hostname
            except ValueError:
                return False
            return hostname in self.ALLOWED_HOSTNAMES

        def _reject(self, code: int, message: str) -> None:
            self._send_json(code, {"ok": False, "error": message})

        def _drain_small_body(self) -> None:
            """Consume a bounded rejected request body before replying.

            Some Windows HTTP clients reset a keep-alive connection when the
            server responds before consuming a small request body. Draining
            only the bounded JSON limit preserves deterministic 403/415 replies
            without accepting or processing rejected input.
            """
            try:
                length = int(self.headers.get("Content-Length", "0") or "0")
            except ValueError:
                return
            if 0 < length <= 65536:
                self.rfile.read(length)

        def _reject_post(self, code: int, message: str) -> None:
            self._drain_small_body()
            self._reject(code, message)

        def _send_json(self, code: int, payload: Any) -> None:
            body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _send_file(self, path: Path, content_type: str) -> None:
            if not path.is_file():
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
                return
            data = path.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _read_json(self) -> dict[str, Any]:
            try:
                length = int(self.headers.get("Content-Length", "0") or "0")
            except ValueError as exc:
                raise ValueError("Content-Length không hợp lệ") from exc
            if length < 0 or length > 65536:
                raise ValueError("Nội dung yêu cầu quá lớn")
            raw = self.rfile.read(length) if length > 0 else b"{}"
            data = json.loads(raw.decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("JSON gốc phải là một object")
            return data

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            p = parsed.path
            if not self._host_is_local():
                self._reject(HTTPStatus.FORBIDDEN, "Host không hợp lệ: chỉ chấp nhận truy cập cục bộ.")
                return

            if p in ("/", "/index.html"):
                self._send_file(paths.public_dir / "index.html", "text/html; charset=utf-8")
                return
            if p == "/store.js":
                self._send_file(
                    paths.public_dir / "store.js", "application/javascript; charset=utf-8"
                )
                return
            if p == "/styles/tokens.css":
                self._send_file(
                    paths.public_dir / "styles" / "tokens.css", "text/css; charset=utf-8"
                )
                return
            if p == "/styles/store.css":
                self._send_file(
                    paths.public_dir / "styles" / "store.css", "text/css; charset=utf-8"
                )
                return
            if p == "/data/catalog.json":
                self._send_file(paths.catalog_path, "application/json; charset=utf-8")
                return
            if p == "/trueos-logo.png":
                self._send_file(paths.public_dir / "trueos-logo.png", "image/png")
                return
            if p == "/trueos-mark.png":
                self._send_file(paths.public_dir / "trueos-mark.png", "image/png")
                return
            if p == "/trueos-wallpaper.jpg":
                self._send_file(paths.public_dir / "trueos-wallpaper.jpg", "image/jpeg")
                return
            if p.startswith("/fonts/"):
                name = p[len("/fonts/"):]
                # Only plain font filenames, no traversal
                if "/" in name or "\\" in name or ".." in name or not name.endswith(".ttf"):
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
                    return
                font_path = paths.public_dir / "fonts" / name
                if font_path.is_file():
                    data = font_path.read_bytes()
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", "font/ttf")
                    self.send_header("Content-Length", str(len(data)))
                    self.send_header("Cache-Control", "public, max-age=604800")
                    self.end_headers()
                    self.wfile.write(data)
                else:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
                return
            if p in ("/desktop", "/desktop/"):
                self._send_file(paths.desktop_preview_path, "text/html; charset=utf-8")
                return

            if p in ("/health", "/health/"):
                body = health_page(system_health()).encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
                return
            if p == "/api/health":
                self._send_json(HTTPStatus.OK, system_health())
                return
            if p in ("/health/report.txt", "/health/report"):
                health = system_health()
                body = health_report_text(health).encode("utf-8")
                stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header(
                    "Content-Disposition",
                    f'attachment; filename="trueos-health-{stamp}.txt"',
                )
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
                return
            if p in ("/print", "/print/"):
                query = parse_qs(urlparse(self.path).query)
                grade = (query.get("grade") or [""])[0].strip() or None
                subject = (query.get("subject") or [""])[0].strip() or None
                if grade and grade not in ("all", "10", "11", "12"):
                    grade = None
                body = print_page_filtered(
                    load_catalog(paths), grade=grade, subject=subject
                ).encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if p in ("/help", "/help/"):
                body = help_page().encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
                return
            if p in ("/handover", "/handover/"):
                body = handover_page(system_health(), load_state(paths), load_catalog(paths)).encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
                return
            if p in ("/log", "/log/"):
                body = log_page(load_state(paths)).encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
                return
            if p in ("/selected/report.txt", "/selected/report"):
                state = load_state(paths)
                catalog = load_catalog(paths)
                body = selection_report_text(catalog, list(state.get("selected_ids", []))).encode("utf-8")
                stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header(
                    "Content-Disposition",
                    f'attachment; filename="trueos-selected-{stamp}.txt"',
                )
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
                return

            if p == "/api/catalog":
                cat = load_catalog(paths)
                st = load_state(paths)
                self._send_json(
                    HTTPStatus.OK,
                    {
                        **cat,
                        "selected_ids": st.get("selected_ids", []),
                        "installed": st.get("installed", {}),
                        "history": st.get("history", []),
                    },
                )
                return

            if p.startswith("/api/app/"):
                app_id = p[len("/api/app/") :]
                cat = load_catalog(paths)
                app = next((a for a in cat.get("apps", []) if a["id"] == app_id), None)
                if app is None:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "App not found"})
                else:
                    self._send_json(HTTPStatus.OK, app)
                return

            if p == "/api/focus/status":
                focus_bin = str(find_rust_binary("focus-guard", paths.repo_root))
                _, status = run_rust_json(
                    [focus_bin, "status", "--state-dir", str(paths.focus_state_dir), "--json"]
                )
                _, logs = run_rust_json(
                    [
                        focus_bin,
                        "logs",
                        "--state-dir",
                        str(paths.focus_state_dir),
                        "--limit",
                        "12",
                        "--json",
                    ]
                )
                self._send_json(
                    HTTPStatus.OK,
                    {"status": status, "logs": logs if isinstance(logs, list) else []},
                )
                return

            if p == "/api/hardware-profile":
                if paths.hw_profile_path.exists():
                    self._send_json(
                        HTTPStatus.OK,
                        {
                            "path": str(paths.hw_profile_path),
                            "toml": paths.hw_profile_path.read_text(encoding="utf-8"),
                        },
                    )
                else:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "Profile missing"})
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            p = parsed.path
            # Local-only + CSRF hardening. The store page is same-origin, so it
            # can send both the JSON content type and the custom header. A
            # malicious website cannot add X-TrueOS-Client without a preflight,
            # and cross-site form/fetch(text/plain) requests are rejected here.
            if not self._host_is_local():
                self._reject_post(HTTPStatus.FORBIDDEN, "Host không hợp lệ: chỉ chấp nhận truy cập cục bộ.")
                return
            if not self._origin_is_local():
                self._reject_post(HTTPStatus.FORBIDDEN, "Origin không được phép.")
                return
            content_type = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            if content_type != "application/json":
                self._reject_post(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "Chỉ chấp nhận Content-Type: application/json.")
                return
            if self.headers.get("X-TrueOS-Client") != self.CLIENT_MARKER:
                self._reject_post(HTTPStatus.FORBIDDEN, "Thiếu mã ứng dụng TrueOS hợp lệ.")
                return
            try:
                payload = self._read_json()

                if p == "/api/selected":
                    action = str(payload.get("action", "toggle"))
                    app_id = str(payload.get("id", "")).strip()
                    cat_ids = {a["id"] for a in load_catalog(paths).get("apps", [])}
                    st = load_state(paths)
                    sel = list(st.get("selected_ids", []))
                    if action == "clear":
                        sel = []
                    elif action == "set":
                        # Replace the whole selection in one write: importing a
                        # profile must not race with itself (idea #37).
                        wanted = payload.get("ids")
                        if not isinstance(wanted, list):
                            raise ValueError("Thiếu danh sách “ids” cho thao tác set.")
                        sel = []
                        for item in wanted:
                            item = str(item)
                            if item in cat_ids and item not in sel:
                                sel.append(item)
                    elif app_id in cat_ids:
                        if action == "add" and app_id not in sel:
                            sel.append(app_id)
                        elif action == "remove" and app_id in sel:
                            sel.remove(app_id)
                        elif action == "toggle":
                            if app_id in sel:
                                sel.remove(app_id)
                            else:
                                sel.append(app_id)
                    st["selected_ids"] = sel
                    save_state(paths, st)
                    self._send_json(HTTPStatus.OK, {"ok": True, "selected_ids": sel})
                    return

                if p == "/api/install":
                    app_id = str(payload.get("id", ""))
                    res = install_app(paths, app_id, allow_live_apt=allow_live_apt)
                    self._send_json(HTTPStatus.OK, res)
                    return

                if p == "/api/focus/start":
                    focus_bin = str(find_rust_binary("focus-guard", paths.repo_root))
                    raw_subject = payload.get("subject")
                    subject = str(raw_subject).strip() if raw_subject is not None else ""
                    if not subject:
                        self._reject(HTTPStatus.BAD_REQUEST, "Tên môn học không được để trống.")
                        return
                    if len(subject) > 80:
                        self._reject(HTTPStatus.BAD_REQUEST, "Tên môn học quá dài (tối đa 80 ký tự).")
                        return
                    minutes, merr = parse_focus_minutes(payload.get("minutes", 45))
                    if merr is not None:
                        self._reject(HTTPStatus.BAD_REQUEST, merr)
                        return
                    code, data, _out, err = run_rust_json_full(
                        [
                            focus_bin,
                            "start",
                            "--subject",
                            subject,
                            "--minutes",
                            str(minutes),
                            "--state-dir",
                            str(paths.focus_state_dir),
                            "--dry-run",
                            "--json",
                        ]
                    )
                    if not isinstance(data, dict):
                        data = {"raw": data}
                    if code != 0:
                        data["ok"] = False
                        data["exit_code"] = code
                        data["error"] = last_nonempty_line(err) or data.get("error") or f"focus-guard thoát với mã {code}"
                    self._send_json(HTTPStatus.OK, data)
                    return

                if p == "/api/focus/stop":
                    focus_bin = str(find_rust_binary("focus-guard", paths.repo_root))
                    code, data, _out, err = run_rust_json_full(
                        [
                            focus_bin,
                            "stop",
                            "--state-dir",
                            str(paths.focus_state_dir),
                            "--dry-run",
                            "--json",
                        ]
                    )
                    if not isinstance(data, dict):
                        data = {"raw": data}
                    if code != 0:
                        data["ok"] = False
                        data["exit_code"] = code
                        data["error"] = last_nonempty_line(err) or data.get("error") or f"focus-guard thoát với mã {code}"
                    self._send_json(HTTPStatus.OK, data)
                    return

                if p == "/api/focus/check":
                    focus_bin = str(find_rust_binary("focus-guard", paths.repo_root))
                    target = str(payload.get("target", "tiktok.com")).strip()
                    if not target or len(target) > 253:
                        self._reject(HTTPStatus.BAD_REQUEST, "Target không hợp lệ (1-253 ký tự).")
                        return
                    code, data, _out, err = run_rust_json_full(
                        [
                            focus_bin,
                            "check-target",
                            target,
                            "--config",
                            str(paths.policy_path),
                            "--state-dir",
                            str(paths.focus_state_dir),
                            "--dry-run",
                            "--json",
                        ]
                    )
                    if not isinstance(data, dict):
                        data = {"raw": data}
                    if code != 0:
                        data["ok"] = False
                        data["exit_code"] = code
                        data["error"] = last_nonempty_line(err) or data.get("error") or f"focus-guard thoát với mã {code}"
                    self._send_json(HTTPStatus.OK, data)
                    return

                if p == "/api/runner/run":
                    runner_bin = str(find_rust_binary("edu-exe-runner", paths.repo_root))
                    req_exe = str(payload.get("exe", "GeoGebra_VN_Setup.exe")).strip()
                    # Only a plain .exe basename from the bundled sample directory
                    # is allowed. The previous check accidentally accepted every
                    # absolute/traversal path instead of rejecting it.
                    if (
                        not req_exe
                        or ".." in req_exe
                        or "/" in req_exe
                        or "\\" in req_exe
                        or not req_exe.lower().endswith(".exe")
                    ):
                        self._reject(
                            HTTPStatus.BAD_REQUEST,
                            "Tên tệp .exe không hợp lệ (chỉ chấp nhận tên tệp trong kho mẫu).",
                        )
                        return
                    cand = paths.repo_root / "demo-kit" / "assets" / "sample_app" / req_exe
                    if not cand.is_file():
                        self._reject(
                            HTTPStatus.NOT_FOUND,
                            f"Không tìm thấy tệp mẫu: {req_exe}",
                        )
                        return
                    exe_arg = str(cand)
                    code, data, _out, err = run_rust_json_full(
                        [
                            runner_bin,
                            exe_arg,
                            "--low-ram",
                            "--dry-run",
                            "--prefix-root",
                            str(paths.prefix_root),
                            "--desktop-dir",
                            str(paths.desktop_dir),
                            "--json",
                        ]
                    )
                    if not isinstance(data, dict):
                        data = {"raw": data}
                    if code != 0:
                        data["error"] = last_nonempty_line(err) or data.get("error") or f"edu-exe-runner thoát với mã {code}"
                    self._send_json(HTTPStatus.OK if code == 0 else HTTPStatus.BAD_REQUEST, data)
                    return

                if p == "/api/ide/run":
                    lang = str(payload.get("language", "python")).strip().lower()
                    code = str(payload.get("code", ""))
                    if len(code) > 16384:
                        self._send_json(
                            HTTPStatus.BAD_REQUEST,
                            {"ok": False, "error": "Mã nguồn vượt quá giới hạn 16384 ký tự."},
                        )
                        return
                    if lang == "html":
                        self._send_json(
                            HTTPStatus.OK,
                            {
                                "ok": True,
                                "language": "html",
                                "preview_supported": True,
                                "length": len(code),
                            },
                        )
                        return
                    if lang != "python":
                        self._send_json(
                            HTTPStatus.BAD_REQUEST,
                            {"ok": False, "error": f"Ngôn ngữ chưa hỗ trợ trong sandbox web: {lang}"},
                        )
                        return

                    t0 = time.perf_counter()
                    with tempfile.TemporaryDirectory() as sandbox_dir:
                        try:
                            exit_code, stdout, stderr = run_student_code(code, sandbox_dir)
                            elapsed_ms = int((time.perf_counter() - t0) * 1000)
                            ide_resp = {
                                "ok": exit_code == 0,
                                "language": "python",
                                "exit_code": exit_code,
                                "stdout": stdout[:16384],
                                "stderr": stderr[:16384],
                                "elapsed_ms": elapsed_ms,
                            }
                            if exit_code != 0:
                                ide_resp["error"] = (
                                    last_nonempty_line(stderr)
                                    or f"Chương trình kết thúc với mã {exit_code}"
                                )
                            self._send_json(HTTPStatus.OK, ide_resp)
                        except subprocess.TimeoutExpired:
                            elapsed_ms = int((time.perf_counter() - t0) * 1000)
                            self._send_json(
                                HTTPStatus.OK,
                                {
                                    "ok": False,
                                    "language": "python",
                                    "exit_code": -1,
                                    "stdout": "",
                                    "stderr": "Quá thời gian chạy cho phép (timeout 5s).",
                                    "error": "Quá thời gian chạy cho phép (timeout 5s).",
                                    "elapsed_ms": elapsed_ms,
                                },
                            )
                    return

                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
            except Exception as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})

    return StoreHandler


def run_self_check() -> int:
    real = default_paths()
    with tempfile.TemporaryDirectory() as tmp:
        rt = Path(tmp)
        paths = StorePaths(
            repo_root=real.repo_root,
            catalog_path=real.catalog_path,
            public_dir=real.public_dir,
            desktop_preview_path=real.desktop_preview_path,
            hw_profile_path=real.hw_profile_path,
            policy_path=real.policy_path,
            sample_exe=real.sample_exe,
            runtime_dir=rt,
            state_path=rt / "state.json",
            focus_state_dir=rt / "focus_state",
            prefix_root=rt / "prefixes",
            desktop_dir=rt / "applications",
        )
        server = ThreadingHTTPServer(("127.0.0.1", 0), create_handler(paths))
        port = server.server_address[1]
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        try:
            base = f"http://127.0.0.1:{port}"
            with urllib.request.urlopen(f"{base}/", timeout=5) as r:
                assert r.status == 200 and "TrueOS Store" in r.read().decode("utf-8")
            with urllib.request.urlopen(f"{base}/trueos-logo.png", timeout=5) as r:
                assert r.status == 200 and len(r.read()) > 10000
            with urllib.request.urlopen(f"{base}/trueos-mark.png", timeout=5) as r:
                assert r.status == 200 and len(r.read()) > 5000
            with urllib.request.urlopen(f"{base}/trueos-wallpaper.jpg", timeout=5) as r:
                assert r.status == 200 and len(r.read()) > 50000
            with urllib.request.urlopen(f"{base}/api/catalog", timeout=5) as r:
                cat = json.loads(r.read().decode("utf-8"))
                assert len(cat["apps"]) >= 16
            with urllib.request.urlopen(f"{base}/api/app/geogebra-vn-exe", timeout=5) as r:
                detail = json.loads(r.read().decode("utf-8"))
                assert detail["id"] == "geogebra-vn-exe"

            # Idea #31: every page the UI links to must exist and render real
            # content. A function that silently returns None (as health_page did
            # once) is caught here instead of in the packaged ISO.
            page_expectations = (
                ("/health", "Kiểm tra hệ thống"),
                ("/help", "Trợ giúp"),
                ("/print", "Danh sách phần mềm"),
                ("/handover", "Phiếu bàn giao máy TrueOS"),
                ("/log", "Nhật ký cài đặt"),
            )

            def fetch(path: str, timeout: int = 10) -> tuple[str, Any]:
                """GET a page and turn network failures into a named assertion."""
                try:
                    with urllib.request.urlopen(f"{base}{path}", timeout=timeout) as r:
                        return r.read().decode("utf-8"), r
                except urllib.error.HTTPError as exc:
                    raise AssertionError(f"GET {path} -> HTTP {exc.code}") from None
                except Exception as exc:  # noqa: BLE001 - report, never mask
                    raise AssertionError(f"GET {path} -> {type(exc).__name__}: {exc}") from None

            for path, marker in page_expectations:
                body, response = fetch(path)
                assert response.status == 200, (path, response.status)
                assert marker in body, f"{path} thiếu “{marker}”"
                assert "None" not in body, f"{path} chứa 'None' (hàm trả về rỗng?)"
                assert "<script" not in body, f"{path} không được có script"

            with urllib.request.urlopen(f"{base}/api/health", timeout=10) as r:
                health = json.loads(r.read().decode("utf-8"))
            assert isinstance(health.get("checks"), list) and health["checks"]
            assert {"kernel", "disk", "install"} <= {c["name"] for c in health["checks"]}

            for path, marker in (
                ("/health/report.txt", "Báo cáo tình trạng máy"),
                ("/selected/report.txt", "Danh sách phần mềm đã chọn"),
            ):
                attachment, response = fetch(path)
                assert response.status == 200, (path, response.status)
                assert marker in attachment, f"{path} thiếu “{marker}”"
                assert response.headers.get("Content-Disposition", "").startswith("attachment")

            def post(path: str, data: dict[str, Any]) -> dict[str, Any]:
                req = urllib.request.Request(
                    f"{base}{path}",
                    data=json.dumps(data).encode("utf-8"),
                    headers={
                        "Content-Type": "application/json",
                        "X-TrueOS-Client": "store",
                    },
                    method="POST",
                )
                try:
                    with urllib.request.urlopen(req, timeout=10) as r:
                        assert r.status == 200
                        return json.loads(r.read().decode("utf-8"))
                except urllib.error.HTTPError as exc:
                    body = exc.read().decode("utf-8", "replace")
                    raise AssertionError(
                        f"POST {path} -> HTTP {exc.code}: {body[:1000]}"
                    ) from None

            def post_expect_error(
                path: str, data: dict[str, Any], headers: dict[str, str], expected: int
            ) -> None:
                req = urllib.request.Request(
                    f"{base}{path}",
                    data=json.dumps(data).encode("utf-8"),
                    headers=headers,
                    method="POST",
                )
                try:
                    urllib.request.urlopen(req, timeout=5)
                except urllib.error.HTTPError as exc:
                    assert exc.code == expected, (exc.code, expected)
                else:
                    raise AssertionError(f"Mong doi HTTP {expected} cho {path}")

            # Negative security checks: no client marker -> 403, non-JSON
            # request (classic cross-site form/fetch) -> 415.
            post_expect_error(
                "/api/selected",
                {"action": "clear"},
                {"Content-Type": "application/json"},
                403,
            )
            post_expect_error(
                "/api/selected",
                {"action": "clear"},
                {"Content-Type": "text/plain", "X-TrueOS-Client": "store"},
                415,
            )

            sel = post("/api/selected", {"action": "add", "id": "geogebra-vn-exe"})
            assert "geogebra-vn-exe" in sel["selected_ids"]

            # Idea #37: importing a profile replaces the selection in one write,
            # and ids that are not in the catalogue are dropped.
            replaced = post(
                "/api/selected",
                {"action": "set", "ids": ["thonny-apt", "khong-ton-tai", "thonny-apt"]},
            )
            assert replaced["selected_ids"] == ["thonny-apt"], replaced["selected_ids"]

            inst = post("/api/install", {"id": "geogebra-vn-exe"})
            assert inst["ok"] is True and inst["detail"]["low_ram_mode"] is True

            fg = post("/api/focus/start", {"subject": "Toán 12", "minutes": 45})
            assert fg["active"] is True
            chk = post("/api/focus/check", {"target": "tiktok.com"})
            assert chk["verdict"] == "BLOCK" and chk["log_written"] is True

            ide_py = post("/api/ide/run", {"language": "python", "code": "print(2 + 40)"})
            assert ide_py["ok"] is True and "42" in ide_py["stdout"]
            ide_html = post("/api/ide/run", {"language": "html", "code": "<h1>TrueOS</h1>"})
            assert ide_html["ok"] is True and ide_html["preview_supported"] is True

            if real.desktop_preview_path.exists():
                with urllib.request.urlopen(f"{base}/desktop", timeout=5) as r:
                    desk_html = r.read().decode("utf-8")
                    assert r.status == 200 and "TrueOS Desktop" in desk_html
                    assert "TrueOS Powered by Deepin" in desk_html

            print(f"[trueos-store-web Check] OK (HTTP 200 tren tat ca endpoint, port={port})")
            return 0
        finally:
            server.shutdown()
            server.server_close()


def main() -> None:
    parser = argparse.ArgumentParser(description="TrueOS Store Web Server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8090)
    parser.add_argument("--open", action="store_true")
    parser.add_argument("--allow-live-apt", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    if args.check:
        sys.exit(run_self_check())

    paths = default_paths()
    paths.runtime_dir.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer(
        (args.host, args.port),
        create_handler(paths, allow_live_apt=args.allow_live_apt),
    )
    url = f"http://{args.host}:{args.port}/"
    print(f"TrueOS Store Web dang chay tai: {url} (Desktop Preview: {url}desktop)")
    if args.open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nDa dung TrueOS Store Web.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
