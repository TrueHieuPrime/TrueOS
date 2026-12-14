import importlib.util
import pathlib
import tempfile
import unittest
from unittest import mock


ROOT = pathlib.Path(__file__).parents[1]
spec = importlib.util.spec_from_file_location("trueos_installer_helper", ROOT / "trueos_installer_helper.py")
helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)


class InstallerValidationTests(unittest.TestCase):
    def test_username_validation(self):
        self.assertEqual(helper.validate_username(" Minh-Anh_01 "), "minh-anh_01")
        with self.assertRaises(ValueError):
            helper.validate_username("Bad Name")
        with self.assertRaises(ValueError):
            helper.validate_username("root")

    def test_display_name_and_password(self):
        self.assertEqual(helper.validate_display_name("  Nguyễn   An  "), "Nguyễn An")
        self.assertEqual(helper.validate_password("TrueOS-HocSinh!2026", "TrueOS-HocSinh!2026"), "TrueOS-HocSinh!2026")
        with self.assertRaises(ValueError):
            helper.validate_password("short", "short")
        with self.assertRaises(ValueError):
            helper.validate_password("password123", "different123")

    def test_format_size(self):
        self.assertEqual(helper.format_size(1024), "1.0 KB")
        self.assertIn("GB", helper.format_size(4 * 1024 * 1024 * 1024))


class InstallTargetFlowTests(unittest.TestCase):
    """Exercise install_target end to end with every privileged command mocked.

    The squashfs copy stage used to raise NameError on an undefined temp path
    after the target disk had already been partitioned, so this test asserts the
    copy happens and the install reports success.
    """

    def test_install_copies_squashfs_and_reports_success(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = pathlib.Path(tmpdir)
            media = tmp / "media"
            (media / "live").mkdir(parents=True)
            kernel = media / "live/vmlinuz-6.6"
            kernel.write_bytes(b"kernel")
            (media / "live/initrd-6.6").write_bytes(b"initrd")
            (media / "live/filesystem.squashfs").write_bytes(b"squash")

            target = tmp / "target"
            target.mkdir()
            (target / "lib/modules/6.6").mkdir(parents=True)

            commands: list[list[str]] = []

            def record(argv, **kwargs):
                commands.append(list(argv))
                return ""

            def fake_chroot(root, argv, **kwargs):
                commands.append(["chroot", *argv])
                return ""

            disks = [{"path": "/dev/sdz", "name": "sdz", "size": 1_000_000, "model": "FakeDisk", "type": "disk"}]
            events: list[dict] = []

            with mock.patch.object(helper, "installer_mode", return_value=True), \
                    mock.patch.object(helper, "disk_rows", side_effect=lambda: list(disks)), \
                    mock.patch.object(helper, "disk_partitions", return_value={"1": "/dev/sdz1", "2": "/dev/sdz2", "3": "/dev/sdz3"}), \
                    mock.patch.object(helper, "preflight", return_value={"media": str(media), "kernel": str(kernel), "initrd": str(media / "live/initrd-6.6"), "tools": True}), \
                    mock.patch.object(helper, "TARGET_ROOT", target), \
                    mock.patch.object(helper, "run_checked", side_effect=record), \
                    mock.patch.object(helper, "run_command", side_effect=record), \
                    mock.patch.object(helper, "chroot_run", side_effect=fake_chroot), \
                    mock.patch.object(helper.time, "sleep"):
                result = helper.install_target({
                    "device": "/dev/sdz",
                    "display_name": "Nguyễn An",
                    "username": "minhanh",
                    "password": "TrueOS-HocSinh!2026",
                    "password_confirmation": "TrueOS-HocSinh!2026",
                    "admin": True,
                    "autologin": True,
                    "confirmation": "ERASE /dev/sdz",
                    "hostname": "trueos-lab",
                }, events.append)

            self.assertTrue(result["ok"])
            self.assertEqual(result["username"], "minhanh")

            mounts = [c for c in commands if c and c[0] == "mount"]
            self.assertTrue(any("filesystem.squashfs" in " ".join(m) for m in mounts))
            rsync = [c for c in commands if c and c[0] == "rsync"]
            self.assertEqual(len(rsync), 1)
            self.assertIn("--numeric-ids", rsync[0])
            self.assertTrue((target / "etc/hostname").read_text(encoding="utf-8").strip() == "trueos-lab")
            fstab = (target / "etc/fstab").read_text(encoding="utf-8")
            self.assertIn("LABEL=TRUEOS_ROOT", fstab)
            self.assertIn("LABEL=TRUEOS_EFI", fstab)
            self.assertTrue(any(e.get("stage") == "complete" for e in events))


if __name__ == "__main__":
    unittest.main()
