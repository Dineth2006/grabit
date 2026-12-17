"""Settings dialog (v1 transitional) — replaced by the full 7-section
Settings page in the phase-8 redesign. Kept in its own file so the app
stays fully functional while the new UI lands phase by phase.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QCheckBox, QDialog, QFileDialog, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QVBoxLayout,
)

from . import settings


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
        if hasattr(win, "status_dest"):
            win.status_dest.setText(f"saving to {win.mgr.dest_dir}")
        self.accept()
