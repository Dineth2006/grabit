"""Localhost HTTP API — the bridge between the browser extension and the app.

Binds 127.0.0.1 on the first free port in BASE_PORT..BASE_PORT+9 and writes
the chosen port to <user-data>/api_port.txt so the extension can find it.
"""
from __future__ import annotations

import json
import os
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

BASE_PORT = 8787
PORT_SPAN = 10
USER_DATA = Path(os.environ.get("GRABIT_DATA",
                                Path.home() / "AppData" / "Roaming" / "GrabIt"))

# ---- security: only the browser extension (or local non-browser clients) ----
# The server binds 127.0.0.1 (LAN devices can never reach it), but ANY
# website the user visits could otherwise call it through the visitor's
# browser. Requests carrying a non-extension Origin get 403; requests with
# no Origin (curl, CLI, local tools) are allowed.


class RateLimiter:
    """Global cap on /api/add: max `limit` adds per `window` seconds."""

    def __init__(self, limit: int = 20, window: float = 60.0):
        self.limit, self.window = limit, window
        self.hits: list[float] = []
        self.mu = threading.Lock()

    def allow(self) -> bool:
        now = time.time()
        with self.mu:
            self.hits = [t for t in self.hits if now - t < self.window]
            if len(self.hits) >= self.limit:
                return False
            self.hits.append(now)
            return True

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
        self.rate = RateLimiter()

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
            # Echo the Origin back only for our browser extension; web pages
            # get no CORS headers, so their fetch() is blocked by the browser.
            o = self.headers.get("Origin") or ""
            if o.lower().startswith("chrome-extension://"):
                self.send_header("Access-Control-Allow-Origin", o)
                self.send_header("Access-Control-Allow-Methods",
                                 "GET, POST, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "Content-Type")

        def _origin_ok(self) -> bool:
            """Reject requests that carry a non-extension Origin (web pages)."""
            o = self.headers.get("Origin") or ""
            if o and not o.lower().startswith("chrome-extension://"):
                self._json({"ok": False, "error": "forbidden origin"}, 403)
                return False
            return True

        def _json(self, obj: dict, code: int = 200):
            body = json.dumps(obj).encode()
            self.send_response(code)
            self._cors()
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_OPTIONS(self):
            if not self._origin_ok():
                return
            self.send_response(204)
            self._cors()
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_GET(self):
            if not self._origin_ok():
                return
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
            if not self._origin_ok():
                return
            p = urlparse(self.path).path
            try:
                n = int(self.headers.get("Content-Length") or 0)
                data = json.loads(self.rfile.read(n) or b"{}") if n else {}
            except (ValueError, json.JSONDecodeError):
                self._json({"ok": False, "error": "bad json"}, 400)
                return

            if p == "/api/add":
                if not api.rate.allow():
                    self._json({"ok": False,
                                "error": "rate limit: max 20 adds/min"}, 429)
                    return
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
