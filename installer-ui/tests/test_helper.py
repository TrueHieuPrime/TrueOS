import ast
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


class TargetSizeGuardTests(unittest.TestCase):
    """An undersized disk must be refused before anything is written."""

    def test_large_enough_disks_pass(self):
        self.assertIsNone(helper.target_size_error(helper.MIN_TARGET_BYTES))
        self.assertIsNone(helper.target_size_error(32 * 1024**3))

    def test_small_disk_is_refused_with_clear_text(self):
        message = helper.target_size_error(8 * 1024**3)
        self.assertIsNotNone(message)
        self.assertIn("tối thiểu", message)
        self.assertIn("Chưa có dữ liệu nào bị xóa", message)

    def test_unknown_size_is_refused(self):
        for value in (None, 0, -5, "abc"):
            message = helper.target_size_error(value)
            self.assertIsNotNone(message, value)
            self.assertIn("chưa có dữ liệu nào bị xóa", message.lower())

    def test_install_refuses_small_disk_before_touching_it(self):
        commands = []

        def record(argv, **kwargs):
            commands.append(list(argv))
            return ""

        disks = [{"path": "/dev/sdz", "name": "sdz", "size": 8 * 1024**3, "model": "TinyDisk", "type": "disk"}]
        with mock.patch.object(helper, "installer_mode", return_value=True), \
                mock.patch.object(helper, "disk_rows", side_effect=lambda: list(disks)), \
                mock.patch.object(helper, "run_checked", side_effect=record), \
                mock.patch.object(helper, "run_command", side_effect=record):
            with self.assertRaisesRegex(ValueError, "tối thiểu"):
                helper.install_target({
                    "device": "/dev/sdz",
                    "display_name": "Nguyễn An",
                    "username": "minhanh",
                    "password": "TrueOS-HocSinh!2026",
                    "password_confirmation": "TrueOS-HocSinh!2026",
                    "admin": True,
                    "autologin": True,
                    "confirmation": "ERASE /dev/sdz",
                    "hostname": "trueos-lab",
                }, lambda _e: None)
        self.assertEqual(commands, [], "no partitioning tool may run on a disk that is too small")


