"""Unit tests for the URL normalisation used by the bundled TrueOS Browser.

`trueos-browser.py` only imports GTK lazily, so `normalize_url` is testable on
any machine. This pins audit item B2: local paths must become file:// URIs
instead of being mangled into http:// hosts.
"""
import importlib.util
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).parents[1]
ASSET = ROOT / "assets" / "trueos-browser.py"
spec = importlib.util.spec_from_file_location("trueos_browser", ASSET)
browser = importlib.util.module_from_spec(spec)
spec.loader.exec_module(browser)


class NormalizeUrlTests(unittest.TestCase):
    def test_existing_absolute_file_becomes_file_uri(self):
        with tempfile.TemporaryDirectory() as tmp:
            page = pathlib.Path(tmp) / "page.html"
            page.write_text("<h1>hi</h1>", encoding="utf-8")
            uri = browser.normalize_url(str(page))
            self.assertTrue(uri.startswith("file://"), uri)
            self.assertTrue(uri.endswith("page.html"), uri)

    def test_existing_relative_file_becomes_file_uri(self):
        with tempfile.TemporaryDirectory() as tmp:
            page = pathlib.Path(tmp) / "rel.html"
            page.write_text("x", encoding="utf-8")
            cwd = pathlib.Path.cwd()
            try:
                import os

                os.chdir(tmp)
                uri = browser.normalize_url("rel.html")
            finally:
                os.chdir(cwd)
            self.assertTrue(uri.startswith("file://"), uri)

    def test_missing_absolute_path_stays_a_file_request(self):
        """A typo must not turn into a DNS lookup for a host named 'opt'."""
        uri = browser.normalize_url("/opt/trueos/does_not_exist.html")
        self.assertTrue(uri.startswith("file://"), uri)
        self.assertNotIn("http://", uri)

    def test_explicit_schemes_are_untouched(self):
        for url in ("http://127.0.0.1:8090/", "https://example.org/x?y=1", "file:///etc/hostname"):
            self.assertEqual(browser.normalize_url(url), url)

    def test_schemes_without_double_slash_are_untouched(self):
        """data:/mailto:/about: have no "//" and used to become http:// hosts."""
        for url in (
            "data:text/html,<h1>hi</h1>",
            "mailto:someone@example.com",
            "about:blank",
            "javascript:void(0)",
        ):
            self.assertEqual(browser.normalize_url(url), url)

    def test_bare_host_gets_http_prefix(self):
        self.assertEqual(browser.normalize_url("example.com"), "http://example.com")
        self.assertEqual(browser.normalize_url("127.0.0.1:8090"), "http://127.0.0.1:8090")

    def test_empty_input_returns_none(self):
        self.assertIsNone(browser.normalize_url(""))
        self.assertIsNone(browser.normalize_url("   "))
        self.assertIsNone(browser.normalize_url(None))

    def test_surrounding_whitespace_is_trimmed(self):
        self.assertEqual(browser.normalize_url("  https://example.com  "), "https://example.com")

    def test_fallback_url_is_a_loopback_store(self):
        self.assertEqual(browser.normalize_url(browser.FALLBACK_URL), browser.FALLBACK_URL)


if __name__ == "__main__":
    unittest.main()
