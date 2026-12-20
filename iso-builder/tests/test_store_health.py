"""Tests for the "Kiểm tra hệ thống" page (idea #19).

The store runs sandboxed inside the installed system, so the health page may only
use what that sandbox can read (/proc, /etc marker, systemctl best effort). These
tests pin the contract — the page must always render a complete table even when
individual readings are unavailable (for example on the Windows dev machine).
"""
import importlib.util
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SERVER = ROOT / "edu-store-web" / "server.py"
spec = importlib.util.spec_from_file_location("trueos_store_server", SERVER)
server = importlib.util.module_from_spec(spec)
# dataclasses looks the module up in sys.modules while processing the class.
sys.modules[spec.name] = server
spec.loader.exec_module(server)


class SystemHealthTests(unittest.TestCase):
    def test_snapshot_has_every_check(self):
        health = server.system_health()
        names = {check["name"] for check in health["checks"]}
        for expected in ("kernel", "uptime", "memory", "disk", "trueos-store", "lightdm", "install"):
            self.assertIn(expected, names)

    def test_snapshot_shape(self):
        health = server.system_health()
        self.assertIsInstance(health["ok"], bool)
        self.assertIsInstance(health["problems"], int)
        self.assertEqual(health["problems"], sum(1 for c in health["checks"] if not c["ok"]))
        self.assertTrue(health["checked_at"].endswith("+00:00"))
        for check in health["checks"]:
            self.assertEqual(set(check), {"name", "label", "value", "ok"})
            self.assertIsInstance(check["value"], str)
            self.assertTrue(check["label"].strip())

    def test_uptime_formatting(self):
        self.assertEqual(server._format_uptime(59), "0 phút")
        self.assertEqual(server._format_uptime(125), "2 phút")
        self.assertEqual(server._format_uptime(3 * 3600 + 5 * 60), "3 giờ 5 phút")
        self.assertEqual(server._format_uptime(50 * 3600), "2 ngày 2 giờ")

    def test_page_renders_a_row_per_check(self):
        health = server.system_health()
        page = server.health_page(health)
        self.assertIn("<title>Kiểm tra hệ thống — TrueOS</title>", page)
        self.assertEqual(page.count("<tr>"), len(health["checks"]) + 1)  # + header row
        for check in health["checks"]:
            self.assertIn(check["label"], page)
        self.assertIn("Quay lại kho ứng dụng", page)

    def test_page_states_problem_count(self):
        fake = {
            "ok": False,
            "checked_at": "2026-12-20T12:00:00+00:00",
            "problems": 1,
            "checks": [
                {"name": "disk", "label": "Dung lượng trống", "value": "0.3 GB / 32 GB", "ok": False},
                {"name": "kernel", "label": "Nhân (kernel)", "value": "6.6.84", "ok": True},
            ],
        }
        page = server.health_page(fake)
        self.assertIn("Có 1 mục cần chú ý", page)
        self.assertIn("Cần chú ý", page)
        self.assertIn("6.6.84", page)

    def test_page_is_self_contained(self):
        page = server.health_page(server.system_health())
        # No external requests: the machine may be offline.
        self.assertNotIn("http://", page.replace("http://www.w3.org", ""))
        self.assertNotIn("<script", page)




class BuildProvenanceTests(unittest.TestCase):
    """Idea #28: the health page says which ISO the machine is running."""

    def test_parse_build_info(self):
        info = server.parse_build_info(
            "build_commit=abcdef1234567890\nbuild_date=2026-12-20T08:00:00Z\nbuild_channel=stable\n"
        )
        self.assertEqual(info["build_commit"], "abcdef1234567890")
        self.assertEqual(info["build_date"], "2026-12-20T08:00:00Z")
        self.assertEqual(info["build_channel"], "stable")

    def test_parse_ignores_noise(self):
        info = server.parse_build_info("\n# comment\nbroken line\nkey=value\n")
        self.assertEqual(info, {"key": "value"})

    def test_health_includes_a_build_check(self):
        health = server.system_health()
        names = {c["name"] for c in health["checks"]}
        self.assertIn("build", names)

    def test_report_mentions_the_build(self):
        health = {"ok": True, "checked_at": "2026-12-20T08:00:00+00:00", "problems": 0,
                  "checks": [{"name": "build", "label": "Bản dựng (ISO)", "value": "abc123", "ok": True}]}
        text = server.health_report_text(health)
        self.assertIn("Bản dựng (ISO): abc123", text)

class LastUpdateTests(unittest.TestCase):
    """The store shows which offline update was applied last (idea #35)."""

    def test_health_has_an_update_check(self):
        health = server.system_health()
        names = {c["name"] for c in health["checks"]}
        self.assertIn("update", names)

    def test_state_file_is_rendered(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            state = pathlib.Path(tmpdir) / "last-update.json"
            state.write_text(
                '{"version": "1.2.0", "applied_at": "2026-12-20T11:00:00+00:00", "files": 3}',
                encoding="utf-8",
            )
            original = server.LAST_UPDATE
            try:
                server.LAST_UPDATE = state
                health = server.system_health()
            finally:
                server.LAST_UPDATE = original
        entry = [c for c in health["checks"] if c["name"] == "update"][0]
        self.assertIn("1.2.0", entry["value"])
        self.assertTrue(entry["ok"])

    def test_no_updates_yet_is_not_a_problem(self):
        entry = [c for c in server.system_health()["checks"] if c["name"] == "update"][0]
        self.assertTrue(entry["ok"], "a machine that never updated is healthy")