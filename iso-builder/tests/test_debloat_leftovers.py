"""Regression tests for leftovers found by the post-debloat audit (idea #47).

After wave 2 the debloated live ISO booted and System Monitor + Calculator still
launched, but /etc/skel still carried configuration from removed apps:

* dde-launchpad's item-arrangement.ini named ~20 apps the image no longer ships
  (App Store, music, movie, camera, games, ...);
* Sogou's ~/.config/SogouPY directory survived the Sogou package purge.

These tests drive the cleaner over the real arrangement file extracted from the
debloated ISO, and pin the builder wiring so the leftovers cannot come back.
"""
import importlib.util
import pathlib
import shutil
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
MODULE = ROOT / "iso-builder" / "assets" / "clean_launcher_arrangement.py"
FIXTURE = ROOT / "iso-builder" / "tests" / "fixtures" / "launcher-arrangement.ini"
BUILDER = (ROOT / "iso-builder" / "build_deepin_iso.sh").read_text(encoding="utf-8")

spec = importlib.util.spec_from_file_location("clean_launcher_arrangement", MODULE)
cleaner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cleaner)


class LauncherArrangementTests(unittest.TestCase):
    def test_real_layout_names_removed_apps(self):
        # Guard against a vacuous test: the fixture really is dirty.
        text = FIXTURE.read_text(encoding="utf-8")
        for stale in ("deepin-app-store.desktop", "deepin-music.desktop", "deepin-gomoku.desktop"):
            self.assertIn(stale, text)

    def test_removes_stale_entries(self):
        cleaned, removed = cleaner.clean_text(FIXTURE.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(removed), 15)
        for token in removed:
            self.assertNotIn(token, cleaned)
        for stale in ("deepin-app-store.desktop", "deepin-music.desktop", "deepin-movie.desktop",
                      "deepin-album.desktop", "deepin-reader.desktop", "deepin-camera.desktop",
                      "deepin-gomoku.desktop", "deepin-lianliankan.desktop",
                      "dde-introduction.desktop", "dde-cooperation.desktop"):
            self.assertNotIn(stale, cleaned)

    def test_keeps_installed_apps_in_order(self):
        cleaned, _ = cleaner.clean_text(FIXTURE.read_text(encoding="utf-8"))
        for kept in ("deepin-terminal.desktop", "deepin-editor.desktop", "deepin-draw.desktop",
                     "deepin-screen-recorder.desktop", "deepin-calculator.desktop",
                     "deepin-system-monitor.desktop", "deepin-image-viewer.desktop",
                     "deepin-compressor.desktop", "dde-file-manager.desktop",
                     "org.deepin.browser.desktop", "libreoffice-writer.desktop"):
            self.assertIn(kept, cleaned, kept)
        top = [l for l in cleaned.splitlines() if l.startswith("toplevel\\pageItems\\0=")][0]
        self.assertLess(top.index("org.deepin.browser.desktop"), top.index("dde-file-manager.desktop"))
        self.assertLess(top.index("dde-file-manager.desktop"), top.index("deepin-screen-recorder.desktop"))

    def test_other_lines_are_untouched(self):
        original = FIXTURE.read_text(encoding="utf-8").splitlines()
        cleaned_text, _ = cleaner.clean_text(FIXTURE.read_text(encoding="utf-8"))
        cleaned = cleaned_text.splitlines()
        for before, after in zip(original, cleaned):
            if "pageItems" not in before:
                self.assertEqual(before, after)

    def test_cleaning_is_idempotent(self):
        once, removed = cleaner.clean_text(FIXTURE.read_text(encoding="utf-8"))
        twice, removed_again = cleaner.clean_text(once)
        self.assertEqual(once, twice)
        self.assertEqual(removed_again, [])

    def test_clean_file_rewrites_in_place(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            target = pathlib.Path(tmpdir) / "item-arrangement.ini"
            shutil.copyfile(FIXTURE, target)
            removed = cleaner.clean_file(target)
            self.assertTrue(removed)
            self.assertNotIn("deepin-music.desktop", target.read_text(encoding="utf-8"))
            self.assertEqual(cleaner.clean_file(target), [], "lần hai không còn gì để gỡ")

    def test_missing_file_is_not_an_error(self):
        self.assertEqual(cleaner.main([str(FIXTURE) + ".khong-ton-tai"]), 0)


class BuilderWiringTests(unittest.TestCase):
    def test_builder_calls_the_cleaner_and_drops_sogou_config(self):
        self.assertIn("iso-builder/assets/clean_launcher_arrangement.py", BUILDER)
        self.assertIn("item-arrangement.ini", BUILDER)
        self.assertIn('rm -rf "$ROOTFS/etc/skel/.config/SogouPY"', BUILDER)

    def test_kept_deepin_home_launcher_is_not_deleted_by_pattern(self):
        """deepin-home is kept on purpose; the rm pattern must not list it."""
        line = [l for l in BUILDER.splitlines() if l.strip().startswith("for _pat in game-center")][0]
        self.assertNotIn("deepin-home", line)
        self.assertIn("deepin-music", line)


if __name__ == "__main__":
    unittest.main()
