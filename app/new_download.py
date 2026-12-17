"""GrabIt New download modal — URL input with live server probe,
thread/speed options, and batch mode. Matches the v1.0 mockup.
"""
from __future__ import annotations

import time
import threading
from urllib.parse import urlparse, unquote

import requests

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QStackedWidget, QTextEdit, QVBoxLayout, QWidget,
)

from .api_server import looks_like_media
from .engine import guess_filename
from .ytdlp import QUALITY_LABELS

EXT_LABELS = {
    ".zip": "ZIP archive", ".rar": "RAR archive", ".7z": "7z archive",
    ".gz": "GZIP archive", ".tar": "TAR archive", ".iso": "ISO disc image",
    ".exe": "Windows executable", ".msi": "Windows installer",
    ".dmg": "macOS image", ".apk": "Android app", ".deb": "Debian package",
    ".mp4": "Video", ".mkv": "Video", ".webm": "Video", ".mov": "Video",
    ".mp3": "Audio", ".flac": "Audio", ".wav": "Audio", ".m4a": "Audio",
    ".jpg": "Image", ".jpeg": "Image", ".png": "Image", ".webp": "Image",
    ".gif": "Image", ".pdf": "PDF document", ".docx": "Word document",
    ".xlsx": "Excel sheet", ".pptx": "PowerPoint deck", ".txt": "Text file",
    ".json": "JSON data", ".bin": "Binary data", ".safetensors": "Model weights",
}
ICONS = {
    "archive": "🗜", "iso": "💿", "exe": "⚙", "media": "🎬", "audio": "🎵",
    "image": "🖼", "doc": "📄", "data": "🧊", "file": "📦",
}


def kind_of(url: str) -> str:
    ext = "." + (urlparse(url).path.rsplit("/", 1)[-1].rsplit(".", 1)[-1].lower()
                 if "." in urlparse(url).path else "")
    for k, v in EXT_LABELS.items():
        if ext == k:
            if k in (".zip", ".rar", ".7z", ".gz", ".tar"):
                return "archive"
            if k == ".iso":
                return "iso"
            if k in (".exe", ".msi", ".dmg", ".apk", ".deb"):
                return "exe"
            if k in (".mp4", ".mkv", ".webm", ".mov"):
                return "media"
            if k in (".mp3", ".flac", ".wav", ".m4a"):
                return "audio"
            if k in (".jpg", ".jpeg", ".png", ".webp", ".gif"):
                return "image"
            if k in (".pdf", ".docx", ".xlsx", ".pptx", ".txt"):
                return "doc"
    return "file"


class _Probe(QObject):
    """Background HEAD/Range probe; emits (url, result-dict) via Qt queue."""
    done = Signal(object, object)

    def __init__(self, url: str, referer: str = ""):
        super().__init__()
        self.url, self.referer = url, referer

    def run(self) -> None:
        url, ref = self.url, self.referer
        h = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
        if ref:
            h["Referer"] = ref
        try:
            r = requests.head(url, headers=h, allow_redirects=True, timeout=8)
            if r.status_code >= 400:
                r.close()
                r = requests.get(url, headers={**h, "Range": "bytes=0-0"},
                                 stream=True, timeout=8)
            status = r.status_code
            size = int(r.headers.get("Content-Length", 0)) or 0
            # a ranged GET returning 206 means ranges are supported
            ranges = r.headers.get("Accept-Ranges", "") == "bytes" or status == 206
            if status == 206:
                cr = r.headers.get("Content-Range", "")
                if "/" in cr:
                    size = int(cr.rsplit("/", 1)[-1]) or size
            fname = guess_filename(url, dict(r.headers))
            r.close()
            self.done.emit(url, {"ok": status < 400, "status": status,
                                 "size": size, "ranges": ranges, "file": fname})
        except requests.RequestException:
            self.done.emit(url, {"ok": False, "status": 0, "size": 0,
                                 "ranges": False,
                                 "file": guess_filename(url, {})})


