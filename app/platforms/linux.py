"""Linux desktop paths. Ignore relative XDG paths and never source shell files."""
import os
from pathlib import Path
import re
import shutil
import subprocess


def _xdg(key, fallback):
    path = Path(os.environ.get(key, ""))
    return path if path.is_absolute() else Path.home() / fallback


def profile_dirs():
    return (_xdg("XDG_CONFIG_HOME", ".config") / "grabit",
            _xdg("XDG_DATA_HOME", ".local/share") / "grabit")


def downloads():
    config = _xdg("XDG_CONFIG_HOME", ".config") / "user-dirs.dirs"
    try:
        lines = config.read_text(encoding="utf8").splitlines()
    except (OSError, UnicodeError):
        lines = []
    for line in lines:
        match = re.fullmatch(r'\s*XDG_DOWNLOAD_DIR="([^"]+)"\s*(?:#.*)?', line)
        if match:
            value = match.group(1)
            if value.startswith("$HOME/"):
                return Path.home().joinpath(value[6:].lstrip("/"))
            if Path(value).is_absolute():
                return Path(value)
    return Path.home() / "Downloads"


def open_wsl_folder(folder: Path) -> bool:
    """Use Explorer for directories on WSL installations without a file manager."""
    if not os.environ.get("WSL_DISTRO_NAME") or not folder.is_dir():
        return False
    explorer = shutil.which("explorer.exe")
    convert = shutil.which("wslpath")
    if not explorer or not convert:
        return False
    try:
        path = subprocess.check_output(
            [convert, "-w", str(folder.resolve())], text=True, timeout=3
        ).rstrip("\r\n")
        if not path:
            return False
        subprocess.Popen([explorer, path])
        return True
    except (OSError, subprocess.SubprocessError):
        return False
