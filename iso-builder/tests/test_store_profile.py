"""Tests for machine profile export/import (idea #37).

A lab should be configured once and cloned, not clicked twenty times. The profile
is client-side (settings live in localStorage), so these tests pin the contract
between store.js, index.html and the atomic "set" action on the server.
"""
import importlib.util
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
STORE_JS = (ROOT / "edu-store-web" / "public" / "store.js").read_text(encoding="utf-8")
STORE_HTML = (ROOT / "edu-store-web" / "public" / "index.html").read_text(encoding="utf-8")


class ProfileContractTests(unittest.TestCase):
    def test_profile_has_a_stable_format_tag(self):
        self.assertIn("var PROFILE_FORMAT = 'trueos-profile'", STORE_JS)
        self.assertIn("format: PROFILE_FORMAT", STORE_JS)

    def test_export_collects_settings_and_selection(self):
        block = STORE_JS.split("function collectProfile", 1)[1][:600]
        self.assertIn("textSize", block)
        self.assertIn("contrast", block)
        self.assertIn("selected_ids", block)

    def test_import_validates_before_applying(self):
        block = STORE_JS.split("function validateProfile", 1)[1][:900]
        self.assertIn("PROFILE_FORMAT", block)
        self.assertIn("['normal', 'large']", block)
        self.assertIn("['normal', 'high']", block)
        self.assertIn("Array.isArray", block)

    def test_import_replaces_the_selection_atomically(self):
        block = STORE_JS.split("function importProfileFile", 1)[1][:2000]
        self.assertIn("updateSelected('set'", block)
        self.assertNotIn("updateSelected('clear'", block, "clear+add in sequence raced and dropped apps")

    def test_settings_are_applied_to_the_document(self):
        block = STORE_JS.split("function applyProfileSettings", 1)[1][:700]
        self.assertIn("data-text", block)
        self.assertIn("data-contrast", block)
        self.assertIn("localStorage.setItem", block)

    def test_controls_exist_in_the_ui(self):
        self.assertIn('onclick="exportProfile()', STORE_HTML)
        self.assertIn('id="profileInput"', STORE_HTML)
        self.assertIn("importProfileFile(this)", STORE_HTML)


class SetActionContractTests(unittest.TestCase):
    """The profile import depends on one atomic request."""

    def test_server_understands_the_set_action(self):
        source = (ROOT / "edu-store-web" / "server.py").read_text(encoding="utf-8")
        block = source.split('elif action == "set":', 1)[1][:600]
        self.assertIn('payload.get("ids")', block)
        self.assertIn("if item in cat_ids", block)

    def test_self_check_exercises_set(self):
        source = (ROOT / "edu-store-web" / "server.py").read_text(encoding="utf-8")
        self.assertIn('"action": "set"', source)


if __name__ == "__main__":
    unittest.main()
