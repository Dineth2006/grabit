"""Shared desktop capabilities and profile overrides."""
import os
from pathlib import Path
import sys

from . import linux, windows

WINDOWS = sys.platform == "win32"
desktop = windows if WINDOWS else linux


def profile_dirs():
    """Return the settings and data roots for one profile."""
    override = os.environ.get("GRABIT_DATA")
    if override:
        path = Path(override).expanduser().absolute()
        return path, path
    return desktop.profile_dirs()


def autostart_enabled():
    return WINDOWS and windows.autostart_enabled()


def set_autostart(on):
    return WINDOWS and windows.set_autostart(on)
