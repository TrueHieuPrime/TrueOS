import importlib.util
import pathlib
import unittest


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

    def test_display_name_and_password(self):
        self.assertEqual(helper.validate_display_name("  Nguyễn   An  "), "Nguyễn An")
        self.assertEqual(helper.validate_password("TrueOS-HocSinh!2026", "TrueOS-HocSinh!2026"), "TrueOS-HocSinh!2026")
        with self.assertRaises(ValueError):
            helper.validate_password("short", "short")
        with self.assertRaises(ValueError):
            helper.validate_password("password123", "different123")

    def test_format_size(self):
        self.assertEqual(helper.format_size(1024), "1.0 KB")
        self.assertIn("GB", helper.format_size(4 * 1024 * 1024 * 1024))


if __name__ == "__main__":
    unittest.main()
