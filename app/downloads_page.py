"""GrabIt Downloads page — v1.0 mockup (Downloads · Dark.png).

Header (title + Pause all + New download), three stat cards (download
speed + sparkline, active/slot limit, connections), filter tabs +
search, a live job table (icon tile, name + host·size, progress bar
with %, speed, ETA, status pill, row actions) and a footer with
totals + "When finished" dropdown.
"""
from __future__ import annotations

import os
import subprocess
import sys
import time

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QMenu,
    QProgressBar, QPushButton, QScrollArea, QTabBar, QVBoxLayout,
    QWidget,
)

from . import theme
from .engine import MAX_SEGMENTS
from .widgets import (
    Sparkline, file_icon_pixmap, fmt, fmt_eta, host_of, make_pill,
    update_pill,
)

SLOT_LIMIT = 5  # global concurrency slots (engine enforces in a later step)
ACTIVE = ("pending", "running", "paused", "error")
RANK = {"running": 0, "pending": 1, "paused": 2, "error": 3}
BAR_KEY = {"running": "accent", "pending": "accent",
           "paused": "amber", "error": "red"}


def fmt_units(n: float) -> tuple[str, str]:
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or u == "TB":
            return (f"{int(n)}", u) if u == "B" else (f"{n:.1f}", u)
        n /= 1024
    return f"{n:.1f}", "TB"


class Row(QFrame):
    """One job row: icon + name/sub | speed | ETA | pill + actions,
    with a progress bar + % beneath the name."""

    def __init__(self, win, dl, parent=None):
        super().__init__(parent)
        self.win = win
        self.setObjectName("seg")
        self.setFixedHeight(74)

        top = QHBoxLayout()
        top.setSpacing(12)
        self.icon = QLabel()
        self.icon.setFixedSize(40, 40)
        self.icon.setPixmap(file_icon_pixmap(dl.filename, 40))
        name_v = QVBoxLayout()
        name_v.setSpacing(3)
        self.name = QLabel(dl.filename)
        self.name.setStyleSheet("font-weight:600; font-size:14px;")
        self.name.setToolTip(dl.url)
        self.sub = QLabel("")
        self.sub.setObjectName("muted")
        name_v.addWidget(self.name)
        name_v.addWidget(self.sub)

        self.speed = QLabel("—")
        self.speed.setFixedWidth(92)
        self.speed.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.speed.setStyleSheet("font-weight:600;")
        self.eta = QLabel("—")
        self.eta.setObjectName("muted")
        self.eta.setFixedWidth(64)
        self.eta.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.pill = make_pill(dl.state.value)
        self.pill.setFixedWidth(104)
        self.act_btn = QPushButton()
        self.act_btn.setObjectName("iconBtn")
        self.act_btn.setFixedSize(26, 26)
        self.more_btn = QPushButton("⋯")
        self.more_btn.setObjectName("iconBtn")
        self.more_btn.setFixedSize(26, 26)

        top.addWidget(self.icon)
        top.addLayout(name_v, 1)
        top.addWidget(self.speed)
        top.addWidget(self.eta)
        top.addWidget(self.pill)
        top.addWidget(self.act_btn)
        top.addWidget(self.more_btn)

        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(4)
        self.pct = QLabel("0%")
        self.pct.setObjectName("muted")
        self.pct.setFixedWidth(42)
        bot = QHBoxLayout()
        bot.setSpacing(8)
        bot.addSpacing(52)  # align under the name (icon 40 + gap 12)
        bot.addWidget(self.bar, 1)
        bot.addWidget(self.pct)

        v = QVBoxLayout(self)
        v.setContentsMargins(14, 9, 14, 9)
        v.setSpacing(8)
        v.addLayout(top)
        v.addLayout(bot)

        self.act_btn.clicked.connect(lambda: self._act(self._dl))
        self.more_btn.clicked.connect(lambda: self._more(self._dl))
        self._dl = dl
        self.update(dl)

    def mouseDoubleClickEvent(self, ev) -> None:
        self.win.open_transfer(self._dl.id)
        ev.accept()

    def _act(self, dl) -> None:
        st = dl.state.value
        if st == "running":
            self.win.act("pause", dl)
        elif st == "paused":
            self.win.act("resume", dl)
        elif st == "error":
            self._retry(dl)

    def _retry(self, dl) -> None:
        self.win.act("remove", dl)
        self.win.add_url(dl.url, filename=dl.filename,
                         referer=dl.meta.get("referer", ""))

    def _more(self, dl) -> None:
        m = QMenu(self)
        if dl.state.value == "running":
            m.addAction("Cancel", lambda: self.win.act("cancel", dl))
        m.addAction("Remove", lambda: self.win.act("remove", dl))
        m.exec(self.more_btn.mapToGlobal(
            self.more_btn.rect().bottomLeft()))

    def update(self, dl) -> None:
        self._dl = dl
        t = theme.THEMES[theme.current()]
        st = dl.state.value
        self.sub.setText(
            f"{host_of(dl.url)} · {fmt(dl.done)}"
            + (f" of {fmt(dl.total_size)}" if dl.total_size > 0 else ""))

        frac = (dl.done / dl.total_size) if dl.total_size > 0 else 0.0
        self.bar.setValue(int(frac * 1000))
        color = t[BAR_KEY.get(st, "accent")]
        self.bar.setStyleSheet(f"QProgressBar::chunk {{ background:{color}; }}")
        if dl.total_size > 0:
            self.pct.setText(f"{int(frac * 100)}%")
        else:
            self.pct.setText("—")
        self.pct.setStyleSheet(f"color:{color}; font-size:11px; font-weight:600;")

        if st == "running" and dl.speed > 0:
            self.speed.setText(f"{fmt(dl.speed)}/s")
            rem = (dl.total_size - dl.done) / dl.speed if dl.total_size > 0 else 0
            self.eta.setText(fmt_eta(rem) if dl.total_size > 0 else "—")
        else:
            self.speed.setText("—")
            self.eta.setText("—")

        update_pill(self.pill, st)
        if st == "running" and not dl.is_media:
            self.act_btn.setText("❙❙")
            self.act_btn.setVisible(True)
            self.act_btn.setToolTip("Pause")
        elif st == "paused":
            self.act_btn.setText("▶")
            self.act_btn.setVisible(True)
            self.act_btn.setToolTip("Resume")
        elif st == "error":
            self.act_btn.setText("↻")
            self.act_btn.setVisible(True)
            self.act_btn.setToolTip("Retry")
        else:
            self.act_btn.setVisible(False)


