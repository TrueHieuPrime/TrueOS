"""Static contract tests for the 2026-12-20 UI design pass.

The visual audits (type scale, contrast, hit targets) were run with a headless
browser outside the repo. These tests pin the *source* facts those audits
depended on, so a later edit cannot silently reintroduce the problems:

  * the token file must define the type/space/focus scale,
  * the fixes that only worked through specificity must keep their selectors,
  * both themes must keep an AA-capable secondary ink,
  * the desktop must keep the enlarged window-control hit area and its own
    on-accent colour (white on #2ca7f8 is only 2.2:1),
  * reduced-motion handling must stay in place.
"""
import pathlib
import re
import unittest

REPO = pathlib.Path(__file__).resolve().parents[2]
TOKENS = REPO / "edu-store-web" / "public" / "styles" / "tokens.css"
STORE = REPO / "edu-store-web" / "public" / "styles" / "store.css"
PREVIEW = REPO / "desktop-winlike" / "desktop-shell" / "eduos_desktop_preview.html"
INSTALLER_CSS = REPO / "installer-ui" / "trueos-installer.css"
STORE_HTML = REPO / "edu-store-web" / "public" / "index.html"
STORE_JS = REPO / "edu-store-web" / "public" / "store.js"


def read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


TOKENS_SRC = read(TOKENS)
STORE_SRC = read(STORE)
PREVIEW_SRC = read(PREVIEW)
INSTALLER_SRC = read(INSTALLER_CSS)
STORE_HTML_SRC = read(STORE_HTML)
STORE_JS_SRC = read(STORE_JS)


class GradeFilterContractTests(unittest.TestCase):
    """Idea #22: filter the catalog by school grade."""

    def test_markup_has_the_filter_group(self):
        self.assertIn('id="gradeFilter"', STORE_HTML_SRC)
        self.assertIn('aria-label="Khối lớp"', STORE_HTML_SRC)

    def test_js_exposes_the_filter(self):
        for name in ("gradeFilterId", "renderGradeFilter", "setGradeFilter", "appMatchesGrade"):
            self.assertIn(name, STORE_JS_SRC)

    def test_grades_come_from_the_catalog(self):
        # The chips must never offer a grade the catalog does not contain.
        self.assertIn("function availableGrades", STORE_JS_SRC)
        self.assertIn("gradeList(app)", STORE_JS_SRC)

    def test_universal_apps_always_match(self):
        self.assertIn("grades.indexOf('Tất cả')", STORE_JS_SRC)

    def test_filter_is_applied_in_getFiltered(self):
        # getFiltered contains an anonymous callback, so bound the slice by size.
        block = STORE_JS_SRC.split("function getFiltered", 1)[1][:2000]
        self.assertIn("appMatchesGrade(app, grade)", block)

    def test_select_whole_grade_action_exists(self):
        """Idea #23: one click prepares every app meant for the chosen grade."""
        self.assertIn('id="selectGradeBtn"', STORE_HTML_SRC)
        self.assertIn("function selectAllForGrade", STORE_JS_SRC)
        self.assertIn("selectAllForGrade()", STORE_HTML_SRC)

    def test_action_is_disabled_until_a_grade_is_chosen(self):
        self.assertIn('id="selectGradeBtn" type="button" onclick="selectAllForGrade()" disabled', STORE_HTML_SRC)
        block = STORE_JS_SRC.split("function setGradeFilter", 1)[1][:800]
        self.assertIn("action.disabled = val === 'all'", block)


