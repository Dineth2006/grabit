"""GrabIt All files page — file browser for the download folder.

Scans the destination folder on disk (recursive, .part files
skipped), newest first: icon + name + folder chip, size · modified
· relative path, and Open / Folder / Delete actions.
"""
from __future__ import annotations

import os
import platform
import subprocess
import sys
import time
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
    QScrollArea, QVBoxLayout, QWidget,
)

from .widgets import file_icon_pixmap, fmt

SCAN_INTERVAL = 3.0  # seconds between disk scans (tick is 0.5 s)
SKIP_NAMES = {".git", ".venv", "__pycache__", ".grabit"}


def fmt_when(ts: float) -> str:
    if not ts:
        return ""
    now = time.time()
    if now - ts < 86400 and \
            time.strftime("%Y%m%d", time.localtime(ts)) == \
            time.strftime("%Y%m%d", time.localtime(now)):
        return f"Today {time.strftime('%H:%M', time.localtime(ts))}"
    return time.strftime("%b %d, %H:%M", time.localtime(ts))


def open_path(p: str) -> None:
    if platform.system() == "Windows":
        os.startfile(p)  # type: ignore[attr-defined]
    elif platform.system() == "Darwin":
        subprocess.Popen(["open", p])
    else:
        subprocess.Popen(["xdg-open", p])


def select_in_explorer(p: str) -> None:
    """Open the file's folder and select it."""
    if sys.platform == "win32":
        subprocess.Popen(["explorer", f"/select,{p}"])
    else:
        open_path(str(Path(p).parent))


