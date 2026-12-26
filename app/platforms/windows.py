"""Windows login and profile integration."""
import sys
from pathlib import Path

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "GrabIt"


def profile_dirs():
    data = Path.home() / "AppData" / "Roaming" / "GrabIt"
    return data, data


def downloads():
    return Path.home() / "Downloads"


def autostart_enabled() -> bool:
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            val, _ = winreg.QueryValueEx(k, RUN_NAME)
            return "grabit" in val.lower()
    except OSError:
        return False


def set_autostart(on: bool, extra_args: str = "--service") -> bool:
    """Register/unregister GrabIt to run at login (background, no window)."""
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
