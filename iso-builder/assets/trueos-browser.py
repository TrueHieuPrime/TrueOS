#!/usr/bin/env python3
"""TrueOS Web Browser — minimal GTK3 + WebKit2 browser.

The Deepin 23.1 base image ships libwebkit2gtk-4.1 but no browser package, and
`apt-get install` fails inside the rootfs because Deepin's `lastore` hook breaks
`apt-get update`. WebKit2 is already present, so this script provides a real,
working browser without needing any package installation.

Exit codes:
    0  normal close
    2  WebKit2/GTK3 bindings unavailable
    3  bad command line

Usage:
    trueos-browser.py [URL]
"""

import sys
import re
from pathlib import Path
from urllib.parse import quote

FALLBACK_URL = "http://127.0.0.1:8090/"

USAGE_ERROR = 3

# Any "scheme:" prefix, including the schemes that do not use "//" (data:,
# mailto:, about:, javascript:). Without this they were treated as host names
# and became "http://data:text/html,..." — observed with a data: URL.
# A scheme needs at least two characters so a Windows drive letter ("C:") is
# not mistaken for one.
SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.\-]+:")


def fail_missing_bindings(detail):
    sys.stderr.write(
        "TrueOS Browser: GTK3/WebKit2 bindings are not available.\n"
        "  %s\n"
        "Install them with: sudo apt install python3-gi gir1.2-webkit2-4.1 "
        "gir1.2-gtk-3.0\n"
        "Then run this command again.\n" % detail
    )
    return 2


def load_gtk():
    """Import GTK3 + WebKit2, tolerating the several API names distributions use."""
    import gi

    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk

    webkit = None
    # WebKit2 4.1 is what Deepin 23 / Debian 12 ship; 4.0 is the older name.
    for namespace in ("WebKit2", "WebKit"):
        for version in ("4.1", "4.0"):
            try:
                gi.require_version(namespace, version)
                webkit = __import__("gi.repository", fromlist=[namespace])
                webkit = getattr(webkit, namespace)
                return Gtk, webkit, "%s %s" % (namespace, version)
            except (ValueError, ImportError):
                continue

    raise ImportError("no WebKit2 4.1/4.0 typelib found")


def normalize_url(target):
    """Normalize a user-supplied target into something loadable.

    - existing local paths (absolute or relative) become file:// URIs
    - anything with an explicit scheme (http://, https://, file://, …) is kept
    - bare hosts get an http:// prefix (legacy behaviour)
    """
    if not target:
        return None
    t = target.strip()
    if not t:
        return None
    low = t.lower()
    if low.startswith("file://"):
        return t
    if "://" in t:
        return t
    if SCHEME_RE.match(t):
        return t
    try:
        p = Path(t)
        if p.exists():
            return p.resolve().as_uri()
    except (OSError, ValueError):
        pass
    # An absolute path is a file request, never a host name. Loading it as a
    # file:// URI lets WebKit report "file not found" instead of a confusing
    # DNS error ("Error resolving 'opt'") when the path has a typo.
    if t.startswith("/"):
        # Built by hand rather than via Path.as_uri(): on non-POSIX hosts a
        # "/opt/..." string is not an absolute path, so as_uri() would raise.
        return "file://" + quote(t)
    return "http://" + t.lstrip("/")


