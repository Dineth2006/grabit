import base64
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch, MagicMock

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from tools import release as publisher
from app.version import __version__, linux_artifacts
from app.updater import download, verify_manifest, version_tuple


class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.key = Ed25519PrivateKey.generate()
        self.public = self.key.public_key().public_bytes_raw()

    def envelope(self, version, linux=False):
        info = dict(size=5, sha256=hashlib.sha256(b"setup").hexdigest())
        artifacts = {f"GrabIt-Setup-{version}.exe": info}
        if linux:
            artifacts.update(dict.fromkeys(linux_artifacts(version).values(), info))
        data = json.dumps(dict(version=version, artifacts=artifacts)).encode()
        return dict(payload=base64.b64encode(data).decode(),
                    signature=base64.b64encode(self.key.sign(data)).decode())

    @patch("app.updater.requests.get")
    def test_linux_formats_verify_before_replacing(self, get):
        envelope = self.envelope("99.0.0", linux=True)
        response = get.return_value.__enter__.return_value
        with TemporaryDirectory() as temp:
            for kind, suffix in (("rpm", ".rpm"), ("deb", ".deb"), ("appimage", ".AppImage")):
                release = verify_manifest(envelope, self.public, kind)
                self.assertTrue(release["name"].endswith(suffix))
                response.iter_content.return_value = [b"setup"]
                target = download(release, Path(temp), lambda n: None)
                self.assertEqual(target.name, release["name"])
                response.iter_content.return_value = [b"wrong"]
                with self.assertRaises(ValueError):
                    download(release, Path(temp), lambda n: None)
                self.assertEqual(target.read_bytes(), b"setup")
        with self.assertRaises(KeyError):
            verify_manifest(self.envelope("99.0.0"), self.public, "rpm")

    def test_preview_can_upgrade_to_matching_stable(self):
        envelope = self.envelope(__version__, linux=True)
        with patch("app.updater.PREVIEW", "rc1"):
            self.assertIsNotNone(verify_manifest(envelope, self.public, "deb"))
        with patch("app.updater.PREVIEW", ""):
            self.assertIsNone(verify_manifest(envelope, self.public, "deb"))

    def test_release_requires_all_platforms_and_rejects_previews(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(publisher, "OUT", root))
        self.enterContext(patch.object(publisher, "signing_key", return_value=self.key))
        with patch.object(publisher, "PREVIEW", "rc1"), self.assertRaises(ValueError):
            publisher.sign()
        self.enterContext(patch.object(publisher, "PREVIEW", ""))
        version = "99.0.0"
        self.enterContext(patch.object(publisher, "version", version))
        for name in (f"GrabIt-Setup-{version}.exe", f"GrabIt-Extension-{version}.zip"):
            (root / name).write_bytes(b"windows")
        with self.assertRaises(FileNotFoundError):
            publisher.sign()
        for kind, name in linux_artifacts(version).items():
            (root / name).write_bytes(kind.encode())
        publisher.sign()
        envelope = json.loads((root / "update.json").read_text())
        for kind in linux_artifacts(version):
            result = verify_manifest(envelope, self.public, kind)
            self.assertEqual(result["digest"], hashlib.sha256(kind.encode()).hexdigest())
        self.assertEqual(verify_manifest(envelope, self.public)["size"], 7)

    def test_only_newer_signed_stable_versions(self):
        self.assertIsNone(verify_manifest(self.envelope("0.9.1"), self.public))
        self.assertLess(version_tuple("1.9.0"), version_tuple("1.10.0"))
        with self.assertRaises(ValueError):
            verify_manifest(self.envelope("99.0.0-beta"), self.public)
        edited = self.envelope("99.0.0")
        edited["payload"] = self.envelope("99.0.1")["payload"]
        with self.assertRaises(InvalidSignature):
            verify_manifest(edited, self.public)
        with self.assertRaises(InvalidSignature):
            verify_manifest(self.envelope("99.0.0"))

    @patch("app.updater.requests.get")
    def test_installer_verification_and_cleanup(self, get):
        release = verify_manifest(self.envelope("99.0.0"), self.public)
        response = MagicMock()
        get.return_value.__enter__.return_value = response
        with TemporaryDirectory() as temp:
            root = Path(temp)
            for content in (b"wrong", b"se", b"toolong"):
                response.iter_content.return_value = [content]
                with self.assertRaises(ValueError):
                    download(release, root, lambda n: None)
                self.assertEqual(list(root.iterdir()), [])
            response.iter_content.return_value = [b"se", b"tup"]
            path = download(release, root, lambda n: None)
            self.assertEqual(path.read_bytes(), b"setup")
            self.assertTrue(get.call_args.args[0].endswith("/v99.0.0/GrabIt-Setup-99.0.0.exe"))