class BootReadinessTests(unittest.TestCase):
    """`ok: True` must mean the installed system can actually start."""

    RELEASE = "6.6.84-amd64-desktop-hwe"

    def _write_complete_root(self, root: pathlib.Path) -> None:
        (root / "etc").mkdir(parents=True, exist_ok=True)
        (root / "etc/os-release").write_text("ID=trueos\n", encoding="utf-8")
        (root / "etc/fstab").write_text("LABEL=TRUEOS_ROOT / ext4 defaults 0 1\n", encoding="utf-8")
        (root / "boot/grub").mkdir(parents=True, exist_ok=True)
        (root / "boot/grub/grub.cfg").write_text("menuentry 'TrueOS' {}\n", encoding="utf-8")
        (root / "boot").mkdir(parents=True, exist_ok=True)
        (root / f"boot/initrd.img-{self.RELEASE}").write_bytes(b"initrd")
        (root / "boot/efi/EFI/TrueOS").mkdir(parents=True, exist_ok=True)
        (root / "boot/efi/EFI/TrueOS/grubx64.efi").write_bytes(b"efi")

    def test_complete_tree_has_no_issues(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            self._write_complete_root(root)
            self.assertEqual(helper.boot_readiness_errors(root, self.RELEASE), [])

    def test_missing_os_release_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            self._write_complete_root(root)
            (root / "etc/os-release").unlink()
            self.assertIn("thiếu /etc/os-release", helper.boot_readiness_errors(root, self.RELEASE))

    def test_empty_initramfs_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            self._write_complete_root(root)
            (root / f"boot/initrd.img-{self.RELEASE}").write_bytes(b"")
            issues = helper.boot_readiness_errors(root, self.RELEASE)
            self.assertTrue(any("initrd.img" in issue and "rỗng" in issue for issue in issues))

    def test_missing_fstab_root_entry_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            self._write_complete_root(root)
            (root / "etc/fstab").write_text("# empty\n", encoding="utf-8")
            self.assertTrue(any("fstab" in issue for issue in helper.boot_readiness_errors(root, self.RELEASE)))

    def test_missing_efi_loader_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            self._write_complete_root(root)
            for item in (root / "boot/efi/EFI").rglob("*"):
                if item.is_file():
                    item.unlink()
            self.assertTrue(any("EFI loader" in issue for issue in helper.boot_readiness_errors(root, self.RELEASE)))

    def test_missing_grub_cfg_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            self._write_complete_root(root)
            (root / "boot/grub/grub.cfg").unlink()
            self.assertTrue(any("grub.cfg" in issue for issue in helper.boot_readiness_errors(root, self.RELEASE)))


class UsabilityWarningTests(unittest.TestCase):
    """Warnings must never block an install, but they must be accurate."""

    def _root(self, tmp: pathlib.Path) -> pathlib.Path:
        (tmp / "etc/systemd/system/multi-user.target.wants").mkdir(parents=True, exist_ok=True)
        (tmp / "etc/systemd/system/multi-user.target.wants/trueos-store.service").write_text("x", encoding="utf-8")
        (tmp / "etc").mkdir(parents=True, exist_ok=True)
        (tmp / "etc/passwd").write_text("root:x:0:0:root:/root:/bin/bash\nminhanh:x:1000:1000::/home/minhanh:/bin/bash\n", encoding="utf-8")
        (tmp / "home/minhanh").mkdir(parents=True, exist_ok=True)
        (tmp / "etc/lightdm/lightdm.conf.d").mkdir(parents=True, exist_ok=True)
        (tmp / "etc/lightdm/lightdm.conf.d/99-trueos-installed.conf").write_text(
            "[Seat:*]\nautologin-user=minhanh\n", encoding="utf-8"
        )
        return tmp

    def test_complete_system_has_no_warnings(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._root(pathlib.Path(tmp))
            self.assertEqual(helper.usability_warnings(root, "minhanh", True), [])

    def test_missing_store_unit_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._root(pathlib.Path(tmp))
            (root / "etc/systemd/system/multi-user.target.wants/trueos-store.service").unlink()
            warnings = helper.usability_warnings(root, "minhanh", True)
            self.assertTrue(any("Store" in w for w in warnings))

    def test_missing_user_and_home_are_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._root(pathlib.Path(tmp))
            warnings = helper.usability_warnings(root, "someoneelse", True)
            self.assertTrue(any("passwd" in w for w in warnings))
            self.assertTrue(any("/home/someoneelse" in w for w in warnings))

    def test_autologin_mismatch_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._root(pathlib.Path(tmp))
            (root / "etc/lightdm/lightdm.conf.d/99-trueos-installed.conf").write_text(
                "[Seat:*]\nautologin-user=other\n", encoding="utf-8"
            )
            warnings = helper.usability_warnings(root, "minhanh", True)
            self.assertTrue(any("autologin" in w for w in warnings))

    def test_autologin_check_is_skipped_when_disabled(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self._root(pathlib.Path(tmp))
            (root / "etc/lightdm/lightdm.conf.d/99-trueos-installed.conf").unlink()
            self.assertEqual(helper.usability_warnings(root, "minhanh", False), [])

    def test_display_name_and_password(self):
        self.assertEqual(helper.validate_display_name("  Nguyễn   An  "), "Nguyễn An")
        with self.assertRaises(ValueError):
            helper.validate_display_name("Nguyễn: An")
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

    It also pins the real kernel release: the live media file is named
    vmlinuz-6.6, but the target modules live under the full upstream release
    (for example 6.6.84-amd64-desktop-hwe). Using the short series name makes
    update-initramfs fail or emit an initramfs with no matching modules.
    """

    def test_install_copies_squashfs_and_reports_success(self):
        release = "6.6.84-amd64-desktop-hwe"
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
            (target / "lib/modules" / release).mkdir(parents=True)
            (target / "boot").mkdir(parents=True)
            (target / "boot" / f"config-{release}").write_bytes(b"CONFIG_RD_GZIP=y\n")
            (target / "boot" / f"vmlinuz-{release}").write_bytes(b"already-installed-kernel")
            stock_release = "6.12.20-amd64-desktop-rolling"
            for name in (f"vmlinuz-{stock_release}", f"initrd.img-{stock_release}", f"config-{stock_release}", f"System.map-{stock_release}"):
                (target / "boot" / name).write_bytes(b"stock-deepin")
            (target / "etc/grub.d").mkdir(parents=True)
            for obsolete in ("08_fallback_counting", "25_bli", "99_deepin-boot-kit"):
                script = target / "etc/grub.d" / obsolete
                script.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
                script.chmod(0o755)
            (target / "etc/passwd").write_text(
                "root:x:0:0:root:/root:/bin/bash\n"
                "trueos-live:x:1000:1000::/home/trueos-live:/bin/bash\n"
                "minhanh:x:1000:1000::/home/minhanh:/bin/bash\n",
                encoding="utf-8",
            )
            (target / "home/minhanh").mkdir(parents=True, exist_ok=True)
            (target / "etc/systemd/system/multi-user.target.wants").mkdir(parents=True, exist_ok=True)
            (target / "etc/systemd/system/multi-user.target.wants/trueos-store.service").write_text(
                "[Unit]\nDescription=TrueOS Store\n", encoding="utf-8"
            )
            # The final readiness gate requires these, exactly like a real
            # grub-install/update-initramfs run would leave them behind.
            (target / "etc/os-release").write_text("ID=trueos\nNAME=TrueOS\n", encoding="utf-8")
            (target / "boot/efi/EFI/TrueOS").mkdir(parents=True, exist_ok=True)
            (target / "boot/efi/EFI/TrueOS/grubx64.efi").write_bytes(b"efi-loader")
            (target / "usr/share/xsessions").mkdir(parents=True)
            (target / "usr/share/xsessions/dde-x11.desktop").write_text("[Desktop Entry]\nName=deepin\n", encoding="utf-8")

            commands: list[list[str]] = []

            def record(argv, **kwargs):
                # Regression: run_checked() only accepts timeout. Passing
                # check=False raised TypeError, then rmtree on the still-mounted
                # SquashFS surfaced as Errno 30 and aborted a completed rsync.
                self.assertNotIn("check", kwargs, "run_checked() does not accept check=")
                commands.append(list(argv))
                return ""

            def fake_chroot(root, argv, *, timeout=120, input_text=None, check=True):
                commands.append(["chroot", *argv])
                if argv and argv[0] == "update-initramfs":
                    (root / "boot" / f"initrd.img-{argv[-1]}").write_bytes(b"generated-initrd")
                elif argv and argv[0] == "grub-mkconfig":
                    cfg = root / "boot/grub/grub.cfg"
                    cfg.parent.mkdir(parents=True, exist_ok=True)
                    cfg.write_text(
                        "menuentry 'TrueOS GNU/Linux' {\n"
                        f"\tlinux /boot/vmlinuz-{release} root=UUID=test ro quiet splash\n"
                        f"\tinitrd /boot/initrd.img-{release}\n"
                        "}\n",
                        encoding="utf-8",
                    )
                elif argv and argv[0] == "userdel" and argv[-1] == "trueos-live":
                    passwd = root / "etc/passwd"
                    kept = [line for line in passwd.read_text(encoding="utf-8").splitlines() if not line.startswith("trueos-live:")]
                    passwd.write_text("\n".join(kept) + "\n", encoding="utf-8")
                return ""

            def fake_rsync(argv, send, **kwargs):
                # The copy stage streams percentages so the UI can show real
                # progress and keep its idle timeout satisfied.
                commands.append(list(argv))
                send({"event": "progress", "stage": "copy", "percent": 42, "message": "copy 42%"})

            disks = [{"path": "/dev/sdz", "name": "sdz", "size": 32 * 1024**3, "model": "FakeDisk", "type": "disk"}]
            events: list[dict] = []

            with mock.patch.object(helper, "installer_mode", return_value=True), \
                    mock.patch.object(helper, "disk_rows", side_effect=lambda: list(disks)), \
                    mock.patch.object(helper, "disk_partitions", return_value={"1": "/dev/sdz1", "2": "/dev/sdz2", "3": "/dev/sdz3"}), \
                    mock.patch.object(helper, "preflight", return_value={"media": str(media), "kernel": str(kernel), "initrd": str(media / "live/initrd-6.6"), "tools": True, "release": release}), \
                    mock.patch.object(helper, "TARGET_ROOT", target), \
                    mock.patch.object(helper, "run_checked", side_effect=record), \
                    mock.patch.object(helper, "run_command", side_effect=record), \
                    mock.patch.object(helper, "run_rsync_with_progress", side_effect=fake_rsync), \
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
            self.assertEqual(
                result["verified"],
                ["os-release", "initramfs", "grub.cfg", "fstab", "efi-loader"],
            )
            self.assertEqual(result["warnings"], [])
            marker = target / "etc/trueos-install-complete"
            self.assertTrue(marker.is_file(), "success must leave a completion marker")
            marker_text = marker.read_text(encoding="utf-8")
            self.assertIn("device=/dev/sdz", marker_text)
            self.assertIn(f"release={release}", marker_text)
            self.assertIn("user=minhanh", marker_text)

            mounts = [c for c in commands if c and c[0] == "mount"]
            self.assertTrue(any("filesystem.squashfs" in " ".join(m) for m in mounts))
            rsync = [c for c in commands if c and c[0] == "rsync"]
            self.assertEqual(len(rsync), 1)
            self.assertIn("--numeric-ids", rsync[0])
            self.assertIn("--info=progress2", rsync[0])
            self.assertTrue(
                any(e.get("stage") == "copy" and e.get("percent") == 42 for e in events),
                "progress events from the copy stage must reach the UI",
            )
            self.assertTrue((target / "etc/hostname").read_text(encoding="utf-8").strip() == "trueos-lab")
            fstab = (target / "etc/fstab").read_text(encoding="utf-8")
            self.assertIn("LABEL=TRUEOS_ROOT", fstab)
            self.assertIn("LABEL=TRUEOS_EFI", fstab)
            self.assertTrue(any(e.get("stage") == "complete" for e in events))
            initramfs_calls = [c for c in commands if len(c) > 2 and c[0] == "chroot" and c[1] == "update-initramfs"]
            self.assertEqual(len(initramfs_calls), 1)
            self.assertEqual(initramfs_calls[0][-1], release)
            self.assertTrue((target / "boot" / f"vmlinuz-{release}").is_file())
            self.assertTrue((target / "boot" / f"initrd.img-{release}").is_file())
            self.assertFalse((target / "boot" / "vmlinuz-6.6").exists())
            self.assertTrue(any(c == ["chroot", "userdel", "-r", "trueos-live"] for c in commands))
            lightdm = (target / "etc/lightdm/lightdm.conf.d/99-trueos-installed.conf").read_text(encoding="utf-8")
            self.assertIn("user-session=dde-x11", lightdm)
            self.assertIn("autologin-user=minhanh", lightdm)
            self.assertIn("autologin-session=dde-x11", lightdm)
            self.assertNotIn("user-session=deepin", lightdm)
            self.assertNotIn("trueos-live:", (target / "etc/passwd").read_text(encoding="utf-8"))
            for obsolete in ("08_fallback_counting", "25_bli", "99_deepin-boot-kit"):
                self.assertFalse((target / "etc/grub.d" / obsolete).exists())
            grub_defaults = (target / "etc/default/grub").read_text(encoding="utf-8")
            self.assertIn('GRUB_DISTRIBUTOR="TrueOS"', grub_defaults)
            self.assertIn('GRUB_DISABLE_OS_PROBER=true', grub_defaults)
            disabled = target / "boot/stock-kernels-disabled"
            for name in (f"vmlinuz-{stock_release}", f"initrd.img-{stock_release}", f"config-{stock_release}", f"System.map-{stock_release}"):
                self.assertFalse((target / "boot" / name).exists(), name)
                self.assertTrue((disabled / name).is_file(), name)
            grub_cfg = (target / "boot/grub/grub.cfg").read_text(encoding="utf-8")
            self.assertIn(f"/boot/vmlinuz-{release}", grub_cfg)
            self.assertNotIn(stock_release, grub_cfg)
            grub_commands = [c for c in commands if len(c) > 2 and c[0] == "chroot" and c[1] == "grub-install"]
            self.assertTrue(any("x86_64-efi" in " ".join(c) for c in grub_commands))
            self.assertTrue(any("i386-pc" in " ".join(c) for c in grub_commands))
            self.assertTrue(any(c[:2] == ["chroot", "grub-mkconfig"] for c in commands))
            unmounts = [c for c in commands if c and c[0] == "umount"]
            self.assertTrue(any(str(target) in c for c in unmounts), "target root was never unmounted")
            self.assertTrue(any("trueos-installer-source-" in " ".join(c) for c in unmounts), "source SquashFS was never unmounted")
            # Happy-path plain unmount must succeed; no lazy/forced fallback needed.
            self.assertFalse(any("-Rlf" in c for c in unmounts))

    def test_install_refuses_kernel_without_matching_modules(self):
        release = "6.6.84-amd64-desktop-hwe"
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
            # Only the short series directory exists: not a usable module tree.
            (target / "lib/modules/6.6").mkdir(parents=True)
            commands: list[list[str]] = []

            def record(argv, **kwargs):
                self.assertNotIn("check", kwargs, "run_checked() does not accept check=")
                commands.append(list(argv))
                return ""

            def fake_chroot(root, argv, *, timeout=120, input_text=None, check=True):
                commands.append(["chroot", *argv])
                return ""

            disks = [{"path": "/dev/sdz", "name": "sdz", "size": 32 * 1024**3, "model": "FakeDisk", "type": "disk"}]
            with mock.patch.object(helper, "installer_mode", return_value=True), \
                    mock.patch.object(helper, "disk_rows", side_effect=lambda: list(disks)), \
                    mock.patch.object(helper, "disk_partitions", return_value={"1": "/dev/sdz1", "2": "/dev/sdz2", "3": "/dev/sdz3"}), \
                    mock.patch.object(helper, "preflight", return_value={"media": str(media), "kernel": str(kernel), "initrd": str(media / "live/initrd-6.6"), "tools": True, "release": release}), \
                    mock.patch.object(helper, "TARGET_ROOT", target), \
                    mock.patch.object(helper, "run_checked", side_effect=record), \
                    mock.patch.object(helper, "run_command", side_effect=record), \
                    mock.patch.object(helper, "run_rsync_with_progress", side_effect=lambda argv, send, **kw: commands.append(list(argv))), \
                    mock.patch.object(helper, "chroot_run", side_effect=fake_chroot), \
                    mock.patch.object(helper.time, "sleep"):
                with self.assertRaisesRegex(RuntimeError, release):
                    helper.install_target({
                        "device": "/dev/sdz",
                        "display_name": "Nguyễn An",
                        "username": "minhanh",
                        "password": "TrueOS-HocSinh!2026",
                        "password_confirmation": "TrueOS-HocSinh!2026",
                        "admin": True,
                        "autologin": True,
                        "confirmation": "ERASE /dev/sdz",
                        "hostname": "trueos-lab",
                    }, lambda event: None)
            self.assertFalse(any("update-initramfs" in c for c in commands))


class HelperCallSignatureTests(unittest.TestCase):
    """Static guard against the 'unexpected keyword argument' bug family.

    A real install already failed twice from calling a local helper with a
    keyword it did not declare: run_checked(..., check=False) masked by rmtree
    as Errno 30, then chroot_run(..., check=False) at the accounts stage after
    initramfs had succeeded. Mocked functions accept **kwargs and hide this,
    so inspect the real AST of every call to a helper defined in this module.
    """

    def test_internal_calls_only_pass_declared_keywords(self):
        tree = ast.parse(pathlib.Path(helper.__file__).read_text(encoding="utf-8"))
        signatures: dict[str, tuple[set[str], bool]] = {}
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                args = node.args
                declared = {a.arg for a in [*args.posonlyargs, *args.args, *args.kwonlyargs]}
                accepts_any = args.kwarg is not None or args.vararg is not None
                signatures[node.name] = (declared, accepts_any)
        checked = 0
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
                continue
            name = node.func.id
            if name not in signatures:
                continue
            declared, accepts_any = signatures[name]
            for keyword in node.keywords:
                if keyword.arg is None or accepts_any:
                    continue
                checked += 1
                with self.subTest(function=name, keyword=keyword.arg, line=node.lineno):
                    self.assertIn(keyword.arg, declared, f"{name}() does not accept {keyword.arg}=")
        self.assertGreater(checked, 20, "AST signature guard did not inspect enough call sites")

    def test_chroot_run_accepts_optional_check(self):
        import inspect
        parameter = inspect.signature(helper.chroot_run).parameters.get("check")
        self.assertIsNotNone(parameter)
        self.assertIs(parameter.default, True)



class KeepDataHelperTests(unittest.TestCase):
    """Pure decisions behind the keep-data reinstall (#10)."""

    def test_copy_excludes_add_home_only_when_keeping(self):
        plain = helper.copy_excludes(False)
        self.assertEqual(plain, list(helper.COPY_EXCLUDES))
        self.assertNotIn("--exclude=/home/", plain)

        keeping = helper.copy_excludes(True)
        self.assertEqual(keeping.count("--exclude=/home/"), 1)
        self.assertEqual(keeping[: len(helper.COPY_EXCLUDES)], list(helper.COPY_EXCLUDES))

    def test_keep_data_problem_explains_why_it_cannot(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = pathlib.Path(tmpdir)
            message = helper.keep_data_problem(root)
            self.assertIsNotNone(message)
            self.assertIn("TrueOS", message)

            (root / "etc").mkdir()
            (root / "etc/os-release").write_text("ID=trueos\nNAME=TrueOS\n", encoding="utf-8")
            message = helper.keep_data_problem(root)
            self.assertIsNotNone(message)
            self.assertIn("/home", message)

            (root / "home/minhanh").mkdir(parents=True)
            self.assertIsNone(helper.keep_data_problem(root))

    def test_keep_data_requires_the_reinstall_confirmation(self):
        disks = [{"path": "/dev/sdz", "name": "sdz", "size": 32 * 1024**3, "model": "FakeDisk", "type": "disk"}]
        with mock.patch.object(helper, "installer_mode", return_value=True), \
                mock.patch.object(helper, "disk_rows", side_effect=lambda: list(disks)):
            with self.assertRaisesRegex(ValueError, "REINSTALL /dev/sdz"):
                helper.install_target({
                    "device": "/dev/sdz",
                    "display_name": "Nguyễn An",
                    "username": "minhanh",
                    "password": "TrueOS-HocSinh!2026",
                    "password_confirmation": "TrueOS-HocSinh!2026",
                    "keep_data": True,
                    "confirmation": "ERASE /dev/sdz",
                }, lambda event: None)


if __name__ == "__main__":
    unittest.main()


class KeepDataFlowTests(unittest.TestCase):
    """A keep-data reinstall must not repartition or reformat the root."""

    def test_keep_data_skips_zap_and_root_format(self):
        release = "6.6.84-amd64-desktop-hwe"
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
            (target / "lib/modules" / release).mkdir(parents=True)
            (target / "boot").mkdir(parents=True)
            (target / "boot" / f"config-{release}").write_bytes(b"cfg")
            (target / "etc").mkdir(exist_ok=True)
            (target / "etc/os-release").write_text("ID=trueos\nNAME=TrueOS\n", encoding="utf-8")
            (target / "etc/grub.d").mkdir(parents=True)
            (target / "etc/passwd").write_text(
                "root:x:0:0:root:/root:/bin/bash\n"
                "trueos-live:x:1000:1000::/home/trueos-live:/bin/bash\n",
                encoding="utf-8",
            )
            (target / "home/minhanh").mkdir(parents=True)
            (target / "home/minhanh/baitap.txt").write_text("bai tap cua hoc sinh", encoding="utf-8")
            (target / "etc/systemd/system/multi-user.target.wants").mkdir(parents=True)
            (target / "usr/share/xsessions").mkdir(parents=True)
            (target / "usr/share/xsessions/dde-x11.desktop").write_text("[Desktop Entry]\n", encoding="utf-8")
            (target / "boot/efi/EFI/TrueOS").mkdir(parents=True)
            (target / "boot/efi/EFI/TrueOS/grubx64.efi").write_bytes(b"efi")

            commands: list[list[str]] = []

            def record(argv, **kwargs):
                commands.append(list(argv))
                return ""

            def fake_chroot(root, argv, *, timeout=120, input_text=None, check=True):
                commands.append(["chroot", *argv])
                if argv and argv[0] == "update-initramfs":
                    (root / "boot" / f"initrd.img-{argv[-1]}").write_bytes(b"initrd")
                elif argv and argv[0] == "grub-mkconfig":
                    cfg = root / "boot/grub/grub.cfg"
                    cfg.parent.mkdir(parents=True, exist_ok=True)
                    cfg.write_text(
                        "menuentry 'TrueOS GNU/Linux' {\n"
                        f"\tlinux /boot/vmlinuz-{release} root=UUID=test ro quiet splash\n"
                        f"\tinitrd /boot/initrd.img-{release}\n"
                        "}\n",
                        encoding="utf-8",
                    )
                elif argv and argv[0] == "userdel" and argv[-1] == "trueos-live":
                    passwd = root / "etc/passwd"
                    kept = [
                        line
                        for line in passwd.read_text(encoding="utf-8").splitlines()
                        if not line.startswith("trueos-live:")
                    ]
                    passwd.write_text("\n".join(kept) + "\n", encoding="utf-8")
                return ""

            def fake_rsync(argv, send, **kwargs):
                commands.append(list(argv))

            disks = [{"path": "/dev/sdz", "name": "sdz", "size": 32 * 1024**3, "model": "FakeDisk", "type": "disk"}]
            events: list[dict] = []

            with mock.patch.object(helper, "installer_mode", return_value=True), \
                    mock.patch.object(helper, "disk_rows", side_effect=lambda: list(disks)), \
                    mock.patch.object(helper, "disk_partitions", return_value={"1": "/dev/sdz1", "2": "/dev/sdz2", "3": "/dev/sdz3"}), \
                    mock.patch.object(helper, "preflight", return_value={"media": str(media), "kernel": str(kernel), "initrd": str(media / "live/initrd-6.6"), "tools": True, "release": release}), \
                    mock.patch.object(helper, "TARGET_ROOT", target), \
                    mock.patch.object(helper, "run_checked", side_effect=record), \
                    mock.patch.object(helper, "run_command", side_effect=record), \
                    mock.patch.object(helper, "run_rsync_with_progress", side_effect=fake_rsync), \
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
                    "keep_data": True,
                    "confirmation": "REINSTALL /dev/sdz",
                    "hostname": "trueos-lab",
                }, events.append)

            self.assertTrue(result["ok"], result)

            joined = [" ".join(c) for c in commands]
            self.assertFalse([c for c in joined if c.startswith("sgdisk")], "keep-data must not repartition")
            self.assertFalse([c for c in joined if c.startswith("mkfs.ext4")], "keep-data must not reformat the root")
            self.assertTrue([c for c in joined if c.startswith("mkfs.vfat")], "the ESP is rebuilt")

            rsync = [c for c in commands if c and c[0] == "rsync"]
            self.assertEqual(len(rsync), 1)
            self.assertIn("--exclude=/home/", rsync[0], "/home must be protected from --delete")
            self.assertTrue(result["ok"] and (target / "etc/trueos-install-complete").is_file())
            self.assertEqual((target / "home/minhanh/baitap.txt").read_text(encoding="utf-8"), "bai tap cua hoc sinh")


if __name__ == "__main__":
    unittest.main()


class RsyncFailureReportingTests(unittest.TestCase):
    """A failed copy must say why, not just echo the argv."""

    def _run_with_output(self, payload: bytes, code: int):
        class FakeStdout:
            def __init__(self, data):
                self.data = data
                self.closed = False

            def read1(self, _n):
                chunk, self.data = self.data, b""
                return chunk

            def close(self):
                self.closed = True

        class FakeProc:
            def __init__(self, data, rc):
                self.stdout = FakeStdout(data)
                self.rc = rc

            def wait(self):
                return self.rc

            def poll(self):
                return self.rc

            def kill(self):
                pass

        with mock.patch.object(helper.subprocess, "Popen", return_value=FakeProc(payload, code)):
            helper.run_rsync_with_progress(["rsync", "a", "b"], lambda event: None)

    def test_failure_reports_the_rsync_message(self):
        payload = (
            b"      1,234  45%  1.2MB/s\r"
            b"rsync: [receiver] mkstemp \"/mnt/x/.y.Z\" failed: Permission denied (13)\r"
            b"rsync error: some files/attrs were not transferred (see previous errors) (code 23)\r"
        )
        with self.assertRaises(RuntimeError) as ctx:
            self._run_with_output(payload, 23)
        message = str(ctx.exception)
        self.assertIn("Permission denied", message)
        self.assertIn("23", message)
        self.assertNotIn("['rsync'", message, "the argv alone is not an explanation")

    def test_success_still_returns_quietly(self):
        self._run_with_output(b"  1,234  100%  1.2MB/s\r\n", 0)


if __name__ == "__main__":
    unittest.main()

class MountReadOnlyTests(unittest.TestCase):
    """Diagnose the keep-data copy failure: a dirty ext4 mounts read-only."""

    def _check(self, mounts_text: str, target: str) -> bool:
        with tempfile.TemporaryDirectory() as tmpdir:
            fake = pathlib.Path(tmpdir) / "mounts"
            fake.write_text(mounts_text, encoding="utf-8")

            def fake_path(value):
                return fake if str(value) == "/proc/self/mounts" else pathlib.Path(value)

            with mock.patch.object(helper, "Path", fake_path):
                # POSIX paths keep their forward slashes on Windows too, which is
                # what /proc/self/mounts contains on the target system.
                return helper.mount_is_read_only(pathlib.PurePosixPath(target))

    def test_read_only_mount_is_detected(self):
        text = (
            "/dev/vda3 /mnt/trueos-target ext4 ro,relatime 0 0\n"
            "/dev/vda2 /boot/efi vfat rw,relatime 0 0\n"
        )
        self.assertTrue(self._check(text, "/mnt/trueos-target"))

    def test_writable_mount_is_not_flagged(self):
        text = "/dev/vda3 /mnt/trueos-target ext4 rw,relatime,errors=remount-ro 0 0\n"
        self.assertFalse(self._check(text, "/mnt/trueos-target"))

    def test_other_mount_points_do_not_confuse_it(self):
        text = "/dev/vda3 /mnt/other ext4 ro,relatime 0 0\n"
        self.assertFalse(self._check(text, "/mnt/trueos-target"))

class KeepDataFlagsTests(unittest.TestCase):
    """Fix for the real failure: rsync could not delete a non-empty directory."""

    def test_force_is_added_only_for_keep_data(self):
        self.assertEqual(helper.keep_data_flags(True), ["-x", "--force"])
        self.assertEqual(helper.keep_data_flags(False), [])

    def test_flow_passes_force_and_home_exclude_together(self):
        source = (ROOT / "trueos_installer_helper.py").read_text(encoding="utf-8")
        self.assertIn("copy_excludes(keep_data) + keep_data_flags(keep_data)", source)

class SmartHealthTests(unittest.TestCase):
    """Idea #24: warn (never block) when the target disk is dying."""

    PASSED = (
        "smartctl 7.4 2023-08-01 r5530 [x86_64-linux] (local build)\n"
        "SMART overall-health self-assessment test result: PASSED\n"
        "ID# ATTRIBUTE_NAME          FLAG     VALUE WORST THRESH TYPE      UPDATED  WHEN_FAILED RAW_VALUE\n"
        "  5 Reallocated_Sector_Ct   0x0033   100   100   010    Pre-fail  Always       -       0\n"
        "197 Current_Pending_Sector  0x0012   100   100   000    Old_age   Always       -       0\n"
        "198 Offline_Uncorrectable   0x0010   100   100   000    Old_age   Offline      -       0\n"
    )

    def test_passed_disk_reads_as_ok(self):
        verdict = helper.parse_smart_output(self.PASSED)
        self.assertEqual(verdict["health"], "passed")
        self.assertEqual(verdict["reallocated"], 0)
        level, message = helper.smart_health_message(verdict)
        self.assertEqual(level, "ok")
        self.assertIn("tốt", message)

    def test_failed_disk_warns_about_replacement(self):
        verdict = helper.parse_smart_output("SMART overall-health self-assessment test result: FAILED!\n")
        level, message = helper.smart_health_message(verdict)
        self.assertEqual(level, "warn")
        self.assertIn("thay", message)

    def test_reallocated_sectors_are_reported(self):
        text = self.PASSED.replace("Always       -       0", "Always       -       12", 1)
        verdict = helper.parse_smart_output(text)
        self.assertEqual(verdict["reallocated"], 12)
        level, message = helper.smart_health_message(verdict)
        self.assertEqual(level, "warn")
        self.assertIn("12", message)

    def test_pending_sectors_outrank_reallocated(self):
        text = (
            "  5 Reallocated_Sector_Ct   0x0033   100   100   010    Pre-fail  Always       -       3\n"
            "197 Current_Pending_Sector  0x0012   100   100   000    Old_age   Always       -       8\n"
        )
        verdict = helper.parse_smart_output(text)
        level, message = helper.smart_health_message(verdict)
        self.assertEqual(level, "warn")
        self.assertIn("8", message)
        self.assertIn("không sửa được", message)

    def test_unknown_output_never_raises(self):
        verdict = helper.parse_smart_output("smartctl: command not understood\n")
        self.assertEqual(verdict["health"], "unknown")
        level, _ = helper.smart_health_message(verdict)
        self.assertEqual(level, "unknown")

    def test_missing_tool_is_reported_not_fatal(self):
        with mock.patch.object(helper, "command_path", return_value=None):
            verdict = helper.smart_check("/dev/sdz")
        self.assertFalse(verdict["available"])
        self.assertIn("smartctl", verdict["reason"])
        level, message = helper.smart_health_message(verdict)
        self.assertEqual(level, "unknown")
        self.assertIn("không kiểm tra được", message)

    def test_smart_command_rejects_unknown_disks(self):
        with mock.patch.object(helper, "disk_rows", return_value=[]):
            with self.assertRaisesRegex(ValueError, "không hợp lệ"):
                helper.handle({"command": "smart", "device": "/dev/nope"}, lambda _e: None)

    def test_smart_command_returns_level_and_message(self):
        disks = [{"path": "/dev/sdz", "name": "sdz", "size": 32 * 1024**3, "model": "FakeDisk", "type": "disk"}]
        with mock.patch.object(helper, "disk_rows", return_value=disks), \
                mock.patch.object(helper, "smart_check", return_value={"available": True, "health": "passed",
                                                                       "reallocated": 0, "pending": 0, "uncorrectable": 0}):
            result = helper.handle({"command": "smart", "device": "/dev/sdz"}, lambda _e: None)
        self.assertTrue(result["ok"])
        self.assertEqual(result["level"], "ok")
        self.assertIn("tốt", result["message"])

class ResetUserDataTests(unittest.TestCase):
    """Idea #32: wipe the students' files but keep the system and its apps."""

    def _tree(self, tmp: pathlib.Path) -> pathlib.Path:
        home = tmp / "home"
        (home / "minhanh" / "Documents").mkdir(parents=True)
        (home / "minhanh" / "Documents" / "baitap.txt").write_text("bai tap", encoding="utf-8")
        (home / "minhanh" / ".config").mkdir()
        (home / "minhanh" / ".config" / "app.conf").write_text("x", encoding="utf-8")
        (home / "hocsinh2").mkdir()
        (home / "hocsinh2" / "note.txt").write_text("ghi chu", encoding="utf-8")
        return home

    def test_wipes_files_but_keeps_home_directories(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = pathlib.Path(tmpdir)
            home = self._tree(tmp)
            summary = helper.reset_home_contents(tmp)
            self.assertEqual(summary["users"], 2)
            self.assertGreaterEqual(summary["entries"], 3)
            self.assertTrue((home / "minhanh").is_dir(), "home directory must survive")
            self.assertTrue((home / "hocsinh2").is_dir())
            self.assertEqual(list((home / "minhanh").iterdir()), [])
            self.assertEqual(list((home / "hocsinh2").iterdir()), [])

    def test_missing_home_is_explained(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with self.assertRaisesRegex(ValueError, "không có /home"):
                helper.reset_home_contents(pathlib.Path(tmpdir))

    def test_reset_needs_its_own_confirmation(self):
        disks = [{"path": "/dev/sdz", "name": "sdz", "size": 32 * 1024**3, "model": "FakeDisk", "type": "disk"}]
        with mock.patch.object(helper, "installer_mode", return_value=True), \
                mock.patch.object(helper, "disk_rows", side_effect=lambda: list(disks)):
            with self.assertRaisesRegex(ValueError, "RESET /dev/sdz"):
                helper.install_target({
                    "device": "/dev/sdz",
                    "display_name": "Nguyễn An",
                    "username": "minhanh",
                    "password": "TrueOS-HocSinh!2026",
                    "password_confirmation": "TrueOS-HocSinh!2026",
                    "reset_data": True,
                    "confirmation": "ERASE /dev/sdz",
                }, lambda _e: None)

    def test_keep_data_and_reset_are_mutually_exclusive(self):
        disks = [{"path": "/dev/sdz", "name": "sdz", "size": 32 * 1024**3, "model": "FakeDisk", "type": "disk"}]
        with mock.patch.object(helper, "installer_mode", return_value=True), \
                mock.patch.object(helper, "disk_rows", side_effect=lambda: list(disks)):
            with self.assertRaisesRegex(ValueError, "một trong hai"):
                helper.install_target({
                    "device": "/dev/sdz",
                    "display_name": "Nguyễn An",
                    "username": "minhanh",
                    "password": "TrueOS-HocSinh!2026",
                    "password_confirmation": "TrueOS-HocSinh!2026",
                    "keep_data": True,
                    "reset_data": True,
                    "confirmation": "REINSTALL /dev/sdz",
                }, lambda _e: None)

    def test_reset_flow_touches_no_partitions_and_keeps_the_system(self):
        release = "6.6.84-amd64-desktop-hwe"
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = pathlib.Path(tmpdir)
            target = tmp / "target"
            (target / "etc").mkdir(parents=True)
            (target / "etc/os-release").write_text("ID=trueos\nNAME=TrueOS\n", encoding="utf-8")
            home = self._tree(target)
            commands: list[list[str]] = []

            def record(argv, **kwargs):
                commands.append(list(argv))
                return ""

            disks = [{"path": "/dev/sdz", "name": "sdz", "size": 32 * 1024**3, "model": "FakeDisk", "type": "disk"}]
            events: list[dict] = []
            with mock.patch.object(helper, "installer_mode", return_value=True), \
                    mock.patch.object(helper, "disk_rows", side_effect=lambda: list(disks)), \
                    mock.patch.object(helper, "disk_partitions", return_value={"1": "/dev/sdz1", "2": "/dev/sdz2", "3": "/dev/sdz3"}), \
                    mock.patch.object(helper, "preflight", return_value={"media": str(tmp), "kernel": "", "initrd": "", "tools": True, "release": release}), \
                    mock.patch.object(helper, "TARGET_ROOT", target), \
                    mock.patch.object(helper, "run_checked", side_effect=record), \
                    mock.patch.object(helper, "run_command", side_effect=record), \
                    mock.patch.object(helper, "mount_is_read_only", return_value=False), \
                    mock.patch.object(helper.time, "sleep"):
                result = helper.install_target({
                    "device": "/dev/sdz",
                    "display_name": "Nguyễn An",
                    "username": "minhanh",
                    "password": "TrueOS-HocSinh!2026",
                    "password_confirmation": "TrueOS-HocSinh!2026",
                    "reset_data": True,
                    "confirmation": "RESET /dev/sdz",
                }, events.append)

            self.assertTrue(result["ok"])
            self.assertEqual(result["mode"], "reset-data")
            self.assertEqual(result["users"], 2)
            joined = [" ".join(c) for c in commands]
            self.assertFalse([c for c in joined if c.startswith("sgdisk")], "reset must not repartition")
            self.assertFalse([c for c in joined if c.startswith("mkfs")], "reset must not format")
            self.assertFalse([c for c in joined if c.startswith("rsync")], "reset must not reinstall")
            self.assertEqual(list((home / "minhanh").iterdir()), [])
            self.assertTrue((target / "etc/os-release").is_file(), "the system stays")
            self.assertTrue(any(e.get("stage") == "cleanup" for e in events))

class ResetSkeletonTests(unittest.TestCase):
    """After wiping, the account gets its shell defaults back from /etc/skel."""

    def test_skel_is_restored_into_each_home(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = pathlib.Path(tmpdir)
            (root / "etc/skel/.config").mkdir(parents=True)
            (root / "etc/skel/.bashrc").write_text("# bashrc\n", encoding="utf-8")
            (root / "etc/skel/.config/user.conf").write_text("x", encoding="utf-8")
            home = root / "home/minhanh"
            home.mkdir(parents=True)
            (home / "Documents").mkdir()
            (home / "Documents/baitap.txt").write_text("bai tap", encoding="utf-8")

            helper.reset_home_contents(root)

            self.assertFalse((home / "Documents").exists(), "student files must be gone")
            self.assertTrue((home / ".bashrc").is_file(), "shell defaults must be restored")
            self.assertTrue((home / ".config/user.conf").is_file())

    def test_missing_skel_still_wipes(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = pathlib.Path(tmpdir)
            home = root / "home/minhanh"
            home.mkdir(parents=True)
            (home / "x.txt").write_text("x", encoding="utf-8")
            summary = helper.reset_home_contents(root)
            self.assertEqual(summary["users"], 1)
            self.assertEqual(list(home.iterdir()), [])