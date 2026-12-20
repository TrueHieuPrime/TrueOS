"""Tests for applying an offline update package (idea #35, part 2).

Applying is the dangerous half, so every rule has a test: an unverified package
must never be applied, writes stay inside the target, symlinked directories are
refused, and a rollback restores exactly what was replaced.
"""
import importlib.util
import json
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
MODULE = ROOT / "updates" / "trueos_update_verify.py"
spec = importlib.util.spec_from_file_location("trueos_update_apply", MODULE)
verify = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verify)

OPENSSL = verify.find_openssl()


def make_keys(tmp: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path]:
    private = tmp / "private.pem"
    public = tmp / "public.pem"
    subprocess.run([OPENSSL, "genrsa", "-out", str(private), "2048"], check=True, capture_output=True)
    subprocess.run(
        [OPENSSL, "rsa", "-in", str(private), "-pubout", "-out", str(public)],
        check=True,
        capture_output=True,
    )
    return private, public


def build_package(tmp: pathlib.Path, files: dict[str, bytes]) -> pathlib.Path:
    package = tmp / "pkg"
    payload = package / "payload"
    payload.mkdir(parents=True, exist_ok=True)
    entries = []
    for rel, content in files.items():
        target = payload / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        entries.append(
            {"path": rel, "sha256": verify.sha256_file(target), "size": target.stat().st_size}
        )
    manifest = {"version": "1.2.0", "created": "2026-12-20T00:00:00Z", "files": entries}
    (package / verify.MANIFEST_NAME).write_text(json.dumps(manifest), encoding="utf-8")
    return package


def sign(package: pathlib.Path, private: pathlib.Path) -> None:
    subprocess.run(
        [
            OPENSSL, "dgst", "-sha256", "-sign", str(private),
            "-out", str(package / verify.SIGNATURE_NAME),
            str(package / verify.MANIFEST_NAME),
        ],
        check=True,
        capture_output=True,
    )


@unittest.skipUnless(OPENSSL, "openssl không có trên máy này")
def setup_case(tmp: pathlib.Path, files: dict[str, bytes]):
    private, public = make_keys(tmp)
    package = build_package(tmp, files)
    sign(package, private)
    root = tmp / "root"
    root.mkdir()
    return private, public, package, root, tmp / "backup"


class ApplyPackageTests(unittest.TestCase):


    def test_applies_new_and_changed_files(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = pathlib.Path(tmpdir)
            _pr, public, package, root, backup = setup_case(
                tmp, {"new.txt": b"moi", "etc/app.conf": b"ban moi"}
            )
            (root / "etc").mkdir()
            (root / "etc/app.conf").write_text("ban cu", encoding="utf-8")
            result = verify.apply_package(package, root, public, backup)
            self.assertEqual(sorted(result["applied"]), ["etc/app.conf", "new.txt"])
            self.assertEqual((root / "new.txt").read_bytes(), b"moi")
            self.assertEqual((root / "etc/app.conf").read_bytes(), b"ban moi")
            self.assertEqual((backup / "etc/app.conf").read_text(encoding="utf-8"), "ban cu")
            self.assertFalse(list(root.rglob("*.trueos-new")), "temporary files must not linger")

    def test_rollback_restores_and_removes(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = pathlib.Path(tmpdir)
            _pr, public, package, root, backup = setup_case(
                tmp, {"new.txt": b"moi", "etc/app.conf": b"ban moi"}
            )
            (root / "etc").mkdir()
            (root / "etc/app.conf").write_text("ban cu", encoding="utf-8")
            verify.apply_package(package, root, public, backup)
            result = verify.rollback(backup, root)
            self.assertEqual(result["restored"], ["etc/app.conf"])
            self.assertEqual(result["removed"], ["new.txt"])
            self.assertEqual((root / "etc/app.conf").read_text(encoding="utf-8"), "ban cu")
            self.assertFalse((root / "new.txt").exists())

    def test_unverified_package_is_never_applied(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = pathlib.Path(tmpdir)
            _pr, public, package, root, backup = setup_case(tmp, {"a.txt": b"x"})
            (package / verify.SIGNATURE_NAME).unlink()
            with self.assertRaisesRegex(verify.VerificationError, "Thiếu chữ ký"):
                verify.apply_package(package, root, public, backup)
            self.assertFalse((root / "a.txt").exists(), "nothing may be written")

    def test_tampered_payload_is_not_applied(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = pathlib.Path(tmpdir)
            _pr, public, package, root, backup = setup_case(tmp, {"a.txt": b"x"})
            (package / "payload" / "a.txt").write_bytes(b"y")
            with self.assertRaisesRegex(verify.VerificationError, "sha256"):
                verify.apply_package(package, root, public, backup)
            self.assertFalse((root / "a.txt").exists())

    def test_symlinked_directory_escape_is_refused(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = pathlib.Path(tmpdir)
            _pr, public, package, root, backup = setup_case(tmp, {"link/evil.txt": b"x"})
            outside = tmp / "outside"
            outside.mkdir()
            try:
                (root / "link").symlink_to(outside, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("symlink không tạo được trên nền này")
            with self.assertRaisesRegex(verify.VerificationError, "liên kết"):
                verify.apply_package(package, root, public, backup)
            self.assertFalse((outside / "evil.txt").exists())

    def test_safe_target_refuses_parent_traversal(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = pathlib.Path(tmpdir) / "root"
            root.mkdir()
            with self.assertRaisesRegex(verify.VerificationError, "ngoài thư mục đích"):
                verify._safe_target(root, "../escape.txt")
            with self.assertRaisesRegex(verify.VerificationError, "ngoài thư mục đích"):
                verify._safe_target(root, "a/../../escape.txt")
            self.assertEqual(verify._safe_target(root, "a/b.txt"), root.resolve() / "a" / "b.txt")

    def test_cli_apply_and_rollback(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = pathlib.Path(tmpdir)
            _pr, public, package, root, backup = setup_case(tmp, {"a.txt": b"x"})
            self.assertEqual(
                verify.main([str(package), "--pubkey", str(public), "--apply", str(root),
                             "--backup", str(backup)]),
                0,
            )
            self.assertEqual((root / "a.txt").read_bytes(), b"x")
            self.assertEqual(
                verify.main([str(package), "--pubkey", str(public), "--apply", str(root),
                             "--backup", str(backup), "--rollback", str(backup)]),
                0,
            )
            self.assertFalse((root / "a.txt").exists())




class UpdateStateTests(unittest.TestCase):
    """The applied version is recorded so the health page can show it."""

    def test_apply_writes_the_state_inside_the_root(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = pathlib.Path(tmpdir)
            _pr, public, package, root, backup = setup_case(tmp, {"a.txt": b"x"})
            verify.apply_package(package, root, public, backup)
            state = root / "var/lib/trueos/last-update.json"
            self.assertTrue(state.is_file, "state file must be written")
            data = json.loads(state.read_text(encoding="utf-8"))
            self.assertEqual(data["version"], "1.2.0")
            self.assertEqual(data["files"], 1)
            self.assertTrue(data["applied_at"].endswith("+00:00"))

    def test_state_is_never_written_outside_the_root(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = pathlib.Path(tmpdir)
            _pr, public, package, root, backup = setup_case(tmp, {"a.txt": b"x"})
            verify.apply_package(package, root, public, backup)
            self.assertFalse(pathlib.Path("/var/lib/trueos/last-update.json").exists(),
                             "tests must not touch the real system path")