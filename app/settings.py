"""GrabIt settings — persisted JSON + Windows "service" (autostart) helpers."""
from __future__ import annotations

import json
import os
from pathlib import Path

USER_DATA = Path(os.environ.get("GRABIT_DATA",
                                Path.home() / "AppData" / "Roaming" / "GrabIt"))
SETTINGS_FILE = USER_DATA / "settings.json"

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "GrabIt"


def defaults() -> dict:
    return {
        "dest": str(Path.home() / "Downloads" / "GrabIt"),
        "threads": 16, "slots": 5, "limit": 0, "resume": True,
        "updates": True, "notifications": True, "finish": "Do nothing", "delay": 0,
        "browser_prompts": True,
        "autostart": False,      # run as background service at login
        "start_minimized": False,  # legacy preference name for closing to tray
        "control_style": "windows", "control_side": "right",
        "theme": "system",        # "dark" | "light" | "system"
    }


def load() -> dict:
    defaults_dict = defaults()
    try:
        data = json.loads(SETTINGS_FILE.read_text())
        defaults_dict.update({k: v for k, v in data.items() if k in defaults_dict})
    except (OSError, json.JSONDecodeError):
        pass
    return defaults_dict


def save(settings: dict) -> None:
    USER_DATA.mkdir(parents=True, exist_ok=True)
    temp = SETTINGS_FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(settings, indent=2))
    temp.replace(SETTINGS_FILE)


# ---------- Windows autostart ("service mode") ----------

def exe_path() -> str:
    """Path that will (re)launch GrabIt: the running exe or the python module."""
    import sys
    if getattr(sys, "frozen", False):  # PyInstaller
        return sys.executable
    if getattr(sys, "service", False):
        # service instance: find the sibling GUI launcher if possible
        return sys.executable  # same exe; GUI is default
    return f'"{sys.executable}" -m app.main'


def autostart_enabled() -> bool:
    import sys
    if sys.platform != "win32":
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            val, _ = winreg.QueryValueEx(k, RUN_NAME)
            return "grabit" in val.lower()
    except OSError:
        return False


def set_autostart(on: bool, extra_args: str = "--service") -> bool:
    """Register/unregister GrabIt to run at login (background, no window)."""
    import sys
    if sys.platform != "win32":
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0,
                            winreg.KEY_SET_VALUE) as k:
            if on:
                # frozen: exe --service ; dev: python -m app.main --service
                if getattr(sys, "frozen", False):
                    cmd = f'"{sys.executable}" {extra_args}'
                else:
                    cmd = f'"{sys.executable}" -m app.main {extra_args}'
                winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, cmd)
            else:
                try:
                    winreg.DeleteValue(k, RUN_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False
