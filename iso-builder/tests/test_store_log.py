"""Tests for the install log page (idea #38).

The state file already keeps the last installs; the page turns them into
something a teacher can read and print, and it must never pretend a simulated
install was real.
"""
import importlib.util
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SERVER = ROOT / "edu-store-web" / "server.py"
spec = importlib.util.spec_from_file_location("trueos_store_server_log", SERVER)
server = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = server
spec.loader.exec_module(server)

STATE = {
    "history": [
        {"timestamp": "2026-12-20T09:00:00+00:00", "id": "geogebra-vn-exe", "name": "GeoGebra",
         "version": "6.0", "install_type": "wine_exe"},
        {"timestamp": "2026-12-20T10:00:00+00:00", "id": "thonny-apt", "name": "Thonny",
         "version": "4.1", "install_type": "apt"},
        {"timestamp": "2026-12-20T11:00:00+00:00", "id": "chemdraw", "name": "ChemDraw",
         "version": "20", "install_type": "wine_exe", "simulated": True},
    ]
}


class LogPageTests(unittest.TestCase):
    def _page(self) -> str:
        return server.log_page(STATE)

    def test_lists_every_entry(self):
        page = self._page()
        for name in ("GeoGebra", "Thonny", "ChemDraw"):
            self.assertIn(name, page)

    def test_newest_first(self):
        page = self._page()
        self.assertLess(page.index("ChemDraw"), page.index("Thonny"))
        self.assertLess(page.index("Thonny"), page.index("GeoGebra"))

    def test_simulated_installs_are_marked(self):
        page = self._page()
        self.assertIn("Mô phỏng", page)
        self.assertEqual(page.count("Đã cài"), 2)

    def test_counts_are_stated(self):
        self.assertIn("3 lần gần nhất", self._page())

    def test_formats_and_versions_are_shown(self):
        page = self._page()
        self.assertIn("Windows .exe", page)
        self.assertIn("Linux APT", page)
        self.assertIn("6.0", page)

    def test_empty_log_is_explicit(self):
        page = server.log_page({"history": []})
        self.assertIn("Chưa có lần cài nào", page)
        self.assertIn("0 lần gần nhất", page)

    def test_broken_entries_are_skipped(self):
        page = server.log_page({"history": ["rác", 42, {"name": "OK", "timestamp": "2026-12-20T00:00:00Z"}]})
        self.assertIn("OK", page)
        self.assertIn("1 lần gần nhất", page)

    def test_page_is_printable_and_offline(self):
        page = self._page()
        self.assertIn("background:#ffffff", page)
        self.assertIn("@media print", page)
        self.assertNotIn("<script", page)
        self.assertNotIn("http://", page)

    def test_log_links_back_to_the_store(self):
        """A page with no way back is a dead end (found on hardware)."""
        self.assertIn('Quay lại kho ứng dụng', self._page())

    def test_store_links_to_the_log(self):
        html = (ROOT / "edu-store-web" / "public" / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="/log"', html)
        self.assertGreaterEqual(html.count('href="/log"'), 2, "sidebar and hero")


if __name__ == "__main__":
    unittest.main()