class DownloadsPage(QWidget):
    def __init__(self, win, mgr, parent=None):
        super().__init__(parent)
        self.win = win
        self.mgr = mgr
        self._rows: dict[str, Row] = {}
        self._order: list[str] = []
        self._q = ""
        self._tab = "all"
        self._prev: dict[str, str] = {}
        self._sess: list[float] = []
        self._last_samp = 0.0

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 22, 28, 12)
        root.setSpacing(14)

        # ---- header ----
        head = QHBoxLayout()
        head.setSpacing(10)
        tt = QVBoxLayout()
        tt.setSpacing(2)
        title = QLabel("Downloads")
        title.setObjectName("title")
        sub = QLabel("Everything you need. Arriving faster.")
        sub.setObjectName("subtitle")
        tt.addWidget(title)
        tt.addWidget(sub)
        head.addLayout(tt)
        head.addStretch(1)
        self.pause_all = QPushButton("❙❙  Pause all")
        self.new_btn = QPushButton("+  New download")
        self.new_btn.setObjectName("go")
        head.addWidget(self.pause_all)
        head.addWidget(self.new_btn)
        root.addLayout(head)

        # ---- stat cards ----
        self.spark = Sparkline(bars=20)
        self.spark.setFixedWidth(150)
        self.stat_speed, self.sp_num, self.sp_unit, self.sp_note = \
            self._stat_card("DOWNLOAD SPEED", spark=self.spark)
        self.stat_active, self.sa_num, self.sa_unit, self.sa_note = \
            self._stat_card("ACTIVE DOWNLOADS")
        self.stat_conn, self.sc_num, self.sc_unit, self.sc_note = \
            self._stat_card("CONNECTIONS")
        cards = QHBoxLayout()
        cards.setSpacing(14)
        for c in (self.stat_speed, self.stat_active, self.stat_conn):
            cards.addWidget(c, 1)
        root.addLayout(cards)

        # ---- filter tabs + search ----
        filt = QHBoxLayout()
        filt.setSpacing(10)
        self.tabs = QTabBar()
        for key, label in (("all", "All downloads"), ("active", "Active"),
                           ("paused", "Paused"), ("error", "Error")):
            self.tabs.addTab(label)
        self.tabs.setExpanding(False)
        self.tabs.currentChanged.connect(self._on_tab)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search downloads…")
        self.search.setFixedWidth(240)
        self.search.textChanged.connect(self._on_search)
        filt.addWidget(self.tabs)
        filt.addStretch(1)
        filt.addWidget(self.search)
        root.addLayout(filt)

        # ---- table column headers ----
        header = QHBoxLayout()
        header.setSpacing(12)
        for text, w, stretch in (("FILE NAME", 0, 1), ("SPEED", 92, 0),
                                 ("TIME LEFT", 64, 0), ("STATUS", 164, 0)):
            lbl = QLabel(text)
            lbl.setObjectName("label")
            if stretch:
                header.addWidget(lbl, 1)
            else:
                lbl.setFixedWidth(w)
                lbl.setAlignment(Qt.AlignRight)
                header.addWidget(lbl)
        root.addLayout(header)

        # ---- rows ----
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.holder = QWidget()
        self.list_v = QVBoxLayout(self.holder)
        self.list_v.setContentsMargins(0, 4, 6, 0)
        self.list_v.setSpacing(8)
        self.empty = QLabel(
            "No active downloads\nUse “New download”, or click a download "
            "link in your browser.")
        self.empty.setObjectName("muted")
        self.empty.setAlignment(Qt.AlignCenter)
        self.empty.setFixedHeight(180)
        self.list_v.addWidget(self.empty)
        self.list_v.addStretch(1)
        self.scroll.setWidget(self.holder)
        root.addWidget(self.scroll, 1)

        # ---- footer ----
        foot = QHBoxLayout()
        self.total_lbl = QLabel("")
        self.total_lbl.setObjectName("muted")
        foot.addWidget(self.total_lbl)
        foot.addStretch(1)
        wf_lbl = QLabel("When finished:")
        wf_lbl.setObjectName("muted")
        self.wf = QComboBox()
        self.wf.addItems(["Do nothing", "Open folder", "Show in Completed"])
        self.wf.setFixedWidth(170)
        foot.addWidget(wf_lbl)
        foot.addWidget(self.wf)
        root.addLayout(foot)

        self.pause_all.clicked.connect(self._pause_all)
        self.new_btn.clicked.connect(self.win._new_download)

    def _stat_card(self, label: str, spark: Sparkline | None = None
                   ) -> tuple[QFrame, QLabel, QLabel, QLabel]:
        card = QFrame()
        card.setObjectName("cardFlat")
        card.setFixedHeight(104)
        v = QVBoxLayout(card)
        v.setContentsMargins(16, 14, 16, 12)
        v.setSpacing(6)
        lab = QLabel(label)
        lab.setObjectName("label")
        mid = QHBoxLayout()
        mid.setSpacing(6)
        num = QLabel("0")
        num.setObjectName("stat")
        unit = QLabel("")
        unit.setObjectName("muted")
        mid.addWidget(num)
        mid.addWidget(unit)
        mid.addStretch(1)
        if spark is not None:
            mid.addWidget(spark)
        note = QLabel("")
        note.setObjectName("statnote")
        v.addWidget(lab)
        v.addLayout(mid)
        v.addStretch(1)
        v.addWidget(note)
        return card, num, unit, note

    # ---------- events ----------

    def _on_tab(self, i: int) -> None:
        self._tab = ("all", "active", "paused", "error")[i]
        self.refresh()

    def _on_search(self, text: str) -> None:
        self._q = text.strip().lower()
        self.refresh()

    def _pause_all(self) -> None:
        jobs = self.mgr.list()
        if any(j.state.value == "running" for j in jobs):
            for j in jobs:
                if j.state.value == "running":
                    self.win.act("pause", j)
        else:
            for j in jobs:
                if j.state.value == "paused":
                    self.win.act("resume", j)

    def _on_finished(self, dl) -> None:
        if self.wf.currentIndex() == 1 and dl.dest_dir:
            if sys.platform == "win32":
                os.startfile(dl.dest_dir)  # type: ignore[attr-defined]
            else:
                subprocess.Popen(["xdg-open", dl.dest_dir])
        elif self.wf.currentIndex() == 2:
            self.win.navigate("completed")

    # ---------- refresh (called by the shell tick) ----------

    def refresh(self) -> None:
        all_jobs = self.mgr.list()
        # when-finished hooks (finished jobs leave this view, detect first)
        for j in all_jobs:
            if self._prev.get(j.id) in ("running", "paused") \
                    and j.state.value == "finished":
                self._on_finished(j)
        self._prev = {j.id: j.state.value for j in all_jobs}

        active = [j for j in all_jobs if j.state.value in ACTIVE]
        if self._q:
            active = [j for j in active
                      if self._q in j.filename.lower()
                      or self._q in j.url.lower()]
        if self._tab == "active":
            shown = [j for j in active if j.state.value in ("pending", "running")]
        elif self._tab == "paused":
            shown = [j for j in active if j.state.value == "paused"]
        elif self._tab == "error":
            shown = [j for j in active if j.state.value == "error"]
        else:
            shown = active
        shown.sort(key=lambda j: (RANK.get(j.state.value, 9), j.id))

        self._sync_rows(shown)

        # stat cards (always from the full job list, not the tab filter)
        running = [j for j in all_jobs if j.state.value == "running"]
        n_run = len(running)
        n_wait = sum(1 for j in all_jobs if j.state.value == "pending")
        n_paused = sum(1 for j in all_jobs if j.state.value == "paused")
        n_err = sum(1 for j in all_jobs if j.state.value == "error")
        total_speed = sum(j.speed for j in running)

        now = time.time()
        if now - self._last_samp >= 1.0:
            self._sess.append(total_speed)
            self._sess = self._sess[-300:]
            self._last_samp = now
        agg: list[float] = [0.0] * 20
        for j in running:
            h = j.speed_history
            for i in range(20):
                idx = -(20 - i)
                if -len(h) <= idx < 0:
                    agg[i] += h[idx]
        self.spark.set_data(agg)

        num, unit = fmt_units(total_speed)
        self.sp_num.setText(num)
        self.sp_unit.setText(f"{unit}/s" if unit != "B" else "B/s")
        if len(self._sess) >= 10:
            avg = sum(self._sess) / len(self._sess)
            if avg > 1:
                pct = (total_speed - avg) / avg * 100
                self.sp_note.setText(
                    f"{'↑' if pct >= 0 else '↓'} {abs(pct):.1f}% this session")
                self.sp_note.setObjectName("ok" if pct >= 0 else "err")
            else:
                self.sp_note.setText("idle")
                self.sp_note.setObjectName("statnote")
        else:
            self.sp_note.setText("warming up…")
            self.sp_note.setObjectName("statnote")

        n_active = n_run + n_wait
        self.sa_num.setText(str(n_active))
        self.sa_unit.setText(f"/ {SLOT_LIMIT}")
        used = getattr(self.mgr, "slots_in_use", n_active)
        self.sa_note.setText(f"{max(0, SLOT_LIMIT - used)} slots available")
        conns = sum(j.seg_used for j in running if not j.is_media)
        self.sc_num.setText(str(conns))
        self.sc_unit.setText(f"/ {SLOT_LIMIT * MAX_SEGMENTS}")
        self.sc_note.setText(f"{MAX_SEGMENTS} threads per download")

        # tab counts + footer
        self.tabs.setTabText(0, f"All downloads  {len(active)}")
        self.tabs.setTabText(1, f"Active  {n_active}")
        self.tabs.setTabText(2, f"Paused  {n_paused}")
        self.tabs.setTabText(3, f"Error  {n_err}")
        foot = f"{len(active)} downloads · {n_active} active"
        if n_paused:
            foot += f", {n_paused} paused"
        if n_err:
            foot += f", {n_err} needs attention"
        self.total_lbl.setText(foot)
        self.pause_all.setText(
            "❙❙  Pause all" if n_run else "▶  Resume all")

    def _sync_rows(self, shown: list) -> None:
        order = [j.id for j in shown]
        seen = set(order)
        for j in shown:
            row = self._rows.get(j.id)
            if row is None:
                row = Row(self.win, j)
                self._rows[j.id] = row
        if order != self._order:
            for jid in order:
                self.list_v.addWidget(self._rows[jid])
            self._order = order
        for j in shown:
            self._rows[j.id].update(j)
        for jid, row in list(self._rows.items()):
            if jid not in seen:
                del self._rows[jid]
                self.list_v.removeWidget(row)
                row.deleteLater()
        self.empty.setVisible(not shown)
