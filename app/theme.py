"""GrabIt theme system — dark/light palettes, QSS generation, system detection.

All colors come from the v1.0 mockups (C:\\dev\\grabit-design). Widgets use
semantic QSS object names (#sidebar, #card, #go, #flat, #side, ...) so a
theme switch is just `app.setStyleSheet(build_qss(THEMES[name]))`.
"""
from __future__ import annotations

import sys

# ---------- palettes ----------

DARK: dict = {
    "bg": "#0a0a0f",
    "panel": "#0e0e14",
    "card": "#14141c",
    "card_hover": "#191922",
    "border": "#23232f",
    "text": "#f5f5f7",
    "text_2": "#a1a1aa",
    "text_3": "#67677a",
    "accent": "#6366f1",
    "accent_hover": "#7d80f3",
    "accent_soft": "rgba(99, 102, 241, 0.14)",
    "accent_text": "#c7d2fe",
    "green": "#34d399",
    "green_soft": "rgba(52, 211, 153, 0.14)",
    "amber": "#fbbf24",
    "amber_soft": "rgba(251, 191, 36, 0.14)",
    "red": "#f87171",
    "red_soft": "rgba(248, 113, 113, 0.14)",
    "track": "#23232f",
    "input_bg": "#0f0f16",
}

LIGHT: dict = {
    "bg": "#f6f7f9",
    "panel": "#ffffff",
    "card": "#ffffff",
    "card_hover": "#f1f2f6",
    "border": "#e4e6ec",
    "text": "#111318",
    "text_2": "#5c6270",
    "text_3": "#9aa0ad",
    "accent": "#4f46e5",
    "accent_hover": "#6366f1",
    "accent_soft": "rgba(79, 70, 229, 0.10)",
    "accent_text": "#3730a3",
    "green": "#059669",
    "green_soft": "rgba(5, 150, 105, 0.12)",
    "amber": "#d97706",
    "amber_soft": "rgba(217, 119, 6, 0.12)",
    "red": "#dc2626",
    "red_soft": "rgba(220, 38, 38, 0.10)",
    "track": "#e4e6ec",
    "input_bg": "#ffffff",
}

THEMES = {"dark": DARK, "light": LIGHT}


def system_theme() -> str:
    """Follow the Windows app theme ('light'/'dark'); 'dark' fallback."""
    if sys.platform != "win32":
        return "dark"
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            val, _ = winreg.QueryValueEx(k, "AppsUseLightTheme")
        return "light" if int(val) == 1 else "dark"
    except OSError:
        return "dark"


# ---------- QSS ----------

