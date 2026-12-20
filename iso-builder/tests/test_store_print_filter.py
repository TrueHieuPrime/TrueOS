"""Tests for printing the catalogue narrowed to a grade or subject (idea #40).

A lab usually needs "what does grade 11 install?", not all sixteen apps on one
sheet, so /print accepts ?grade= and ?subject=.
"""
import importlib.util
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SERVER = ROOT / "edu-store-web" / "server.py"
spec = importlib.util.spec_from_file_location("trueos_store_server_print_filter", SERVER)
server = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = server
spec.loader.exec_module(server)

CATALOG = {
    "target_hardware": "Intel i3-7100",
    "apps": [
        {"id": "a", "name": "CongCu10", "subject": "Toán học", "grades": "10", "size_mb": 10,
         "install_type": "apt"},
        {"id": "b", "name": "CongCu11", "subject": "Toán học", "grades": "11, 12", "size_mb": 20,
         "install_type": "wine_exe"},
        {"id": "c", "name": "CongCuMoi", "subject": "Tin học & Lập trình", "grades": "Tất cả",
         "size_mb": 30, "install_type": "apt"},
    ],
}


class PrintFilterTests(unittest.TestCase):
    def test_grade_filter_keeps_matching_and_all_grade_apps(self):
        page = server.print_page_filtered(CATALOG, grade="11")
        self.assertIn("CongCu11", page)
        self.assertIn("CongCuMoi", page, "'Tất cả' apps apply to every grade")
        self.assertNotIn("CongCu10", page)

    def test_grade_filter_is_in_the_title(self):
        page = server.print_page_filtered(CATALOG, grade="12")
        self.assertIn("— khối 12", page)

    def test_subject_filter(self):
        page = server.print_page_filtered(CATALOG, subject="Toán học")
        self.assertIn("CongCu10", page)
        self.assertIn("CongCu11", page)
        self.assertNotIn("CongCuMoi", page)

    def test_no_filter_prints_everything(self):
        page = server.print_page(CATALOG)
        for name in ("CongCu10", "CongCu11", "CongCuMoi"):
            self.assertIn(name, page)
        self.assertNotIn("— khối", page)

    def test_filter_bar_is_screen_only(self):
        page = server.print_page(CATALOG)
        self.assertIn('class="sub no-print"', page)
        for grade in ("10", "11", "12"):
            self.assertIn(f'href="/print?grade={grade}"', page)
        # A separator must sit between "Tất cả" and the first grade: the live
        # run rendered "Tất cảKhối 10" because the joiner was missing.
        self.assertIn('Tất cả</a> · ', page)

    def test_grade_helper_understands_lists_and_all(self):
        self.assertTrue(server.app_matches_grade_value({"grades": "Tất cả"}, "10"))
        self.assertTrue(server.app_matches_grade_value({"grades": "10, 11, 12"}, "11"))
        self.assertFalse(server.app_matches_grade_value({"grades": "10"}, "12"))
        self.assertFalse(server.app_matches_grade_value({}, "12"))

    def test_empty_result_still_renders(self):
        page = server.print_page_filtered(CATALOG, grade="all", subject="Không tồn tại")
        self.assertIn("0 phần mềm", page)


if __name__ == "__main__":
    unittest.main()
