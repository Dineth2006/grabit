"""Desktop window and the private bridge to the bundled interface."""
from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

from PySide6.QtCore import (QBuffer, QEvent, QIODevice, QObject, Qt, QTimer,
                            QUrl, Signal, Slot, QSize, QRect)
from PySide6.QtGui import QDesktopServices, QIcon, QImageReader
from PySide6.QtPdf import QPdfDocument
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEnginePage
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import (QApplication, QFileDialog, QMainWindow, QMenu,
                               QMessageBox, QSystemTrayIcon)

from . import browsers, platforms, settings
from .api_server import looks_like_media, probe_url
from .ytdlp import inspect_media
from .engine import State, guess_filename, MAX_CONNECTIONS, connection_notice, facebook_video_share
from .version import AUTHOR, __version__, LINUX_PACKAGE, PREVIEW
from .updater import Updater

ROOT = Path(__file__).resolve().parent
INDEX = QUrl.fromLocalFile(str(ROOT / "ui/index.html"))


class LocalPage(QWebEnginePage):
    def acceptNavigationRequest(self, url, kind, main):
        return main and url == INDEX


def thumbnail(path):
    if path.suffix.lower() == ".pdf":
        pdf = QPdfDocument()
        if pdf.load(str(path)) != QPdfDocument.Error.None_ or not pdf.pageCount():
            return ""
        size = pdf.pagePointSize(0).toSize().scaled(500, 350, Qt.KeepAspectRatio)
        image = pdf.render(0, size)
    elif path.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".bmp"}:
        reader = QImageReader(str(path))
        reader.setScaledSize(reader.size().scaled(500, 350, Qt.KeepAspectRatio))
        image = reader.read()
    else:
        return ""
    buffer = QBuffer()
    buffer.open(QIODevice.WriteOnly)
    if image.save(buffer, "PNG"):
        return "data:image/png;base64," + base64.b64encode(buffer.data()).decode()
    return ""


