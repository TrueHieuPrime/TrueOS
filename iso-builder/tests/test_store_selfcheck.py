"""Tests for the store self-check (idea #31).

A page function that silently returns None shipped a broken /health page once.
`server.py --check` now walks every page the UI links to, so this file pins both
halves: the check passes on the real code, and it fails when a page breaks.
"""
import contextlib
import importlib.util
import io
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SERVER = ROOT / "edu-store-web" / "server.py"


def load_module(name: str):
    spec = importlib.util.spec_from_file_location(name, SERVER)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class SelfCheckTests(unittest.TestCase):
    def test_check_passes_on_the_real_code(self):
        module = load_module("trueos_selfcheck_ok")
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = module.run_self_check()
        self.assertEqual(code, 0)
        self.assertIn("OK (HTTP 200", out.getvalue())

    def test_check_fails_when_a_page_returns_nothing(self):
        module = load_module("trueos_selfcheck_broken")
        module.health_page = lambda _health: None  # the round-28 regression
        with contextlib.redirect_stdout(io.StringIO()) as out, \
                contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(AssertionError) as ctx:
                module.run_self_check()
        self.assertIn("/health", str(ctx.exception))
        self.assertNotIn("OK (HTTP 200", out.getvalue())

    def test_missing_marker_is_reported(self):
        module = load_module("trueos_selfcheck_marker")
        module.help_page = lambda: "<html><body>Trang khác</body></html>"
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(AssertionError) as ctx:
                module.run_self_check()
        self.assertIn("/help", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
