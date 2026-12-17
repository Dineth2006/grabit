"""GrabIt v1.0 UI — app shell: sidebar + content stack + status bar.

Pages land phase by phase (Downloads → Transfer → Completed → Settings);
until a page exists it shows a placeholder.
"""
from __future__ import annotations

import shutil

from PySide6.QtCore import QPointF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QMainWindow, QMenu, QProgressBar, QPushButton, QStackedWidget,
    QSystemTrayIcon, QVBoxLayout, QWidget,
)
from PySide6.QtCore import QSize

from . import settings, theme
from .api_server import looks_like_media
from .settings_dialog import SettingsDialog
from .version import __version__
from .ytdlp import QUALITY_LABELS


def fmt(n: float) -> str:
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or u == "TB":
            return f"{int(n)} B" if u == "B" else f"{n:3.1f} {u}"
        n /= 1024
    return f"{n:.1f} TB"


def _accent_pixmap(sz: int, r: float) -> QPixmap:
    pm = QPixmap(sz, sz)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(theme.THEMES["dark"]["accent"]))
    p.drawRoundedRect(0, 0, sz, sz, r, r)
    p.setPen(QPen(QColor("white"), max(2, int(sz * 0.07))))
    cx = sz / 2
    p.drawLine(int(cx), int(sz * 0.22), int(cx), int(sz * 0.60))
    p.drawLine(int(cx), int(sz * 0.60), int(sz * 0.34), int(sz * 0.44))
    p.drawLine(int(cx), int(sz * 0.60), int(sz * 0.66), int(sz * 0.44))
    p.setPen(QPen(QColor("white"), max(1, int(sz * 0.06))))
    p.drawLine(int(sz * 0.22), int(sz * 0.76), int(sz * 0.78), int(sz * 0.76))
    p.end()
    return pm


def make_icon() -> QIcon:
    return QIcon(_accent_pixmap(64, 14))


def _line_icon(kind: str, color: str, size: int = 16) -> QIcon:
    """Mockup-matching line icons (font-independent): downloads/completed/scheduled/files."""
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(color))
    pen.setWidthF(1.6)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    if kind == "downloads":
        p.drawLine(8, 2.5, 8, 10.5)
        p.drawLine(4.5, 7.5, 8, 11)
        p.drawLine(11.5, 7.5, 8, 11)
        p.drawLine(3, 13.5, 13, 13.5)
    elif kind == "completed":
        p.drawPolyline(QPolygonF([QPointF(3.5, 8.5), QPointF(6.5, 11.5),
                                  QPointF(12.5, 4.5)]))
    elif kind == "scheduled":
        p.drawEllipse(3, 3, 10, 10)
        p.drawLine(8, 5.5, 8, 8)
        p.drawLine(8, 8, 10.5, 9.5)
    elif kind == "files":
        for x, y in ((3, 3), (8.5, 3), (3, 8.5), (8.5, 8.5)):
            p.drawRoundedRect(x, y, 4.5, 4.5, 1, 1)
    p.end()
    return QIcon(pm)


def _page_placeholder(title: str) -> QWidget:
    w = QWidget()
    v = QVBoxLayout(w)
    v.setContentsMargins(28, 24, 28, 24)
    lab = QLabel(title)
    lab.setObjectName("title")
    sub = QLabel("landing in the next step…")
    sub.setObjectName("muted")
    v.addWidget(lab)
    v.addWidget(sub)
    v.addStretch(1)
    return w


# ---------- main window ----------

