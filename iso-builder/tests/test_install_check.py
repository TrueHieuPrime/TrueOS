"""Contract tests for the install-completeness check (idea #7).

The helper writes /etc/trueos-install-complete only after the offline copy, the
boot-readiness gate and the usability checks passed. The image therefore gets a
small oneshot unit that warns when the marker is missing, so a half-installed
disk is not mistaken for a working machine.

These tests pin the parts that matter and cannot be exercised without a full
install: the live-media guard, the console/journal message, the systemd
condition, the enablement symlink, and that the embedded script is valid sh.
"""
import pathlib
import re
import shutil
import subprocess
import unittest

REPO = pathlib.Path(__file__).resolve().parents[2]
BUILDER = REPO / "iso-builder" / "build_deepin_iso.sh"
SOURCE = BUILDER.read_text(encoding="utf-8")


def embedded_script() -> str:
    match = re.search(
        r"cat > \"\$ROOTFS/usr/local/bin/trueos-install-check\" <<'EOF'\n(.*?)\nEOF\n",
        SOURCE,
        re.S,
    )
    if not match:
        raise AssertionError("trueos-install-check heredoc not found in the builder")
    return match.group(1)


def embedded_unit() -> str:
    match = re.search(
        r"cat > \"\$ROOTFS/etc/systemd/system/trueos-install-check\.service\" <<'EOF'\n(.*?)\nEOF\n",
        SOURCE,
        re.S,
    )
    if not match:
        raise AssertionError("trueos-install-check.service heredoc not found")
    return match.group(1)


def find_shell() -> str | None:
    """Windows runners often keep Git's shell off PATH for Python."""
    for candidate in ("sh", "bash"):
        found = shutil.which(candidate)
        if found:
            return found
    for path in (
        r"C:\Program Files\Git\bin\bash.exe",
        r"C:\Program Files\Git\usr\bin\sh.exe",
        "/bin/sh",
        "/bin/bash",
    ):
        if pathlib.Path(path).is_file():
            return path
    return None


class InstallCheckTests(unittest.TestCase):
    def test_script_skips_live_media(self):
        script = embedded_script()
        self.assertIn("[ -d /run/live ] && exit 0", script)

    def test_script_is_silent_when_the_marker_exists(self):
        script = embedded_script()
        self.assertIn("[ -e /etc/trueos-install-complete ] && exit 0", script)

    def test_script_warns_on_console_and_journal(self):
        script = embedded_script()
        self.assertIn("/dev/console", script)
        self.assertIn("logger -t trueos-install", script)
        self.assertIn("/var/lib/trueos/install-incomplete", script)

    def test_unit_only_runs_without_the_marker(self):
        unit = embedded_unit()
        self.assertIn("ConditionPathExists=!/etc/trueos-install-complete", unit)
        self.assertIn("Type=oneshot", unit)
        self.assertIn("Before=display-manager.service", unit)

    def test_unit_is_enabled_in_the_image(self):
        self.assertIn(
            'ln -sf /etc/systemd/system/trueos-install-check.service '
            '"$ROOTFS/etc/systemd/system/multi-user.target.wants/trueos-install-check.service"',
            SOURCE,
        )

    def test_embedded_script_is_valid_sh(self):
        shell = find_shell()
        if not shell:
            self.skipTest("no shell available")
        result = subprocess.run(
            [shell, "-n"], input=embedded_script(), text=True, capture_output=True
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_builder_still_passes_a_syntax_check(self):
        shell = find_shell()
        if not shell:
            self.skipTest("no shell available")
        result = subprocess.run([shell, "-n", str(BUILDER)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)




class SmartToolPackagingTests(unittest.TestCase):
    """The SMART warning needs smartmontools inside the live image."""

    def test_smartmontools_is_requested(self):
        source = (REPO / "iso-builder" / "build_deepin_iso.sh").read_text(encoding="utf-8")
        self.assertIn("desktop-file-utils smartmontools", source)
        # It must be installed conditionally, like the other study tools.
        self.assertIn("apt-cache show \"$pkg\"", source)

class BuildInfoPackagingTests(unittest.TestCase):
    """The image must carry its own build provenance."""

    def test_builder_writes_build_info(self):
        source = (REPO / "iso-builder" / "build_deepin_iso.sh").read_text(encoding="utf-8")
        self.assertIn("/etc/trueos-build-info", source)
        self.assertIn("build_commit=", source)
        self.assertIn("GITHUB_SHA", source)