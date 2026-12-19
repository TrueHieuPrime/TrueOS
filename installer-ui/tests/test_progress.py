import importlib.util
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).parents[1]
spec = importlib.util.spec_from_file_location("trueos_installer_helper", ROOT / "trueos_installer_helper.py")
helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)


class ParseProgressTests(unittest.TestCase):
    def test_typical_progress2_lines(self):
        self.assertEqual(helper.parse_progress_percent("     1,234,567  42%   12.34MB/s    0:00:12"), 42)
        self.assertEqual(helper.parse_progress_percent("100%"), 100)
        self.assertEqual(helper.parse_progress_percent("  7%  123.45MB/s"), 7)

    def test_lines_without_percentage_are_ignored(self):
        self.assertIsNone(helper.parse_progress_percent(""))
        self.assertIsNone(helper.parse_progress_percent("sending incremental file list"))
        self.assertIsNone(helper.parse_progress_percent("rsync: connection unexpectedly closed"))

    def test_out_of_range_percentages_are_rejected(self):
        self.assertIsNone(helper.parse_progress_percent("999%"))
        self.assertIsNone(helper.parse_progress_percent("150%"))


class StreamingRsyncTests(unittest.TestCase):
    EMITTER = (
        "import sys, time\n"
        "for pct in (5, 25, 60, 100):\n"
        "    sys.stdout.write('%d%%\\r' % pct)\n"
        "    sys.stdout.flush()\n"
        "    time.sleep(0.05)\n"
    )

    def test_percentages_are_forwarded_as_events(self):
        events = []
        helper.run_rsync_with_progress(
            [sys.executable, "-c", self.EMITTER],
            events.append,
            timeout=30,
            interval=0.0,
        )
        self.assertEqual([e["percent"] for e in events], [5, 25, 60, 100])
        self.assertTrue(all(e["stage"] == "copy" for e in events))
        self.assertEqual(events[0]["stage"], "copy")
        self.assertIn("100%", events[-1]["message"])

    def test_nonzero_exit_raises(self):
        with self.assertRaises(subprocess.CalledProcessError):
            helper.run_rsync_with_progress(
                [sys.executable, "-c", "import sys; sys.exit(3)"],
                lambda _e: None,
                timeout=30,
                interval=0.0,
            )

    def test_timeout_kills_the_child(self):
        code = "import time; time.sleep(30)"
        with self.assertRaises(subprocess.TimeoutExpired):
            helper.run_rsync_with_progress(
                [sys.executable, "-c", code],
                lambda _e: None,
                timeout=0.3,
                interval=0.0,
            )


class ProgressStageContractTests(unittest.TestCase):
    def test_copy_stage_forwards_percent_kwarg(self):
        """The helper must emit percent=..., which the UI maps to a fraction."""
        source = (ROOT / "trueos_installer_helper.py").read_text(encoding="utf-8")
        self.assertIn('stage="copy"', source)
        self.assertIn("percent=percent", source)


if __name__ == "__main__":
    unittest.main()
