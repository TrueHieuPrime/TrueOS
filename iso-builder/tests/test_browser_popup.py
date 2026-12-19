"""Contract tests for pop-up handling in the bundled TrueOS Browser (audit B1).

The GTK callback itself needs a desktop to exercise, but the *contract* is
static: WebKit only emits ``create`` for ``window.open()``/``target=_blank``
when the setting is enabled, the signal must be connected, and the handler must
build a real window/WebView and return it. If a future refactor drops any of
those, pop-ups silently break again — these tests catch that without a VM.
"""
import importlib.util
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).parents[1]
ASSET = ROOT / "assets" / "trueos-browser.py"
SOURCE = ASSET.read_text(encoding="utf-8")

spec = importlib.util.spec_from_file_location("trueos_browser_popup", ASSET)
browser = importlib.util.module_from_spec(spec)
spec.loader.exec_module(browser)


class PopupContractTests(unittest.TestCase):
    def test_javascript_can_open_windows_is_enabled(self):
        self.assertIn("javascript-can-open-windows-automatically", SOURCE)
        self.assertRegex(
            SOURCE,
            r"javascript-can-open-windows-automatically[^\n]*True",
            "the setting must be enabled, otherwise WebKit never emits 'create'",
        )

    def test_create_signal_is_connected_to_the_handler(self):
        self.assertIn('webview.connect("create", on_create)', SOURCE)
        self.assertIn("def on_create(", SOURCE)

    def test_handler_builds_and_returns_a_webview(self):
        match = re.search(r"def on_create\(.*?\n(?=    def )", SOURCE, re.S)
        self.assertIsNotNone(match, "on_create body not found")
        body = match.group(0)
        self.assertIn("build_window(", body, "a real window must be created")
        self.assertIn("return popup_webview", body, "WebKit loads the URL into the returned view")

    def test_handler_loads_the_requested_uri(self):
        """Observed defect: the popup opened but stayed empty.

        on_create must pull the URI out of the navigation action and pass it to
        build_window, which loads it; do not rely on WebKit filling the view.
        """
        match = re.search(r"def on_create\(.*?\n(?=    def )", SOURCE, re.S)
        self.assertIsNotNone(match, "on_create body not found")
        body = match.group(0)
        self.assertIn("get_request()", body)
        self.assertIn(".get_uri()", body)
        self.assertRegex(body, r"build_window\(Gtk, WebKit2, uri, windows\)")

    def test_popup_windows_are_tracked_so_they_are_not_garbage_collected(self):
        """build_window must add the new window to the keeping set."""
        match = re.search(r"def build_window\(.*?\n(?=def )", SOURCE, re.S)
        self.assertIsNotNone(match, "build_window body not found")
        body = match.group(0)
        self.assertRegex(body, r"windows\.(add|append)\(", "the window must be kept alive")

    def test_build_window_accepts_a_none_url_for_popups(self):
        """on_create passes None: build_window must not require a URL."""
        self.assertIn("def build_window(", SOURCE)
        self.assertIn("if url:", SOURCE)


class NormalizeUrlStillIntactTests(unittest.TestCase):
    def test_existing_file_and_http_urls(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            page = pathlib.Path(tmp) / "p.html"
            page.write_text("x", encoding="utf-8")
            self.assertTrue(browser.normalize_url(str(page)).startswith("file://"))
        self.assertEqual(browser.normalize_url("http://127.0.0.1:8090/"), "http://127.0.0.1:8090/")


if __name__ == "__main__":
    unittest.main()
