"""Tests for the plain-text health report (idea #26).

A teacher should be able to hand support one file instead of describing the
machine over the phone, so the report must be complete and readable on its own.
"""
import importlib.util
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SERVER = ROOT / "edu-store-web" / "server.py"
spec = importlib.util.spec_from_file_location("trueos_store_server_report", SERVER)
server = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = server
spec.loader.exec_module(server)

HEALTHY = {
    "ok": True,
    "checked_at": "2026-12-20T08:00:00+00:00",
    "problems": 0,
    "checks": [
        {"name": "kernel", "label": "Nhân (kernel)", "value": "6.6.84-amd64-desktop-hwe", "ok": True},
        {"name": "memory", "label": "Bộ nhớ RAM", "value": "3.8 GB, đang dùng 41%", "ok": True},
    ],
}

BROKEN = {
    "ok": False,
    "checked_at": "2026-12-20T08:00:00+00:00",
    "problems": 2,
    "checks": [
        {"name": "disk", "label": "Dung lượng trống", "value": "0.4 GB / 30 GB", "ok": False},
        {"name": "trueos-store", "label": "TrueOS Store", "value": "failed", "ok": False},
        {"name": "kernel", "label": "Nhân (kernel)", "value": "6.6.84", "ok": True},
    ],
}


class HealthReportTests(unittest.TestCase):
    def test_healthy_report_says_so(self):
        text = server.health_report_text(HEALTHY)
        self.assertIn("TrueOS — Báo cáo tình trạng máy", text)
        self.assertIn("máy hoạt động bình thường", text)
        self.assertIn("2026-12-20T08:00:00+00:00", text)

    def test_every_check_appears_with_its_state(self):
        text = server.health_report_text(HEALTHY)
        for check in HEALTHY["checks"]:
            self.assertIn(check["label"], text)
            self.assertIn(check["value"], text)
        self.assertEqual(text.count("[Đạt"), 2)

    def test_problem_count_is_reported(self):
        text = server.health_report_text(BROKEN)
        self.assertIn("2 mục cần chú ý", text)
        self.assertIn("Cần chú ý", text)
        self.assertIn("0.4 GB / 30 GB", text)
        self.assertIn("failed", text)

    def test_report_is_self_explanatory(self):
        text = server.health_report_text(BROKEN)
        self.assertIn("chỉ đọc thông tin cục bộ", text)
        self.assertIn("gửi tệp này", text)

    def test_report_is_plain_text_with_newlines(self):
        text = server.health_report_text(HEALTHY)
        self.assertTrue(text.endswith("\n"))
        self.assertGreaterEqual(text.count("\n"), 6)
        self.assertNotIn("<", text)

    def test_health_page_links_to_the_report(self):
        page = server.health_page(HEALTHY)
        self.assertIn('/health/report.txt', page)
        self.assertIn("download", page)


if __name__ == "__main__":
    unittest.main()
