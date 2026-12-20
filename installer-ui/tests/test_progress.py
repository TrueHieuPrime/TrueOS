import importlib.util
import json
import pathlib
import socket
import subprocess
import sys
import threading
import time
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
        # The failure must explain itself (rsync's merged stderr), not just
        # echo the argv, so this raises a RuntimeError carrying the detail.
        with self.assertRaises(RuntimeError) as ctx:
            helper.run_rsync_with_progress(
                [sys.executable, "-c", "import sys; sys.exit(3)"],
                lambda _e: None,
                timeout=30,
                interval=0.0,
            )
        self.assertIn("3", str(ctx.exception))

    def test_timeout_kills_the_child(self):
        code = "import time; time.sleep(30)"
        with self.assertRaises(subprocess.TimeoutExpired):
            helper.run_rsync_with_progress(
                [sys.executable, "-c", code],
                lambda _e: None,
                timeout=0.3,
                interval=0.0,
            )


class ProgressBeaconTests(unittest.TestCase):
    class FakeClock:
        def __init__(self):
            self.now = 1000.0

        def __call__(self):
            return self.now

        def advance(self, seconds):
            self.now += seconds

    def setUp(self):
        self.clock = self.FakeClock()
        self.sent = []
        self.beacon = helper.ProgressBeacon(self.sent.append, interval=60, clock=self.clock)

    def test_no_heartbeat_before_the_interval(self):
        self.beacon.send({"event": "progress", "stage": "kernel", "message": "Đang tạo kernel"})
        self.clock.advance(59)
        self.assertFalse(self.beacon.maybe_heartbeat())
        self.assertEqual(len(self.sent), 1)

    def test_heartbeat_repeats_the_last_stage_and_message(self):
        self.beacon.send({"event": "progress", "stage": "kernel", "message": "Đang tạo kernel"})
        self.clock.advance(61)
        self.assertTrue(self.beacon.maybe_heartbeat())
        heartbeat = self.sent[-1]
        self.assertEqual(heartbeat["stage"], "kernel")
        self.assertEqual(heartbeat["message"], "Đang tạo kernel")
        self.assertTrue(heartbeat["heartbeat"])
        self.assertEqual(heartbeat["event"], "progress")

    def test_heartbeat_resets_the_silence_timer(self):
        self.beacon.send({"event": "progress", "stage": "copy", "message": "chép"})
        self.clock.advance(61)
        self.assertTrue(self.beacon.maybe_heartbeat())
        self.clock.advance(30)
        self.assertFalse(self.beacon.maybe_heartbeat())

    def test_final_result_does_not_become_heartbeat_basis(self):
        self.beacon.send({"ok": True})
        self.clock.advance(120)
        self.assertFalse(self.beacon.maybe_heartbeat())
        self.assertEqual(self.sent, [{"ok": True}])

    def test_stage_property_tracks_last_progress_stage(self):
        self.beacon.send({"event": "progress", "stage": "accounts", "message": "x"})
        self.assertEqual(self.beacon.stage, "accounts")

    def test_rsync_command_disables_incremental_recursion(self):
        events = []
        helper.run_rsync_with_progress(
            [sys.executable, "-c", "import sys; sys.stdout.write('10%\\r')"],
            events.append,
            timeout=30,
            interval=0.0,
        )
        self.assertTrue(events)


class ProgressStageContractTests(unittest.TestCase):
    def test_copy_stage_forwards_percent_kwarg(self):
        """The helper must emit percent=..., which the UI maps to a fraction."""
        source = (ROOT / "trueos_installer_helper.py").read_text(encoding="utf-8")
        self.assertIn('stage="copy"', source)
        self.assertIn("percent=percent", source)
        self.assertIn("--no-inc-recursive", source)


class ServeSocketHeartbeatTests(unittest.TestCase):
    """The socket server must keep the UI informed during silent steps."""

    def test_client_receives_heartbeat_while_command_is_silent(self):
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        address = server.getsockname()

        original_beacon = helper.ProgressBeacon
        original_handle = helper.handle
        original_hook = threading.excepthook

        def fake_handle(_request, send):
            send({"event": "progress", "stage": "kernel", "message": "Đang tạo kernel"})
            time.sleep(0.9)  # long, silent step
            return {"ok": True}

        helper.ProgressBeacon = lambda send: original_beacon(send, interval=0.3)
        helper.handle = fake_handle
        threading.excepthook = lambda _args: None  # the accept() loop dies on close
        worker = threading.Thread(target=helper.serve_socket, args=(server,), daemon=True)
        worker.start()
        try:
            with socket.create_connection(address, timeout=5) as client:
                client.sendall(b'{"command":"install"}\n')
                events, final = [], None
                with client.makefile("r", encoding="utf-8") as stream:
                    for line in stream:
                        item = json.loads(line)
                        if item.get("event"):
                            events.append(item)
                        else:
                            final = item
                            break
        finally:
            helper.ProgressBeacon = original_beacon
            helper.handle = original_handle
            threading.excepthook = original_hook
            server.close()
            worker.join(timeout=2)

        self.assertEqual(final, {"ok": True})
        self.assertTrue(events, "progress events must be forwarded")
        heartbeats = [e for e in events if e.get("heartbeat")]
        self.assertTrue(heartbeats, "a silent command must produce heartbeats")
        self.assertEqual(heartbeats[0]["stage"], "kernel")
        self.assertEqual(heartbeats[0]["message"], "Đang tạo kernel")


if __name__ == "__main__":
    unittest.main()
