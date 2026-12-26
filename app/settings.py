"""Persist preferences independently of the download queue."""
from __future__ import annotations

import json

from .platforms import autostart_enabled, desktop, profile_dirs, set_autostart

CONFIG_DIR, USER_DATA = profile_dirs()
SETTINGS_FILE = CONFIG_DIR / "settings.json"


def defaults() -> dict:
    return {
        "dest": str(desktop.downloads() / "GrabIt"),
        "threads": 16, "slots": 5, "limit": 0, "resume": True,
        "updates": True, "notifications": True, "finish": "Do nothing", "delay": 0,
        "browser_prompts": True, "setup_complete": False,
        "autostart": False,      # run as background service at login
        "start_minimized": False,  # legacy preference name for closing to tray
        "control_style": "windows", "control_side": "right",
        "theme": "system",        # "dark" | "light" | "system"
    }


def load() -> dict:
    defaults_dict = defaults()
    try:
        data = json.loads(SETTINGS_FILE.read_text(encoding="utf8"))
        defaults_dict.update({k: v for k, v in data.items() if k in defaults_dict})
    except (OSError, UnicodeError, json.JSONDecodeError):
        pass
    return defaults_dict


def save(settings: dict) -> None:
    SETTINGS_FILE.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temp = SETTINGS_FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(settings, indent=2), encoding="utf8")
    temp.replace(SETTINGS_FILE)
