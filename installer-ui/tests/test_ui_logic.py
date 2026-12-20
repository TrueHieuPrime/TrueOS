import importlib.util
import json
import os
import pathlib
import socket
import tempfile
import threading
import time
import unittest

ROOT = pathlib.Path(__file__).parents[1]
spec = importlib.util.spec_from_file_location("installer_ui_logic", ROOT / "installer_ui_logic.py")
logic = importlib.util.module_from_spec(spec)
spec.loader.exec_module(logic)


class StageFractionTests(unittest.TestCase):
    def test_known_stages_are_monotonic(self):
        fractions = [logic.stage_fraction(stage) for stage in logic.STAGE_ORDER]
        self.assertTrue(all(f is not None for f in fractions))
        self.assertEqual(fractions, sorted(fractions))
        self.assertEqual(logic.stage_fraction("complete"), 1.0)

    def test_unknown_or_missing_stage_returns_none(self):
        self.assertIsNone(logic.stage_fraction(None))
        self.assertIsNone(logic.stage_fraction("nope"))

    def test_copy_stage_interpolates_and_caps(self):
        start = logic.stage_fraction("copy", copy_elapsed=0)
        middle = logic.stage_fraction("copy", copy_elapsed=logic.COPY_ESTIMATE_SECONDS / 2)
        late = logic.stage_fraction("copy", copy_elapsed=logic.COPY_ESTIMATE_SECONDS * 5)
        self.assertEqual(start, logic.STAGE_FRACTIONS["copy"])
        self.assertGreater(middle, start)
        self.assertLess(middle, logic.STAGE_FRACTIONS["kernel"])
        self.assertLessEqual(late, logic.STAGE_FRACTIONS["kernel"])
        self.assertGreaterEqual(late, middle)

    def test_copy_negative_elapsed_is_clamped(self):
        self.assertEqual(
            logic.stage_fraction("copy", copy_elapsed=-30),
            logic.STAGE_FRACTIONS["copy"],
        )

    def test_copy_percent_takes_priority_over_elapsed(self):
        start = logic.STAGE_FRACTIONS["copy"]
        end = logic.STAGE_FRACTIONS["kernel"]
        self.assertEqual(logic.stage_fraction("copy", copy_percent=0), start)
        self.assertEqual(logic.stage_fraction("copy", copy_percent=100), end)
        half = logic.stage_fraction("copy", copy_percent=50, copy_elapsed=999)
        self.assertAlmostEqual(half, start + (end - start) / 2, places=6)

    def test_copy_percent_is_clamped(self):
        self.assertEqual(
            logic.stage_fraction("copy", copy_percent=-5),
            logic.STAGE_FRACTIONS["copy"],
        )
        self.assertEqual(
            logic.stage_fraction("copy", copy_percent=250),
            logic.STAGE_FRACTIONS["kernel"],
        )


class DiskTouchedTests(unittest.TestCase):
    def test_stages_after_partitioning_count_as_touched(self):
        for stage in ("disk", "mount", "copy", "kernel", "accounts", "bootloader"):
            self.assertTrue(logic.disk_is_touched(stage), stage)

    def test_early_stages_are_not_touched(self):
        self.assertFalse(logic.disk_is_touched("preflight"))
        self.assertFalse(logic.disk_is_touched(None))


class FailureMessageTests(unittest.TestCase):
    def test_idle_timeout_is_explained_and_warns_about_disk(self):
        exc = logic.InstallerTimeout("x", kind="idle", stage="copy", seconds=300)
        text = logic.failure_message(exc, stage="copy")
        self.assertIn("300 giây", text)
        self.assertIn("sao chép hệ thống", text)
        self.assertIn("KHÔNG khởi động được", text)
        self.assertIn("/tmp/trueos-installer.log", text)

    def test_hard_timeout_reports_minutes(self):
        exc = logic.InstallerTimeout("x", kind="hard", stage="bootloader", seconds=3 * 3600)
        text = logic.failure_message(exc)
        self.assertIn("180 phút", text)
        self.assertIn("bootloader", text.lower())
        self.assertIn("KHÔNG khởi động được", text)

    def test_error_before_partitioning_says_disk_is_untouched(self):
        text = logic.failure_message(RuntimeError("thiếu công cụ"), stage="preflight")
        self.assertIn("thiếu công cụ", text)
        self.assertIn("Chưa có dữ liệu nào bị ghi", text)
        self.assertNotIn("KHÔNG khởi động được", text)

    def test_error_mid_install_mentions_retry(self):
        text = logic.failure_message(OSError("No space left"), stage="copy")
        self.assertIn("No space left", text)
        self.assertIn("Hãy chạy lại trình cài đặt", text)

    def test_blank_exception_still_produces_a_message(self):
        text = logic.failure_message(RuntimeError(""), stage="disk")
        self.assertIn("RuntimeError", text)