def build_qss(t: dict) -> str:
    return f"""
    * {{ outline: none; }}
    QWidget {{
        background: {t["bg"]};
        color: {t["text"]};
        font-family: 'Segoe UI Variable', 'Segoe UI', sans-serif;
        font-size: 13px;
    }}
    QMainWindow, QDialog {{ background: {t["bg"]}; }}

    /* ---- panels & cards ---- */
    QFrame#sidebar {{ background: {t["panel"]}; border-right: 1px solid {t["border"]}; }}
    QFrame#content  {{ background: {t["bg"]}; }}
    QFrame#card {{
        background: {t["card"]};
        border: 1px solid {t["border"]};
        border-radius: 12px;
    }}
    QFrame#card:hover {{ background: {t["card_hover"]}; }}
    QFrame#banner {{
        background: {t["green_soft"]};
        border: 1px solid {t["green"]};
        border-radius: 10px;
    }}

    /* ---- text helpers (set via setObjectName) ---- */
    QLabel#title    {{ font-size: 22px; font-weight: 700; }}
    QLabel#subtitle {{ color: {t["text_2"]}; font-size: 13px; }}
    QLabel#label    {{ color: {t["text_2"]}; font-size: 11px; font-weight: 600;
                       letter-spacing: 0.08em; }}
    QLabel#stat     {{ font-size: 24px; font-weight: 700; }}
    QLabel#statnote {{ color: {t["text_2"]}; font-size: 11px; }}
    QLabel#muted    {{ color: {t["text_3"]}; font-size: 12px; }}
    QLabel#accent   {{ color: {t["accent_text"]}; }}

    /* ---- buttons ---- */
    QPushButton {{
        background: {t["card_hover"]};
        border: 1px solid {t["border"]};
        border-radius: 8px;
        padding: 7px 14px;
        font-weight: 600;
    }}
    QPushButton:hover {{ background: {t["track"]}; }}
    QPushButton:disabled {{ color: {t["text_3"]}; }}
    QPushButton#go {{
        background: {t["accent"]};
        border: none;
        color: #ffffff;
    }}
    QPushButton#go:hover {{ background: {t["accent_hover"]}; }}
    QPushButton#flat {{ background: transparent; border: none; }}
    QPushButton#flat:hover {{ background: {t["card_hover"]}; }}
    QPushButton#side {{
        background: transparent; border: none; text-align: left;
        padding: 8px 12px; border-radius: 8px; color: {t["text_2"]};
        font-weight: 500;
    }}
    QPushButton#side:hover {{ background: {t["card_hover"]}; color: {t["text"]}; }}
    QPushButton#sideActive {{
        background: {t["accent_soft"]};
        color: {t["accent_text"]};
        font-weight: 600;
    }}

    /* ---- inputs ---- */
    QLineEdit, QComboBox {{
        background: {t["input_bg"]};
        border: 1px solid {t["border"]};
        border-radius: 8px;
        padding: 7px 10px;
        selection-background-color: {t["accent"]};
    }}
    QLineEdit:focus, QComboBox:focus {{ border: 1px solid {t["accent"]}; }}
    QComboBox::drop-down {{ border: none; width: 24px; }}
    QComboBox QAbstractItemView {{
        background: {t["card"]}; border: 1px solid {t["border"]};
        selection-background-color: {t["accent_soft"]};
    }}
    QCheckBox {{ spacing: 8px; }}
    QCheckBox::indicator {{
        width: 16px; height: 16px; border-radius: 5px;
        border: 1px solid {t["border"]}; background: {t["input_bg"]};
    }}
    QCheckBox::indicator:checked {{ background: {t["accent"]}; border-color: {t["accent"]}; }}

    /* ---- progress ---- */
    QProgressBar {{
        background: {t["track"]};
        border: none; border-radius: 4px;
        min-height: 8px; max-height: 8px;
        text-align: center; font-size: 10px;
    }}
    QProgressBar::chunk {{ background: {t["accent"]}; border-radius: 4px; }}

    /* ---- tabs (filter pills) ---- */
    QTabBar {{ background: transparent; }}
    QTabBar::tab {{
        background: transparent;
        color: {t["text_2"]};
        padding: 6px 12px; margin-right: 6px;
        border-radius: 8px; font-weight: 600; font-size: 12px;
    }}
    QTabBar::tab:selected {{ background: {t["accent_soft"]}; color: {t["accent_text"]}; }}
    QTabBar::tab:hover:!selected {{ background: {t["card_hover"]}; }}

    /* ---- table (downloads list) ---- */
    QTableWidget {{
        background: transparent; border: none;
        gridline-color: transparent;
    }}
    QTableWidget::item {{ background: transparent; padding: 0; border-bottom: 1px solid {t["border"]}; }}
    QTableWidget::item:selected {{ background: {t["accent_soft"]}; color: {t["text"]}; }}
    QHeaderView::section {{
        background: transparent; border: none;
        color: {t["text_3"]}; font-size: 10px; font-weight: 700;
        letter-spacing: 0.08em; padding: 8px 10px;
    }}
    QTableView {{ selection-background-color: {t["accent_soft"]}; }}

    /* ---- status bar / menu / scrollbars ---- */
    QStatusBar {{ background: {t["panel"]}; border-top: 1px solid {t["border"]};
                  color: {t["text_2"]}; font-size: 11px; }}
    QMenu {{
        background: {t["card"]}; border: 1px solid {t["border"]};
        border-radius: 10px; padding: 6px;
    }}
    QMenu::item {{ padding: 7px 18px; border-radius: 6px; }}
    QMenu::item:selected {{ background: {t["accent_soft"]}; color: {t["accent_text"]}; }}
    QToolTip {{
        background: {t["card"]}; color: {t["text"]};
        border: 1px solid {t["border"]}; padding: 6px 9px; border-radius: 6px;
    }}
    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
    QScrollBar::handle:vertical {{ background: {t["track"]}; border-radius: 4px; min-height: 30px; }}
    QScrollBar::handle:vertical:hover {{ background: {t["text_3"]}; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
    QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
    QScrollBar::handle:horizontal {{ background: {t["track"]}; border-radius: 4px; min-width: 30px; }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
    """


_current: str = "dark"


def apply(app, name: str) -> None:
    global _current
    _current = resolve(name)
    app.setStyleSheet(build_qss(THEMES[_current]))


def current() -> str:
    """Concrete theme name last applied ('dark' before any apply)."""
    return _current


def resolve(name: str) -> str:
    """'system' -> concrete name; unknown -> 'dark'."""
    if name == "system":
        return system_theme()
    return name if name in THEMES else "dark"
