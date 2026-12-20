"""Tests for collecting and summarising machine reports (idea #43).

Walking a lab with a USB stick is how a school inventories machines offline, so
the report file and the summary table must be readable and never crash on a
missing field.
"""
import importlib.util
import pathlib
import sys
import tempfile
import unittest
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parents[2]
MODULE = ROOT / "tools" / "trueos_report.py"
spec = importlib.util.spec_from_file_location("trueos_report", MODULE)
report = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = report
spec.loader.exec_module(report)

WHEN = datetime(2026, 12, 21, 1, 0, tzinfo=timezone.utc)

HEALTH = {
    "ok": False,
    "problems": 2,
    "checks": [
        {"name": "kernel", "label": "Nhân (kernel)", "value": "6.6.84", "ok": True},
        {"name": "disk", "label": "Dung lượng trống", "value": "0.9 GB / 30 GB", "ok": False},
        {"name": "build", "label": "Bản dựng (ISO)", "value": "abcdef123456, 2026-12-20", "ok": True},
        {"name": "update", "label": "Cập nhật gần nhất", "value": "phiên bản 1.2.0", "ok": True},
    ],
}
CATALOG = {"apps": [{"id": "a"}, {"id": "b"}], "installed": {"a": {}}}


class BuildReportTests(unittest.TestCase):
    def test_extracts_identity_and_verdict(self):
        data = report.build_report(HEALTH, CATALOG, host="may-01", when=WHEN)
        self.assertEqual(data["host"], "may-01")
        self.assertEqual(data["problems"], 2)
        self.assertFalse(data["ok"])
        self.assertEqual(data["installed"], 1)
        self.assertEqual(data["apps"], 2)
        self.assertIn("abcdef123456", data["build"])
        self.assertIn("1.2.0", data["update"])

    def test_missing_fields_do_not_crash(self):
        data = report.build_report({"checks": []}, {}, host="x", when=WHEN)
        self.assertEqual(data["build"], "")
        self.assertEqual(data["checks"], [])

    def test_text_is_readable(self):
        text = report.render_report(report.build_report(HEALTH, CATALOG, host="may-01", when=WHEN))
        self.assertIn("báo cáo máy may-01", text)
        self.assertIn("2 mục cần chú ý", text)
        self.assertIn("[Cần chú ý] Dung lượng trống: 0.9 GB / 30 GB", text)
        self.assertIn("Phần mềm đã cài: 1 / 2", text)


class FilenameTests(unittest.TestCase):
    def test_filename_is_filesystem_safe(self):
        name = report.report_filename("phong-may/01: A", WHEN)
        self.assertTrue(name.startswith("trueos-report-phong-may-01--A-"))
        self.assertTrue(name.endswith(".txt"))
        self.assertNotIn("/", name)
        self.assertNotIn(":", name)

    def test_empty_host_still_has_a_name(self):
        self.assertIn("may", report.report_filename("", WHEN))


class SummarizeTests(unittest.TestCase):
    def _write(self, directory: pathlib.Path, host: str, verdict: str, installed: int, build: str) -> None:
        data = {
            "format": "trueos-report/1",
            "host": host,
            "at": WHEN.isoformat(),
            "build": build,
            "update": "",
            "ok": verdict == "bình thường",
            "problems": 0 if verdict == "bình thường" else 2,
            "checks": [],
            "installed": installed,
            "apps": 16,
        }
        (directory / report.report_filename(host, WHEN)).write_text(
            report.render_report(data), encoding="utf-8"
        )

    def test_table_lists_every_machine(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            directory = pathlib.Path(tmpdir)
            self._write(directory, "may-01", "bình thường", 4, "abcdef123456")
            self._write(directory, "may-02", "2 mục cần chú ý", 0, "abcdef123456")
            text = report.summarize(report.load_reports(directory))
        self.assertIn("may-01", text)
        self.assertIn("may-02", text)
        self.assertIn("bình thường", text)
        self.assertIn("2 mục cần chú ý", text)
        self.assertIn("Tổng: 2 máy", text)

    def test_empty_directory_says_so(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            text = report.summarize(report.load_reports(pathlib.Path(tmpdir)))
        self.assertIn("Không tìm thấy báo cáo nào", text)

    def test_ignores_unrelated_files(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            directory = pathlib.Path(tmpdir)
            (directory / "notes.txt").write_text("khác", encoding="utf-8")
            self._write(directory, "may-01", "bình thường", 3, "x")
            self.assertEqual(len(report.load_reports(directory)), 1)


if __name__ == "__main__":
    unittest.main()
