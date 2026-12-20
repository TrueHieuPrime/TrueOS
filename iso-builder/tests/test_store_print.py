"""Tests for the printable catalogue page (idea #25).

A lab wall needs a paper list of what is installed; the page is generated from the
same catalogue the store shows, so it can never drift.
"""
import importlib.util
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SERVER = ROOT / "edu-store-web" / "server.py"
spec = importlib.util.spec_from_file_location("trueos_store_server_print", SERVER)
server = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = server
spec.loader.exec_module(server)

CATALOG = {
    "catalog_version": 1,
    "target_hardware": "Intel i3-7100 · 4GB RAM · 1TB HDD",
    "apps": [
        {"name": "GeoGebra <VN>", "subject": "Toán học", "grades": "10, 11, 12",
         "size_mb": 120, "install_type": "wine_exe"},
        {"name": "Thonny", "subject": "Tin học & Lập trình", "grades": "Tất cả",
         "size_mb": 30, "install_type": "apt"},
        {"name": "Anki", "subject": "Toán học", "grades": "12",
         "size_mb": 50, "install_type": "wine_exe"},
    ],
}


class PrintPageTests(unittest.TestCase):
    def test_groups_by_subject_sorted(self):
        page = server.print_page(CATALOG)
        first = page.index("Tin học &amp; Lập trình")
        second = page.index("Toán học")
        self.assertLess(first, second, "subjects must be alphabetical")

    def test_every_app_is_listed_once(self):
        page = server.print_page(CATALOG)
        for name in ("GeoGebra", "Thonny", "Anki"):
            self.assertEqual(page.count(name), 1, name)

    def test_names_are_escaped(self):
        page = server.print_page(CATALOG)
        self.assertIn("GeoGebra &lt;VN&gt;", page)
        self.assertNotIn("GeoGebra <VN>", page)

    def test_totals_and_hardware_are_shown(self):
        page = server.print_page(CATALOG)
        self.assertIn("3 phần mềm", page)
        self.assertIn("200 MB", page)          # 120 + 30 + 50
        self.assertIn("Intel i3-7100", page)

    def test_install_type_is_human_readable(self):
        page = server.print_page(CATALOG)
        self.assertIn("Windows .exe", page)
        self.assertIn("Linux APT", page)

    def test_print_styles_are_present(self):
        page = server.print_page(CATALOG)
        self.assertIn("@media print", page)
        self.assertIn("break-inside:avoid", page)
        # A dark page would waste toner: the printable page stays light.
        self.assertIn("background:#ffffff", page)

    def test_page_is_offline_and_script_free(self):
        page = server.print_page(CATALOG)
        self.assertNotIn("<script", page)
        self.assertNotIn("http://", page.replace("http://www.w3.org", ""))

    def test_empty_catalogue_still_renders(self):
        page = server.print_page({"apps": []})
        self.assertIn("0 phần mềm", page)
        self.assertIn("</html>", page)


if __name__ == "__main__":
    unittest.main()
