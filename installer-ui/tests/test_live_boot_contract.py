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


if __name__ == "__main__":
    unittest.main()
