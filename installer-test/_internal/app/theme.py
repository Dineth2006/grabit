"""GrabIt theme system — v1.0 palettes measured 1:1 from C:\\dev\\grabit-design.

Tokens live in design-tokens.md (source of truth). All colors come from the
mockups; widgets use semantic QSS object names (#sidebar, #card, #go, #seg,
#pill, ...) so switching themes is just `app.setStyleSheet(build_qss(t))`.

API (used by gui.py / downloads_page.py — do not break):
    THEMES[name]  -> palette dict   (all old keys preserved, new ones added)
    apply(app, name), current(), resolve(name), system_theme(), build_qss(t)
"""
from __future__ import annotations

import sys

FONT = "Inter, 'Segoe UI Variable Text', 'Segoe UI', sans-serif"

# ---------- palettes (measured from the mockups) ----------

DARK: dict = {
    "bg": "#15171c",          # window bg
    "panel": "#191c23",       # sidebar
    "card": "#20232b",        # stat cards, modal, connection panel
    "card_hover": "#22252e",
    "row": "#1b1d24",         # table rows, thread tiles, inputs
    "row_hover": "#22252e",
    "row_active": "#2b3152",  # selected row / active nav (indigo tint)
    "inset": "#14161b",
    "border": "#262a35",
    "border_strong": "#333848",
    "text": "#f5f6f8",
    "text_2": "#a8abb3",
    "text_3": "#6b6f7a",
    "accent": "#6366f1",
    "accent_hover": "#7c7ff5",
    "accent_soft": "rgba(99, 102, 241, 0.14)",
    "accent_tint": "#2b3152",
    "accent_text": "#a5a8ff",
    "green": "#34d399",
    "green_soft": "rgba(52, 211, 153, 0.14)",
    "green_tint": "#203a33",
    "amber": "#fbbf24",
    "amber_soft": "rgba(251, 191, 36, 0.14)",
    "amber_tint": "#3a2f16",
    "red": "#f87171",
    "red_soft": "rgba(248, 113, 113, 0.14)",
    "red_tint": "#3b1e22",
    "track": "#262a35",
    "input_bg": "#1b1d24",
}

