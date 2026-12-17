"""GrabIt Downloads page — live job cards.

Each card mirrors the v1.0 mockup: name + status chip, source URL, a
16-segment progress bar (visual proof of the segmented engine), size /
percent, per-file speed and ETA, plus Pause / Cancel / Remove controls.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QLineEdit, QProgressBar, QPushButton,
    QScrollArea, QVBoxLayout, QWidget,
)

from . import theme
from .engine import State

SEGMENTS = 16
ACTIVE = ("pending", "running", "paused", "error")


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


CHIP = {
    "running": ("Running", "accent_soft", "accent_text"),
    "pending": ("Queued", "track", "text_2"),
    "paused": ("Paused", "amber_soft", "amber"),
    "error": ("Error", "red_soft", "red"),
}


class SegmentBar(QFrame):
    """16-cell segmented progress bar; fill follows overall progress."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(14)
        self._frac = 0.0
        self._state = "running"
        self._indeterminate = False

    def set_state(self, frac: float, state: str, indeterminate: bool = False):
        self._frac = max(0.0, min(1.0, frac))
        self._state = state
        self._indeterminate = indeterminate
        self.update()

    def paintEvent(self, _ev) -> None:
        t = theme.THEMES[theme.current()]
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        gap = 3
        cell = (w - (SEGMENTS - 1) * gap) / SEGMENTS
        fill = t["accent"]
        if self._state == "paused":
            fill = t["amber"]
        elif self._state == "error":
            fill = t["red"]
        for i in range(SEGMENTS):
            x = i * (cell + gap)
            if self._indeterminate:
                f = 0.55 if self._state == "running" else 1.0
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(t["track"]) if f < 1 else QColor(fill))
                p.drawRoundedRect(int(x), 0, max(2, int(cell * f)), h, 3, 3)
                continue
            f = max(0.0, min(1.0, self._frac * SEGMENTS - i))
            p.setPen(Qt.NoPen)
            if f <= 0:
                p.setBrush(QColor(t["track"]))
                p.drawRoundedRect(int(x), 0, int(cell), h, 3, 3)
            else:
                p.setBrush(QColor(fill))
                p.drawRoundedRect(int(x), 0, max(2, int(cell * f)), h, 3, 3)
        p.end()


class JobCard(QFrame):
    def __init__(self, win, dl, parent=None):
        super().__init__(parent)
        self.win = win
        self.setObjectName("card")
        self.setFixedHeight(122)

        v = QVBoxLayout(self)
        v.setContentsMargins(16, 12, 16, 10)
        v.setSpacing(7)

        top = QHBoxLayout()
        top.setSpacing(8)
        self.name = QLabel(dl.filename)
        self.name.setStyleSheet("font-weight:600; font-size:14px;")
        self.name.setToolTip(dl.url)
        self.chip = QLabel()
        self.chip.setFixedHeight(20)
        top.addWidget(self.name, 1)
        top.addWidget(self.chip)

        self.url = QLabel(dl.url)
        self.url.setObjectName("muted")

        self.bar = SegmentBar()

        stats = QHBoxLayout()
        stats.setSpacing(8)
        self.size = QLabel("")
        self.size.setObjectName("statnote")
        self.speed = QLabel("")
        self.speed.setObjectName("statnote")
        stats.addStretch(1)
        stats.addWidget(self.size)
        stats.addSpacing(14)
        stats.addWidget(self.speed)

        btns = QHBoxLayout()
        btns.setSpacing(8)
        btns.addStretch(1)
        self.btn_a = QPushButton()
        self.btn_a.setObjectName("side")
        self.btn_a.setFixedHeight(28)
        self.btn_b = QPushButton("Cancel")
        self.btn_b.setObjectName("side")
        self.btn_b.setFixedHeight(28)
        self.btn_r = QPushButton("Remove")
        self.btn_r.setObjectName("side")
        self.btn_r.setFixedHeight(28)
        btns.addWidget(self.btn_a)
        btns.addWidget(self.btn_b)
        btns.addWidget(self.btn_r)

        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(3)

        v.addLayout(top)
        v.addWidget(self.url)
        v.addWidget(self.bar)
        v.addLayout(stats)
        v.addLayout(btns)
        v.addWidget(self.progress)

        self.btn_a.clicked.connect(self._on_a)
        self.btn_b.clicked.connect(self._on_b)
        self.btn_r.clicked.connect(lambda: self.win.act("remove", dl))
        self._dl = dl
        self.update(dl)

    def _on_a(self) -> None:
        dl = self._dl
        self.win.act("resume" if dl.state.value == "paused" else "pause", dl)

    def _on_b(self) -> None:
        dl = self._dl
        if dl.state.value == "error":
            self._retry(dl)
        else:
            self.win.act("cancel", dl)

    def update(self, dl) -> None:
        self._dl = dl
        st = dl.state.value
        self.name.setText(dl.filename)
        label, bg, fg = CHIP.get(st, ("", "track", "text_2"))
        self.chip.setText(label)
        self.chip.setStyleSheet(
            f"background:{bg}; color:{fg}; border-radius:5px;"
            f"padding:0 8px; font-size:11px; font-weight:600;")
        self.url.setText(dl.url)

        frac = (dl.done / dl.total_size) if dl.total_size > 0 else 0.0
        indet = dl.total_size <= 0
        self.bar.set_state(frac, st if st in ("running", "paused", "error") else "pending",
                           indeterminate=indet)
        pct = int(frac * 100)
        if dl.total_size > 0:
            self.size.setText(f"{pct}%   {fmt(dl.done)} / {fmt(dl.total_size)}")
        else:
            self.size.setText(f"{fmt(dl.done)}")
        if st == "running" and dl.speed > 0:
            eta = ((dl.total_size - dl.done) / dl.speed) if dl.total_size > 0 else -1
            self.speed.setText(f"↓ {fmt(dl.speed)}/s   ETA {fmt_eta(eta)}")
        elif st == "error":
            self.speed.setText(dl.error or "Failed")
        elif st == "paused":
            self.speed.setText("paused")
        elif st == "pending":
            self.speed.setText("waiting…")
        else:
            self.speed.setText("↓ 0 B/s")

        # controls: media (yt-dlp) jobs only get Cancel; errors get Retry/Remove
        self.btn_r.setVisible(st == "error")
        if st == "error":
            self.btn_a.hide()
            self.btn_b.setText("Retry")
        else:
            self.btn_b.setText("Cancel")
            if st == "paused":
                self.btn_a.show()
                self.btn_a.setText("Resume")
            elif st == "running" and not dl.is_media:
                self.btn_a.show()
                self.btn_a.setText("Pause")
            else:
                self.btn_a.hide()
        self.progress.setValue(int(frac * 1000))

    def _retry(self, dl) -> None:
        url, fn, ref = dl.url, dl.filename, dl.meta.get("referer", "")
        self.win.act("remove", dl)
        self.win.add_url(url, filename=fn, referer=ref)


