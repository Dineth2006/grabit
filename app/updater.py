"""Check signed release metadata. Fetch the installer only after approval."""
import base64
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading

import requests
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from PySide6.QtCore import QObject, QTimer, Signal, Slot
from PySide6.QtWidgets import QApplication

from . import settings
from .release_key import PUBLIC_KEY
from .version import GITHUB_REPO, __version__

RELEASES = f"https://github.com/{GITHUB_REPO}/releases"


def version_tuple(text):
    if not isinstance(text, str) or not re.fullmatch(r"(0|[1-9]\d{0,5})(\.(0|[1-9]\d{0,5})){2}", text, re.ASCII):
        raise ValueError("Unexpected version")
    return tuple(map(int, text.split(".")))


def verify_manifest(envelope, public_key=PUBLIC_KEY):
    payload = base64.b64decode(envelope["payload"], validate=True)
    signature = base64.b64decode(envelope["signature"], validate=True)
    Ed25519PublicKey.from_public_bytes(public_key).verify(signature, payload)
    release = json.loads(payload)
    version = release["version"]
    if version_tuple(version) <= version_tuple(__version__):
        return None
    name = f"GrabIt-Setup-{version}.exe"
    info = release["artifacts"][name]
    if not re.fullmatch("[0-9a-f]{64}", info["sha256"]) or not 0 < info["size"] <= 2**30:
        raise ValueError("Invalid installer metadata")
    return dict(version=version, name=name, size=info["size"], digest=info["sha256"])


def fetch_manifest():
    with requests.get(RELEASES + "/latest/download/update.json", stream=True,
                      timeout=(6, 15)) as response:
        if response.status_code == 404:
            return None
        response.raise_for_status()
        raw = bytearray()
        for chunk in response.iter_content(8192):
            raw.extend(chunk)
            if len(raw) > 16384:
                raise ValueError("Invalid manifest size")
    return verify_manifest(json.loads(raw))


def download(release, directory, progress):
    directory.mkdir(parents=True, exist_ok=True)
    url = f"{RELEASES}/download/v{release['version']}/{release['name']}"
    digest = hashlib.sha256()
    received = 0
    path = None
    try:
        with requests.get(url, stream=True, timeout=(10, 60)) as response:
            response.raise_for_status()
            with tempfile.NamedTemporaryFile(dir=directory, suffix=".exe", delete=False) as file:
                path = Path(file.name)
                for chunk in response.iter_content(512 * 1024):
                    received += len(chunk)
                    if received > release["size"]:
                        raise ValueError("Unexpected download size")
                    digest.update(chunk)
                    file.write(chunk)
                    progress(received * 100 // release["size"])
        if received != release["size"] or digest.hexdigest() != release["digest"]:
            raise ValueError("Installer verification failed")
        return path
    except Exception:
        if path:
            path.unlink(missing_ok=True)
        raise


class Updater(QObject):
    complete = Signal(object)
    message = Signal(str)

    def __init__(self, bridge):
        super().__init__(bridge)
        self.bridge = bridge
        self.release = None
        self.busy = False
        self.manual = False
        self.complete.connect(self.finish)
        self.message.connect(self.notify)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.automatic)
        self.timer.start(12 * 3600 * 1000)
        if getattr(sys, "frozen", False):
            QTimer.singleShot(7000, self.automatic)

    def automatic(self):
        if self.bridge.prefs["updates"] and getattr(sys, "frozen", False):
            self.start(False, False)

    @Slot(str)
    def notify(self, text):
        self.bridge.result.emit(json.dumps({"updateStatus": text}))

    def start(self, install=False, manual=True):
        if self.busy:
            return
        if install and not self.release:
            return
        if install and not getattr(sys, "frozen", False):
            self.notify("Install the packaged version to apply updates.")
            return
        if install and self.bridge.mgr.slots_in_use:
            self.notify("Pause active downloads or let them finish before updating.")
            return
        self.manual = manual
        self.busy = True
        if manual:
            self.notify("Downloading update…" if install else "Checking for updates…")
        threading.Thread(target=self.run, args=(self.release if install else None,), daemon=True).start()

    def run(self, release):
        try:
            if release:
                result = download(release, settings.USER_DATA / "updates",
                                  lambda n: self.message.emit(f"Downloading update · {n}%"))
            else:
                result = fetch_manifest()
        except (OSError, ValueError, TypeError, KeyError, InvalidSignature) as error:
            result = error
        self.complete.emit(result)

    @Slot(object)
    def finish(self, result):
        self.busy = False
        if isinstance(result, Exception):
            if self.manual:
                self.notify("Could not retrieve or verify the update. Please try again later.")
            return
        if isinstance(result, Path):
            if self.bridge.mgr.slots_in_use:
                result.unlink(missing_ok=True)
                self.notify("A transfer started. Try updating after it finishes.")
                return
            try:
                self.bridge.mgr.checkpoint()
                subprocess.Popen([str(result), "/UPDATE", "/SILENT", "/NORESTART",
                                  "/NOCANCEL", "/SP-", "/NOCLOSEAPPLICATIONS"])
            except OSError:
                self.notify("Could not start setup. Please try again.")
                return
            QApplication.quit()
            return
        self.release = result
        if result:
            self.bridge.result.emit(json.dumps({"updateAvailable": result["version"],
                                                 "size": result["size"]}))
        elif self.manual:
            self.notify("No newer release is available.")