class Bridge(QObject):
    changed = Signal(str)
    result = Signal(str)
    error = Signal(str)
    scanned = Signal(str, object)

    def __init__(self, win, mgr, media):
        super().__init__(win)
        self.win, self.mgr, self.media = win, mgr, media
        self.prefs = settings.load()
        self.prefs.update(dest=str(mgr.dest_dir), autostart=settings.autostart_enabled())
        self.updater = Updater(self) if platforms.WINDOWS or LINUX_PACKAGE else None
        self.browsers = win.api.browsers if win.api else browsers.Connections()
        self.detected = browsers.detect()
        self.desktop_notifications = not platforms.WINDOWS and bool(platforms.linux.notification_tool())
        self.files = {}
        self.scanning = False
        self.scanned.connect(self.receive_files)
        self.seen = {d.id for d in mgr.list() if d.state == State.FINISHED}
        self.last_scan = self.last_save = self.last_sample = 0
        self.speeds = []
        self.previous = None
        self.ready = False
        self.scan_id = None

    def open_folder(self, folder):
        directory = Path(folder)
        if not platforms.WINDOWS and not shutil.which("xdg-open") and platforms.linux.open_wsl_folder(directory):
            return
        if QDesktopServices.openUrl(QUrl.fromLocalFile(str(directory))):
            return
        self.error.emit(f"Could not open folder: {directory}")

    def receive_files(self, root, files):
        self.scanning = False
        if str(self.mgr.dest_dir) == root:
            self.files = files

    def scan(self, root):
        files = {}
        for folder, dirs, names in os.walk(root):
            dirs[:] = [d for d in dirs if not d.startswith(".") and d not in
                       {"node_modules", "__pycache__", "$RECYCLE.BIN"}]
            for name in names:
                if name.startswith(".") or name.endswith((".part", ".tmp")):
                    continue
                path = Path(folder) / name
                try:
                    st = path.stat()
                except OSError:
                    continue
                key = f"local{abs(hash(path))}"
                files[key] = dict(id=key, filename=name, dest_dir=folder, state="finished",
                                  total_size=st.st_size, finished_at=st.st_mtime, path=str(path))
        self.scanned.emit(root, files)

    def tick(self):
        now = time.monotonic()
        jobs = self.mgr.list()
        active = [d for d in jobs if d.state == State.RUNNING]
        if now - self.last_sample >= 1:
            self.last_sample = now
            self.speeds = self.speeds[-59:] + [sum(d.speed for d in active)]
            for d in active:
                d.speed_history = d.speed_history[-59:] + [d.speed]
        for d in jobs:
            if d.state == State.FINISHED and d.id not in self.seen:
                self.seen.add(d.id)
                self.last_scan = 0
                if self.prefs["notifications"]:
                    notified = self.desktop_notifications and platforms.linux.notify(d.filename)
                    if not notified and self.win.tray:
                        self.win.tray.showMessage("Download complete", d.filename)
                if not active and not any(j.state == State.PENDING for j in jobs):
                    if self.prefs["finish"] == "Show completed":
                        self.result.emit('{"page":"completed"}')
                    elif self.prefs["finish"] == "Open folder":
                        self.open_folder(d.dest_dir)
        if not self.scanning and now - self.last_scan >= 5:
            self.last_scan = now
            self.scanning = True
            threading.Thread(target=self.scan, args=(str(self.mgr.dest_dir),), daemon=True).start()
        if now - self.last_save >= 3:
            self.last_save = now
            try:
                self.mgr.checkpoint()
            except OSError as e:
                self.error.emit(str(e))
        try:
            disk = shutil.disk_usage(self.mgr.dest_dir)
            storage = [disk.used, disk.total]
        except OSError:
            storage = [0, 0]
        dark = QApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
        rows = []
        for d in jobs:
            row = d.to_dict()
            row["path"] = str(d.path)
            if d.state == State.FINISHED:
                try:
                    row["matches"] = d.path.stat().st_size == d.total_size
                except OSError:
                    row["matches"] = False
            rows.append(row)
        state = json.dumps(dict(jobs=rows, files=list(self.files.values()), prefs=self.prefs, max_connections=MAX_CONNECTIONS,
                                storage=storage, dark=dark, version=__version__, author=AUTHOR,
                                preview=PREVIEW, speeds=self.speeds,
                                maximized=self.win.isMaximized(), windows=platforms.WINDOWS,
                                updatesAvailable=self.updater is not None, tray=self.win.tray is not None,
                                canNotify=self.desktop_notifications or self.win.tray is not None,
                                browsers=self.browsers.snapshot(self.detected),
                                extensionFolder=str(browsers.extension_dir())))
        if state != self.previous:
            self.previous = state
            self.changed.emit(state)

    def inspect_links(self, request):
        items, errors, notices, collection = [], [], [], False
        for url in request["urls"]:
            if request["id"] != self.scan_id:
                return
            try:
                parsed = urlparse(url)
                if parsed.scheme not in ("http", "https") or not parsed.hostname:
                    raise ValueError("Invalid link")
                media = request.get("mediaPage") or looks_like_media(url)
                if media and not parsed.path.lower().endswith((".m3u8", ".mpd")):
                    entries, playlist, warnings = inspect_media(url)
                    notices.extend(warnings)
                    collection |= playlist
                    if not entries:
                        raise ValueError("No available entries")
                else:
                    entries = [dict(url=url, media=bool(media))]
                for entry in entries:
                    entry["title"] = entry.get("title") or guess_filename(entry["url"])
                items.extend(entries)
            except Exception as exc:
                notice = connection_notice(exc)
                if not notice and facebook_video_share(url):
                    notice = "Facebook could not provide the video. Open the shared link in a browser and paste the full video or reel URL."
                if notice and notice not in notices:
                    notices.append(notice)
                errors.append(url)
        if request["id"] == self.scan_id:
            self.result.emit(json.dumps(dict(review=request["id"], items=items,
                                             errors=errors, notices=notices, playlist=collection)))

    def probe(self, url):
        try:
            info = (dict(media=True, filename=guess_filename(url)) if looks_like_media(url)
                    else probe_url(url))
        except Exception as e:
            info = dict(error=str(e))
        self.result.emit(json.dumps(dict(url=url, info=info)))

    def configure(self, patch):
        prefs = {**self.prefs, **patch}
        dest = Path(prefs["dest"]).absolute()
        dest.mkdir(parents=True, exist_ok=True)
        if prefs["autostart"] != self.prefs["autostart"]:
            if not settings.set_autostart(prefs["autostart"]):
                raise OSError("Could not change startup settings")
        try:
            settings.save(prefs)
        except OSError:
            if prefs["autostart"] != self.prefs["autostart"]:
                settings.set_autostart(self.prefs["autostart"])
            raise
        self.prefs = prefs
        if self.mgr.dest_dir != dest:
            self.files = {}
            self.last_scan = 0
        self.mgr.dest_dir = self.media.dest_dir = dest
        self.mgr.max_seg = prefs["threads"]
        self.mgr.slot_limit = prefs["slots"]
        self.mgr.limit = prefs["limit"] * 1024**2
        self.mgr.dispatch()

    @Slot(str, str)
    def command(self, action, data):
        try:
            self.handle(action, json.loads(data))
            self.tick()
        except (ValueError, OSError, KeyError, TypeError) as e:
            self.previous = None
            self.error.emit(str(e))

    def handle(self, action, x):
        mgr = self.mgr
        if action == "ready":
            self.previous = None
            self.ready = True
        elif action == "reviewState" and self.win.api:
            self.win.api.review_state(x["id"], x["state"])
        elif action == "inspectLinks":
            self.scan_id = x["id"]
            threading.Thread(target=self.inspect_links, args=(x,), daemon=True).start()
        elif action == "cancelScan":
            self.scan_id = None
        elif action in ("checkUpdate", "installUpdate"):
            if self.updater is None:
                raise ValueError("In-app updates are unavailable on this platform.")
            self.updater.start(action == "installUpdate")
        elif action == "finishSetup" and not platforms.WINDOWS:
            # Only apply the wizard fields after the user confirms the summary.
            allowed = {"theme", "dest", "slots", "threads", "limit", "browser_prompts",
                       "autostart", "notifications"}
            changes = {k: v for k, v in x.items() if k in allowed}
            self.configure(dict(changes, setup_complete=True))
            self.result.emit(json.dumps({"setupSaved": True}))
        elif action == "settings":
            self.configure(x)
        elif action == "browserScan":
            self.detected = browsers.detect()
            if x != "silent":
                self.result.emit(json.dumps(dict(browserMessage="Browser list refreshed.")))
        elif action == "browserConnect":
            browsers.open_setup(x)
        elif action == "browserFolder":
            folder = browsers.extension_dir()
            if not (folder / "manifest.json").is_file():
                raise ValueError("Extension files missing. Run GrabIt setup again to restore them.")
            self.open_folder(folder)
        elif action == "browserCopy":
            QApplication.clipboard().setText(str(browsers.extension_dir()))
            self.result.emit(json.dumps(dict(browserMessage="Extension folder path copied.")))
        elif action in ("browserManage", "browserRepair"):
            self.browsers.request(x, "manage" if action == "browserManage" else "repair")
            self.result.emit(json.dumps(dict(browserMessage="Request sent. Open the extension popup to check in now.")))
        elif action == "reset":
            self.configure(dict(settings.defaults(), setup_complete=self.prefs["setup_complete"]))
        elif action == "browse":
            folder = QFileDialog.getExistingDirectory(self.win, "Download folder", str(mgr.dest_dir))
            if folder and x == "settings":
                self.configure({"dest": folder})
            elif folder:
                self.result.emit(json.dumps(dict(folder=folder)))
        elif action == "probe":
            if urlparse(x).scheme in ("http", "https"):
                threading.Thread(target=self.probe, args=(x,), daemon=True).start()
        elif action == "add":
            for item in x["items"]:
                url = item["url"]
                parsed = urlparse(url)
                if parsed.scheme not in ("http", "https") or not parsed.hostname:
                    raise ValueError("Enter a valid HTTP or HTTPS link on each line.")
            dest = Path(x["dest"] or mgr.dest_dir).absolute()
            dest.mkdir(parents=True, exist_ok=True)
            for item in x["items"]:
                url = item["url"]
                meta = dict(speed_limit=x["limit"] * 1024**2, seg_count=x["threads"],
                            start_at=x["at"], quality=x["quality"])
                if item["media"]:
                    meta["reviewed"] = True
                if item.get("position"):
                    meta["position"] = int(item["position"])
                mgr.add(url, dest_dir=str(dest), meta=meta,
                        filename=item["title"] if item["media"] else "",
                        kind="media" if item["media"] else "file")
            self.result.emit(json.dumps(dict(page="scheduled" if x["at"] > time.time() else "downloads",
                                             added=True)))
        elif action == "clear":
            for d in mgr.list():
                if d.state == State.FINISHED:
                    mgr.remove(d.id)
        elif action == "folder":
            self.open_folder(mgr.dest_dir)
        elif action in ("pause", "resume", "cancel", "remove", "start_now"):
            getattr(mgr, action)(x)
        elif action in ("open", "reveal", "preview", "delete"):
            d = mgr.get(x)
            path = d.path if d else Path(self.files[x]["path"])
            if action == "preview":
                self.result.emit(json.dumps(dict(preview=x, image=thumbnail(path))))
            elif action == "reveal":
                if os.name == "nt" and path.exists():
                    subprocess.Popen(["explorer.exe", "/select,", str(path)])
                else:
                    self.open_folder(path.parent)
            elif not path.is_file():
                raise OSError("This file is no longer available.")
            elif action == "delete":
                if QMessageBox.question(self.win, "Delete file", f"Permanently delete {path}?") == QMessageBox.Yes:
                    path.unlink()
                    self.last_scan = 0
            elif not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
                raise OSError("Could not open this file.")
        elif action == "window":
            if x == "close":
                self.win.close()
            elif x == "minimize":
                self.win.showMinimized()
            elif x == "maximize":
                self.win.showNormal() if self.win.isMaximized() else self.win.showMaximized()


