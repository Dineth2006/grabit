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
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import requests

from .version import __version__
from .browsers import Connections
from .engine import facebook_video_share
from . import settings

BASE_PORT = 8787
PORT_SPAN = 10
USER_DATA = settings.USER_DATA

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


def looks_like_media(url: str) -> bool:
    """Keep direct files on the HTTP engine. Generic matches every URL."""
    from yt_dlp.extractor import gen_extractor_classes

    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return False
    if parsed.path.lower().endswith((".m3u8", ".mpd")):
        return True
    # Share links redirect to the canonical post before the site extractor runs.
    if facebook_video_share(url):
        return True
    if parsed.hostname in ("instagram.com", "www.instagram.com") and parsed.path.startswith("/share/"):
        return True
    # File hosts also have video extractors. Respect explicit file downloads.
    if parsed.hostname in ("dropbox.com", "www.dropbox.com"):
        query = parse_qs(parsed.query)
        if any("1" in query.get(key, []) for key in ("dl", "raw")):
            return False
    return any(ie.ie_key() != "Generic" and ie.working() and ie.suitable(url)
               for ie in gen_extractor_classes())


class LoopbackServer(ThreadingHTTPServer):
    # SO_REUSEADDR lets two Windows profiles claim the same live listener.
    allow_reuse_address = os.name != "nt"
    allow_reuse_port = False

    def server_bind(self):
        if os.name == "nt":
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


class ApiServer:
    def __init__(self, mgr, media):
        self.mgr = mgr          # DownloadManager
        self.media = media      # MediaManager
        self.port: int | None = None
        self._httpd = None
        self._thread: threading.Thread | None = None
        self.rate = RateLimiter()
        self.browsers = Connections()
        self.review_link = None
        self._reviews = {}
        self._review_lock = threading.Lock()

    def request_review(self, url, dest, quality):
        with self._review_lock:
            if any(row["url"] == url for row in self._reviews.values()):
                return False
            key = uuid.uuid4().hex
            self._reviews[key] = dict(url=url, state="waiting", created=time.time())
        try:
            self.review_link(dict(url=url, dest=dest, quality=quality, reviewId=key))
        except Exception:
            self.review_state(key, "closed")
            raise
        return True

    def review_state(self, key, state):
        with self._review_lock:
            if state == "closed":
                self._reviews.pop(key, None)
            elif key in self._reviews and state in ("checking", "choosing", "unavailable"):
                self._reviews[key]["state"] = state

    def reviews(self):
        with self._review_lock:
            return [row.copy() for row in self._reviews.values()]

    # ---------- lifecycle ----------

    def start(self) -> int:
        for port in range(BASE_PORT, BASE_PORT + PORT_SPAN):
            try:
                self._httpd = LoopbackServer(("127.0.0.1", port), _make_handler(self))
                self.port = port
                break
            except OSError:
                continue
        if self.port is None:
            raise RuntimeError(f"no free port in {BASE_PORT}..{BASE_PORT+PORT_SPAN-1}")
        USER_DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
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


# ---------- probe (HEAD with GET fallback) ----------

