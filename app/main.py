"""GrabIt — entry point. Wires engine + media + API server + GUI."""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

from PySide6.QtWidgets import QApplication, QMessageBox

from . import settings
from .api_server import ApiServer
from .engine import DownloadManager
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
    from .fonts import register as _register_fonts
    _register_fonts()

    st = settings.load()
    dest = Path(os.environ.get("GRABIT_DEST", str(st["dest"])))
    dest.mkdir(parents=True, exist_ok=True)

    mgr = DownloadManager(dest_dir=str(dest))
    media = MediaManager(dest_dir=str(dest))
    media.set_manager(mgr)

    api = ApiServer(mgr, media)
    try:
        port = api.start()
    except RuntimeError as e:
        if "--service" not in sys.argv:
            QMessageBox.critical(None, "GrabIt", f"API server failed: {e}")
        else:
            print(f"API server failed: {e}")
        return 1

    if "--service" in sys.argv:
        # Background service: API + downloaders only, no window.
        print(f"GrabIt service running - API on port {port}, "
              f"downloads to {dest}")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
        api.stop()
        return 0

    win = GrabItWindow(mgr, media, api)
    win.show()
    print(f"GrabIt running - API on http://127.0.0.1:{port}")

    code = app.exec()
    api.stop()
    return code


if __name__ == "__main__":
    sys.exit(main())
