"""GrabIt GUI — modern dark UI with per-job speed / size / ETA details."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QDesktopServices, QIcon, QPen, QPixmap, QPainter
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog,
    QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QMainWindow,
    QMenu, QProgressBar, QPushButton, QScrollArea, QSystemTrayIcon,
    QVBoxLayout, QWidget,
)

from . import settings
from .api_server import looks_like_media
from .ytdlp import QUALITY_LABELS

ACCENT = "#3b82f6"

QSS = """
* { font-family: 'Segoe UI', sans-serif; }
QMainWindow, QDialog { background: #0b0f17; color: #e5e7eb; }
QFrame#panel { background: #111827; border: 1px solid #1f2937; border-radius: 10px; }
QFrame#card { background: #131b2b; border: 1px solid #1f2937; border-radius: 10px; }
QFrame#card:hover { border: 1px solid #2c3a52; }
QLabel { background: transparent; }
QLabel#title { font-size: 17px; font-weight: 700; color: #f8fafc; }
QLabel#sub { font-size: 11px; color: #64748b; }
QLabel#stat { font-size: 12px; color: #94a3b8; }
QLabel#name { font-size: 13px; font-weight: 600; color: #f1f5f9; }
QLabel#url { font-size: 10px; color: #64748b; }
QLabel#val { font-size: 12px; color: #cbd5e1; }
QLineEdit, QComboBox {
  background: #0f172a; border: 1px solid #26334d; border-radius: 8px;
  padding: 6px 10px; color: #e5e7eb; font-size: 13px; selection-background-color: #1d4ed8;
}
QLineEdit:focus, QComboBox:focus { border: 1px solid #3b82f6; }
QComboBox::drop-down { border: 0; width: 22px; }
QComboBox QAbstractItemView {
  background: #0f172a; border: 1px solid #26334d; color: #e5e7eb;
  selection-background-color: #1d4ed8;
}
QPushButton {
  background: #1e293b; color: #e5e7eb; border: 1px solid #2c3a52;
  border-radius: 8px; padding: 6px 14px; font-size: 12px; font-weight: 600;
}
QPushButton:hover { background: #263449; }
QPushButton:pressed { background: #1a2333; }
QPushButton#go { background: #2563eb; border: 1px solid #2563eb; color: white; padding: 7px 18px; }
QPushButton#go:hover { background: #1d4ed8; }
QPushButton#flat { border: none; background: transparent; padding: 4px; font-size: 13px; }
QPushButton#flat:hover { background: #1e293b; border-radius: 6px; }
QProgressBar {
  background: #1f2937; border: none; border-radius: 4px;
  height: 8px; text-align: center; color: transparent; font-size: 0px;
}
QProgressBar::chunk { background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
  stop:0 #3b82f6, stop:1 #60a5fa); border-radius: 4px; }
QScrollArea { background: transparent; border: none; }
QScrollBar:vertical { background: transparent; width: 8px; }
QScrollBar::handle:vertical { background: #2c3a52; border-radius: 4px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
"""

PILL_STYLES = {
    "running":  ("#1d4ed8", "DB"),
    "paused":   ("#92400e", "⏸ PAUSED"),
    "queued":   ("#334155", "…"),
    "finished": ("#065f46", "✓ DONE"),
    "error":    ("#7f1d1d", "✕ ERROR"),
    "canceled": ("#374151", "CANCELLED"),
}


def fmt(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024:
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} PB"


def fmt_eta(dl) -> str:
    if dl.state.value == "finished":
        return "done"
    if dl.speed <= 0 or dl.total_size <= 0:
        return "—"
    secs = (dl.total_size - dl.done) / dl.speed
    if secs < 90:
        return f"{secs:.0f}s"
    if secs < 5400:
        return f"{secs / 60:.0f}m"
    return f"{secs / 3600:.1f}h"


def make_icon() -> QIcon:
    sz = 64
    pm = QPixmap(sz, sz)
    pm.fill(Qt.transparent)
    c = QPainter(pm)
    c.setRenderHint(QPainter.RenderHint.Antialiasing)
    c.setPen(Qt.NoPen)
    c.setBrush(QColor(ACCENT))
    c.drawRoundedRect(0, 0, sz, sz, sz * 0.22, sz * 0.22)
    c.setPen(QPen(QColor("white"), sz * 0.07))
    cx = sz / 2
    c.drawLine(int(cx), int(sz * 0.22), int(cx), int(sz * 0.62))
    c.drawLine(int(cx), int(sz * 0.62), int(sz * 0.34), int(sz * 0.46))
    c.drawLine(int(cx), int(sz * 0.62), int(sz * 0.66), int(sz * 0.46))
    c.setBrush(QColor("white"))
    c.setPen(Qt.NoPen)
    c.drawRoundedRect(int(sz * 0.2), int(sz * 0.72), int(sz * 0.6), int(sz * 0.12), 3, 3)
    c.end()
    return QIcon(pm)


# ---------- job row ----------

class JobRow(QFrame):
    def __init__(self, dl, win: "GrabItWindow"):
        super().__init__()
        self.setObjectName("card")
        self.dl_id = dl.id
        self.win = win
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(12)

        ic = QLabel("⬇")
        ic.setFixedSize(30, 30)
        ic.setAlignment(Qt.AlignCenter)
        ic.setStyleSheet("background:#1e293b;border-radius:15px;font-size:14px;")
        lay.addWidget(ic)

        text = QVBoxLayout(); text.setSpacing(1)
        self.lbl_name = QLabel(dl.filename)
        self.lbl_name.setObjectName("name")
        self.lbl_name.setToolTip(dl.url)
        self.lbl_sub = QLabel(f"{dl.url[:70]}  ·  {dl.kind}")
        self.lbl_sub.setObjectName("url")
        text.addWidget(self.lbl_name); text.addWidget(self.lbl_sub)
        lay.addLayout(text, 1)

        self.lbl_size = QLabel("—")
        self.lbl_speed = QLabel("—")
        self.lbl_eta = QLabel("—")
        for l in (self.lbl_size, self.lbl_speed, self.lbl_eta):
            l.setObjectName("val"); l.setMinimumWidth(64)
            l.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        lay.addWidget(self.lbl_size); lay.addWidget(self.lbl_speed); lay.addWidget(self.lbl_eta)

        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setFixedWidth(170)
        lay.addWidget(self.bar)

        self.lbl_pill = QLabel()
        lay.addWidget(self.lbl_pill)

        self.btn_pause = QPushButton("⏸")
        self.btn_cancel = QPushButton("✕")
        self.btn_open = QPushButton("📂")
        for b in (self.btn_pause, self.btn_cancel, self.btn_open):
            b.setObjectName("flat"); b.setFixedSize(26, 26)
            b.setCursor(Qt.PointingHandCursor)
        self.btn_pause.clicked.connect(lambda: self._act("pause"))
        self.btn_cancel.clicked.connect(lambda: self._act("cancel"))
        self.btn_open.clicked.connect(lambda: self._act("open"))
        for b in (self.btn_pause, self.btn_cancel, self.btn_open):
            lay.addWidget(b)
        self.update_dl(dl)

    def _act(self, a):
        d = self.win.mgr.get(self.dl_id)
        if not d:
            return
        if a == "open":
            if d.state.value == "finished" and d.path.exists():
                QDesktopServices.openUrl(d.path.parent.as_uri())
        elif a in ("pause", "resume", "cancel", "remove"):
            self.win._ctl(a, d)

    def update_dl(self, dl):
        st = dl.state.value
        if dl.is_media:
            strat = "yt-dlp media"
        elif dl.seg_used > 1:
            strat = f"multi-threaded ×{dl.seg_used}"
        elif dl.seg_used == 1:
            strat = "single stream"
        else:
            strat = "auto-matched"
        self.lbl_sub.setText(f"{strat}  ·  {dl.url[:58]}")
        bg, label = PILL_STYLES.get(st, ("#334155", st.upper()))
        self.lbl_pill.setText(label)
        self.lbl_pill.setStyleSheet(
            f"background:{bg};color:#e5e7eb;border-radius:6px;padding:2px 8px;"
            f"font-weight:700;font-size:10px;")
        self.lbl_size.setText(fmt(dl.total_size) if dl.total_size else "—")
        self.lbl_speed.setText(fmt(dl.speed) + "/s" if st == "running" else "—")
        self.lbl_eta.setText(fmt_eta(dl))
        self.bar.setValue(int(dl.progress * 1000))
        self.btn_pause.setVisible(st in ("running", "paused"))
        self.btn_pause.setText("▶" if st == "paused" else "⏸")
        self.btn_pause.clicked.disconnect()
        self.btn_pause.clicked.connect(
            lambda: self._act("resume" if st == "paused" else "pause"))
        self.btn_cancel.setVisible(st not in ("finished", "canceled"))
        self.btn_open.setVisible(st in ("finished", "error"))


# ---------- settings dialog ----------

class SettingsDialog(QDialog):
    def __init__(self, win: "GrabItWindow"):
        super().__init__(win)
        self.setWindowTitle("GrabIt Settings")
        self.setMinimumWidth(460)
        lay = QVBoxLayout(self); lay.setSpacing(14)

        s = QLabel("⚙ Settings"); s.setObjectName("title")
        lay.addWidget(s)

        row1 = QHBoxLayout()
        row1.addWidget(QLabel("Download folder"))
        self.dest = QLineEdit(win.settings["dest"])
        browse = QPushButton("Browse…"); browse.clicked.connect(self._browse)
        row1.addWidget(self.dest, 1); row1.addWidget(browse)
        lay.addLayout(row1)

        self.cb_service = QCheckBox("Run as background service (start with Windows, no window)")
        self.cb_service.setToolTip("GrabIt keeps running in the background after login — "
                                   "the browser extension works even without the window open.")
        self.cb_service.setChecked(settings.autostart_enabled())
        self.cb_min = QCheckBox("Start minimized to tray")
        self.cb_min.setChecked(bool(win.settings.get("start_minimized")))
        lay.addWidget(self.cb_service); lay.addWidget(self.cb_min)

        btns = QHBoxLayout()
        save = QPushButton("Save"); save.setObjectName("go")
        cancel = QPushButton("Cancel")
        save.clicked.connect(self._save)
        cancel.clicked.connect(self.reject)
        btns.addStretch(1); btns.addWidget(cancel); btns.addWidget(save)
        lay.addLayout(btns)

    def _browse(self):
        d = QFileDialog.getExistingDirectory(self, "Download folder", self.dest.text())
        if d:
            self.dest.setText(d)

    def _save(self):
        win = self.window()
        on = self.cb_service.isChecked()
        if on != settings.autostart_enabled() and not settings.set_autostart(on):
            self.cb_service.setChecked(settings.autostart_enabled())
        win.settings["dest"] = self.dest.text() or win.settings["dest"]
        win.settings["start_minimized"] = self.cb_min.isChecked()
        settings.save(win.settings)
        win.mgr.dest_dir = Path(win.settings["dest"])
        win.mgr.dest_dir.mkdir(parents=True, exist_ok=True)
        win.status_dest.setText(f"saving to {win.mgr.dest_dir}")
        self.accept()


# ---------- main window ----------

class GrabItWindow(QMainWindow):
    _sig = Signal(object)

    def __init__(self, mgr, media, api):
        super().__init__()
        self.mgr = mgr
        self.media = media
        self.api = api
        self.settings = settings.load()
        self.rows: dict[str, JobRow] = {}
        self._tray = None

        self.setWindowTitle("GrabIt")
        self.setWindowIcon(make_icon())
        self.resize(980, 620)
        self.setStyleSheet(QSS)
        self._sig.connect(self._on_update)
        mgr.on_update = lambda d: self._sig.emit(d)

        central = QWidget(); self.setCentralWidget(central)
        root = QVBoxLayout(central); root.setContentsMargins(18, 14, 18, 12); root.setSpacing(12)

        # header
        head = QFrame(); head.setObjectName("panel")
        hl = QHBoxLayout(head); hl.setContentsMargins(16, 12, 16, 12); hl.setSpacing(10)
        logo = QLabel("⬇"); logo.setFixedSize(34, 34)
        logo.setAlignment(Qt.AlignCenter)
        logo.setStyleSheet(f"background:{ACCENT};border-radius:9px;font-size:17px;color:white;")
        t = QVBoxLayout(); t.setSpacing(0)
        tt = QLabel("GrabIt"); tt.setObjectName("title")
        ss = QLabel("multi-threaded downloads · media · anything")
        ss.setObjectName("sub")
        t.addWidget(tt); t.addWidget(ss)
        hl.addWidget(logo); hl.addLayout(t); hl.addStretch(1)
        self.btn_settings = QPushButton("⚙ Settings")
        self.btn_settings.setObjectName("flat")
        self.btn_settings.clicked.connect(self.open_settings)
        hl.addWidget(self.btn_settings)
        root.addWidget(head)

        # add bar
        addbar = QFrame(); addbar.setObjectName("panel")
        al = QHBoxLayout(addbar); al.setContentsMargins(14, 10, 14, 10); al.setSpacing(10)
        self.url_in = QLineEdit()
        self.url_in.setPlaceholderText(
            "Paste a file URL (zip, exe, mp4…) or a video page (YouTube, TikTok, …)")
        self.qual = QComboBox()
        for key, label in QUALITY_LABELS.items():
            self.qual.addItem(label, key)
        self.qual.setFixedWidth(150)
        go = QPushButton("⬇  Add"); go.setObjectName("go")
        go.clicked.connect(self.add)
        al.addWidget(self.url_in, 1); al.addWidget(self.qual); al.addWidget(go)
        root.addWidget(addbar)

        # jobs
        self.scroll = QScrollArea(); self.scroll.setWidgetResizable(True)
        inner = QWidget(); self.vbox = QVBoxLayout(inner)
        self.vbox.setContentsMargins(0, 0, 6, 0); self.vbox.setSpacing(8)
        self.empty = QLabel("No downloads yet — paste a link above or click a download in your browser.")
        self.empty.setObjectName("stat")
        self.empty.setAlignment(Qt.AlignCenter)
        self.vbox.addWidget(self.empty); self.vbox.addStretch(1)
        self.scroll.setWidget(inner)
        root.addWidget(self.scroll, 1)

        # status bar
        foot = QHBoxLayout(); foot.setSpacing(16)
        self.status_total = QLabel(""); self.status_total.setObjectName("stat")
        self.status_dest = QLabel(f"saving to {mgr.dest_dir}")
        self.status_dest.setObjectName("stat")
        foot.addWidget(self.status_total); foot.addStretch(1); foot.addWidget(self.status_dest)
        root.addLayout(foot)

        self._setup_tray()
        for d in mgr.list():
            self._add_row(d)
        self._tick()
        self._timer = QTimer(self); self._timer.timeout.connect(self._tick)
        self._timer.start(500)
        if self.settings.get("start_minimized"):
            self.hide()

    # ---------- tray ----------

    def _setup_tray(self):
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

    def _tray_activated(self, reason):
        if reason == QSystemTrayIcon.Trigger:
            self.show_normal()

    def show_normal(self):
        self.show(); self.showNormal(); self.activateWindow()

    def real_quit(self):
        self._timer.stop()
        QApplication.quit()

    # ---------- jobs ----------

    def _ctl(self, action: str, dl):
        """Route pause/resume/cancel/remove to the right manager."""
        target = self.media if dl.is_media else self.mgr
        getattr(target, action)(dl.id)

    def _add_row(self, dl):
        if dl.id in self.rows:
            return
        self.empty.setVisible(False)
        row = JobRow(dl, self)
        self.rows[dl.id] = row
        self.vbox.insertWidget(0, row)
        while len(self.rows) > 40:
            old = list(self.rows.values())[-1]
            self.vbox.removeWidget(old); old.deleteLater(); del self.rows[old.dl_id]

    def _on_update(self, dl):
        if dl.id not in self.rows:
            self._add_row(dl)
        self.rows[dl.id].update_dl(dl)
        self._tick()

    def _tick(self):
        jobs = self.mgr.list()
        for j in jobs:
            if j.id not in self.rows:
                self._add_row(j)
            else:
                self.rows[j.id].update_dl(j)
        active = [j for j in jobs if j.state.value == "running"]
        total_speed = sum(j.speed for j in active)
        parts = [f"{len(active)} active"]
        if total_speed > 0:
            parts.append(fmt(total_speed) + "/s total")
        self.status_total.setText("  ·  ".join(parts))

    # ---------- actions ----------

    def add(self):
        url = self.url_in.text().strip()
        if not url:
            return
        quality = self.qual.currentData()
        if looks_like_media(url):
            dl = self.media.add(url, quality=quality or "best",
                                dest_dir=str(self.mgr.dest_dir))
        else:
            dl = self.mgr.add(url, dest_dir=str(self.mgr.dest_dir), kind="file")
        self.url_in.clear()
        if dl.id not in self.rows:
            self._add_row(dl)

    def open_settings(self):
        SettingsDialog(self)

    # close -> tray (when "start minimized") unless quitting
    def closeEvent(self, ev):
        if self._tray and self.settings.get("start_minimized"):
            ev.ignore(); self.hide()
        else:
            ev.accept()
