"""Shared v1.0 widgets: sparkline, speed chart, file-type icons, status pills.

All painters read theme.THEMES[theme.current()] at paint time, so theme
switches restyle them automatically.
"""
from __future__ import annotations

from urllib.parse import urlparse

from PySide6.QtCore import Qt, QPointF
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap, QLinearGradient
from PySide6.QtWidgets import QLabel, QFrame, QWidget

from . import theme

# ---------- format helpers (single source for pages) ----------

def fmt(n: float) -> str:
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or u == "TB":
            return f"{int(n)} B" if u == "B" else f"{n:3.1f} {u}"
        n /= 1024
    return f"{n:.1f} TB"


def fmt_eta(sec: float) -> str:
    if sec <= 0 or sec > 10 * 3600:
        return "—"
    sec = int(sec)
    if sec < 60:
        return f"{sec}s"
    m, s = divmod(sec, 60)
    if m < 60:
        return f"{m}m {s:02d}s"
    return f"{m // 60}h {m % 60:02d}m"


def host_of(url: str) -> str:
    try:
        return urlparse(url).netloc
    except ValueError:
        return url


# ---------- file-type icon squares (mockup: tinted square + line glyph) ----------

TYPE_COLORS = {
    "iso": "#6366f1", "exe": "#6366f1", "msi": "#6366f1", "dmg": "#6366f1",
    "zip": "#6366f1", "rar": "#6366f1", "7z": "#6366f1", "tar": "#6366f1",
    "gz": "#6366f1",
    "mp4": "#fbbf24", "mkv": "#fbbf24", "mov": "#fbbf24", "webm": "#fbbf24",
    "avi": "#fbbf24", "mp3": "#34d399", "wav": "#34d399", "flac": "#34d399",
    "pdf": "#f87171", "doc": "#3b82f6", "docx": "#3b82f6", "txt": "#3b82f6",
    "md": "#3b82f6", "xls": "#3b82f6", "png": "#a855f7", "jpg": "#a855f7",
    "jpeg": "#a855f7", "gif": "#a855f7", "webp": "#a855f7", "fig": "#a855f7",
}
DEFAULT_COLOR = "#6366f1"


def type_color(filename: str) -> str:
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    return TYPE_COLORS.get(ext, DEFAULT_COLOR)


def file_icon_pixmap(filename: str, size: int = 36, color: str | None = None) -> QPixmap:
    """Tinted rounded square with a white file-line glyph (mockup style)."""
    color = color or type_color(filename)
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    c = QColor(color)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(c.red(), c.green(), c.blue(), 28))  # ~12% tint
    p.drawRoundedRect(0, 0, size, size, size * 0.22, size * 0.22)
    pen = QPen(QColor(c.red(), c.green(), c.blue()), max(1.2, size * 0.055))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    u = size / 36.0  # unit scale from the 36px reference
    # document outline with folded corner
    x0, y0, x1, y1 = 10 * u, 7 * u, 26 * u, 29 * u
    fold = 5 * u
    path_pts = [
        QPointF(x0, y0), QPointF(x1 - fold, y0), QPointF(x1, y0 + fold),
        QPointF(x1, y1), QPointF(x0, y1), QPointF(x0, y0),
    ]
    from PySide6.QtGui import QPolygonF
    p.drawPolyline(QPolygonF(path_pts))
    p.drawLine(QPointF(x1 - fold, y0), QPointF(x1 - fold, y0 + fold))
    p.drawLine(QPointF(x1 - fold, y0 + fold), QPointF(x1, y0 + fold))
    # text lines
    p.drawLine(QPointF(13.5 * u, 15 * u), QPointF(22.5 * u, 15 * u))
    p.drawLine(QPointF(13.5 * u, 19 * u), QPointF(22.5 * u, 19 * u))
    p.drawLine(QPointF(13.5 * u, 23 * u), QPointF(19.5 * u, 23 * u))
    p.end()
    return pm


# ---------- status pill ----------

PILL = {
    "running":  ("Downloading", "accent_tint", "accent_text"),
    "pending":  ("Queued", "track", "text_2"),
    "paused":   ("Paused", "amber_tint", "amber"),
    "error":    ("Link expired", "red_tint", "red"),
    "finished": ("Complete", "green_tint", "green"),
    "cancelled": ("Cancelled", "track", "text_2"),
}


def make_pill(state: str, text: str | None = None) -> QLabel:
    label, bg, fg = PILL.get(state, ("", "track", "text_2"))
    pill = QLabel(text or label)
    pill.setFixedHeight(22)
    pill.setStyleSheet(
        f"background:{theme.THEMES[theme.current()][bg]};"
        f"color:{theme.THEMES[theme.current()][fg]};"
        f"border-radius:6px; padding:0 9px; font-size:11px; font-weight:600;")
    return pill