class NewDownloadDialog(QDialog):
    def __init__(self, win, dest_dir: str = "", parent=None):
        super().__init__(parent or win)
        self.win = win
        self.dest_dir = dest_dir or str(win.mgr.dest_dir)
        self.quality = "best"
        self.seg_count = 16
        self.speed_limit = 0  # MB/s; 0 = unlimited
        self._probe_url = ""
        self._result: dict = {}

        self.setWindowTitle("New download")
        self.setFixedWidth(620)
        self.setMinimumHeight(600)
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 20)
        root.setSpacing(12)

        # title row
        tr = QHBoxLayout()
        tt = QLabel("New download")
        tt.setObjectName("title")
        close = QPushButton("✕")
        close.setObjectName("side")
        close.setFixedSize(28, 28)
        close.clicked.connect(self.reject)
        tr.addWidget(tt, 1)
        tr.addWidget(close)
        sub = QLabel("Paste a link. GrabIt takes care of the rest.")
        sub.setObjectName("muted")
        root.addLayout(tr)
        root.addWidget(sub)

        # segmented Single / Batch
        seg_row = QFrame()
        seg_row.setObjectName("card")
        seg = QHBoxLayout(seg_row)
        seg.setContentsMargins(4, 4, 4, 4)
        seg.setSpacing(4)
        self.tab_single = QPushButton("Single URL")
        self.tab_batch = QPushButton("Batch URLs")
        for t in (self.tab_single, self.tab_batch):
            t.setObjectName("side")
            t.setCheckable(True)
            t.setFixedHeight(30)
        self.tab_single.setChecked(True)
        self.tabs = QStackedWidget()
        self.tab_single.clicked.connect(lambda: self._switch(0))
        self.tab_batch.clicked.connect(lambda: self._switch(1))
        seg.addWidget(self.tab_single, 1)
        seg.addWidget(self.tab_batch, 1)
        root.addWidget(seg_row)
        root.addWidget(self.tabs)

        # --- single-URL page ---
        self._page_single = QFrame()
        single = QVBoxLayout(self._page_single)
        single.setContentsMargins(0, 4, 0, 0)
        single.setSpacing(8)
        single.addWidget(QLabel("Download URL"))
        self.url = QLineEdit()
        self.url.setPlaceholderText("https://example.com/datasets/open-images.zip")
        self.url.returnPressed.connect(self.start)
        self.url.textChanged.connect(self._on_url)
        single.addWidget(self.url)

        self.det = QFrame()
        self.det.setObjectName("card")
        dv = QHBoxLayout(self.det)
        dv.setContentsMargins(12, 10, 12, 10)
        self.det_icon = QLabel(ICONS["file"])
        self.det_icon.setStyleSheet("font-size:22px;")
        dt = QVBoxLayout()
        self.det_name = QLabel("—")
        self.det_name.setStyleSheet("font-weight:600;")
        self.det_meta = QLabel("Waiting for URL…")
        self.det_meta.setObjectName("statnote")
        dt.addWidget(self.det_name)
        dt.addWidget(self.det_meta)
        self.det_ok = QLabel("✓")
        self.det_ok.setStyleSheet("color:#34d399; font-size:16px; font-weight:700;")
        self.det_ok.hide()
        dv.addWidget(self.det_icon)
        dv.addLayout(dt, 1)
        dv.addWidget(self.det_ok)
        single.addWidget(self.det)

        self.qual_box = QWidget()
        qual_h = QHBoxLayout(self.qual_box)
        qual_h.setContentsMargins(0, 0, 0, 0)
        qual_h.setSpacing(8)
        qual_h.addWidget(QLabel("Quality"))
        self.qual = QComboBox()
        for key, label in QUALITY_LABELS.items():
            self.qual.addItem(label, key)
        qual_h.addWidget(self.qual, 1)
        single.addWidget(self.qual_box)
        self.qual_box.hide()

        # --- batch page ---
        self._page_batch = QFrame()
        batch = QVBoxLayout(self._page_batch)
        batch.setContentsMargins(0, 4, 0, 0)
        batch.setSpacing(8)
        batch.addWidget(QLabel("Batch URLs"))
        self.batch = QTextEdit()
        self.batch.setPlaceholderText("Paste one URL per line…\nhttps://…\nhttps://…")
        self.batch.setFixedHeight(180)
        batch.addWidget(self.batch)

        self.tabs.insertWidget(0, self._page_single)
        self.tabs.insertWidget(1, self._page_batch)

        # save-to row
        st_row = QHBoxLayout()
        st_row.setSpacing(8)
        st_row.addWidget(QLabel("Save to"))
        self.save_to = QLineEdit(self.dest_dir)
        self.save_to.setReadOnly(False)
        browse = QPushButton("Browse…")
        browse.setObjectName("side")
        browse.setFixedHeight(30)
        browse.clicked.connect(self._browse)
        st_row.addWidget(self.save_to, 1)
        st_row.addWidget(browse)
        root.addLayout(st_row)

        # threads + limit row
        tl = QHBoxLayout()
        tl.setSpacing(12)
        col1 = QVBoxLayout()
        col1.addWidget(QLabel("Parallel threads"))
        self.threads = QComboBox()
        for n, label in ((4, "4 threads"), (8, "8 threads"),
                         (16, "16 threads (recommended)"), (32, "32 threads")):
            self.threads.addItem(label, n)
        self.threads.setCurrentIndex(2)
        col1.addWidget(self.threads)
        col2 = QVBoxLayout()
        col2.addWidget(QLabel("Speed limit"))
        self.limit = QComboBox()
        for m, label in ((0, "Unlimited"), (1, "1 MB/s"), (5, "5 MB/s"),
                         (10, "10 MB/s"), (25, "25 MB/s"), (50, "50 MB/s")):
            self.limit.addItem(label, m)
        col2.addWidget(self.limit)
        col3 = QVBoxLayout()
        col3.addWidget(QLabel("Start time"))
        self.start_when = QComboBox()
        self.start_when.addItem("Now", 0)
        tnow = time.localtime()
        now = time.time()
        self.start_when.addItem("In 15 minutes", now + 900)
        self.start_when.addItem("In 1 hour", now + 3600)
        self.start_when.addItem("In 6 hours", now + 6 * 3600)
        tonight_h, tonight_m = (20, 0)
        if tnow.tm_hour > tonight_h or \
                (tnow.tm_hour == tonight_h and tnow.tm_min >= tonight_m):
            tonight_h += 24  # tonight already passed -> tomorrow
        self.start_when.addItem(
            f"Tonight {tonight_h % 24:02d}:{tonight_m:02d}",
            now + ((tonight_h - tnow.tm_hour) * 3600
                   + (tonight_m - tnow.tm_min) * 60))
        col3.addWidget(self.start_when)
        tl.addLayout(col1, 1)
        tl.addLayout(col2, 1)
        tl.addLayout(col3, 1)
        root.addLayout(tl)

        self.note = QLabel("")
        self.note.setObjectName("statnote")
        root.addWidget(self.note)
        root.addStretch(1)

        # footer
        foot = QHBoxLayout()
        esc = QLabel("Esc to cancel")
        esc.setObjectName("muted")
        queue = QPushButton("Add to queue")
        queue.setObjectName("side")
        queue.setFixedHeight(34)
        queue.clicked.connect(lambda: self._start(queue_now=False))
        go = QPushButton("⬇  Start download")
        go.setObjectName("go")
        go.setFixedHeight(34)
        go.clicked.connect(self._start)
        foot.addWidget(esc, 1)
        foot.addWidget(queue)
        foot.addWidget(go)
        root.addLayout(foot)

        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(500)
        self._debounce.timeout.connect(self._kick_probe)

    # ---------- helpers ----------

    def _switch(self, idx: int) -> None:
        self.tabs.setCurrentIndex(idx)
        self.tab_single.setChecked(idx == 0)
        self.tab_batch.setChecked(idx == 1)

    def _browse(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Choose download folder",
                                             self.save_to.text())
        if d:
            self.save_to.setText(d)

    def _urls(self) -> list[str]:
        if self.tabs.currentIndex() == 1:
            return [l.strip() for l in self.batch.toPlainText().splitlines()
                    if l.strip().startswith(("http://", "https://"))]
        u = self.url.text().strip()
        return [u] if u.startswith(("http://", "https://")) else []

    def _kick_probe(self) -> None:
        url = self.url.text().strip()
        if not url.startswith(("http://", "https://")) or url == self._probe_url:
            return
        self._probe_url = url
        self._result = {}
        if looks_like_media(url):
            self._show_media(url)
            return
        t = _Probe(url)
        t.done.connect(self._probe_done)
        threading.Thread(target=t.run, daemon=True).start()

    def _probe_done(self, url: str, res: dict) -> None:
        if url != self.url.text().strip():
            return
        self._result = res
        self._show_file(res)

    def _show_media(self, url: str) -> None:
        self.det_icon.setText(ICONS["media"])
        self.det_name.setText(guess_filename(url, {}) or "Video")
        self.det_meta.setText("Video link — GrabIt picks the best format")
        self.det_ok.show()
        self.qual_box.show()
        self.note.setText("🎬 Detected a video page. Quality is applied via yt-dlp.")
        self.note.setStyleSheet("color:#34d399;")

    def _show_file(self, res: dict) -> None:
        self.qual_box.hide()
        name = res.get("file") or guess_filename(self._probe_url, {})
        ext = "." + (name.rsplit(".", 1)[-1].lower() if "." in name else "")
        self.det_icon.setText(ICONS[kind_of(self._probe_url)])
        self.det_name.setText(name or "—")
        bits = []
        if res.get("size"):
            bits.append(_fmt(res["size"]))
        bits.append(EXT_LABELS.get(ext, "File"))
        if res.get("ok"):
            bits.append("Resume supported" if res.get("ranges")
                        else "Single connection")
        elif res.get("status"):
            bits.append(f"HTTP {res['status']}")
        self.det_meta.setText(" · ".join(bits))
        self.det_ok.setVisible(bool(res.get("ok")))
        if res.get("ok") and res.get("ranges"):
            self.note.setText("✓ This server supports multi-threaded downloads.")
            self.note.setStyleSheet("color:#34d399;")
        elif res.get("ok"):
            self.note.setText("This server does not support ranges — one connection will be used.")
            self.note.setStyleSheet("color:#fbbf24;")
        else:
            self.note.setText("Could not reach the server — the download will still be attempted.")
            self.note.setStyleSheet("color:#fbbf24;")

    def _on_url(self, _text: str) -> None:
        self._debounce.start()

    def _start(self, queue_now: bool = True) -> None:
        urls = self._urls()
        if not urls:
            return
        if self.tabs.currentIndex() == 0 and looks_like_media(urls[0]):
            self.quality = self.qual.currentData()
        self.seg_count = self.threads.currentData()
        self.speed_limit = self.limit.currentData()
        self.start_at = float(self.start_when.currentData() or 0)
        self.dest_dir = self.save_to.text().strip() or str(self.win.mgr.dest_dir)
        for u in urls:
            self.win.add_url(u, quality=self.quality, dest_dir=self.dest_dir,
                             seg_count=self.seg_count if not looks_like_media(u) else 0,
                             speed_limit=self.speed_limit,
                             start_at=self.start_at)
        self.accept()

    def start(self) -> None:
        self._start()


def _fmt(n: float) -> str:
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or u == "TB":
            return f"{int(n)} B" if u == "B" else f"{n:3.1f} {u}"
        n /= 1024
    return f"{n:.1f} TB"
