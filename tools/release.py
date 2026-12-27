"""Package a store-ready ZIP and authenticate the complete release manifest."""
import base64
import hashlib
import json
import os
from pathlib import Path
import sys
from zipfile import ZIP_DEFLATED, ZipFile

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from app.version import __version__ as version, PREVIEW, linux_artifacts
from app.browsers import BROWSERS

OUT = Path("output") / version
KEY = Path("app/release_key.py")


def package():
    OUT.mkdir(exist_ok=True, parents=True)
    Path("build").mkdir(exist_ok=True)
    Path("build/grabit-bundle.json").write_text(json.dumps({"version": version}), encoding="ascii")
    lines = []
    for key, (name, _, path) in BROWSERS.items():
        exe = "" if key in ("opera", "gx") else path.split("\\")[-1]
        lines.append(f"  AddBrowser('{key}', '{name}', '{path}', '{exe}');")
    Path("build/browsers.iss").write_text("\n".join(lines) + "\n", encoding="ascii")
    root = Path("extension")
    manifest = json.loads((root / "manifest.json").read_text("utf8"))
    if manifest["version"] != version:
        raise ValueError("Extension and desktop versions must agree")
    with ZipFile(OUT / f"GrabIt-Extension-{version}.zip", "w", ZIP_DEFLATED) as archive:
        for name in ("background.js", "integration.js", "content.js", "content.css", "popup.js", "popup.html",
                     "popup.css", "confirm.html", "confirm.js", "manifest.json", "icon.png", "InterVariable.ttf", "OFL.txt"):
            archive.write(root / name, name)
        for name in ("LICENSE", "THIRD_PARTY_NOTICES.md"):
            archive.write(name, name)


def signing_key(init):
    key = Ed25519PrivateKey.from_private_bytes(
        base64.b64decode(os.environ["GRABIT_SIGNING_KEY"].strip(), validate=True))
    public = key.public_key().public_bytes_raw().hex()
    if init and not KEY.exists():
        KEY.write_text(f'PUBLIC_KEY = bytes.fromhex("{public}")\n', encoding="ascii")
    from app.release_key import PUBLIC_KEY
    if key.public_key().public_bytes_raw() != PUBLIC_KEY:
        raise ValueError("Unexpected release key")
    return key


def sign():
    if PREVIEW:
        raise ValueError("Preview builds cannot be signed as stable releases")
    key = signing_key(False)
    artifacts = {}
    for name in (f"GrabIt-Setup-{version}.exe", f"GrabIt-Extension-{version}.zip",
                 *linux_artifacts(version).values()):
        path = OUT / name
        if not 0 < path.stat().st_size <= 2**30:
            raise ValueError(f"Invalid artifact size: {name}")
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        artifacts[name] = {"sha256": digest, "size": path.stat().st_size}
    payload = json.dumps({"version": version, "artifacts": artifacts}, sort_keys=True).encode()
    envelope = {"payload": base64.b64encode(payload).decode(),
                "signature": base64.b64encode(key.sign(payload)).decode()}
    (OUT / "update.json").write_text(json.dumps(envelope), encoding="ascii")


if __name__ == "__main__":
    {"key": lambda: signing_key(True), "package": package, "sign": sign}[sys.argv[1]]()
