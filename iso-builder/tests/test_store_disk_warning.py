"""Tests for the cart capacity warning (idea #33).

A teacher can tick software worth more than the free space; the cart should say so
before the install fails. The health endpoint therefore exposes machine-readable
disk numbers next to the human-readable check.
"""
import importlib.util
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SERVER = ROOT / "edu-store-web" / "server.py"
spec = importlib.util.spec_from_file_location("trueos_store_server_disk", SERVER)
server = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = server
spec.loader.exec_module(server)

STORE_JS = (ROOT / "edu-store-web" / "public" / "store.js").read_text(encoding="utf-8")
STORE_HTML = (ROOT / "edu-store-web" / "public" / "index.html").read_text(encoding="utf-8")
STORE_CSS = (ROOT / "edu-store-web" / "public" / "styles" / "store.css").read_text(encoding="utf-8")


class HealthDiskNumbersTests(unittest.TestCase):
    def test_health_exposes_machine_readable_space(self):
        health = server.system_health()
        self.assertIn("disk", health)
        disk = health["disk"]
        if disk is not None:  # unreadable on a platform without a root fs
            self.assertIsInstance(disk["free_mb"], int)
            self.assertIsInstance(disk["total_mb"], int)
            self.assertGreaterEqual(disk["total_mb"], disk["free_mb"])
            self.assertGreater(disk["total_mb"], 0)

    def test_human_check_is_still_there(self):
        health = server.system_health()
        labels = {c["name"]: c for c in health["checks"]}
        self.assertIn("disk", labels)
        self.assertTrue(labels["disk"]["value"])


class CartWarningWiringTests(unittest.TestCase):
    def test_store_loads_free_space(self):
        self.assertIn("function loadFreeSpace", STORE_JS)
        self.assertIn("/api/health", STORE_JS)
        self.assertIn("freeMb", STORE_JS)

    def test_cart_compares_selection_with_free_space(self):
        self.assertIn("d > STORE.freeMb", STORE_JS)
        self.assertIn("Vượt dung lượng trống", STORE_JS)

    def test_cart_has_a_warning_slot(self):
        self.assertIn('id="cartWarn"', STORE_HTML)
        self.assertIn(".cart-warn", STORE_CSS)

    def test_warning_is_hidden_when_space_is_unknown(self):
        block = STORE_JS.split("var warn = document.getElementById('cartWarn');", 1)[1][:900]
        self.assertIn("warn.hidden = true", block, "without numbers the hint must not claim anything")


if __name__ == "__main__":
    unittest.main()