class GrabItWindow(QMainWindow):
    _sig = Signal(object)

    NAV = (("downloads", "Downloads"), ("completed", "Completed"),
           ("scheduled", "Scheduled"), ("files", "All files"))
    NAV_ICONS = {"downloads": "↓", "completed": "✓", "scheduled": "◷", "files": "▦"}

    def __init__(self, mgr, media, api):
        super().__init__()
        self.mgr = mgr
        self.media = media
        self.api = api
        self.settings = settings.load()
        self._tray = None
        self._transfer = None

        theme.apply(QApplication.instance(),
                    theme.resolve(self.settings.get("theme", "system")))

        self.setWindowTitle("GrabIt")
        self.setWindowIcon(make_icon())
        self.resize(1080, 680)

        self._sig.connect(self._on_update)
        mgr.on_update = lambda d: self._sig.emit(d)

        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_sidebar())

        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        rv.setSpacing(0)
        self.stack = QStackedWidget()
        self.pages: dict[str, QWidget] = {}
        for key, label in self.NAV:
            pg = _page_placeholder(label)
            self.pages[key] = pg
            self.stack.addWidget(pg)
        rv.addWidget(self.stack, 1)
        rv.addWidget(self._build_footer())
        root.addWidget(right, 1)

        self.navigate("downloads")
        from .completed_page import CompletedPage
        from .downloads_page import DownloadsPage
        from .files_page import FilesPage
        from .scheduled_page import ScheduledPage
        self.set_page("downloads", DownloadsPage(self, self.mgr))
        self.set_page("completed", CompletedPage(self, self.mgr))
        self.set_page("files", FilesPage(self, self.mgr))
        self.set_page("scheduled", ScheduledPage(self, self.mgr))
        self.navigate("downloads")

        from PySide6.QtGui import QKeySequence, QShortcut
        QShortcut(QKeySequence("Ctrl+N"), self, activated=self._new_download)
        QShortcut(QKeySequence("Ctrl+F"), self, activated=self._focus_search)
        self._setup_tray()
        self._tick()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(500)
        if self.settings.get("start_minimized"):
            self.hide()

    # ---------- sidebar ----------

    def _build_sidebar(self) -> QFrame:
        side = QFrame()
        side.setObjectName("sidebar")
        side.setFixedWidth(200)
        v = QVBoxLayout(side)
        v.setContentsMargins(14, 16, 14, 14)
        v.setSpacing(8)

        logo = QLabel()
        logo.setPixmap(_accent_pixmap(30, 8))
        name = QLabel("GrabIt")
        name.setStyleSheet("font-weight:700; font-size:15px;")
        hl = QHBoxLayout()
        hl.setSpacing(9)
        hl.addWidget(logo)
        hl.addWidget(name)
        hl.addStretch(1)
        v.addLayout(hl)

        sec = QLabel("DOWNLOAD MANAGER")
        sec.setObjectName("label")
        v.addWidget(sec)
        v.addSpacing(2)

        self.nav_btns: dict[str, QPushButton] = {}
        self.nav_counts: dict[str, QLabel] = {}
        for key, label in self.NAV:
            row = QPushButton(label)
            row.setObjectName("side")
            row.setCheckable(True)
            row.setFixedHeight(34)
            row.setIcon(_line_icon(key, theme.THEMES[theme.current()]["text_2"]))
            row.setIconSize(QSize(16, 16))
            row.clicked.connect(lambda _=False, k=key: self.navigate(k))
            self.nav_btns[key] = row
            cnt = QLabel("")
            cnt.setObjectName("muted")
            cnt.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            cnt.setFixedWidth(24)
            r = QHBoxLayout()
            r.setContentsMargins(0, 0, 0, 0)
            r.setSpacing(4)
            r.addWidget(row, 1)
            r.addWidget(cnt)
            v.addLayout(r)
            self.nav_counts[key] = cnt

        div = QFrame()
        div.setObjectName("hline")
        div.setFixedHeight(1)
        v.addWidget(div)

        new = QPushButton("New download")
        new.setObjectName("go")
        new.setFixedHeight(38)
        new.clicked.connect(self._new_download)
        v.addWidget(new)
        hint = QLabel("Ctrl N")
        hint.setObjectName("muted")
        hint.setStyleSheet("font-size:10px;")
        v.addWidget(hint)
        v.addSpacing(4)

        v.addStretch(1)

        store = QFrame()
        store.setObjectName("card")
        sv = QVBoxLayout(store)
        sv.setContentsMargins(12, 10, 12, 10)
        sv.setSpacing(4)
        st = QLabel("Local storage")
        st.setObjectName("label")
        self.storage_txt = QLabel("—")
        self.storage_txt.setObjectName("statnote")
        self.storage_bar = QProgressBar()
        self.storage_bar.setRange(0, 100)
        self.storage_bar.setTextVisible(False)
        sv.addWidget(st)
        sv.addWidget(self.storage_txt)
        sv.addWidget(self.storage_bar)
        v.addWidget(store)

        for label, slot in (("Settings", self.open_settings),
                            ("Help & shortcuts", self.open_help)):
            b = QPushButton(label)
            b.setObjectName("side")
            b.setFixedHeight(32)
            b.clicked.connect(slot)
            v.addWidget(b)
        return side

    # ---------- footer / status bar ----------

    def _build_footer(self) -> QFrame:
        foot = QFrame()
        foot.setObjectName("sidebar")
        foot.setFixedHeight(34)
        fl = QHBoxLayout(foot)
        fl.setContentsMargins(16, 0, 16, 0)
        fl.setSpacing(10)
        dot = QLabel("●")
        dot.setStyleSheet("color:#34d399; font-size:9px;")
        conn = QLabel("Connected")
        conn.setObjectName("muted")
        note = QLabel("16 threads per file · No speed limit")
        note.setObjectName("muted")
        self.lbl_speed = QLabel("↓ 0 B/s")
        self.lbl_speed.setStyleSheet("font-weight:700;")
        ver = QLabel(f"GrabIt {__version__}")
        ver.setObjectName("muted")
        fl.addWidget(dot)
        fl.addWidget(conn)
        fl.addWidget(note)
        fl.addStretch(1)
        fl.addWidget(self.lbl_speed)
        fl.addSpacing(14)
        fl.addWidget(ver)
        return foot

    # ---------- navigation ----------

    def navigate(self, key: str) -> None:
        if key not in self.pages:
            return
        self.stack.setCurrentWidget(self.pages[key])
        t = theme.THEMES[theme.current()]
        for k, b in self.nav_btns.items():
            b.setObjectName("sideActive" if k == key else "side")
            b.setIcon(_line_icon(k, t["accent_text"] if k == key else t["text_2"]))
            b.style().unpolish(b)
            b.style().polish(b)

    def set_page(self, key: str, widget: QWidget) -> None:
        """Swap a placeholder for a real page (used by the phase steps)."""
        self.stack.removeWidget(self.pages[key])
        self.pages[key].deleteLater()
        self.pages[key] = widget
        self.stack.addWidget(widget)
        self.stack.setCurrentWidget(widget)

    # ---------- data ticks ----------

    def _tick(self) -> None:
        jobs = self.mgr.list()
        active = [j for j in jobs if j.state.value in ("running", "paused", "pending")]
        finished = [j for j in jobs if j.state.value == "finished"]
        self.nav_counts["downloads"].setText(str(len(active)))
        self.nav_counts["completed"].setText(str(len(finished)))
        self.nav_counts["files"].setText(str(len(finished)))
        speed = sum(j.speed for j in jobs if j.state.value == "running")
        self.lbl_speed.setText(f"↓ {fmt(speed)}/s")
        try:
            du = shutil.disk_usage(str(self.mgr.dest_dir))
            self.storage_txt.setText(
                f"{du.used / 1024 ** 3:,.0f} GB of {du.total / 1024 ** 3:,.0f} GB")
            self.storage_bar.setValue(int(100 * du.used / du.total))
        except OSError:
            pass
        self._tick_pages()

    def _on_update(self, dl) -> None:
        self._tick()

    def _tick_pages(self) -> None:
        for key, page in self.pages.items():
            if hasattr(page, "refresh"):
                page.refresh()

    # ---------- actions ----------

    def add_url(self, url: str, quality: str = "best", filename: str = "",
                referer: str = "", dest_dir: str = "", seg_count: int = 0,
                speed_limit: float = 0, start_at: float = 0):
        url = (url or "").strip()
        if not url.startswith(("http://", "https://")):
            return None
        meta = {}
        if referer:
            meta["referer"] = referer
        if seg_count:
            meta["seg_count"] = int(seg_count)
        if speed_limit:
            meta["speed_limit"] = int(float(speed_limit) * 1024 * 1024)
        if start_at:
            meta["start_at"] = float(start_at)
        dest = dest_dir or str(self.mgr.dest_dir)
        if looks_like_media(url):
            return self.media.add(url, quality=quality or "best",
                                  dest_dir=dest, filename=filename)
        return self.mgr.add(url, filename=filename, dest_dir=dest,
                            kind="file", meta=meta)

    def _new_download(self) -> None:
        from .new_download import NewDownloadDialog
        NewDownloadDialog(self).exec()

    def act(self, action: str, dl) -> None:
        """pause / resume / cancel / remove → route to the right manager."""
        if dl is None:
            return
        if action == "cancel":
            (self.media if dl.is_media else self.mgr).cancel(dl.id)
        else:
            getattr(self.mgr, action)(dl.id)  # pause/resume guard media inside

    def open_transfer(self, dl_id: str) -> None:
        """Open (or reuse) the per-job Transfer details page."""
        from .transfer_page import TransferPage
        page = self._transfer
        if page is not None and page.dl_id != dl_id:
            self.stack.removeWidget(page)
            self.pages.pop("transfer", None)
            page.deleteLater()
            page = None
        if page is None:
            page = TransferPage(self, dl_id)
            self._transfer = page
            self.pages["transfer"] = page
            self.stack.addWidget(page)
        self.stack.setCurrentWidget(page)
        t = theme.THEMES[theme.current()]
        for k, b in self.nav_btns.items():  # no sidebar highlight off-nav
            b.setObjectName("side")
            b.setIcon(_line_icon(k, t["text_2"]))
            b.style().unpolish(b)
            b.style().polish(b)

    def files_rescan(self) -> None:
        """Force a re-scan of the All files page (after disk deletes)."""
        page = self.pages.get("files")
        if page is not None and hasattr(page, "rescan"):
            page.rescan()

    def _focus_search(self) -> None:
        page = self.stack.currentWidget()
        if page is not None and hasattr(page, "search"):
            page.search.setFocus()
            page.search.selectAll()

    def open_settings(self) -> None:
        SettingsDialog(self).exec()

    def open_help(self) -> None:
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.information(
            self, "GrabIt",
            "Ctrl+N — new download\nCtrl+F — search downloads\n"
            "Esc — cancel / close\n\nPaste any file URL or video page, "
            "or click a download in your browser to send it to GrabIt.")

    def total_speed(self) -> float:
        return sum(j.speed for j in self.mgr.list() if j.state.value == "running")

    # ---------- tray ----------

    def _setup_tray(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self._tray = QSystemTrayIcon(make_icon(), self)
        self._tray.setToolTip("GrabIt")
        menu = QMenu()
        show = menu.addAction("Show GrabIt")
        show.triggered.connect(self.show_normal)
        quit_ = menu.addAction("Quit GrabIt")
        quit_.triggered.connect(self.real_quit)
        self._tray.setContextMenu(menu)
        self._tray.activated.connect(self._tray_activated)
        self._tray.show()

    def _tray_activated(self, reason) -> None:
        if reason == QSystemTrayIcon.Trigger:
            self.show_normal()

    def show_normal(self) -> None:
        self.show()
        self.showNormal()
        self.activateWindow()

    def real_quit(self) -> None:
        self._timer.stop()
        QApplication.quit()

    def closeEvent(self, ev) -> None:
        if self._tray and self.settings.get("start_minimized"):
            ev.ignore()
            self.hide()
        else:
            ev.accept()
