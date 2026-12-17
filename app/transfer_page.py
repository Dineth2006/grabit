"""GrabIt Transfer details page — v1.0 mockup (Transfer details · Dark.png).

Breadcrumb back to Downloads, job header (icon, name, host·added,
Pause/Resume, close), 4-cell stat strip, 60 s transfer-speed chart,
Connection panel (probe data), 16-tile thread activity grid, and the
Save-to panel with "Show in Explorer".
"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from urllib.parse import urlparse

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QProgressBar, QPushButton,
    QVBoxLayout, QWidget,
)

from . import theme
from .engine import MAX_SEGMENTS
from .widgets import SpeedChart, file_icon_pixmap, fmt, fmt_eta, host_of


class ThreadTile(QFrame):
    """One segment tile: index + % + mini progress bar."""

    def __init__(self, idx: int, parent=None):
        super().__init__(parent)
        self.setObjectName("seg")
        self.setFixedHeight(52)
        v = QVBoxLayout(self)
        v.setContentsMargins(10, 7, 10, 8)
        v.setSpacing(6)
        top = QHBoxLayout()
        top.setSpacing(6)
        self.idx_lbl = QLabel(f"{idx:02d}")
        self.idx_lbl.setObjectName("muted")
        top.addWidget(self.idx_lbl)
        top.addStretch(1)
        self.pct = QLabel("0%")
        self.pct.setStyleSheet("font-size:11px; font-weight:600;")
        top.addWidget(self.pct)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(4)
        v.addLayout(top)
        v.addWidget(self.bar)

    def set_frac(self, frac: float, done: bool, accent: str,
                 green: str) -> None:
        t = theme.THEMES[theme.current()]
        frac = max(0.0, min(1.0, frac))
        color = green if done else accent
        self.pct.setText(f"{int(frac * 100)}%")
        self.pct.setStyleSheet(
            f"color:{color}; font-size:11px; font-weight:600;")
        self.bar.setValue(int(frac * 1000))
        self.bar.setStyleSheet(
            f"QProgressBar::chunk {{ background:{color}; }}")
        bg = t["green_tint"] if done else t["row"]
        self.setStyleSheet(f"background:{bg};")


class TransferPage(QWidget):
    probe_ready = Signal(dict)

    def __init__(self, win, dl_id: str, parent=None):
        super().__init__(parent)
        self.win = win
        self.dl_id = dl_id
        self._probe: dict = {}
        self._tiles: list[ThreadTile] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 18, 28, 14)
        root.setSpacing(14)

        # ---- breadcrumb ----
        crumb = QHBoxLayout()
        crumb.setSpacing(8)
        back = QPushButton("←")
        back.setObjectName("iconBtn")
        back.setFixedWidth(28)
        back.clicked.connect(lambda: win.navigate("downloads"))
        home = QPushButton("All downloads")
        home.setObjectName("link")
        home.clicked.connect(lambda: win.navigate("downloads"))
        slash = QLabel("/")
        slash.setObjectName("muted")
        here = QLabel("Transfer details")
        crumb.addWidget(back)
        crumb.addWidget(home)
        crumb.addWidget(slash)
        crumb.addWidget(here)
        crumb.addStretch(1)
        root.addLayout(crumb)

        # ---- job header ----
        head = QHBoxLayout()
        head.setSpacing(12)
        self.icon = QLabel()
        self.icon.setFixedSize(48, 48)
        hh = QVBoxLayout()
        hh.setSpacing(3)
        self.title = QLabel("")
        self.title.setStyleSheet("font-size:24px; font-weight:700;")
        self.sub = QLabel("")
        self.sub.setObjectName("muted")
        hh.addWidget(self.title)
        hh.addWidget(self.sub)
        head.addLayout(hh)
        head.addStretch(1)
        self.btn_state = QPushButton("")
        self.btn_state.setFixedHeight(36)
        self.close_btn = QPushButton("✕")
        self.close_btn.setObjectName("iconBtn")
        self.close_btn.setFixedSize(36, 36)
        self.close_btn.clicked.connect(lambda: win.navigate("downloads"))
        head.addWidget(self.btn_state)
        head.addWidget(self.close_btn)
        root.addLayout(head)

        # ---- stat strip (one card, 4 cells) ----
        strip = QFrame()
        strip.setObjectName("cardFlat")
        strip.setFixedHeight(96)
        sh = QHBoxLayout(strip)
        sh.setContentsMargins(8, 14, 8, 12)
        sh.setSpacing(0)
        cells = QHBoxLayout()
        cells.setSpacing(0)
        self._strip_vals: list[QLabel] = []
        self._strip_notes: list[QLabel] = []
        for i, v in enumerate(("Downloaded", "Download speed",
                               "Time remaining", "Progress")):
            w = QWidget()
            lv = QVBoxLayout(w)
            lv.setContentsMargins(18, 0, 18, 0)
            lv.setSpacing(4)
            lab = QLabel(v)
            lab.setObjectName("label")
            val = QLabel("—")
            val.setStyleSheet("font-size:22px; font-weight:700;")
            note = QLabel("")
            note.setObjectName("statnote")
            lv.addWidget(lab)
            lv.addWidget(val)
            lv.addStretch(1)
            lv.addWidget(note)
            self._strip_vals.append(val)
            self._strip_notes.append(note)
            cells.addWidget(w, 1)
            if i < 3:
                line = QFrame()
                line.setFixedWidth(1)
                line.setObjectName("vline")
                cells.addWidget(line)
        sh.addLayout(cells, 1)
        root.addWidget(strip)

        # ---- chart + connection (2 columns) ----
        mid = QHBoxLayout()
        mid.setSpacing(14)
        chart_card = QFrame()
        chart_card.setObjectName("cardFlat")
        cv = QVBoxLayout(chart_card)
        cv.setContentsMargins(16, 14, 16, 14)
        cv.setSpacing(10)
        ch_head = QHBoxLayout()
        ct = QLabel("Transfer speed")
        ct.setStyleSheet("font-size:15px; font-weight:600;")
        self.speed_lbl = QLabel("0 B/s")
        self.speed_lbl.setObjectName("accent")
        self.speed_lbl.setStyleSheet(
            f"font-size:13px; font-weight:600; color:"
            f"{theme.THEMES[theme.current()]['accent']};")
        ch_head.addWidget(ct)
        ch_head.addStretch(1)
        ch_head.addWidget(self.speed_lbl)
        self.chart = SpeedChart(seconds=60)
        self.chart.setFixedHeight(210)
        cv.addLayout(ch_head)
        cv.addWidget(self.chart)
        mid.addWidget(chart_card, 3)

        conn_card = QFrame()
        conn_card.setObjectName("cardFlat")
        conn_v = QVBoxLayout(conn_card)
        conn_v.setContentsMargins(16, 14, 16, 16)
        conn_v.setSpacing(12)
        ct2 = QLabel("Connection")
        ct2.setStyleSheet("font-size:15px; font-weight:600;")
        conn_v.addWidget(ct2)
        self.c_proto = self._conn_row(conn_v, "Protocol")
        self.c_server = self._conn_row(conn_v, "Server")
        self.c_range = self._conn_row(conn_v, "Range requests")
        self.c_resume = self._conn_row(conn_v, "Resume support")
        self.c_threads = self._conn_row(conn_v, "Max. threads")
        conn_v.addStretch(1)
        mid.addWidget(conn_card, 2)
        root.addLayout(mid, 1)

        # ---- thread activity ----
        ta = QVBoxLayout()
        ta.setSpacing(6)
        ta_head = QHBoxLayout()
        at = QLabel("Thread activity")
        at.setStyleSheet("font-size:15px; font-weight:600;")
        leg1 = QLabel("● Downloading")
        leg1.setObjectName("accent")
        leg2 = QLabel("● Complete")
        leg2.setStyleSheet(
            f"color:{theme.THEMES[theme.current()]['green']};")
        ta_head.addWidget(at)
        ta_head.addStretch(1)
        ta_head.addWidget(leg1)
        ta_head.addSpacing(16)
        ta_head.addWidget(leg2)
        self.ta_sub = QLabel("")
        self.ta_sub.setObjectName("muted")
        ta.addLayout(ta_head)
        ta.addWidget(self.ta_sub)
        self.grid = QHBoxLayout()
        self.grid.setSpacing(10)
        for i in range(16):
            self._tiles.append(ThreadTile(i + 1))
        for i in range(8):
            col = QVBoxLayout()
            col.setSpacing(10)
            col.addWidget(self._tiles[i])      # seg i   -> top row  (01..08)
            col.addWidget(self._tiles[i + 8])  # seg i+8 -> bottom   (09..16)
            self.grid.addLayout(col)
        ta.addLayout(self.grid)
        root.addLayout(ta)

        # ---- save to ----
        save = QFrame()
        save.setObjectName("cardFlat")
        sv = QHBoxLayout(save)
        sv.setContentsMargins(16, 12, 16, 12)
        sv.setSpacing(12)
        fld = QLabel("🗀")
        fld.setStyleSheet("font-size:18px;")
        sv_lbl = QVBoxLayout()
        sv_lbl.setSpacing(2)
        lab = QLabel("Save to")
        lab.setObjectName("label")
        self.save_path = QLabel("")
        self.save_path.setObjectName("muted")
        sv_lbl.addWidget(lab)
        sv_lbl.addWidget(self.save_path)
        sv.addLayout(sv_lbl)
        sv.addStretch(1)
        show_btn = QPushButton("Show in Explorer")
        show_btn.setObjectName("link")
        show_btn.clicked.connect(self._show_in_explorer)
        sv.addWidget(show_btn)
        root.addWidget(save)

        self.btn_state.clicked.connect(self._toggle_pause)
        self.probe_ready.connect(self._on_probe)
        self._start_probe()
        self.refresh()

    # ---------- helpers ----------

    def _conn_row(self, layout: QVBoxLayout, label: str) -> QLabel:
        h = QHBoxLayout()
        h.setSpacing(8)
        lab = QLabel(label)
        lab.setObjectName("muted")
        lab.setFixedWidth(110)
        val = QLabel("…")
        val.setStyleSheet("font-weight:600;")
        h.addWidget(lab)
        h.addWidget(val)
        h.addStretch(1)
        layout.addLayout(h)
        return val

    def _job(self):
        return self.win.mgr.get(self.dl_id)

    def _start_probe(self) -> None:
        dl = self._job()
        if dl is None or dl.is_media:
            return
        url, ref = dl.url, dl.meta.get("referer", "")

        def worker():
            from .api_server import probe_url
            self.probe_ready.emit(probe_url(url, ref))

        threading.Thread(target=worker, daemon=True).start()

    def _on_probe(self, out: dict) -> None:
        self._probe = out
        t = theme.THEMES[theme.current()]
        self.c_proto.setText(
            (urlparse(self._job().url).scheme or "http").upper()
            if self._job() else "HTTP")
        self.c_server.setText(host_of(self._job().url) if self._job() else "—")
        rng = out.get("accept_ranges", "")
        self.c_range.setText("Supported" if rng == "bytes" else "Not supported")
        self.c_range.setStyleSheet(
            f"color:{t['green'] if rng == 'bytes' else t['red']};"
            " font-weight:600;")
        self.c_resume.setText(
            "Available" if rng == "bytes" else "Unavailable")
        self.c_resume.setStyleSheet(
            f"color:{t['green'] if rng == 'bytes' else t['text_3']};"
            " font-weight:600;")
        self.c_threads.setText(f"{MAX_SEGMENTS} connections")
        if out.get("error"):
            self.c_proto.setText(f"Probe failed — {out['error']}")

    def _toggle_pause(self) -> None:
        dl = self._job()
        if dl is None:
            return
        if dl.state.value == "paused":
            self.win.act("resume", dl)
        elif dl.state.value in ("running", "pending"):
            self.win.act("pause", dl)

    def _show_in_explorer(self) -> None:
        dl = self._job()
        if dl is None:
            return
        path = str(dl.part_path) if dl.part_path and dl.part_path.exists() \
            else str(dl.path)
        if sys.platform == "win32":
            subprocess.Popen(["explorer", f"/select,{path}"])
        else:
            subprocess.Popen(["xdg-open", os.path.dirname(path)])

    # ---------- refresh (shell tick) ----------

    def refresh(self) -> None:
        t = theme.THEMES[theme.current()]
        dl = self._job()
        for tile in self._tiles:
            tile.hide()
        if dl is None:
            self.title.setText("Download not found")
            self.sub.setText("This transfer is no longer in the list.")
            self.btn_state.setEnabled(False)
            return
        self.icon.setPixmap(file_icon_pixmap(dl.filename, 48))
        self.title.setText(dl.filename)
        tm = time.localtime(dl.created)
        h = tm.tm_hour % 12 or 12
        ap = "AM" if tm.tm_hour < 12 else "PM"
        if time.strftime("%Y-%m-%d", tm) == time.strftime("%Y-%m-%d"):
            added = f"today at {h}:{tm.tm_min:02d} {ap}"
        else:
            added = f"{time.strftime('%b %d', tm)}, {h}:{tm.tm_min:02d} {ap}"
        self.sub.setText(f"{host_of(dl.url)} · Added {added}")

        st = dl.state.value
        if st == "paused":
            self.btn_state.setText("▶  Resume download")
        else:
            self.btn_state.setText("❙❙  Pause download")

        frac = (dl.done / dl.total_size) if dl.total_size > 0 else 0.0
        self._strip_vals[0].setText(fmt(dl.done))
        self._strip_notes[0].setText(
            f"of {fmt(dl.total_size)}" if dl.total_size > 0 else "unknown size")
        if st == "running" and dl.speed > 0:
            self._strip_vals[1].setText(f"{fmt(dl.speed)}/s")
        else:
            self._strip_vals[1].setText("0 B/s")
        limit = dl.meta.get("speed_limit", 0)
        self._strip_notes[1].setText(
            f"limited to {fmt(limit)}/s" if limit else "No speed limit")
        if st == "running" and dl.speed > 0 and dl.total_size > 0:
            self._strip_vals[2].setText(
                fmt_eta((dl.total_size - dl.done) / dl.speed))
        else:
            self._strip_vals[2].setText("—")
        rng = self._probe.get("accept_ranges", "")
        self._strip_notes[2].setText(
            "Resumable download" if rng == "bytes" else
            ("Single stream" if not dl.is_media else "Media download"))
        self._strip_vals[3].setText(
            f"{int(frac * 100)}%" if dl.total_size > 0 else "—")
        self._strip_vals[3].setStyleSheet(
            f"font-size:22px; font-weight:700; color:{t['accent']};")
        if dl.is_media:
            self._strip_notes[3].setText("yt-dlp media")
        elif dl.seg_used > 1:
            self._strip_notes[3].setText(
                f"{dl.seg_used} threads downloading"
                if st == "running" else f"{dl.seg_used} threads")
        else:
            self._strip_notes[3].setText("Single stream")

        self.speed_lbl.setStyleSheet(
            f"font-size:13px; font-weight:600; color:{t['accent']};")
        self.speed_lbl.setText(
            f"{fmt(dl.speed)}/s" if dl.speed > 0 else "0 B/s")
        self.chart.set_data(list(dl.speed_history))

        # thread tiles
        bounds = dl.seg_bounds or []
        n = len(bounds) if bounds else (1 if dl.is_media else dl.seg_used)
        if dl.is_media:
            self.ta_sub.setText("Media download via yt-dlp")
            for i, tile in enumerate(self._tiles[:1]):
                tile.show()
                tile.set_frac(frac, st == "finished", t["accent"],
                              t["green"])
        elif bounds:
            self.ta_sub.setText(
                f"{n} segments · "
                + ("Downloading in parallel" if st == "running"
                   else "Paused" if st == "paused" else "Idle"))
            for i, tile in enumerate(self._tiles[:n]):
                s, e = bounds[i]
                pos = dl.seg_pos[i] if i < len(dl.seg_pos) else s
                f = (pos - s) / (e - s) if e > s else 0.0
                tile.show()
                tile.set_frac(f, pos >= e, t["accent"], t["green"])
        else:
            self.ta_sub.setText("Single connection")
            tile = self._tiles[0]
            tile.show()
            tile.set_frac(frac, False, t["accent"], t["green"])

        path = str(dl.part_path) if dl.part_path and dl.part_path.exists() \
            else str(dl.path)
        self.save_path.setText(path)

        # divider recolor (theme-aware)
        for line in self.findChildren(QFrame, "vline"):
            line.setStyleSheet(f"background:{t['border']};")