class FileCard(QFrame):
    def __init__(self, win, f: dict, parent=None):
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
        self.icon.setPixmap(file_icon_pixmap(f["name"], 30))
        self.name = QLabel(f["name"])
        self.name.setStyleSheet("font-weight:600; font-size:14px;")
        self.name.setToolTip(f["path"])
        chip = QLabel(f.get("folder") or "root")
        chip.setStyleSheet(
            "background:rgba(129,140,248,0.14); color:#a5b4fc;"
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
        row.addWidget(self._btn("Open", self._open))
        row.addWidget(self._btn("Folder", self._folder))
        row.addWidget(self._btn("Delete", self._delete))
        v.addLayout(top)
        v.addLayout(row)

        self._f = f
        self.update(f)

    def _btn(self, text: str, slot) -> QPushButton:
        b = QPushButton(text)
        b.setObjectName("side")
        b.setFixedHeight(26)
        b.clicked.connect(slot)
        return b

    def update(self, f: dict) -> None:
        self._f = f
        self.icon.setPixmap(file_icon_pixmap(f["name"], 30))
        self.name.setText(f["name"])
        self.info.setText(
            f"{fmt(f['size'])}   ·   {fmt_when(f['mtime'])}   ·   "
            f"{f['path']}")

    def _open(self) -> None:
        p = self._f["path"]
        if Path(p).exists():
            open_path(p)
        else:
            QMessageBox.information(self.win, "File missing",
                                    "This file no longer exists on disk.")

    def _folder(self) -> None:
        select_in_explorer(self._f["path"])

    def _delete(self) -> None:
        f = self._f
        ans = QMessageBox.question(
            self.win, "Delete file",
            f"Delete “{f['name']}” from disk?\nThis does not undo.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if ans != QMessageBox.Yes:
            return
        try:
            Path(f["path"]).unlink()
        except OSError as e:
            QMessageBox.warning(self.win, "Delete failed", str(e))
            return
        self.win.files_rescan()


class FilesPage(QWidget):
    def __init__(self, win, mgr, parent=None):
        super().__init__(parent)
        self.win = win
        self.mgr = mgr
        self._cards: dict[str, FileCard] = {}
        self._files: list[dict] = []
        self._q = ""
        self._last_scan = 0.0

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 22, 28, 14)
        root.setSpacing(12)

        head = QHBoxLayout()
        head.setSpacing(10)
        title = QLabel("All files")
        title.setObjectName("title")
        sub = QLabel("Everything in your download folder, newest first.")
        sub.setObjectName("subtitle")
        tt = QVBoxLayout()
        tt.setSpacing(2)
        tt.addWidget(title)
        tt.addWidget(sub)
        head.addLayout(tt)
        head.addStretch(1)
        self.count = QLabel("")
        self.count.setObjectName("muted")
        refresh = QPushButton("⟳  Refresh")
        refresh.setObjectName("side")
        refresh.setFixedHeight(30)
        refresh.clicked.connect(lambda: self._rescan(force=True))
        openfolder = QPushButton("Open folder")
        openfolder.setObjectName("side")
        openfolder.setFixedHeight(30)
        openfolder.clicked.connect(self._open_root)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search files…")
        self.search.setFixedWidth(220)
        self.search.textChanged.connect(self._on_search)
        head.addWidget(self.count)
        head.addWidget(refresh)
        head.addWidget(openfolder)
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
            "No files in the download folder yet\n"
            "Everything you grab lands here.")
        self.empty.setObjectName("muted")
        self.empty.setAlignment(Qt.AlignCenter)
        self.empty.setFixedHeight(180)
        self.list_v.addWidget(self.empty)
        self.list_v.addStretch(1)
        self.scroll.setWidget(self.holder)
        root.addWidget(self.scroll, 1)

    # ---------- scanning ----------

    def _scan_dir(self) -> list[dict]:
        root_dir = Path(self.mgr.dest_dir)
        out: list[dict] = []
        if not root_dir.exists():
            return out
        try:
            for dirpath, dirnames, filenames in os.walk(root_dir):
                dirnames[:] = [d for d in dirnames
                               if d not in SKIP_NAMES and not d.startswith(".")]
                for fn in filenames:
                    if fn.endswith((".part", ".tmp")) or fn.startswith("."):
                        continue
                    p = Path(dirpath) / fn
                    try:
                        st = p.stat()
                    except OSError:
                        continue
                    rel = p.parent.relative_to(root_dir)
                    out.append({
                        "path": str(p),
                        "name": fn,
                        "size": st.st_size,
                        "mtime": st.st_mtime,
                        "folder": "" if str(rel) == "." else str(rel),
                    })
        except OSError:
            pass
        return out

    def _rescan(self, force: bool = False) -> None:
        now = time.time()
        if not force and now - self._last_scan < SCAN_INTERVAL:
            return
        self._last_scan = now
        self._files = self._scan_dir()
        self._sync()

    def rescan(self) -> None:
        """Public hook (win.files_rescan) after a disk delete."""
        self._rescan(force=True)

    def _open_root(self) -> None:
        p = str(self.mgr.dest_dir)
        if Path(p).exists():
            open_path(p)

    # ---------- events ----------

    def _on_search(self, text: str) -> None:
        self._q = text.strip().lower()
        self._sync()

    # ---------- refresh (called by the shell tick) ----------

    def refresh(self) -> None:
        self._rescan()

    def _sync(self) -> None:
        files = self._files
        if self._q:
            files = [f for f in files
                     if self._q in f["name"].lower()
                     or self._q in f["path"].lower()]
        files.sort(key=lambda f: -f["mtime"])
        seen = set()
        for f in files:
            key = f["path"]
            seen.add(key)
            card = self._cards.get(key)
            if card is None:
                card = FileCard(self.win, f)
                self._cards[key] = card
                self.list_v.insertWidget(len(self._cards), card)
            else:
                card.update(f)
        for key, card in list(self._cards.items()):
            if key not in seen:
                del self._cards[key]
                self.list_v.removeWidget(card)
                card.deleteLater()
        self.empty.setVisible(not files)
        total_size = sum(f["size"] for f in self._files)
        self.count.setText(
            f"{len(self._files)} files · {fmt(total_size)}")
        if hasattr(self.win, "nav_counts"):
            self.win.nav_counts["files"].setText(str(len(self._files)))
