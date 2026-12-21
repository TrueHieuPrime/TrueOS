"""Tests for the debloat step (ideas #45/#46).

Debloating a remaster is easy to get wrong in both directions: a package name
that does not exist silently removes nothing, and a name that matters bricks the
desktop. The fixture is the real dpkg database extracted from the built image,
so these tests check the builder against reality instead of guesses — including
a dependency-closure check that the desktop shell never depends on a removed
package.
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
BUILDER = ROOT / "iso-builder" / "build_deepin_iso.sh"
FIXTURE = ROOT / "iso-builder" / "tests" / "fixtures" / "deepin-231-packages.tsv"

SOURCE = BUILDER.read_text(encoding="utf-8")


def _assignments() -> dict[str, str]:
    found: dict[str, str] = {}
    for line in SOURCE.splitlines():
        m = re.match(r'^([A-Z][A-Z0-9_]*)="([^"]*)"\s*$', line)
        if m:
            found[m.group(1)] = m.group(2)
    return found


def _list_from(var: str) -> list[str]:
    assignments = _assignments()
    if var not in assignments:
        raise AssertionError(f"không thấy {var} trong builder")
    out: list[str] = []
    for token in assignments[var].split():
        if token.startswith("$"):
            name = token[1:]
            if name not in assignments:
                raise AssertionError(f"{var} dùng biến chưa định nghĩa: {token}")
            out.extend(assignments[name].split())
        else:
            out.append(token)
    return out


def _fixture() -> tuple[dict[str, int], dict[str, set[str]]]:
    """name -> installed KB, name -> direct Depends/Pre-Depends (installed only)."""
    sizes: dict[str, int] = {}
    depends: dict[str, set[str]] = {}
    for line in FIXTURE.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        parts = line.split("\t")
        name = parts[0]
        sizes[name] = int(parts[1] or 0)
        deps = set(parts[2].split(",")) if len(parts) > 2 and parts[2] else set()
        depends[name] = deps
    return sizes, depends


class DebloatListTests(unittest.TestCase):
    def test_every_removed_package_really_exists(self):
        """A typo would make the step look successful while freeing nothing."""
        sizes, _ = _fixture()
        for name in _list_from("DEBLOAT_PKGS"):
            # Packages from the first wave are already gone from the fixture.
            if name in _list_from("DEBLOAT_APPS"):
                continue
            self.assertIn(name, sizes, f"{name} không có trong image Deepin 23.1")

    def test_first_wave_names_were_real_too(self):
        # The first wave removed these; they must NOT still be installed in the
        # fixture taken after that build.
        sizes, _ = _fixture()
        for name in _list_from("DEBLOAT_APPS"):
            self.assertNotIn(name, sizes, f"{name} lẽ ra đã bị gỡ ở đợt 1")

    def test_critical_packages_are_never_removed(self):
        remove = set(_list_from("DEBLOAT_PKGS"))
        critical = set(_list_from("DEBLOAT_CRITICAL"))
        self.assertEqual(remove & critical, set())

    def test_critical_packages_exist(self):
        sizes, _ = _fixture()
        for name in _list_from("DEBLOAT_CRITICAL"):
            self.assertIn(name, sizes, f"guard trỏ tới gói không tồn tại: {name}")

    def test_teaching_tools_are_kept(self):
        """Tools a teacher uses in class stay, even though they are Deepin apps."""
        remove = set(_list_from("DEBLOAT_PKGS"))
        for name in ("deepin-draw", "deepin-screen-recorder", "deepin-calculator",
                     "deepin-system-monitor", "deepin-image-viewer", "deepin-compressor",
                     "deepin-terminal", "deepin-editor"):
            self.assertNotIn(name, remove)

    def test_entertainment_and_junk_are_removed(self):
        remove = set(_list_from("DEBLOAT_PKGS"))
        for name in ("com.deepin.gomoku", "com.deepin.lianliankan", "deepin-music",
                     "deepin-movie", "deepin-installer", "sogou-ime-ng", "cpis-base",
                     "deepin-app-store", "deepin-sync-daemon", "dde-introduction",
                     "dde-cooperation", "uos-ai", "deepin-reader", "pandoc",
                     "seetaface-models", "deepin-feedback", "deepin-upgrade-manager"):
            self.assertIn(name, remove)

    def test_second_wave_frees_more_than_a_gigabyte(self):
        sizes, _ = _fixture()
        freed_kb = sum(sizes.get(n, 0) for n in _list_from("DEBLOAT_PKGS"))
        self.assertGreater(freed_kb, 1000 * 1024, "đợt 2 nên tiết kiệm hơn 1 GB")

    def test_no_listed_package_is_duplicated(self):
        names = _list_from("DEBLOAT_PKGS")
        self.assertEqual(len(names), len(set(names)), "một gói bị liệt kê hai lần")


class DependencySafetyTests(unittest.TestCase):
    def test_no_critical_package_depends_on_a_removed_one(self):
        """Transitive: nothing the shell needs may depend on anything we remove."""
        sizes, depends = _fixture()
        remove = set(_list_from("DEBLOAT_PKGS"))
        seen: set[str] = set()
        stack = list(_list_from("DEBLOAT_CRITICAL"))
        while stack:
            pkg = stack.pop()
            if pkg in seen or pkg not in sizes:
                continue
            seen.add(pkg)
            stack.extend(depends[pkg] - seen)
        hit = sorted(seen & remove)
        self.assertEqual(hit, [], f"gói thiết yếu phụ thuộc gói bị gỡ: {hit}")

    def test_no_remaining_package_is_left_with_a_removed_dependency(self):
        sizes, depends = _fixture()
        remove = set(_list_from("DEBLOAT_PKGS"))
        broken = {}
        for pkg, deps in depends.items():
            if pkg in remove:
                continue
            missing = sorted(deps & remove)
            if missing:
                broken[pkg] = missing
        self.assertEqual(broken, {}, f"còn gói phụ thuộc gói bị gỡ: {broken}")


class DebloatSafetyTests(unittest.TestCase):
    def test_step_can_be_skipped(self):
        self.assertIn("TRUEOS_NO_DEBLOAT", SOURCE)
        self.assertIn('[ "$TRUEOS_NO_DEBLOAT" != "1" ]', SOURCE)

    def _block(self) -> str:
        return SOURCE.split("5.4 Debloat", 1)[1].split('else\n    echo "  debloat: bỏ qua', 1)[0]

    def test_build_fails_when_a_desktop_binary_disappears(self):
        block = self._block()
        self.assertIn("dừng build", block)
        self.assertIn("exit 1", block)
        self.assertIn("startdde", block)
        self.assertIn("deepin-terminal", block)

    def test_guard_checks_packages_not_only_binaries(self):
        block = self._block()
        self.assertIn("dpkg-query", block)
        self.assertIn("$DEBLOAT_CRITICAL", block)

    def test_guard_covers_the_shell(self):
        critical = set(_list_from("DEBLOAT_CRITICAL"))
        for name in ("dde-launchpad", "dde-control-center", "dde-session-shell",
                     "deepin-kwin-x11", "dde-file-manager", "dde-appearance"):
            self.assertIn(name, critical)

    def test_removal_has_a_dpkg_fallback(self):
        block = SOURCE.split("5.4 Debloat", 1)[1]
        self.assertIn("dpkg --purge --force-all", block)
        self.assertIn("dpkg -L", block, "phải có đường lui khi hook của lastore chặn dpkg")

    def test_progress_is_reported(self):
        block = SOURCE.split("5.4 Debloat", 1)[1]
        self.assertIn("MB ->", block)


if __name__ == "__main__":
    unittest.main()
