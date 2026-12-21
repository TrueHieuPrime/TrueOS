"""Tests for the debloat step (idea #45).

Debloating a remaster is easy to get wrong in both directions: a package name
that does not exist silently removes nothing, and a name that matters bricks the
desktop. The fixture below is the real package list extracted from the built
image, so these tests check the builder against reality instead of guesses.
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
BUILDER = ROOT / "iso-builder" / "build_deepin_iso.sh"
FIXTURE = ROOT / "iso-builder" / "tests" / "fixtures" / "deepin-231-packages.tsv"

SOURCE = BUILDER.read_text(encoding="utf-8")


def _list_from(var: str) -> list[str]:
    for line in SOURCE.splitlines():
        if line.startswith(f"{var}="):
            raw = line.split("=", 1)[1].strip().strip('"')
            return raw.split()
    raise AssertionError(f"không thấy {var} trong builder")


def _fixture() -> dict[str, int]:
    packages: dict[str, int] = {}
    for line in FIXTURE.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        name, _, size = line.partition("\t")
        packages[name] = int(size or 0)
    return packages


class DebloatListTests(unittest.TestCase):
    def test_every_removed_package_really_exists(self):
        """A typo would make the step look successful while freeing nothing."""
        installed = _fixture()
        for name in _list_from("DEBLOAT_PKGS"):
            self.assertIn(name, installed, f"{name} không có trong image Deepin 23.1")

    def test_critical_packages_are_never_removed(self):
        remove = set(_list_from("DEBLOAT_PKGS"))
        critical = set(_list_from("DEBLOAT_CRITICAL"))
        self.assertEqual(remove & critical, set())

    def test_critical_packages_exist(self):
        installed = _fixture()
        for name in _list_from("DEBLOAT_CRITICAL"):
            self.assertIn(name, installed, f"guard trỏ tới gói không tồn tại: {name}")

    def test_teaching_tools_are_kept(self):
        """Media players, the recorder and the drawing app stay for lessons."""
        remove = set(_list_from("DEBLOAT_PKGS"))
        for name in ("deepin-music", "deepin-movie", "deepin-draw",
                     "deepin-screen-recorder", "deepin-calculator"):
            self.assertNotIn(name, remove)

    def test_small_gain_is_real(self):
        installed = _fixture()
        freed_kb = sum(installed.get(n, 0) for n in _list_from("DEBLOAT_PKGS"))
        self.assertGreater(freed_kb, 100 * 1024, "debloat nên tiết kiệm > 100 MB")


class DebloatSafetyTests(unittest.TestCase):
    def test_step_can_be_skipped(self):
        self.assertIn("TRUEOS_NO_DEBLOAT", SOURCE)
        self.assertIn('[ "$TRUEOS_NO_DEBLOAT" != "1" ]', SOURCE)

    def test_build_fails_when_a_desktop_binary_disappears(self):
        block = SOURCE.split("5.4 Debloat", 1)[1].split("else\n    echo \"  debloat: bỏ qua", 1)[0]
        self.assertIn("dừng build", block)
        self.assertIn("exit 1", block)
        self.assertIn("startdde", block)
        self.assertIn("deepin-terminal", block)

    def test_guard_checks_packages_not_only_binaries(self):
        block = SOURCE.split("5.4 Debloat", 1)[1].split("else\n    echo \"  debloat: bỏ qua", 1)[0]
        self.assertIn("dpkg-query", block)
        self.assertIn("$DEBLOAT_CRITICAL", block)

    def test_removal_has_a_dpkg_fallback(self):
        block = SOURCE.split("5.4 Debloat", 1)[1]
        self.assertIn("dpkg --purge --force-all", block)
        self.assertIn("dpkg -L", block, "phải có đường lui khi hook của lastore chặn dpkg")

    def test_progress_is_reported(self):
        block = SOURCE.split("5.4 Debloat", 1)[1]
        self.assertIn("MB ->", block)


if __name__ == "__main__":
    unittest.main()
