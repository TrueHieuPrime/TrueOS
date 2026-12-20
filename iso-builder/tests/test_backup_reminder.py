"""Tests for the student-backup reminder (idea #42).

The reminder is a date calculation plus one notification; the date part is what
can silently be wrong, so every boundary is pinned here.
"""
import contextlib
import importlib.util
import io
import pathlib
import sys
import tempfile
import unittest
from datetime import date, timedelta

ROOT = pathlib.Path(__file__).resolve().parents[2]
MODULE = ROOT / "tools" / "trueos_backup_reminder.py"
spec = importlib.util.spec_from_file_location("trueos_backup_reminder", MODULE)
reminder = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = reminder
spec.loader.exec_module(reminder)

TODAY = date(2026, 12, 21)


class DueTests(unittest.TestCase):
    def test_never_backed_up_is_due(self):
        self.assertTrue(reminder.is_due(None, TODAY))

    def test_recent_backup_is_not_due(self):
        self.assertFalse(reminder.is_due(TODAY - timedelta(days=3), TODAY))

    def test_boundary_is_due_exactly_on_the_interval(self):
        self.assertTrue(reminder.is_due(TODAY - timedelta(days=14), TODAY))
        self.assertFalse(reminder.is_due(TODAY - timedelta(days=13), TODAY))

    def test_custom_interval(self):
        self.assertTrue(reminder.is_due(TODAY - timedelta(days=7), TODAY, interval_days=7))
        self.assertFalse(reminder.is_due(TODAY - timedelta(days=6), TODAY, interval_days=7))

    def test_future_date_is_not_due(self):
        self.assertFalse(reminder.is_due(TODAY + timedelta(days=5), TODAY))


class MarkerTests(unittest.TestCase):
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            marker = pathlib.Path(tmpdir) / ".trueos-last-backup"
            reminder.write_last_backup(marker, TODAY)
            self.assertEqual(reminder.read_last_backup(marker), TODAY)

    def test_missing_or_broken_marker_reads_as_none(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            marker = pathlib.Path(tmpdir) / "m"
            self.assertIsNone(reminder.read_last_backup(marker))
            marker.write_text("không phải ngày", encoding="utf-8")
            self.assertIsNone(reminder.read_last_backup(marker))
            marker.write_text("", encoding="utf-8")
            self.assertIsNone(reminder.read_last_backup(marker))


class TextTests(unittest.TestCase):
    def test_never_backed_up_text_explains_what_to_do(self):
        text = reminder.reminder_text(None, TODAY)
        self.assertIn("chưa ghi lần sao lưu nào", text)
        self.assertIn("USB", text)

    def test_overdue_text_states_the_days(self):
        text = reminder.reminder_text(TODAY - timedelta(days=20), TODAY)
        self.assertIn("20 ngày", text)
        self.assertIn("USB", text)


class CommandLineTests(unittest.TestCase):
    def test_mark_then_skip(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            marker = pathlib.Path(tmpdir) / reminder.MARKER_NAME
            home_patch = pathlib.Path(tmpdir)

            original = pathlib.Path.home
            try:
                pathlib.Path.home = staticmethod(lambda: home_patch)  # type: ignore[assignment]
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(reminder.main(["--mark"]), 0)
                self.assertTrue(marker.is_file())
                # Just marked: nothing to remind about, and no notifier is called.
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(reminder.main(["--dry-run"]), 0)
                self.assertEqual(out.getvalue(), "")
            finally:
                pathlib.Path.home = original  # type: ignore[assignment]

    def test_dry_run_prints_when_due(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            home_patch = pathlib.Path(tmpdir)
            original = pathlib.Path.home
            try:
                pathlib.Path.home = staticmethod(lambda: home_patch)  # type: ignore[assignment]
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(reminder.main(["--dry-run"]), 0)
                self.assertIn("Sao lưu bài học sinh", out.getvalue())
            finally:
                pathlib.Path.home = original  # type: ignore[assignment]


if __name__ == "__main__":
    unittest.main()
