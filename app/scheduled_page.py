"""GrabIt Scheduled page — downloads waiting for their start time.

A job shows here while its start_at is in the future (state pending);
when the time arrives the engine starts it and it moves to Downloads.
Cards carry the scheduled time, a live countdown, and Start now /
Cancel actions.
"""
from __future__ import annotations

import time

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
    QScrollArea, QVBoxLayout, QWidget,
)

from .widgets import file_icon_pixmap, host_of


def fmt_countdown(secs: float) -> str:
    secs = max(0, int(secs))
    d, rem = divmod(secs, 86400)
    h, rem = divmod(rem, 3600)
    m, s = divmod(rem, 60)
    if d:
        return f"{d}d {h:02d}h {m:02d}m"
    if h:
        return f"{h}h {m:02d}m {s:02d}s"
    if m:
        return f"{m}m {s:02d}s"
    return f"{s}s"


def fmt_at(ts: float) -> str:
    if not ts:
        return ""
    now = time.time()
    if now - ts < 86400 and \
            time.strftime("%Y%m%d", time.localtime(ts)) == \
            time.strftime("%Y%m%d", time.localtime(now)):
        return f"Today {time.strftime('%H:%M', time.localtime(ts))}"
    return time.strftime("%b %d, %H:%M", time.localtime(ts))


class SchedCard(QFrame):
    def __init__(self, win, dl, parent=None):
        super().__init__(parent)
        self.win = win
        self.setObjectName("card")
        self.setFixedHeight(92)

        v = QVBoxLayout(self)
        v.setContentsMargins(16, 12, 16, 12)
        v.setSpacing(7)

        top = QHBoxLayout()
        top.setSpacing(8)
        self.icon = QLabel()
        self.icon.setFixedSize(30, 30)
        self.name = QLabel(dl.filename)
        self.name.setStyleSheet("font-weight:600; font-size:14px;")
        self.name.setToolTip(dl.url)
        chip = QLabel("Scheduled")
        chip.setStyleSheet(
            "background:rgba(251,191,36,0.14); color:#fbbf24;"
            "border-radius:5px; padding:0 8px; font-size:11px; "
            "font-weight:600;")
        top.addWidget(self.icon)
        top.addWidget(self.name, 1)
        top.addWidget(chip)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.info = QLabel("")
        self.info.setObjectName("statnote")
        row.addWidget(self.info, 1)
        row.addWidget(self._btn("Start now", self._start_now))
        row.addWidget(self._btn("Cancel", self._cancel))
        v.addLayout(top)
        v.addLayout(row)

        self._dl = dl
        self.update(dl)

    def _btn(self, text: str, slot) -> QPushButton:
        b = QPushButton(text)
        b.setObjectName("side")
        b.setFixedHeight(26)
        b.clicked.connect(slot)
        return b

    def update(self, dl) -> None:
        self._dl = dl
        self.icon.setPixmap(file_icon_pixmap(dl.filename, 30))
        self.name.setText(dl.filename)
        start_at = float(dl.meta.get("start_at", 0) or 0)
        left = start_at - time.time()
        self.info.setText(
            f"At {fmt_at(start_at)}   ·   in {fmt_countdown(left)}   ·   "
            f"{host_of(dl.url)}")

    def _start_now(self) -> None:
        self.win.act("start_now", self._dl)

    def _cancel(self) -> None:
        dl = self._dl
        ans = QMessageBox.question(
            self.win, "Cancel scheduled download",
            f"Remove “{dl.filename}” from the schedule?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if ans != QMessageBox.Yes:
            return
        self.win.act("remove", dl)


class ScheduledPage(QWidget):
    def __init__(self, win, mgr, parent=None):
        super().__init__(parent)
        self.win = win
        self.mgr = mgr
        self._cards: dict[str, SchedCard] = {}
        self._q = ""

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 22, 28, 14)
        root.setSpacing(12)

        head = QHBoxLayout()
        head.setSpacing(10)
        tt = QVBoxLayout()
        tt.setSpacing(2)
        title = QLabel("Scheduled")
        title.setObjectName("title")
        sub = QLabel("Downloads that start later — on the quiet hours.")
        sub.setObjectName("subtitle")
        tt.addWidget(title)
        tt.addWidget(sub)
        head.addLayout(tt)
        head.addStretch(1)
        self.count = QLabel("")
        self.count.setObjectName("muted")
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search scheduled…")
        self.search.setFixedWidth(220)
        self.search.textChanged.connect(self._on_search)
        head.addWidget(self.count)
        head.addWidget(self.search)
        root.addLayout(head)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.holder = QWidget()
        self.list_v = QVBoxLayout(self.holder)
        self.list_v.setContentsMargins(0, 0, 6, 0)
        self.list_v.setSpacing(10)
        self.empty = QLabel(
            "Nothing scheduled\n"
            "Pick a start time in “New download” to queue a download "
            "for later.")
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

    def _jobs(self) -> list:
        now = time.time()
        jobs = [j for j in self.mgr.list()
                if j.state.value in ("pending", "running")
                and not j.is_media
                and float(j.meta.get("start_at", 0) or 0) > now]
        if self._q:
            jobs = [j for j in jobs
                    if self._q in j.filename.lower()
                    or self._q in j.url.lower()]
        jobs.sort(key=lambda j: float(j.meta.get("start_at", 0) or 0))
        return jobs

    def refresh(self) -> None:
        jobs = self._jobs()
        seen = set()
        for j in jobs:
            seen.add(j.id)
            card = self._cards.get(j.id)
            if card is None:
                card = SchedCard(self.win, j)
                self._cards[j.id] = card
                self.list_v.insertWidget(len(self._cards), card)
            else:
                card.update(j)
        for jid, card in list(self._cards.items()):
            if jid not in seen:
                del self._cards[jid]
                self.list_v.removeWidget(card)
                card.deleteLater()
        self.empty.setVisible(not jobs)
        self.count.setText(f"{len(jobs)} scheduled" if jobs else "")
        if hasattr(self.win, "nav_counts"):
            self.win.nav_counts["scheduled"].setText(str(len(jobs)))