class ProgressTrackerTests(unittest.TestCase):
    def test_tracks_stage_and_counts_events(self):
        tracker = logic.ProgressTracker()
        message, fraction, stage = tracker.on_event(
            {"event": "progress", "stage": "disk", "message": "Đang xóa phân vùng"}, now=100.0
        )
        self.assertEqual(stage, "disk")
        self.assertEqual(message, "Đang xóa phân vùng")
        self.assertEqual(fraction, logic.STAGE_FRACTIONS["disk"])
        self.assertEqual(tracker.events, 1)

    def test_copy_start_time_is_set_once(self):
        tracker = logic.ProgressTracker()
        tracker.on_event({"stage": "copy", "message": "a"}, now=10.0)
        self.assertEqual(tracker.copy_started_at, 10.0)
        _, fraction, _ = tracker.on_event({"stage": "copy", "message": "b"}, now=460.0)
        self.assertEqual(tracker.copy_started_at, 10.0)
        self.assertEqual(
            fraction,
            logic.stage_fraction("copy", copy_elapsed=450.0),
        )

    def test_event_without_stage_keeps_previous_stage(self):
        tracker = logic.ProgressTracker()
        tracker.on_event({"stage": "copy", "message": "a"}, now=1.0)
        message, fraction, stage = tracker.on_event({"message": "vẫn đang chép"}, now=2.0)
        self.assertEqual(stage, "copy")
        self.assertEqual(message, "vẫn đang chép")
        self.assertIsNotNone(fraction)

    def test_percent_from_backend_drives_the_fraction(self):
        tracker = logic.ProgressTracker()
        _, fraction, _ = tracker.on_event(
            {"stage": "copy", "message": "Đang sao chép 50%", "percent": 50}, now=10.0
        )
        self.assertAlmostEqual(
            fraction,
            logic.stage_fraction("copy", copy_percent=50),
            places=6,
        )


class TimeoutPolicyTests(unittest.TestCase):
    def test_idle_is_much_smaller_than_hard_cap(self):
        self.assertLess(logic.IDLE_TIMEOUT_SECONDS, logic.HARD_TIMEOUT_SECONDS)
        self.assertGreaterEqual(logic.IDLE_TIMEOUT_SECONDS, 60)
        self.assertGreaterEqual(logic.HARD_TIMEOUT_SECONDS, 60 * 60)


def _event(stage: str, message: str) -> bytes:
    return (json.dumps({"event": "progress", "stage": stage, "message": message}) + "\n").encode()


def _final(**payload) -> bytes:
    return (json.dumps(payload) + "\n").encode()


class InstallerClientTests(unittest.TestCase):
    def setUp(self):
        # TCP loopback stands in for the real UNIX socket so these tests also
        # run on Windows, where Python ships without AF_UNIX.
        self.server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server.bind(("127.0.0.1", 0))
        self.server.listen(1)
        self.address = self.server.getsockname()
        self.seen_request = None

    def _start_server(self, handler):
        def serve():
            try:
                conn, _ = self.server.accept()
                with conn:
                    data = b""
                    while not data.endswith(b"\n"):
                        chunk = conn.recv(4096)
                        if not chunk:
                            break
                        data += chunk
                    self.seen_request = json.loads(data.decode("utf-8") or "{}")
                    handler(conn)
            finally:
                self.server.close()

        thread = threading.Thread(target=serve, daemon=True)
        thread.start()
        return thread

    def tearDown(self):
        try:
            self.server.close()
        except OSError:
            pass

    def _client(self, **kwargs):
        kwargs.setdefault("idle_timeout", 5)
        kwargs.setdefault("hard_timeout", 10)
        return logic.InstallerClient(
            socket_path=self.address, family=socket.AF_INET, **kwargs
        )

    def test_events_are_streamed_and_final_result_returned(self):
        def handler(conn):
            conn.sendall(_event("disk", "Đang xóa phân vùng"))
            conn.sendall(_event("copy", "Đang sao chép"))
            conn.sendall(_final(ok=True))

        self._start_server(handler)
        client = self._client()
        events = []
        result = client.request({"command": "install"}, on_event=events.append)
        self.assertTrue(result["ok"])
        self.assertEqual([e["stage"] for e in events], ["disk", "copy"])
        self.assertEqual(self.seen_request["command"], "install")
        self.assertEqual(client.last_stage, "copy")

    def test_idle_backend_raises_timeout_naming_the_stage(self):
        def handler(conn):
            conn.sendall(_event("copy", "Đang sao chép"))
            time.sleep(3)

        self._start_server(handler)
        client = self._client(idle_timeout=0.6, hard_timeout=30)
        started = time.monotonic()
        with self.assertRaises(logic.InstallerTimeout) as ctx:
            client.request({"command": "install"})
        self.assertLess(time.monotonic() - started, 2.5)
        self.assertEqual(ctx.exception.kind, "idle")
        self.assertEqual(ctx.exception.stage, "copy")

    def test_slow_but_progressing_install_survives_idle_timeout(self):
        """The regression we hit for real: 15+ minutes of copying must not abort."""

        def handler(conn):
            for _ in range(8):
                conn.sendall(_event("copy", "Đang sao chép hệ thống"))
                time.sleep(0.3)
            conn.sendall(_final(ok=True))

        self._start_server(handler)
        client = self._client(idle_timeout=0.8, hard_timeout=30)
        result = client.request({"command": "install"})
        self.assertTrue(result["ok"])

    def test_hard_cap_stops_a_chatty_backend(self):
        def handler(conn):
            try:
                while True:
                    conn.sendall(_event("copy", "vẫn chạy"))
                    time.sleep(0.1)
            except OSError:
                pass

        self._start_server(handler)
        client = self._client(idle_timeout=5, hard_timeout=0.9)
        with self.assertRaises(logic.InstallerTimeout) as ctx:
            client.request({"command": "install"})
        self.assertEqual(ctx.exception.kind, "hard")

    def test_missing_final_result_is_an_error(self):
        def handler(conn):
            conn.sendall(_event("preflight", "kiểm tra"))
            # server closes without a final payload

        self._start_server(handler)
        client = self._client(idle_timeout=2, hard_timeout=5)
        with self.assertRaises(RuntimeError):
            client.request({"command": "install"})




