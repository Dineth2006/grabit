"""Desktop browser discovery and short-lived extension connections."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.parse import urlencode

from .version import __version__

# The installer page uses the same candidates (see tools.release).
BROWSERS = {
    "chrome": ("Google Chrome", "chrome://extensions", r"Google\Chrome\Application\chrome.exe"),
    "edge": ("Microsoft Edge", "edge://extensions", r"Microsoft\Edge\Application\msedge.exe"),
    "brave": ("Brave", "brave://extensions", r"BraveSoftware\Brave-Browser\Application\brave.exe"),
    "opera": ("Opera", "opera://extensions", r"Opera\launcher.exe"),
    "gx": ("Opera GX", "opera://extensions", r"Opera GX\launcher.exe"),
    "vivaldi": ("Vivaldi", "vivaldi://extensions", r"Vivaldi\Application\vivaldi.exe"),
}
LINUX_COMMANDS = {
    "chrome": ("google-chrome-stable", "google-chrome"),
    "edge": ("microsoft-edge-stable", "microsoft-edge"),
    "brave": ("brave-browser", "brave-browser-stable", "brave"),
    "opera": ("opera", "opera-stable"),
    "vivaldi": ("vivaldi-stable", "vivaldi"),
    "chromium": ("chromium", "chromium-browser"),
}
if sys.platform.startswith("linux"):
    BROWSERS["chromium"] = ("Chromium", "chrome://extensions", "")

# Set these to the approved public extension IDs after first publication.
STORE_IDS = {"chrome": "", "edge": ""}


def store_url(key):
    store = "edge" if key == "edge" else "chrome"
    item = STORE_IDS[store]
    if not re.fullmatch("[a-p]{32}", item):
        return ""
    prefix = ("https://microsoftedge.microsoft.com/addons/detail/" if store == "edge"
              else "https://chromewebstore.google.com/detail/")
    return prefix + item


# The portable launcher exports the unpacked extension outside its temporary mount.
portable_extension: Path | None = None


def extension_dir():
    if portable_extension:
        return portable_extension
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent / "extension"
    return Path(__file__).resolve().parents[1] / "extension"


def candidates(key):
    if os.name != "nt":
        # Only launch known native commands, never a .desktop Exec string.
        for command in LINUX_COMMANDS.get(key, ()):
            path = shutil.which(command)
            if path and Path(path).is_absolute():
                yield Path(path)
        return
    rel = Path(BROWSERS[key][2])
    paths = [rel]
    if key in ("opera", "gx"):
        paths.append(rel.with_name("opera.exe"))
    for var, sub in [("LOCALAPPDATA", ""), ("LOCALAPPDATA", "Programs"),
                     ("ProgramFiles", ""), ("ProgramFiles(x86)", "")]:
        if os.environ.get(var):
            for path in paths:
                yield Path(os.environ[var]) / sub / path
    if key in ("opera", "gx"):
        return
    import winreg
    location = r"Software\Microsoft\Windows\CurrentVersion\App Paths" + "\\" + rel.name
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            try:
                with winreg.OpenKey(hive, location, 0, winreg.KEY_READ | view) as k:
                    value, _ = winreg.QueryValueEx(k, None)
                path = Path(os.path.expandvars(str(value).strip('"')))
                if path.is_absolute() and path.name.lower() == rel.name.lower():
                    yield path
            except OSError:
                continue


def detect():
    return {key: next((p for p in candidates(key) if p.is_file()), None) for key in BROWSERS}


def open_setup(key, manual=False):
    name, address, _ = BROWSERS[key]
    exe = detect().get(key)
    if not exe:
        raise ValueError(f"{name} was not found. Use manual installation.")
    url = store_url(key) if not manual else ""
    if not url:
        guide = Path(__file__).parent / "ui" / "browser.html"
        url = guide.resolve().as_uri() + "#" + urlencode(dict(
            name=name, address=address, folder=str(extension_dir()), version=__version__))
    subprocess.Popen([str(exe), url])


class Connections:
    """Live reports only. No profile names, browsing history or persistent identifiers."""
    def __init__(self):
        self.lock = threading.Lock()
        self.seen = {}
        self.commands = {}

    def report(self, data, origin):
        key, version = data.get("browser"), data.get("version")
        if (not re.fullmatch(r"chrome-extension://[a-p]{32}", origin)
                or not isinstance(key, str) or key not in (*BROWSERS, "chromium", "other")
                or not isinstance(version, str) or not re.fullmatch(r"\d{1,5}(?:\.\d{1,5}){2,3}", version)):
            raise ValueError("Invalid browser report")
        now = time.monotonic()
        with self.lock:
            self.seen[key] = (now, version, data.get("ask") is not False,
                              data.get("bundled") is True)
            command, expiry = self.commands.pop(key, ("", 0))
        return command if expiry > now else ""

    def request(self, key, action):
        if action not in ("manage", "repair"):
            raise ValueError("Unknown browser action")
        now = time.monotonic()
        with self.lock:
            if key not in self.seen or now - self.seen[key][0] > 95:
                raise ValueError("Open the extension in the browser and try again.")
            self.commands[key] = (action, now + 95)

    def snapshot(self, found):
        now = time.monotonic()
        with self.lock:
            live = {key: value for key, value in self.seen.items() if now - value[0] <= 95}
        rows = []
        for key, (name, address, _) in BROWSERS.items():
            _, version, ask, bundled = live.get(key, (0, "", True, False))
            rows.append(dict(key=key, name=name, address=address, installed=bool(found.get(key) or version),
                             version=version, ask=ask, bundled=bundled, store=bool(store_url(key))))
        if "other" in live:
            _, version, ask, bundled = live["other"]
            rows.append(dict(key="other", name="Other Chromium browser", installed=True,
                             version=version, ask=ask, bundled=bundled))
        return rows
