import base64
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch, MagicMock

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app.updater import download, verify_manifest, version_tuple


class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.key = Ed25519PrivateKey.generate()
        self.public = self.key.public_key().public_bytes_raw()

    def envelope(self, version):
        info = dict(size=5, sha256=hashlib.sha256(b"setup").hexdigest())
        artifacts = {f"GrabIt-Setup-{version}.exe": info}
        data = json.dumps(dict(version=version, artifacts=artifacts)).encode()
        return dict(payload=base64.b64encode(data).decode(),
                    signature=base64.b64encode(self.key.sign(data)).decode())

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