class KeepDataFailureMessageTests(unittest.TestCase):
    """A keep-data failure must not claim the disk was erased."""

    def test_keep_data_message_says_home_survives(self):
        message = logic.failure_message(RuntimeError("rsync lỗi"), stage="copy", keep_data=True)
        self.assertIn("/home vẫn còn", message)
        self.assertNotIn("KHÔNG khởi động được", message)
        self.assertNotIn("dữ liệu cũ trên ổ đã mất", message)

    def test_erase_mode_still_warns_about_the_disk(self):
        message = logic.failure_message(RuntimeError("rsync lỗi"), stage="copy", keep_data=False)
        self.assertIn("KHÔNG khởi động được", message)

class LogExportTests(unittest.TestCase):
    """Idea #21: save the install log to a USB stick (or home) after a failure."""

    def _logic(self):
        return logic

    def test_file_name_is_unique_per_second(self):
        a = logic.log_file_name(0)
        b = logic.log_file_name(3600)
        self.assertTrue(a.startswith("trueos-install-"))
        self.assertTrue(a.endswith(".log"))
        self.assertNotEqual(a, b)

    def test_candidates_include_home_and_mounted_media(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = pathlib.Path(tmpdir)
            home = tmp / "home"
            home.mkdir()
            media = tmp / "media"
            usb = media / "KINGSTON"
            usb.mkdir(parents=True)
            found = logic.export_candidates(home, [media])
            self.assertEqual(found[0], home, "home must be the first fallback")
            self.assertIn(usb, found)

    def test_nonexistent_roots_are_ignored(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = pathlib.Path(tmpdir)
            home = tmp / "home"
            home.mkdir()
            found = logic.export_candidates(home, [tmp / "missing"])
            self.assertEqual(found, [home])

    def test_export_writes_a_copy(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = pathlib.Path(tmpdir)
            log = tmp / "install.log"
            log.write_text("dòng nhật ký\n", encoding="utf-8")
            dest = tmp / "dest"
            dest.mkdir()
            written = logic.export_log(log, dest, now=0)
            self.assertEqual(written.parent, dest)
            self.assertEqual(written.read_text(encoding="utf-8"), "dòng nhật ký\n")

    def test_export_refuses_an_empty_log(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = pathlib.Path(tmpdir)
            log = tmp / "install.log"
            log.write_text("", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "Chưa có nhật ký"):
                logic.export_log(log, tmp)

    def test_save_anywhere_explains_when_there_is_nowhere(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = pathlib.Path(tmpdir)
            log = tmp / "install.log"
            log.write_text("x\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "cắm USB"):
                logic.save_log_anywhere(log, None, [], now=0)

    def test_save_anywhere_uses_the_first_candidate(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = pathlib.Path(tmpdir)
            log = tmp / "install.log"
            log.write_text("x\n", encoding="utf-8")
            home = tmp / "home"
            home.mkdir()
            written = logic.save_log_anywhere(log, home, [], now=0)
            self.assertEqual(written.parent, home)
            self.assertTrue(written.name.startswith("trueos-install-"))

class CompletionMessageTests(unittest.TestCase):
    def test_install_message_mentions_the_checks(self):
        message = logic.completion_message({"ok": True, "verified": ["os-release", "grub.cfg"], "warnings": []})
        self.assertIn("Cài đặt hoàn tất", message)
        self.assertIn("os-release, grub.cfg", message)

    def test_reset_message_is_not_an_install_message(self):
        message = logic.completion_message({"ok": True, "mode": "reset-data", "users": 2, "entries": 37})
        self.assertIn("Đã xoá dữ liệu của 2 tài khoản (37 mục)", message)
        self.assertIn("Hệ thống và phần mềm", message)
        self.assertNotIn("Cài đặt hoàn tất", message)

    def test_warnings_are_appended(self):
        message = logic.completion_message({"ok": True, "verified": [], "warnings": ["thiếu autologin"]})
        self.assertIn("Lưu ý: thiếu autologin", message)