class GrabItWindow(QMainWindow):
    def __init__(self, mgr, media, api):
        super().__init__()
        self.api = api
        self.setWindowTitle("GrabIt")
        icon = "grabit.ico" if platforms.WINDOWS else "grabit.png"
        self.setWindowIcon(QIcon(str(ROOT.parent / "assets" / icon)))
        self.setWindowFlag(Qt.FramelessWindowHint)
        self.resize(1240, 860)
        if platforms.WINDOWS:
            self.setMinimumSize(950, 620)
            self.resize(self.size().boundedTo(self.screen().availableSize()))
        else:
            self._fit_screen(self.screen().availableGeometry())
            self.screen().availableGeometryChanged.connect(self._fit_screen)
        self.view = QWebEngineView()
        self.view.setPage(LocalPage(self.view))
        self.view.setAcceptDrops(False)
        self.view.setContextMenuPolicy(Qt.NoContextMenu)
        self.setCentralWidget(self.view)
        self.channel = QWebChannel(self)
        self.bridge = Bridge(self, mgr, media)
        self.channel.registerObject("desktop", self.bridge)
        self.view.page().setWebChannel(self.channel)
        self.view.load(INDEX)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.bridge.tick)
        self.timer.start(400)
        if platforms.WINDOWS:
            QApplication.instance().installEventFilter(self)
        self.tray = None
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = QSystemTrayIcon(self.windowIcon(), self)
            menu = QMenu(self)
            menu.addAction("Show GrabIt", self.restore)
            menu.addAction("Quit GrabIt", QApplication.quit)
            self.tray.setContextMenu(menu)
            self.tray.activated.connect(lambda reason: self.restore()
                                        if reason == QSystemTrayIcon.Trigger else None)
            self.tray.show()

    @Slot(QRect)
    def _fit_screen(self, geometry):
        # Qt gives logical pixels after scaling and desktop panel reservations.
        if geometry.isEmpty() or self.screen().availableGeometry() != geometry:
            return
        self.setMinimumSize(min(950, geometry.width()), min(620, geometry.height()))
        if not self.isMaximized():
            self.resize(self.size().boundedTo(geometry.size()))

    def _screen_changed(self, screen):
        if screen:
            self._fit_screen(screen.availableGeometry())
            screen.availableGeometryChanged.connect(self._fit_screen, Qt.UniqueConnection)

    def showEvent(self, event):
        super().showEvent(event)
        # A global Python event filter can crash when Qt wraps private WebEngine
        # objects on Linux. The top-level QWindow receives pointer events first.
        if not platforms.WINDOWS and self.windowHandle():
            self.windowHandle().installEventFilter(self)
            if not getattr(self, "_watching_screens", False):
                self.windowHandle().screenChanged.connect(self._screen_changed)
                self._watching_screens = True

    def restore(self):
        self.showNormal()
        self.activateWindow()

    def eventFilter(self, obj, event):
        if event.type() in (QEvent.MouseButtonPress, QEvent.MouseButtonDblClick) and self.windowHandle():
            if event.button() == Qt.LeftButton and QApplication.activeWindow() == self:
                p = self.mapFromGlobal(event.globalPosition().toPoint())
                x, y = p.x(), p.y()
                edges = Qt.Edge(0)
                for gap, edge in [(x, Qt.LeftEdge), (y, Qt.TopEdge),
                                  (self.width()-x, Qt.RightEdge), (self.height()-y, Qt.BottomEdge)]:
                    if gap < 5:
                        edges |= edge
                if edges and not self.isMaximized():
                    return self.windowHandle().startSystemResize(edges)
                prefs = self.bridge.prefs
                distance = x if prefs["control_side"] == "left" else self.width() - x
                controls = 86 if prefs["control_style"] == "mac" else 138
                if 0 <= y < 44 and distance > controls:
                    if event.type() == QEvent.MouseButtonDblClick:
                        self.bridge.handle("window", "maximize")
                        return True
                    return self.windowHandle().startSystemMove()
        return super().eventFilter(obj, event)

    def closeEvent(self, event):
        if self.tray and self.bridge.prefs["start_minimized"]:
            event.ignore()
            self.hide()
        else:
            event.accept()
            QApplication.quit()