def update_pill(pill: QLabel, state: str) -> None:
    label, bg, fg = PILL.get(state, ("", "track", "text_2"))
    pill.setText(label)
    pill.setStyleSheet(
        f"background:{theme.THEMES[theme.current()][bg]};"
        f"color:{theme.THEMES[theme.current()][fg]};"
        f"border-radius:6px; padding:0 9px; font-size:11px; font-weight:600;")


# ---------- sparkline (stat card: 20 speed bars) ----------

class Sparkline(QWidget):
    def __init__(self, bars: int = 20, parent=None):
        super().__init__(parent)
        self._bars = bars
        self._data: list[float] = []
        self.setFixedHeight(30)
        self.setMinimumWidth(64)

    def set_data(self, data: list[float]) -> None:
        self._data = list(data)[-self._bars:]
        self.update()

    def paintEvent(self, _ev) -> None:
        t = theme.THEMES[theme.current()]
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        n = self._bars
        gap = 3
        bw = (w - (n - 1) * gap) / n
        mx = max(self._data) if self._data else 0.0
        p.setPen(Qt.NoPen)
        for i in range(n):
            v = self._data[i] if i < len(self._data) else 0.0
            bh = int((v / mx) * (h - 4)) if mx > 0 else 0
            x = i * (bw + gap)
            p.setBrush(QColor(t["accent"]))
            p.setOpacity(0.75 if (i < len(self._data)) else 0.25)
            p.drawRoundedRect(int(x), h - max(3, bh), max(3, int(bw)), max(3, bh), 2, 2)
        p.setOpacity(1.0)
        p.end()


# ---------- speed chart (transfer details: 60 s line + gradient fill) ----------

class SpeedChart(QWidget):
    def __init__(self, seconds: int = 60, parent=None):
        super().__init__(parent)
        self._sec = seconds
        self._data: list[float] = []
        self.setMinimumHeight(150)

    def set_data(self, data: list[float]) -> None:
        self._data = list(data)[-self._sec:]
        self.update()

    def paintEvent(self, _ev) -> None:
        t = theme.THEMES[theme.current()]
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        pad_l, pad_r, pad_t, pad_b = 40, 10, 12, 22
        pw, ph = w - pad_l - pad_r, h - pad_t - pad_b
        mx = max(self._data) if self._data else 0.0
        step = 10 * 1024 * 1024
        if mx > 0:
            import math
            step = 10 ** math.ceil(math.log10(max(mx, 1))) / 2
            mx = max(mx, step * 2)
        # gridlines + y labels
        p.setPen(QPen(QColor(t["border"]), 1))
        p.setFont(self.font())
        ylabs = 4
        for i in range(ylabs + 1):
            y = pad_t + ph - i * ph / ylabs
            p.drawLine(int(pad_l), int(y), int(pad_l + pw), int(y))
            val = mx * i / ylabs
            txt = fmt(val).replace(" ", "") if val >= 1024 else f"{int(val)}"
            p.setPen(QColor(t["text_3"]))
            p.drawText(2, int(y) - 7, pad_l - 6, 14,
                       Qt.AlignRight | Qt.AlignVCenter, txt)
        # x labels
        p.setPen(QColor(t["text_3"]))
        p.drawText(int(pad_l), h - 16, 40, 14, Qt.AlignLeft, f"{self._sec}s ago")
        p.drawText(int(pad_l + pw // 2), h - 16, 60, 14, Qt.AlignCenter, "30s")
        p.drawText(int(pad_l + pw - 40), h - 16, 40, 14, Qt.AlignRight, "Now")
        if not self._data:
            p.end()
            return
        # line points (right-anchored: newest at right)
        n = self._sec
        pts = []
        for i, v in enumerate(self._data):
            x = pad_l + pw * (i + 1) / n
            y = pad_t + ph - (v / mx) * ph
            pts.append(QPointF(x, y))
        # gradient fill
        grad = QLinearGradient(0, pad_t, 0, pad_t + ph)
        ac = QColor(t["accent"])
        ac.setAlpha(64)
        ac2 = QColor(t["accent"])
        ac2.setAlpha(0)
        grad.setColorAt(0.0, ac)
        grad.setColorAt(1.0, ac2)
        p.setPen(Qt.NoPen)
        p.setBrush(grad)
        from PySide6.QtGui import QPolygonF
        poly = QPolygonF(pts)
        poly += [QPointF(pts[-1].x(), pad_t + ph), QPointF(pts[0].x(), pad_t + ph)]
        p.drawPolygon(poly)
        # line
        pen = QPen(QColor(t["accent"]), 2)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawPolyline(QPolygonF(pts))
        p.end()
