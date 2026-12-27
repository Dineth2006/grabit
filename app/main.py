"""GrabIt — entry point. Wires engine + media + API server + GUI."""
from __future__ import annotations

import os
import sys
import hashlib
import json
from queue import SimpleQueue

from PySide6.QtCore import QTimer
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from pathlib import Path

from PySide6.QtWidgets import QApplication, QMessageBox

from . import platforms, settings
from .api_server import ApiServer
from .engine import DownloadManager, State
from .gui import GrabItWindow
from .ytdlp import MediaManager


def main() -> int:
    # Frozen exes default stdout to the system code page (cp1252 on en-US),
    # which chokes on unicode when output is redirected. Force UTF-8.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    app = QApplication(sys.argv)
    app.setApplicationName("GrabIt")
    if sys.platform.startswith("linux"):
        app.setDesktopFileName("grabit")
    if len(sys.argv) == 3 and sys.argv[1] == "--browser-setup":
        from .browsers import BROWSERS, open_setup
        for key in dict.fromkeys(sys.argv[2].split(",")):
            if key in BROWSERS:
                try:
                    open_setup(key)
                except (ValueError, OSError):
                    QMessageBox.warning(None, "GrabIt", "Open Settings → Browser integration to reconnect " + BROWSERS[key][0])
        return 0
    # Only one writer may own a profile and its partial files. A second
    # launch brings the existing window (including a background service) up.
    app.setQuitOnLastWindowClosed(False)
    name = "GrabIt-" + hashlib.sha256(str(settings.USER_DATA.resolve()).encode()).hexdigest()[:20]
    client = QLocalSocket()
    server = QLocalServer()
    if sys.platform.startswith("linux"):
        # Linux releases abstract sockets on exit, including crashes and SIGKILL.
        client.setSocketOptions(QLocalSocket.SocketOption.AbstractNamespaceOption)
        server.setSocketOptions(QLocalServer.SocketOption.AbstractNamespaceOption)
    client.connectToServer(name)
    if client.waitForConnected(500):
        if "--service" not in sys.argv:
            client.write(b"show")
            client.waitForBytesWritten(500)
        client.disconnectFromServer()
        return 0
    if not server.listen(name):
        return 1

    settings.USER_DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
    st = settings.load()
    dest = Path(os.environ.get("GRABIT_DEST", str(st["dest"])))
    dest.mkdir(parents=True, exist_ok=True)

    mgr = DownloadManager(str(dest), st["threads"], st["slots"],
                          history=settings.USER_DATA / "downloads.json",
                          limit=st["limit"] * 1024**2)
    media = MediaManager(dest_dir=str(dest))
    media.set_manager(mgr)

    api = ApiServer(mgr, media)
    browser_links = SimpleQueue()
    api.review_link = browser_links.put
    try:
        port = api.start()
    except RuntimeError as e:
        if "--service" not in sys.argv:
            QMessageBox.critical(None, "GrabIt", f"API server failed: {e}")
        else:
            print(f"API server failed: {e}")
        return 1

    mgr.restore(st["resume"])
    win = None
    checkpoint = QTimer()
    checkpoint.timeout.connect(mgr.checkpoint)

    if "--service" in sys.argv and not platforms.WINDOWS and st["notifications"]:
        # A login service has no visible window. Its timer stops on promotion.
        seen = {d.id for d in mgr.list() if d.state == State.FINISHED}

        def notify_finished():
            for job in mgr.list():
                if job.state == State.FINISHED and job.id not in seen:
                    seen.add(job.id)
                    platforms.linux.notify(job.filename)

        checkpoint.timeout.connect(notify_finished)

    def show_window():
        nonlocal win
        if win is None:
            checkpoint.stop()
            win = GrabItWindow(mgr, media, api)
        win.restore()

    def check_browser_links():
        if browser_links.empty():
            return
        if win is None or not win.isVisible() or win.isMinimized():
            show_window()
        if win.bridge.ready:
            win.bridge.result.emit(json.dumps({"browserLink": browser_links.get_nowait()}))

    link_timer = QTimer()
    link_timer.timeout.connect(check_browser_links)
    link_timer.start(300)

    def received():
        socket = server.nextPendingConnection()

        def read():
            if socket.readAll().data() == b"show":
                show_window()
            socket.deleteLater()

        socket.readyRead.connect(read)
        if socket.bytesAvailable():
            read()

    server.newConnection.connect(received)
    if "--service" in sys.argv:
        checkpoint.start(3000)
    else:
        win = GrabItWindow(mgr, media, api)
        win.show()

    code = app.exec()
    server.close()
    api.stop()
    mgr.shutdown()
    return code


if __name__ == "__main__":
    sys.exit(main())
