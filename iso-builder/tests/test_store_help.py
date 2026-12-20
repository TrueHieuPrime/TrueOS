"""Tests for the help page (idea #29).

The features added in this cycle are useless if nobody knows they exist, so the
help page must cover them, stay offline, and link to the pages it talks about.
"""
import importlib.util
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SERVER = ROOT / "edu-store-web" / "server.py"
spec = importlib.util.spec_from_file_location("trueos_store_server_help", SERVER)
server = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = server
spec.loader.exec_module(server)

PAGE = server.help_page()


class HelpPageTests(unittest.TestCase):
    def test_covers_the_everyday_tasks(self):
        titles = [title for title, _ in server.HELP_SECTIONS]
        self.assertEqual(len(titles), 8)
        for expected in (
            "Cài phần mềm",
            "Kiểm tra máy",
            "In danh sách phần mềm",
            "Cài lại mà giữ dữ liệu",
            "Khi cài đặt gặp lỗi",
            "Cỡ chữ và tương phản",
            "Nhắc sao lưu bài học sinh",
            "Kiểm kê nhiều máy bằng USB",
        ):
            self.assertIn(expected, titles)

    def test_every_section_has_text(self):
        for title, body in server.HELP_SECTIONS:
            self.assertGreater(len(body), 40, title)

    def test_sections_are_numbered_and_rendered(self):
        for index in range(1, 9):
            self.assertIn(f'<span class="num">{index}</span>', PAGE)

    def test_links_to_the_pages_it_mentions(self):
        self.assertIn('href="/health"', PAGE)
        self.assertIn('href="/print"', PAGE)
        self.assertIn('href="/"', PAGE)

    def test_mentions_the_keep_data_confirmation(self):
        text = " ".join(body for _, body in server.HELP_SECTIONS)
        self.assertIn("REINSTALL", text)
        self.assertIn("/home", text)

    def test_mentions_the_log_export_button(self):
        text = " ".join(body for _, body in server.HELP_SECTIONS)
        self.assertIn("Lưu nhật ký", text)
        self.assertIn("USB", text)

    def test_page_is_print_friendly(self):
        """Teachers tape the help page to the lab wall (idea #44)."""
        self.assertIn("@media print", PAGE)
        self.assertIn("background:#fff", PAGE)
        self.assertIn("In trang trợ giúp", PAGE)
        self.assertIn("window.print()", PAGE)

    def test_page_is_offline_and_script_free(self):
        self.assertNotIn("<script", PAGE)
        self.assertNotIn("http://", PAGE.replace("http://www.w3.org", ""))
        self.assertIn("không cần mạng", PAGE)

    def test_store_links_to_help(self):
        html = (ROOT / "edu-store-web" / "public" / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="/help"', html)
        self.assertGreaterEqual(html.count('href="/help"'), 2, "sidebar and hero")


if __name__ == "__main__":
    unittest.main()