def probe_url(url: str, referer: str = "") -> dict:
    """Fetch file metadata without downloading: size, Range support,
    content-type, server, filename. Uses engine headers (UA + referer)."""
    from .engine import UA, guess_filename
    headers = {"User-Agent": UA, "Accept": "*/*", "Accept-Encoding": "identity",
               "Accept-Language": "en-US,en;q=0.9"}
    if referer:
        headers["Referer"] = referer
    out: dict = {"url": url, "status": 0, "content_length": 0,
                 "accept_ranges": "", "content_type": "",
                 "server": "", "filename": ""}
    with requests.Session() as sess:
        resp = None
        try:
            resp = sess.head(url, headers=headers, allow_redirects=True,
                             timeout=20)
        except requests.RequestException:
            resp = None
        if resp is None or resp.status_code >= 400:
            if resp is not None:
                resp.close()
            # fallback: ranged GET reads only headers
            try:
                r2 = sess.get(url, headers={**headers, "Range": "bytes=0-0"},
                              stream=True, timeout=20)
            except requests.RequestException as e:
                out["error"] = f"request failed: {e}"
                return out
            resp = r2
            if resp.status_code not in (200, 206):
                out["status"] = resp.status_code
                out["error"] = f"HTTP {resp.status_code}"
                resp.close()
                return out
        h = resp.headers
        out["status"] = resp.status_code
        cl = h.get("Content-Length")
        if resp.status_code == 206 and h.get("Content-Range"):
            # "bytes 0-0/12345" -> full size
            try:
                out["content_length"] = int(h["Content-Range"].rsplit("/", 1)[1])
            except (ValueError, IndexError):
                pass
        elif cl:
            out["content_length"] = int(cl)
        out["accept_ranges"] = h.get("Accept-Ranges", "")
        out["content_type"] = h.get("Content-Type", "")
        out["server"] = h.get("Server", "")
        out["filename"] = guess_filename(url, dict(h))
        resp.close()
    return out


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
                self.close_connection = True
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
                self._json({"ok": True, "name": "grabit",
                            "version": __version__})
            elif p == "/api/health":
                self._json({"ok": True})
            elif p == "/api/list":
                self._json({"ok": True, "theme": settings.load()["theme"], "reviews": api.reviews(),
                            "threads": api.mgr.max_seg, "version": __version__, "downloads": [
                    d.to_dict() for d in api.mgr.list()]})
            elif p == "/api/probe":
                qs = parse_qs(urlparse(self.path).query)
                url = (qs.get("url", [""])[0] or "").strip()
                if not url.startswith(("http://", "https://")):
                    self._json({"ok": False, "error": "bad url"}, 400)
                    return
                referer = (qs.get("referer", [""])[0] or "").strip()
                out = probe_url(url, referer)
                self._json({"ok": not out.get("error"), "probe": out})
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

            if not isinstance(data, dict):
                self._json({"ok": False, "error": "expected a JSON object"}, 400)
                return
            if p == "/api/browser":
                try:
                    action = api.browsers.report(data, self.headers.get("Origin", ""))
                except ValueError as exc:
                    self._json({"ok": False, "error": str(exc)}, 403)
                    return
                self._json(dict(ok=True, version=__version__, command=action,
                                prompts=settings.load()["browser_prompts"]))
                return
            # Fail closed for older extension workers replaying browser history.
            # This is a protocol check, not authentication of local processes.
            if p in ("/api/add", "/api/resume") and data.get("intent") != "manual":
                self._json({"ok": False, "error": "Manual request required. Reload the GrabIt extension."}, 403)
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
                if facebook_video_share(url):
                    kind = "media"
                elif kind not in ("file", "media"):
                    kind = "media" if looks_like_media(url) else "file"
                dest = data.get("dest") or str(api.mgr.dest_dir)
                meta = {"source": self.headers.get("Origin") or "local-api"}
                if kind == "media" and api.review_link and looks_like_media(url):
                    accepted = api.request_review(url, dest, data.get("quality") or "best")
                    self._json({"ok": True, "review": True, "duplicate": not accepted})
                    return
                if kind == "media":
                    dl = api.media.add(url, quality=data.get("quality", "best"),
                                       dest_dir=dest,
                                       filename=data.get("filename", ""), meta=meta)
                else:
                    referer = (data.get("referer") or "").strip()
                    if referer:
                        meta["referer"] = referer
                    dl = api.mgr.add(url, filename=data.get("filename", ""),
                                     dest_dir=dest, kind="file", meta=meta)
                self._json({"ok": True, "id": dl.id, "kind": dl.kind,
                            "filename": dl.filename})
            elif p in ("/api/pause", "/api/resume", "/api/cancel", "/api/remove"):
                did = data.get("id", "")
                fn = getattr(api.mgr, p.rsplit("/", 1)[1])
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