LIGHT: dict = {
    "bg": "#ffffff",
    "panel": "#f5f6f8",
    "card": "#ffffff",
    "card_hover": "#f0f1f4",
    "row": "#f7f8fa",
    "row_hover": "#f0f1f4",
    "row_active": "#edf0ff",
    "inset": "#f1f2f5",
    "border": "#e5e7ec",
    "border_strong": "#d4d7e0",
    "text": "#16181d",
    "text_2": "#5c6068",
    "text_3": "#9a9ea8",
    "accent": "#6366f1",
    "accent_hover": "#4f46e5",
    "accent_soft": "rgba(99, 102, 241, 0.10)",
    "accent_tint": "#edf0ff",
    "accent_text": "#4f46e5",
    "green": "#10b981",
    "green_soft": "rgba(16, 185, 129, 0.12)",
    "green_tint": "#eaf6f0",
    "amber": "#d97706",
    "amber_soft": "rgba(217, 119, 6, 0.12)",
    "amber_tint": "#fdf3e2",
    "red": "#dc2626",
    "red_soft": "rgba(220, 38, 38, 0.10)",
    "red_tint": "#fdecec",
    "track": "#e5e7ec",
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
        font-family: {FONT};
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
    QFrame#cardFlat {{ background: {t["card"]}; border: 1px solid {t["border"]}; border-radius: 12px; }}
    QFrame#banner {{
        background: {t["green_tint"]};
        border: 1px solid {t["green_soft"]};
        border-radius: 12px;
    }}
    QFrame#seg {{ background: {t["row"]}; border: 1px solid {t["border"]}; border-radius: 8px; }}
    QFrame#hline {{ background: {t["border"]}; }}
    QFrame#modalCard {{
        background: {t["card"]};
        border: 1px solid {t["border_strong"]};
        border-radius: 14px;
    }}
    QFrame#bannerCard {{
        background: {t["card"]};
        border: 1px solid {t["border"]};
        border-radius: 12px;
    }}

    /* ---- text helpers (set via setObjectName) ---- */
    QLabel#title    {{ font-size: 28px; font-weight: 700; letter-spacing: -0.01em; }}
    QLabel#subtitle {{ color: {t["text_2"]}; font-size: 13px; }}
    QLabel#section  {{ font-size: 15px; font-weight: 600; }}
    QLabel#label    {{ color: {t["text_3"]}; font-size: 11px; font-weight: 600;
                       letter-spacing: 0.05em; }}
    QLabel#stat     {{ font-size: 30px; font-weight: 700; }}
    QLabel#statnote {{ color: {t["text_2"]}; font-size: 11px; }}
    QLabel#muted    {{ color: {t["text_3"]}; font-size: 12px; }}
    QLabel#accent   {{ color: {t["accent_text"]}; }}
    QLabel#ok       {{ color: {t["green"]}; font-size: 12px; font-weight: 600; }}
    QLabel#warn     {{ color: {t["amber"]}; font-size: 12px; font-weight: 600; }}
    QLabel#err      {{ color: {t["red"]}; font-size: 12px; font-weight: 600; }}

    /* ---- buttons ---- */
    QPushButton {{
        background: {t["row_hover"]};
        border: 1px solid {t["border"]};
        border-radius: 8px;
        padding: 8px 14px;
        font-weight: 600;
        min-height: 18px;
    }}
    QPushButton:hover {{ background: {t["track"]}; border-color: {t["border_strong"]}; }}
    QPushButton:disabled {{ color: {t["text_3"]}; }}
    QPushButton#go {{
        background: {t["accent"]};
        border: none;
        color: #ffffff;
    }}
    QPushButton#go:hover {{ background: {t["accent_hover"]}; }}
    QPushButton#flat {{ background: transparent; border: none; color: {t["text_2"]}; }}
    QPushButton#flat:hover {{ background: {t["row_hover"]}; color: {t["text"]}; }}
    QPushButton#link {{ background: transparent; border: none; color: {t["accent_text"]}; padding: 2px 4px; }}
    QPushButton#link:hover {{ color: {t["accent"]}; text-decoration: underline; }}
    QPushButton#side {{
        background: transparent; border: none; text-align: left;
        padding: 8px 12px; border-radius: 8px; color: {t["text_2"]};
        font-weight: 500;
    }}
    QPushButton#side:hover {{ background: {t["row_hover"]}; color: {t["text"]}; }}
    QPushButton#sideActive {{
        background: {t["row_active"]};
        color: {t["accent_text"]};
        font-weight: 600;
    }}
    QPushButton#iconBtn {{
        background: transparent; border: none; border-radius: 6px;
        padding: 4px; min-width: 20px; min-height: 20px; color: {t["text_3"]};
    }}
    QPushButton#iconBtn:hover {{ background: {t["row_hover"]}; color: {t["text"]}; }}

    /* ---- inputs ---- */
    QLineEdit, QComboBox, QPlainTextEdit, QTextEdit {{
        background: {t["input_bg"]};
        border: 1px solid {t["border"]};
        border-radius: 8px;
        padding: 7px 10px;
        selection-background-color: {t["accent"]};
        selection-color: #ffffff;
    }}
    QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus, QTextEdit:focus {{
        border: 1px solid {t["accent"]};
    }}
    QLineEdit::placeholder {{ color: {t["text_3"]}; }}
    QComboBox::drop-down {{ border: none; width: 24px; }}
    QComboBox QAbstractItemView {{
        background: {t["card"]}; border: 1px solid {t["border_strong"]};
        selection-background-color: {t["row_active"]};
        selection-color: {t["text"]};
        border-radius: 8px;
    }}
    QCheckBox {{ spacing: 8px; background: transparent; }}
    QCheckBox::indicator {{
        width: 36px; height: 20px; border-radius: 10px;
        border: 1px solid {t["border_strong"]}; background: {t["track"]};
    }}
    QCheckBox::indicator:checked {{ background: {t["accent"]}; border-color: {t["accent"]}; }}

    /* ---- progress ---- */
    QProgressBar {{
        background: {t["track"]};
        border: none; border-radius: 2px;
        min-height: 4px; max-height: 4px;
        text-align: center; font-size: 0px;
    }}
    QProgressBar::chunk {{ background: {t["accent"]}; border-radius: 2px; }}

    /* ---- filter tabs (segmented) ---- */
    QTabBar {{ background: transparent; }}
    QTabBar::tab {{
        background: transparent;
        color: {t["text_2"]};
        padding: 7px 14px; margin: 2px;
        border: 1px solid transparent;
        border-radius: 6px; font-weight: 600; font-size: 12px;
    }}
    QTabBar::tab:selected {{ background: {t["card"]}; color: {t["text"]};
        border: 1px solid {t["border"]}; }}
    QTabBar::tab:hover:!selected {{ background: {t["row_hover"]}; }}

    /* ---- table (downloads list) ---- */
    QTableWidget {{
        background: transparent; border: none;
        gridline-color: transparent;
    }}
    QTableWidget::item {{ background: transparent; padding: 0; }}
    QTableWidget::item:selected {{ background: {t["row_active"]}; color: {t["text"]}; }}
    QHeaderView::section {{
        background: transparent; border: none;
        color: {t["text_3"]}; font-size: 10px; font-weight: 700;
        letter-spacing: 0.05em; padding: 8px 10px;
    }}
    QTableView {{ selection-background-color: {t["row_active"]}; }}

    /* ---- status bar / menu / scrollbars ---- */
    QStatusBar {{ background: {t["bg"]}; border-top: 1px solid {t["border"]};
                  color: {t["text_2"]}; font-size: 11px; }}
    QMenu {{
        background: {t["card"]}; border: 1px solid {t["border_strong"]};
        border-radius: 10px; padding: 6px;
    }}
    QMenu::item {{ padding: 7px 18px; border-radius: 6px; background: transparent; }}
    QMenu::item:selected {{ background: {t["row_active"]}; color: {t["text"]}; }}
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