class AccessibilityContractTests(unittest.TestCase):
    """Idea #20: larger text and high contrast for classrooms with a projector."""

    def test_large_text_scale_is_defined(self):
        self.assertIn('body[data-text="large"]', TOKENS_SRC)
        block = TOKENS_SRC.split('body[data-text="large"]', 1)[1].split("}", 1)[0]
        for token in ("--fs-2xs", "--fs-sm", "--fs-md", "--fs-lg", "--fs-2xl"):
            self.assertIn(token, block)

    def test_high_contrast_overrides_are_defined_for_both_themes(self):
        self.assertIn('body[data-contrast="high"]', TOKENS_SRC)
        self.assertIn('body[data-contrast="high"][data-theme="light"]', TOKENS_SRC)

    def test_store_exposes_the_two_controls(self):
        for control in ('id="textSizeBtn"', 'id="contrastBtn"'):
            self.assertIn(control, STORE_HTML_SRC)
        self.assertIn("toggleTextSize", STORE_HTML_SRC)
        self.assertIn("toggleContrast", STORE_HTML_SRC)

    def test_choices_are_remembered(self):
        self.assertIn("trueos-text-size", STORE_HTML_SRC)
        self.assertIn("trueos-contrast", STORE_HTML_SRC)
        self.assertIn("localStorage.setItem(TEXT_KEY", STORE_HTML_SRC)

    def test_controls_report_their_state(self):
        # aria-pressed must be kept in sync, otherwise a screen reader lies.
        self.assertIn("setAttribute('aria-pressed'", STORE_HTML_SRC)

    def test_narrow_screens_get_a_utility_row(self):
        """The sidebar becomes a horizontal scroller under 900px, so the extra
        pages need a reachable entry point in the hero."""
        self.assertIn('id="heroUtils"', STORE_HTML_SRC)
        block = STORE_HTML_SRC.split('id="heroUtils"', 1)[1].split("</div>", 1)[0]
        self.assertIn('href="/health"', block)
        self.assertIn('href="/print"', block)

    def test_utility_row_is_hidden_on_wide_screens(self):
        self.assertRegex(STORE_SRC, r"\.hero-utils \{\s*display: none;")
        self.assertIn("@media (max-width: 900px)", STORE_SRC)

    def test_hide_installed_filter_exists(self):
        """Idea #34: on a partly installed machine, show only what is missing."""
        self.assertIn('id="hideInstalledBtn"', STORE_HTML_SRC)
        self.assertIn("function toggleHideInstalled", STORE_JS_SRC)
        self.assertIn("STORE.hideInstalled", STORE_JS_SRC)

    def test_hide_installed_only_affects_the_catalogue(self):
        block = STORE_JS_SRC.split("function getFiltered", 1)[1][:2200]
        self.assertIn(
            "STORE.hideInstalled && STORE.currentView === 'catalog'", block,
            "the installed view must keep working",
        )

    def test_utility_pages_live_in_a_collapsible_group(self):
        """The sidebar grew to nine items; the secondary pages fold away."""
        self.assertIn('id="toolsGroup"', STORE_HTML_SRC)
        self.assertIn("Công cụ &amp; báo cáo", STORE_HTML_SRC)
        group = STORE_HTML_SRC.split('id="toolsGroup"', 1)[1].split("</details>", 1)[0]
        for href in ("/health", "/print", "/log", "/handover", "/help"):
            self.assertIn(f'href="{href}"', group)

    def test_closed_group_is_actually_hidden(self):
        """Chrome keeps a <details> body visible when it is a flex item, so the
        stylesheet hides the children explicitly (caught by the browser audit)."""
        self.assertIn(".nav-group:not([open]) > a.nav-btn", STORE_SRC)

    def test_first_run_panel_exists_with_three_steps(self):
        """Idea #41: a machine with nothing installed needs the first three steps."""
        self.assertIn('id="firstRun"', STORE_HTML_SRC)
        panel = STORE_HTML_SRC.split('id="firstRun"', 1)[1].split("</section>", 1)[0]
        self.assertEqual(panel.count("<li>"), 3)
        self.assertIn("Chọn bộ môn", panel)
        self.assertIn("Cài đặt", panel)
        self.assertIn("Bàn giao", panel)

    def test_first_run_only_on_an_empty_machine(self):
        block = STORE_JS_SRC.split("function isFirstRun", 1)[1][:260]
        self.assertIn("Object.keys(STORE.installedMap).length", block)
        self.assertIn("history.length === 0", block)

    def test_first_run_can_be_dismissed_for_good(self):
        self.assertIn("trueos-first-run-dismissed", STORE_JS_SRC)
        self.assertIn("function dismissFirstRun", STORE_JS_SRC)


