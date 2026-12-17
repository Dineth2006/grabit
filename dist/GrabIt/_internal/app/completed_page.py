"""GrabIt Completed page — finished jobs with open / folder / delete.

Cards are compact compared to active downloads: name + green chip,
size + finished-time + source, and file actions.
"""
from __future__ import annotations

import os
import platform
import subprocess
import sys
import time

from PySide6.QtCore import Qt, QUrl
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
    QScrollArea, QVBoxLayout, QWidget,
)

from .engine import State

DONE_STATES = ("finished",)


def fmt(n: float) -> str:
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or u == "TB":
            return f"{int(n)} B" if u == "B" else f"{n:3.1f} {u}"
        n /= 1024
    return f"{n:.1f} TB"


def fmt_when(ts: float) -> str:
    if not ts:
        return ""
    now = time.time()
    if now - ts < 86400 and time.strftime("%Y%m%d", time.localtime(ts)) == \
            time.strftime("%Y%m%d", time.localtime(now)):
        return f"Today {time.strftime('%H:%M', time.localtime(ts))}"
    return time.strftime("%b %d, %H:%M", time.localtime(ts))


def open_path(p: str) -> None:
    """Open a file or folder in the OS default handler."""
    if platform.system() == "Windows":
        os.startfile(p)  # type: ignore[attr-defined]
    elif platform.system() == "Darwin":
        subprocess.Popen(["open", p])
    else:
        subprocess.Popen(["xdg-open", p])


class CompletedCard(QFrame):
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
        self.name = QLabel(dl.filename)
        self.name.setStyleSheet("font-weight:600; font-size:14px;")
        self.name.setToolTip(dl.url)
        chip = QLabel("Completed")
        chip.setStyleSheet(
            "background:" + "rgba(52,211,153,0.14)" + "; color:#34d399;"
            "border-radius:5px; padding:0 8px; font-size:11px; font-weight:600;")
        top.addWidget(self.name, 1)
        top.addWidget(chip)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.info = QLabel("")
        self.info.setObjectName("statnote")
        row.addWidget(self.info, 1)
        row.addWidget(self._btn("Open", self._open))
        row.addWidget(self._btn("Folder", self._folder))
        row.addWidget(self._btn("Delete", self._delete))
        v.addLayout(top)
        v.addLayout(row)

        self._dl = dl
        self.update(dl)

    def _btn(self, text, slot) -> QPushButton:
        b = QPushButton(text)
        b.setObjectName("side")
        b.setFixedHeight(26)
        b.clicked.connect(slot)
        return b

    def update(self, dl) -> None:
        self._dl = dl
        size = dl.total_size or dl.done
        bits = [fmt(size) if size else "—"]
        when = fmt_when(dl.finished_at)
        if when:
            bits.append(when)
        bits.append(dl.url[:60])
        self.info.setText("   ·   ".join(bits))
        self.name.setText(dl.filename)

    def _open(self) -> None:
        p = self._dl.path
        if p.exists():
            open_path(str(p))
        else:
            QMessageBox.information(self.win, "File missing",
                                    f"{p.name} is not in {self._dl.dest_dir}.")

    def _folder(self) -> None:
        open_path(self._dl.dest_dir)

    def _delete(self) -> None:
        dl = self._dl
        ans = QMessageBox.question(
            self.win, "Delete download",
            f"Delete “{dl.filename}” from disk and the list?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if ans != QMessageBox.Yes:
            return
        try:
            if dl.path.exists():
                dl.path.unlink()
        except OSError as e:
            QMessageBox.warning(self.win, "Delete failed", str(e))
            return
        self.win.act("remove", dl)


class CompletedPage(QWidget):
    def __init__(self, win, mgr, parent=None):
        super().__init__(parent)
        self.win = win
        self.mgr = mgr
        self._cards: dict[str, CompletedCard] = {}
        self._q = ""

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 22, 28, 14)
        root.setSpacing(12)

        head = QHBoxLayout()
        head.setSpacing(10)
        title = QLabel("Completed")
        title.setObjectName("title")
        self.count = QLabel("")
        self.count.setObjectName("muted")
        clear = QPushButton("Clear completed")
        clear.setObjectName("side")
        clear.setFixedHeight(30)
        clear.clicked.connect(self._clear)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search completed…")
        self.search.setFixedWidth(230)
        self.search.textChanged.connect(self._on_search)
        head.addWidget(title)
        head.addWidget(self.count)
        head.addStretch(1)
        head.addWidget(clear)
        head.addWidget(self.search)
        root.addLayout(head)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.holder = QWidget()
        self.list_v = QVBoxLayout(self.holder)
        self.list_v.setContentsMargins(0, 0, 6, 0)
        self.list_v.setSpacing(10)
        self.empty = QLabel("No completed downloads yet\nFinished files land here with one-click Open / Folder / Delete.")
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

    def _clear(self) -> None:
        if not self._cards:
            return
        ans = QMessageBox.question(
            self.win, "Clear completed",
            f"Remove {len(self._cards)} entries from the list? "
            "Files on disk are kept.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if ans != QMessageBox.Yes:
            return
        for jid in list(self._cards):
            dl = self.mgr.get(jid)
            if dl:
                self.win.act("remove", dl)
        self.refresh()

    def refresh(self) -> None:
        jobs = [j for j in self.mgr.list() if j.state.value in DONE_STATES]
        if self._q:
            jobs = [j for j in jobs
                    if self._q in j.filename.lower() or self._q in j.url.lower()]
        jobs.sort(key=lambda j: -(j.finished_at or j.created))
        seen = set()
        for j in jobs:
            seen.add(j.id)
            card = self._cards.get(j.id)
            if card is None:
                card = CompletedCard(self.win, j)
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
        self.count.setText(f"{len(jobs)} files" if jobs else "")
