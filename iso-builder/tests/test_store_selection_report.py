"""Tests for the selected-apps report (idea #30).

A teacher picks what the class needs and hands the technician one file instead of
a chat screenshot, so the list must be complete, grouped and self-explanatory.
"""
import importlib.util
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SERVER = ROOT / "edu-store-web" / "server.py"
spec = importlib.util.spec_from_file_location("trueos_store_server_selection", SERVER)
server = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = server
spec.loader.exec_module(server)

CATALOG = {
    "apps": [
        {"id": "geogebra", "name": "GeoGebra", "subject": "Toán học", "grades": "10, 11, 12",
         "size_mb": 120, "install_type": "wine_exe"},
        {"id": "thonny", "name": "Thonny", "subject": "Tin học & Lập trình", "grades": "Tất cả",
         "size_mb": 30, "install_type": "apt"},
        {"id": "anki", "name": "Anki", "subject": "Toán học", "grades": "12",
         "size_mb": 50, "install_type": "wine_exe"},
        {"id": "unused", "name": "Không chọn", "subject": "Toán học", "grades": "12",
         "size_mb": 999, "install_type": "apt"},
    ]
}


class SelectionReportTests(unittest.TestCase):
    def test_lists_only_selected_apps(self):
        text = server.selection_report_text(CATALOG, ["geogebra", "anki"])
        self.assertIn("GeoGebra", text)
        self.assertIn("Anki", text)
        self.assertNotIn("Không chọn", text)
        self.assertNotIn("Thonny", text)

    def test_totals_count_and_size(self):
        text = server.selection_report_text(CATALOG, ["geogebra", "anki"])
        self.assertIn("2 phần mềm", text)
        self.assertIn("170 MB", text)

    def test_groups_by_subject(self):
        text = server.selection_report_text(CATALOG, ["geogebra", "thonny"])
        self.assertIn("Toán học:", text)
        self.assertIn("Tin học & Lập trình:", text)

    def test_rows_carry_grade_size_and_format(self):
        text = server.selection_report_text(CATALOG, ["geogebra"])
        line = [l for l in text.splitlines() if "GeoGebra" in l][0]
        self.assertIn("[ ]", line)
        self.assertIn("khối 10, 11, 12", line)
        self.assertIn("120 MB", line)
        self.assertIn("Windows .exe", line)

    def test_unknown_ids_are_ignored(self):
        text = server.selection_report_text(CATALOG, ["khong-ton-tai"])
        self.assertIn("0 phần mềm", text)
        self.assertIn("(Chưa chọn phần mềm nào.)", text)

    def test_empty_selection_says_so(self):
        text = server.selection_report_text(CATALOG, [])
        self.assertIn("Chưa chọn phần mềm nào", text)
        self.assertTrue(text.endswith("\n"))

    def test_report_explains_itself(self):
        text = server.selection_report_text(CATALOG, ["geogebra"])
        self.assertIn("không gửi dữ liệu đi đâu", text)
        self.assertIn("kỹ thuật viên", text)

    def test_store_cart_links_to_the_report(self):
        html = (ROOT / "edu-store-web" / "public" / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="/selected/report.txt"', html)
        self.assertIn("Xuất danh sách (.txt)", html)


if __name__ == "__main__":
    unittest.main()
