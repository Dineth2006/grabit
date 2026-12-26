"""Linux desktop paths. Ignore relative XDG paths and never source shell files."""
import html
import os
import sys
from tempfile import NamedTemporaryFile
from pathlib import Path
import re
import shutil
import subprocess


# Set only by our portable launcher. Other AppImages can also set APPIMAGE.
appimage_path: Path | None = None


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


def _startup_file():
    return _xdg("XDG_CONFIG_HOME", ".config") / "autostart/grabit.desktop"


def _startup_contents():
    # The installed launcher adds private wheels to sys.path. Source builds need
    # the absolute interpreter and entry script, independent of login cwd.
    if appimage_path:
        command = [appimage_path]
    elif Path(sys.argv[0]).name == "grabit" or getattr(sys, "frozen", False):
        command = [Path(sys.argv[0]).absolute()]
    else:
        command = [Path(sys.executable), Path(__file__).resolve().parents[2] / "entry.py"]

    def quote(path):
        value = str(path).replace("%", "%%")
        value = re.sub(r'(["$`\\])', r'\\\1', value)
        return '"' + value.replace("\\", "\\\\") + '"'

    args = " ".join(quote(path) for path in command)
    return ("[Desktop Entry]\nType=Application\nName=GrabIt\nIcon=grabit\n"
            f"TryExec={command[0]}\nExec={args} --service\n"
            "Terminal=false\nX-GrabIt-Autostart=true\n")


def autostart_enabled():
    try:
        lines = _startup_file().read_text(encoding="utf8").splitlines()
    except (OSError, UnicodeError):
        return False
    return ("X-GrabIt-Autostart=true" in lines and "Hidden=true" not in lines
            and "X-GNOME-Autostart-enabled=false" not in lines)


def set_autostart(on):
    path = _startup_file()
    try:
        if path.is_symlink() or (path.exists() and "X-GrabIt-Autostart=true" not in
                                 path.read_text(encoding="utf8").splitlines()):
            return False
        if not on:
            path.unlink(missing_ok=True)
            return True
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with NamedTemporaryFile("w", dir=path.parent, encoding="utf8", delete=False) as tmp:
            temporary = Path(tmp.name)
            try:
                tmp.write(_startup_contents())
                tmp.close()
                temporary.replace(path)
            finally:
                temporary.unlink(missing_ok=True)
        return True
    except (OSError, UnicodeError):
        return False


def notification_tool():
    return shutil.which("notify-send") if os.environ.get("DBUS_SESSION_BUS_ADDRESS") else None


def notify(filename):
    tool = notification_tool()
    if not tool:
        return False
    from PySide6.QtCore import QProcess
    started, _ = QProcess.startDetached(tool, [
        "--app-name=GrabIt", "--icon=grabit", "--", "Download complete", html.escape(filename)])
    return started
