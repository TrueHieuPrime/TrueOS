"""Tests for the offline update verifier (idea #35, part 1).

Real RSA keys are generated with openssl (available through Git on Windows and
everywhere on Linux) so the signature path is exercised for real, not mocked.
"""
import importlib.util
import json
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
MODULE = ROOT / "updates" / "trueos_update_verify.py"
spec = importlib.util.spec_from_file_location("trueos_update_verify", MODULE)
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


def build_package(tmp: pathlib.Path, version: str = "1.1.0") -> pathlib.Path:
    package = tmp / "pkg"
    payload = package / "payload"
    payload.mkdir(parents=True)
    (payload / "hello.txt").write_text("xin chào", encoding="utf-8")
    (payload / "sub").mkdir()
    (payload / "sub" / "data.bin").write_bytes(b"\x00\x01\x02")
    files = []
    for rel in ("hello.txt", "sub/data.bin"):
        target = payload / rel
        files.append(
            {"path": rel, "sha256": verify.sha256_file(target), "size": target.stat().st_size}
        )
    manifest = {"version": version, "created": "2026-12-20T00:00:00Z", "files": files}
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
class UpdatePackageTests(unittest.TestCase):
    def test_valid_package_passes(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = pathlib.Path(tmpdir)
            private, public = make_keys(tmp)
            package = build_package(tmp)
            sign(package, private)
            result = verify.verify_package(package, public)
            self.assertTrue(result["ok"])
            self.assertEqual(result["version"], "1.1.0")
            self.assertEqual(result["files"], 2)

    def test_tampered_payload_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = pathlib.Path(tmpdir)
            private, public = make_keys(tmp)
            package = build_package(tmp)
            sign(package, private)
            (package / "payload" / "hello.txt").write_text("bị sửa", encoding="utf-8")
            with self.assertRaisesRegex(verify.VerificationError, "sha256|kích thước"):
                verify.verify_package(package, public)

    def test_tampered_manifest_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = pathlib.Path(tmpdir)
            private, public = make_keys(tmp)
            package = build_package(tmp)
            sign(package, private)
            manifest_path = package / verify.MANIFEST_NAME
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
            data["version"] = "9.9.9"
            manifest_path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(verify.VerificationError, "Chữ ký"):
                verify.verify_package(package, public)

    def test_missing_signature_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = pathlib.Path(tmpdir)
            _private, public = make_keys(tmp)
            package = build_package(tmp)
            with self.assertRaisesRegex(verify.VerificationError, "Thiếu chữ ký"):
                verify.verify_package(package, public)

    def test_signature_from_another_key_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = pathlib.Path(tmpdir)
            private, _public = make_keys(tmp)
            other_dir = tmp / "other"
            other_dir.mkdir()
            other_private, _other_public = make_keys(other_dir)
            package = build_package(tmp)
            sign(package, other_private)
            with self.assertRaisesRegex(verify.VerificationError, "Chữ ký"):
                verify.verify_package(package, (tmp / "public.pem"))

    def test_missing_payload_file_is_reported(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = pathlib.Path(tmpdir)
            private, public = make_keys(tmp)
            package = build_package(tmp)
            sign(package, private)
            (package / "payload" / "sub" / "data.bin").unlink()
            with self.assertRaisesRegex(verify.VerificationError, "thiếu tệp"):
                verify.verify_package(package, public)

    def test_manifest_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = pathlib.Path(tmpdir)
            package = build_package(tmp)
            manifest_path = package / verify.MANIFEST_NAME
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
            data["files"].append({"path": "../escape.txt", "sha256": "0" * 64, "size": 0})
            manifest_path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(verify.VerificationError, "không hợp lệ"):
                verify.load_manifest(package)

    def test_manifest_requires_the_basic_fields(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = pathlib.Path(tmpdir)
            package = tmp / "pkg"
            package.mkdir()
            (package / verify.MANIFEST_NAME).write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(verify.VerificationError, "thiếu trường"):
                verify.load_manifest(package)

    def test_cli_reports_success_and_failure(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = pathlib.Path(tmpdir)
            private, public = make_keys(tmp)
            package = build_package(tmp)
            sign(package, private)
            ok = verify.main([str(package), "--pubkey", str(public), "--json"])
            self.assertEqual(ok, 0)
            (package / "payload" / "hello.txt").write_text("khác", encoding="utf-8")
            bad = verify.main([str(package), "--pubkey", str(public)])
            self.assertEqual(bad, 1)


if __name__ == "__main__":
    unittest.main()
