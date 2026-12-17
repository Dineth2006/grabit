"""Register the bundled Inter font (1:1 typography with the mockups).

Works in dev (app/fonts/) and frozen builds — PyInstaller ships the whole
app/ dir as data, so the same path exists under _internal\\app\\fonts.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QFontDatabase

_registered: bool = False


def register() -> list[str]:
    """Load every .ttf/.otf next to this file. Returns family names found."""
    global _registered
    if _registered:
        return []
    base = Path(__file__).parent / "fonts"
    if not base.exists():
        return []
    families: list[str] = []
    for ext in ("*.ttf", "*.otf"):
        for f in sorted(base.glob(ext)):
            fid = QFontDatabase.addApplicationFont(str(f))
            if fid >= 0:
                families.extend(QFontDatabase.applicationFontFamilies(fid))
    _registered = True
    return families
