"""Regression checks for the TrueOS live-session account contract.

The Deepin live-config components create a default passwordless-sudo "user"
account and rewrite LightDM autologin unless the kernel command line selects a
username and disables root access. Those failures only show up after a real
boot, so these tests pin the boot-entry and account-creation invariants in the
ISO builder before a 14-minute remaster is started.
"""
import pathlib
import re
import unittest


ROOT = pathlib.Path(__file__).parents[2]
BUILDER = ROOT / "iso-builder" / "build_deepin_iso.sh"


class LiveBootContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = BUILDER.read_text(encoding="utf-8")

    def test_every_menu_kernel_line_selects_the_trueos_live_account(self):
        # GRUB "linux" lines and ISOLINUX "append" lines that boot the live
        # desktop/installer with the Vietnamese locale. The separate
        # deepinisocheck.sh integrity entry is not a desktop session.
        boot_lines = [
            line.strip()
            for line in self.script.splitlines()
            if "locales=vi_VN.UTF-8" in line
            and "deepinisocheck.sh" not in line
            and not line.lstrip().startswith("#")
        ]
        # 4 GRUB entries + 4 ISOLINUX entries.
        self.assertEqual(len(boot_lines), 8)
        for line in boot_lines:
            with self.subTest(line=line[:110]):
                self.assertIn("live-config.username=trueos-live", line)
                self.assertIn("live-config.noroot", line)

    def test_installer_entries_also_keep_live_account_policy(self):
        installer_lines = [
            line.strip()
            for line in self.script.splitlines()
            if "trueos.installer=1" in line
            and ("locales=vi_VN.UTF-8" in line)
            and not line.lstrip().startswith("#")
        ]
        self.assertGreaterEqual(len(installer_lines), 4)
        for line in installer_lines:
            with self.subTest(line=line[:110]):
                self.assertIn("live-config.username=trueos-live", line)
                self.assertIn("live-config.noroot", line)

    def test_trueos_live_is_a_regular_non_sudo_login_account(self):
        match = re.search(r"^\s*useradd[^\n]*\btrueos-live\b[^\n]*$", self.script, re.MULTILINE)
        self.assertIsNotNone(match, "trueos-live creation line not found")
        creation = match.group(0)
        self.assertNotIn("--system", creation, "LightDM needs trueos-live as a regular UID>=1000 account")
        self.assertIn("--user-group", creation)
        self.assertIn("--create-home", creation)

    def test_live_session_is_never_added_to_sudo(self):
        self.assertNotRegex(self.script, r"usermod[^\n]*\bsudo\b[^\n]*trueos-live")
        self.assertNotRegex(self.script, r"trueos-live[^\n]*NOPASSWD")

    def test_embedded_chroot_account_script_avoids_host_expanded_quoting(self):
        # The account bootstrap is a host-side single-quoted argument to
        # `/bin/sh -c`. Simple grep patterns in existing quotes are harmless,
        # but awk programs or tr ' ' quoting inside it get their quotes stripped
        # on the host, which then expands $1/$3 or makes dash report a syntax
        # error ("end of file unexpected"). Keep such logic out of the block.
        lines = self.script.splitlines()
        starts = [
            i for i, line in enumerate(lines)
            if 'chroot "$ROOTFS" env TRUEOS_TEACHER_PASSWORD=' in line
        ]
        self.assertEqual(len(starts), 1)
        i = starts[0] + 1
        embedded = []
        while i < len(lines) and lines[i].strip() != "'":
            embedded.append(lines[i])
            i += 1
        self.assertLess(i, len(lines), "unterminated embedded chroot script")
        self.assertGreater(len(embedded), 20)
        joined = "\n".join(embedded)
        self.assertNotIn("awk ", joined)
        self.assertNotIn("tr ' '", joined)
        self.assertIn("grep -qw sudo", joined)
        for number, line in enumerate(embedded, start=1):
            # Every dollar sign must be inside double quotes or escaped; guard
            # against raw positional parameters like awk's $1 leaking to host.
            with self.subTest(embedded_line=number):
                stripped = re.sub(r'"[^"]*"', '""', line)
                self.assertNotRegex(stripped, r"(?<!\\)\$[0-9@*#?]")


class InstallerToolchainBundleTests(unittest.TestCase):
    """The base Deepin image lacks sgdisk, grub-install and GRUB modules.

    The ISO builder must unpack matching Debian packages offline into the
    rootfs and fail the build if the resulting toolchain is incomplete.
    """

    @classmethod
    def setUpClass(cls):
        cls.script = BUILDER.read_text(encoding="utf-8")

    def test_offline_packages_are_downloaded_and_unpacked(self):
        self.assertRegex(
            self.script,
            r"apt-get download gdisk grub2-common grub-common grub-efi-amd64-bin grub-pc-bin",
        )
        self.assertIn('dpkg-deb -x "$_deb" "$INSTALLER_TOOLS_STAGE/rootfs"', self.script)
        self.assertIn('cp -a "$INSTALLER_TOOLS_STAGE/rootfs/usr/." "$ROOTFS/usr/"', self.script)
        # gdisk ships /sbin binaries while the rootfs is usr-merged.
        self.assertIn('install -m 0755 "$INSTALLER_TOOLS_STAGE/rootfs/sbin/$_gbin" "$ROOTFS/usr/sbin/$_gbin"', self.script)
        self.assertIn('[ -L "$ROOTFS/sbin" ]', self.script)

    def test_every_required_disk_tool_is_verified_in_the_bundle(self):
        for relpath in (
            "usr/sbin/grub-install",
            "usr/lib/grub/i386-pc/grub-bios-setup",
            "usr/sbin/grub-mkconfig",
            "usr/sbin/grub-probe",
            "usr/bin/grub-mkimage",
            "usr/sbin/sgdisk",
        ):
            with self.subTest(tool=relpath):
                self.assertIn(relpath, self.script)
        self.assertIn("usr/lib/grub/i386-pc", self.script)
        self.assertIn("usr/lib/grub/x86_64-efi", self.script)
        self.assertIn("normal.mod", self.script)
        self.assertIn("usr/lib/grub/i386-pc/boot.img", self.script)

    def test_toolchain_download_failure_fails_the_build(self):
        marker = "cannot download Debian packages for the offline installer toolchain"
        self.assertIn(marker, self.script)
        tail = self.script.split(marker, 1)[1]
        self.assertRegex(tail, re.compile(r"^\s*exit 1\b", re.MULTILINE), "missing download failure guard")


if __name__ == "__main__":
    unittest.main()