def build_window(Gtk, WebKit2, url, windows):
    window = Gtk.Window(title="TrueOS Browser")
    window.set_default_size(1280, 800)
    window.set_position(Gtk.WindowPosition.CENTER)

    header = Gtk.HeaderBar()
    header.set_show_close_button(True)
    header.props.title = "TrueOS Browser"
    window.set_titlebar(header)

    back = Gtk.Button.new_from_icon_name("go-previous-symbolic", Gtk.IconSize.BUTTON)
    back.set_tooltip_text("Quay lại")
    forward = Gtk.Button.new_from_icon_name("go-next-symbolic", Gtk.IconSize.BUTTON)
    forward.set_tooltip_text("Tiến tới")
    reload_btn = Gtk.Button.new_from_icon_name("view-refresh-symbolic", Gtk.IconSize.BUTTON)
    reload_btn.set_tooltip_text("Tải lại")
    home = Gtk.Button.new_from_icon_name("go-home-symbolic", Gtk.IconSize.BUTTON)
    home.set_tooltip_text("Trang chủ TrueOS")

    for widget in (back, forward, reload_btn, home):
        header.pack_start(widget)

    url_entry = Gtk.Entry()
    url_entry.set_text(url or "")
    url_entry.set_placeholder_text("Nhập địa chỉ rồi nhấn Enter")
    url_entry.set_hexpand(True)
    header.pack_start(url_entry)

    window.set_titlebar(header)

    content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
    window.add(content)

    webview = WebKit2.WebView()
    # Allow JS (window.open, target=_blank) to open new windows.
    try:
        settings = webview.get_settings()
        settings.set_property("javascript-can-open-windows-automatically", True)
    except Exception:
        try:
            settings = WebKit2.Settings()
            settings.set_property("javascript-can-open-windows-automatically", True)
            webview.set_settings(settings)
        except Exception:
            pass
    webview.set_hexpand(True)
    webview.set_vexpand(True)

    scroller = Gtk.ScrolledWindow()
    scroller.set_hexpand(True)
    scroller.set_vexpand(True)
    scroller.add(webview)
    content.pack_start(scroller, True, True, 0)

    # Status bar doubles as a load-error surface so a dead URL is never silent.
    status = Gtk.Label(label="")
    status.set_halign(Gtk.Align.START)
    status.set_margin_start(8)
    status.set_margin_end(8)
    status.set_margin_top(4)
    status.set_margin_bottom(4)
    status.set_ellipsize(3)  # Pango.EllipsizeMode.END
    content.pack_start(status, False, False, 0)

    state = {"url": url or ""}

    def navigate(target):
        target = normalize_url(target)
        if not target:
            return
        state["url"] = target
        url_entry.set_text(target)
        webview.load_uri(target)

    def on_back(_button):
        if webview.can_go_back():
            webview.go_back()

    def on_forward(_button):
        if webview.can_go_forward():
            webview.go_forward()

    def on_reload(_button):
        webview.reload()

    def on_home(_button):
        navigate(FALLBACK_URL)

    def on_create(_view, _navigation_action):
        # WebKit emits "create" for window.open()/target=_blank. Build a real
        # window + WebView for it. The target URI is loaded explicitly: relying
        # on WebKit to fill the returned view produced an empty window in
        # practice (observed with a target=_blank link from the preview page),
        # especially for window.open(..., "noopener") calls.
        uri = None
        try:
            request = _navigation_action.get_request() if _navigation_action else None
            uri = request.get_uri() if request is not None else None
        except Exception:
            uri = None
        _popup_window, popup_webview = build_window(Gtk, WebKit2, uri, windows)
        return popup_webview

    def on_activate(entry):
        navigate(entry.get_text())

    def on_load_changed(_view, event):
        try:
            if event == WebKit2.LoadEvent.STARTED:
                status.set_text("Đang tải…")
            elif event == WebKit2.LoadEvent.FINISHED:
                status.set_text("")
                uri = webview.get_uri() or state["url"]
                if uri and url_entry.get_text() != uri:
                    url_entry.set_text(uri)
        except Exception:
            pass

    def on_load_failed(_view, event, failing_uri, error):
        status.set_text("Không tải được %s — %s" % (failing_uri, error.message))
        return False

    back.connect("clicked", on_back)
    forward.connect("clicked", on_forward)
    reload_btn.connect("clicked", on_reload)
    home.connect("clicked", on_home)
    url_entry.connect("activate", on_activate)
    webview.connect("load-changed", on_load_changed)
    webview.connect("load-failed", on_load_failed)
    webview.connect("create", on_create)

    def on_destroy(_win):
        windows.discard(window)
        try:
            window._webview_ref = None
        except Exception:
            pass
        # Quit only when the last window is closed.
        if not windows:
            Gtk.main_quit()

    window.connect("destroy", on_destroy)
    windows.add(window)
    window._webview_ref = webview  # keep a Python reference (avoid GC)

    if url:
        navigate(url)
    window.show_all()
    return window, webview


def main(argv):
    if len(argv) > 2:
        sys.stderr.write("Cách dùng: trueos-browser.py [URL]\n")
        return USAGE_ERROR

    url = argv[1] if len(argv) == 2 else FALLBACK_URL
    url = normalize_url(url) or FALLBACK_URL

    try:
        Gtk, WebKit2, label = load_gtk()
    except ImportError as exc:
        return fail_missing_bindings(str(exc))

    sys.stderr.write("TrueOS Browser: using %s\n" % label)
    try:
        windows = set()
        build_window(Gtk, WebKit2, url, windows)
        Gtk.main()
    except KeyboardInterrupt:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