class DownloadsPage(QWidget):
    def __init__(self, win, mgr, parent=None):
        super().__init__(parent)
        self.win = win
        self.mgr = mgr
        self._cards: dict[str, JobCard] = {}
        self._order: list[str] = []
        self._q = ""

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 22, 28, 14)
        root.setSpacing(12)

        head = QHBoxLayout()
        head.setSpacing(10)
        title = QLabel("Downloads")
        title.setObjectName("title")
        self.count = QLabel("")
        self.count.setObjectName("muted")
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search downloads…")
        self.search.setFixedWidth(250)
        self.search.textChanged.connect(self._on_search)
        head.addWidget(title)
        head.addWidget(self.count)
        head.addStretch(1)
        head.addWidget(self.search)
        root.addLayout(head)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.holder = QWidget()
        self.list_v = QVBoxLayout(self.holder)
        self.list_v.setContentsMargins(0, 0, 6, 0)
        self.list_v.setSpacing(10)
        self.empty = QLabel("No active downloads\nPaste a URL in the blue button, or let your browser send one over.")
        self.empty.setObjectName("muted")
        self.empty.setAlignment(Qt.AlignCenter)
        self.empty.setFixedHeight(180)
        self.list_v.addWidget(self.empty)
        self.list_v.addStretch(1)
        self.scroll.setWidget(self.holder)
        root.addWidget(self.scroll, 1)

    def _on_search(self, text: str) -> None:
        self._q = text.strip().lower()
        self.refresh()

    def refresh(self) -> None:
        jobs = [j for j in self.mgr.list() if j.state.value in ACTIVE]
        if self._q:
            jobs = [j for j in jobs
                    if self._q in j.filename.lower() or self._q in j.url.lower()]
        # running first, then by id (stable)
        jobs.sort(key=lambda j: (j.state.value != "running", j.id))
        seen = set()
        for j in jobs:
            seen.add(j.id)
            card = self._cards.get(j.id)
            if card is None:
                card = JobCard(self.win, j)
                self._cards[j.id] = card
                self.list_v.insertWidget(len(self._cards), card)
            else:
                card.update(j)
        # keep visual order in sync (re-adding a widget moves it within the layout)
        order = [j.id for j in jobs]
        if order != self._order:
            for jid in order:
                self.list_v.addWidget(self._cards[jid])
            self._order = order
        for jid, card in list(self._cards.items()):
            if jid not in seen:
                del self._cards[jid]
                self.list_v.removeWidget(card)
                card.deleteLater()
        self.empty.setVisible(not jobs)
        self.count.setText(f"{len(jobs)} active" if jobs else "")
