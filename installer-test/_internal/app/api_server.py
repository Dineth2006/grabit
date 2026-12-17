"""Localhost HTTP API — the bridge between the browser extension and the app.

Binds 127.0.0.1 on the first free port in BASE_PORT..BASE_PORT+9 and writes
the chosen port to <user-data>/api_port.txt so the extension can find it.
"""
from __future__ import annotations

import json
import os
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

BASE_PORT = 8787
PORT_SPAN = 10
USER_DATA = Path(os.environ.get("GRABIT_DATA",
                                Path.home() / "AppData" / "Roaming" / "GrabIt"))

SITE_HINTS = (
    "youtube.com", "youtu.be", "tiktok.com", "instagram.com", "facebook.com",
    "fb.watch", "twitter.com", "x.com", "twitch.tv", "vimeo.com", "dailymotion",
    "reddit.com", "netflix.com", "crunchyroll.com", "bilibili.com", "ok.ru",
)


def looks_like_media(url: str) -> bool:
    host = (urlparse(url).netloc or "").lower()
    return any(h in host for h in SITE_HINTS)


class ApiServer:
    def __init__(self, mgr, media):
        self.mgr = mgr          # DownloadManager
        self.media = media      # MediaManager
        self.port: int | None = None
        self._httpd = None
        self._thread: threading.Thread | None = None

    # ---------- lifecycle ----------

    def start(self) -> int:
        for port in range(BASE_PORT, BASE_PORT + PORT_SPAN):
            try:
                self._httpd = ThreadingHTTPServer(("127.0.0.1", port),
                                                  _make_handler(self))
                self.port = port
                break
            except OSError:
                continue
        if self.port is None:
            raise RuntimeError(f"no free port in {BASE_PORT}..{BASE_PORT+PORT_SPAN-1}")
        USER_DATA.mkdir(parents=True, exist_ok=True)
        (USER_DATA / "api_port.txt").write_text(str(self.port))
        self._thread = threading.Thread(target=self._httpd.serve_forever,
                                        daemon=True, name="grabit-api")
        self._thread.start()
        return self.port

    def stop(self) -> None:
        if self._httpd:
            self._httpd.shutdown()
            self._httpd.server_close()
        pf = USER_DATA / "api_port.txt"
        if pf.exists():
            try:
                pf.unlink()
            except OSError:
                pass


# ---------- handler ----------

def _make_handler(api: ApiServer):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):  # quiet
            pass

        def _cors(self):
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")

        def _json(self, obj: dict, code: int = 200):
            body = json.dumps(obj).encode()
            self.send_response(code)
            self._cors()
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_OPTIONS(self):
            self.send_response(204)
            self._cors()
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_GET(self):
            p = urlparse(self.path).path
            if p == "/":
                self._json({"ok": True, "name": "grabit", "version": "0.1.0"})
            elif p == "/api/health":
                self._json({"ok": True})
            elif p == "/api/list":
                self._json({"ok": True, "downloads": [
                    d.to_dict() for d in api.mgr.list()]})
            else:
                self._json({"ok": False, "error": "not found"}, 404)

        def do_POST(self):
            p = urlparse(self.path).path
            try:
                n = int(self.headers.get("Content-Length") or 0)
                data = json.loads(self.rfile.read(n) or b"{}") if n else {}
            except (ValueError, json.JSONDecodeError):
                self._json({"ok": False, "error": "bad json"}, 400)
                return

            if p == "/api/add":
                url = (data.get("url") or "").strip()
                if not url.startswith(("http://", "https://")):
                    self._json({"ok": False, "error": "bad url"}, 400)
                    return
                kind = data.get("kind")
                if kind not in ("file", "media"):
                    kind = "media" if looks_like_media(url) else "file"
                dest = data.get("dest") or str(api.mgr.dest_dir)
                if kind == "media":
                    dl = api.media.add(url, quality=data.get("quality", "best"),
                                       dest_dir=dest,
                                       filename=data.get("filename", ""))
                else:
                    meta = {}
                    referer = (data.get("referer") or "").strip()
                    if referer:
                        meta["referer"] = referer
                    dl = api.mgr.add(url, filename=data.get("filename", ""),
                                     dest_dir=dest, kind="file", meta=meta)
                self._json({"ok": True, "id": dl.id, "kind": dl.kind,
                            "filename": dl.filename})
            elif p in ("/api/pause", "/api/resume", "/api/cancel", "/api/remove"):
                did = data.get("id", "")
                fn = getattr(api.mgr, p.split("/")[1])
                if p == "/api/cancel" and api.mgr.get(did) and api.mgr.get(did).is_media:
                    api.media.cancel(did)
                else:
                    fn(did)
                self._json({"ok": True, "id": did})
            else:
                self._json({"ok": False, "error": "not found"}, 404)

    return Handler


def port_file() -> Path:
    return USER_DATA / "api_port.txt"