class TokenScaleTests(unittest.TestCase):
    def test_type_scale_is_defined(self):
        expected = {
            "--fs-2xs": "11px",
            "--fs-xs": "12px",
            "--fs-sm": "13px",
            "--fs-md": "14px",
            "--fs-lg": "16px",
            "--fs-xl": "20px",
            "--fs-2xl": "26px",
            "--fs-3xl": "32px",
        }
        for name, value in expected.items():
            self.assertRegex(
                TOKENS_SRC,
                rf"{re.escape(name)}:\s*{value}",
                f"{name} should be {value}",
            )

    def test_focus_ring_and_motion_tokens_exist(self):
        self.assertIn("--ring:", TOKENS_SRC)
        self.assertIn("--dur:", TOKENS_SRC)
        self.assertIn("prefers-reduced-motion", TOKENS_SRC)

    def test_secondary_ink_is_aa_on_sheet(self):
        """#9ca3b0-ish greys on #202226 pass; #6c7380 did not."""
        self.assertRegex(TOKENS_SRC, r"--ink-faint:\s*#8a919e")
        self.assertRegex(TOKENS_SRC, r"--ink-faint:\s*#667085")

    def test_light_accent_is_dark_enough_for_white_text(self):
        """#0081ff gave 3.76:1 with white; #0060c9 gives ~5.4:1."""
        light = TOKENS_SRC.split('body[data-theme="light"]', 1)[1]
        self.assertIn("--accent: #0060c9", light)
        self.assertNotIn("--accent: #0081ff", light)


class StoreContractTests(unittest.TestCase):
    def test_specificity_pass_keeps_winning_selectors(self):
        for selector in (
            ".app-card .app-title",
            ".sidebar .nav-btn",
            ".sidebar .nav-label",
        ):
            self.assertIn(selector, STORE_SRC)

    def test_cart_bar_uses_its_own_soft_ink(self):
        self.assertIn("#cartbar .cart-info span", STORE_SRC)
        self.assertIn("var(--tray-soft)", STORE_SRC)

    def test_focus_visible_is_styled_for_controls(self):
        self.assertIn(":focus-visible", STORE_SRC)
        for selector in (".btn", ".chip", ".nav-btn", ".app-card"):
            self.assertRegex(STORE_SRC, re.escape(selector) + r":focus-visible")

    def test_mobile_targets_are_raised(self):
        mobile = STORE_SRC.split("@media (max-width: 720px)", 1)
        self.assertEqual(len(mobile), 2, "the mobile hit-target block is missing")
        self.assertIn("min-height: 40px", mobile[1])


class PreviewContractTests(unittest.TestCase):
    def test_window_controls_have_a_usable_hit_area(self):
        """The original rule is 13x13; the design pass enlarges it to 28x28."""
        blocks = re.findall(r"\.win-btn \{[^}]*\}", PREVIEW_SRC)
        self.assertGreaterEqual(len(blocks), 2, ".win-btn needs the design-pass rule")
        big = [b for b in blocks if "width: 28px" in b and "position: relative" in b]
        self.assertEqual(len(big), 1, "one .win-btn rule must be a 28x28 positioned target")
        self.assertIn(".win-btn::before", PREVIEW_SRC)

    def test_on_accent_is_defined_for_both_themes(self):
        self.assertEqual(PREVIEW_SRC.count("--on-accent:"), 2)
        self.assertIn("--on-accent: #04121f", PREVIEW_SRC)
        self.assertIn("--on-accent: #ffffff", PREVIEW_SRC)

    def test_dock_items_get_an_explicit_colour(self):
        self.assertRegex(PREVIEW_SRC, r"#dock \.dock-item \{[^}]*color: var\(--ink\)")

    def test_light_muted_is_darker_for_small_labels(self):
        light = PREVIEW_SRC.split('body[data-theme="light"]', 1)[1]
        self.assertIn("--muted: #57606d", light)

    def test_reduced_motion_is_honoured(self):
        self.assertGreaterEqual(PREVIEW_SRC.count("prefers-reduced-motion"), 1)


class InstallerThemeTests(unittest.TestCase):
    def test_installer_shares_the_palette(self):
        for value in ("#17181b", "#202226", "#2d3038", "#2ca7f8"):
            self.assertIn(value, INSTALLER_SRC)

    def test_installer_controls_have_a_focus_ring(self):
        self.assertIn("entry:focus", INSTALLER_SRC)
        self.assertIn("box-shadow", INSTALLER_SRC)


if __name__ == "__main__":
    unittest.main()
