"""Tests for the printable handover sheet (idea #36).

A lab changes hands between shifts; the sheet must answer "which build, last
update, is it healthy, what is installed?" on paper, and stay ink-cheap.
"""
import importlib.util
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SERVER = ROOT / "edu-store-web" / "server.py"
spec = importlib.util.spec_from_file_location("trueos_store_server_handover", SERVER)
server = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = server
spec.loader.exec_module(server)

HEALTH = {
    "ok": False,
    "checked_at": "2026-12-20T12:00:00+00:00",
    "problems": 1,
    "checks": [
        {"name": "kernel", "label": "Nhân (kernel)", "value": "6.6.84", "ok": True},
        {"name": "disk", "label": "Dung lượng trống", "value": "1.2 GB / 30 GB", "ok": False},
    ],
}
CATALOG = {"apps": [{"id": "geogebra", "name": "GeoGebra"}, {"id": "thonny", "name": "Thonny"}]}
STATE = {"installed": {"geogebra": {"at": "2026-12-20T10:00:00Z"}}}


class HandoverPageTests(unittest.TestCase):
    def _render(self) -> str:
        return server.handover_page(HEALTH, STATE, CATALOG)

    def test_has_a_title_and_identity_block(self):
        page = self._render()
        self.assertIn("Phiếu bàn giao máy TrueOS", page)
        self.assertIn("Bản dựng", page)
        self.assertIn("Cập nhật gần nhất", page)
        self.assertIn("Thời điểm in", page)

    def test_lists_health_rows_with_states(self):
        page = self._render()
        self.assertIn("Nhân (kernel)", page)
        self.assertIn("Dung lượng trống", page)
        self.assertIn("Đạt", page)
        self.assertIn("Cần chú ý", page)

    def test_lists_installed_apps_by_name(self):
        page = self._render()
        self.assertIn("Phần mềm đã cài (1)", page)
        self.assertIn("GeoGebra", page)
        self.assertNotIn("Thonny", page)

    def test_empty_install_state_is_explicit(self):
        page = server.handover_page(HEALTH, {"installed": {}}, CATALOG)
        self.assertIn("Phần mềm đã cài (0)", page)
        self.assertIn("chưa cài phần mềm nào", page)

    def test_has_signature_lines(self):
        page = self._render()
        self.assertIn("Người bàn giao", page)
        self.assertIn("Người nhận", page)

    def test_is_print_friendly_and_offline(self):
        page = self._render()
        self.assertIn("background:#ffffff", page)
        self.assertIn("@media print", page)
        self.assertNotIn("<script", page)
        self.assertNotIn("http://", page)

    def test_unknown_build_is_said_plainly(self):
        page = self._render()
        self.assertIn("không rõ", page)

    def test_build_and_update_are_read_when_present(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = pathlib.Path(tmpdir)
            build_file = tmp / "build-info"
            build_file.write_text("build_commit=abcdef123456\nbuild_date=2026-12-20T09:00:00Z\n", encoding="utf-8")
            last_file = tmp / "last-update.json"
            last_file.write_text('{"version": "1.2.0", "applied_at": "2026-12-20T11:00:00Z"}', encoding="utf-8")
            old_build, old_last = server.BUILD_INFO, server.LAST_UPDATE
            try:
                server.BUILD_INFO = build_file
                server.LAST_UPDATE = last_file
                page = self._render()
            finally:
                server.BUILD_INFO, server.LAST_UPDATE = old_build, old_last
        self.assertIn("abcdef123456", page)
        self.assertIn("2026-12-20", page)
        self.assertIn("1.2.0", page)

    def test_sheet_links_back_to_the_store(self):
        self.assertIn('Quay lại kho ứng dụng', self._render())

    def test_store_links_to_the_sheet(self):
        html = (ROOT / "edu-store-web" / "public" / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="/handover"', html)
        self.assertGreaterEqual(html.count('href="/handover"'), 2, "sidebar and hero")


if __name__ == "__main__":
    unittest.main()
