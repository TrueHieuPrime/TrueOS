#!/usr/bin/env python3
"""Collect one report per machine on a USB stick, then summarise them (idea #43).

Walking around a lab with a USB stick is how a school actually inventories
machines without a network. Two commands:

    trueos-report --out /media/$USER/USB     # write trueos-report-<host>.txt
    trueos-report --summarize /media/$USER/USB   # table of every report found

The report is built from the local store API (http://127.0.0.1:8090), so there is
no second copy of the health logic to drift: whatever /health shows is what the
file contains.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import socket
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone

DEFAULT_BASE = "http://127.0.0.1:8090"
REPORT_PREFIX = "trueos-report"
REPORT_SUFFIX = ".txt"


def fetch_json(url: str, timeout: float = 10.0) -> dict:
    with urllib.request.urlopen(url, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def build_report(
    health: dict, catalog: dict, *, host: str, when: datetime | None = None
) -> dict:
    """Shape one machine's report; the text is rendered from this dict."""
    when = when or datetime.now(timezone.utc)
    checks = [
        {
            "label": str(c.get("label")),
            "value": str(c.get("value")),
            "ok": bool(c.get("ok")),
        }
        for c in (health.get("checks") or [])
    ]
    return {
        "format": "trueos-report/1",
        "host": host,
        "at": when.isoformat(),
        "version": str((health.get("checks") or [{}])[0].get("value") or ""),
        "ok": bool(health.get("ok")),
        "problems": int(health.get("problems") or 0),
        "checks": checks,
        "installed": len(catalog.get("installed") or {}),
        "apps": len(catalog.get("apps") or []),
        "build": next((c["value"] for c in checks if c["label"].startswith("Bản dựng")), ""),
        "update": next((c["value"] for c in checks if c["label"].startswith("Cập nhật")), ""),
    }


def render_report(report: dict) -> str:
    lines = [
        f"TrueOS — báo cáo máy {report['host']}",
        f"Lúc: {report['at']}",
        f"Bản dựng: {report['build'] or 'không rõ'}",
        f"Cập nhật gần nhất: {report['update'] or 'chưa có'}",
        f"Kết luận: {'bình thường' if report['ok'] else str(report['problems']) + ' mục cần chú ý'}",
        "",
        "Chi tiết:",
    ]
    for check in report["checks"]:
        mark = "Đạt      " if check["ok"] else "Cần chú ý"
        lines.append(f"  [{mark}] {check['label']}: {check['value']}")
    lines += [
        "",
        f"Phần mềm đã cài: {report['installed']} / {report['apps']} trong kho.",
        "",
        "Ghi chú: tệp này do máy tự tạo, chỉ đọc thông tin cục bộ.",
    ]
    return "\n".join(lines) + "\n"


def report_filename(host: str, when: datetime | None = None) -> str:
    when = when or datetime.now(timezone.utc)
    safe = "".join(c if c.isalnum() or c in "-_." else "-" for c in host) or "may"
    return f"{REPORT_PREFIX}-{safe}-{when.strftime('%Y%m%d-%H%M')}{REPORT_SUFFIX}"


def load_reports(directory: pathlib.Path) -> list[dict]:
    """Read every report in a directory, skipping anything unreadable."""
    found: list[dict] = []
    for path in sorted(directory.glob(f"{REPORT_PREFIX}-*{REPORT_SUFFIX}")):
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        found.append({"path": path, "text": text})
    return found


def summarize(reports: list[dict]) -> str:
    """One line per machine: host, build, verdict, installed count."""
    if not reports:
        return "Không tìm thấy báo cáo nào trong thư mục này.\n"
    rows: list[tuple[str, str, str, str]] = []
    for item in reports:
        text = item["text"]
        host = ""
        build = ""
        verdict = "?"
        installed = "?"
        for line in text.splitlines():
            if line.startswith("TrueOS — báo cáo máy "):
                host = line.split("máy ", 1)[1].strip()
            elif line.startswith("Bản dựng: "):
                build = line.split(": ", 1)[1].strip()
            elif line.startswith("Kết luận: "):
                verdict = line.split(": ", 1)[1].strip()
            elif line.startswith("Phần mềm đã cài: "):
                installed = line.split(": ", 1)[1].split("/")[0].strip()
        rows.append((host or item["path"].name, build or "-", verdict, installed))
    width = max(len(r[0]) for r in rows) + 2
    header = "MÁY".ljust(width) + "BẢN DỰNG".ljust(26) + "KẾT LUẬN".ljust(24) + "ĐÃ CÀI"
    lines = [header, "-" * len(header)]
    for host, build, verdict, installed in rows:
        lines.append(host.ljust(width) + build[:24].ljust(26) + verdict[:22].ljust(24) + installed)
    lines.append("")
    lines.append(f"Tổng: {len(rows)} máy.")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Thu thập / tổng hợp báo cáo máy TrueOS.")
    parser.add_argument("--out", metavar="DIR", help="ghi báo cáo vào thư mục (thường là USB)")
    parser.add_argument("--summarize", metavar="DIR", help="tổng hợp các báo cáo trong thư mục")
    parser.add_argument("--base", default=DEFAULT_BASE, help="địa chỉ kho ứng dụng cục bộ")
    args = parser.parse_args(argv)

    if args.summarize:
        print(summarize(load_reports(pathlib.Path(args.summarize))), end="")
        return 0
    if not args.out:
        parser.error("cần --out DIR hoặc --summarize DIR")
    try:
        health = fetch_json(f"{args.base}/api/health")
        catalog = fetch_json(f"{args.base}/api/catalog")
    except (urllib.error.URLError, OSError, json.JSONDecodeError) as exc:
        print(f"Không đọc được kho ứng dụng tại {args.base}: {exc}", file=sys.stderr)
        return 1
    host = socket.gethostname()
    report = build_report(health, catalog, host=host)
    directory = pathlib.Path(args.out)
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / report_filename(host)
    target.write_text(render_report(report), encoding="utf-8")
    print(f"Đã ghi {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
