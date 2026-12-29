"""Core download engine: segmented HTTP downloads with pause/resume."""
from __future__ import annotations

import errno
import json
import os
import re
import shutil
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import urlparse, unquote

import requests

CHUNK = 64 * 1024
MIN_SEGMENT = 256 * 1024  # amortize each range request over at least four chunks
MAX_SEGMENTS = 16
MAX_CONNECTIONS = 64


def facebook_video_share(url):
    link = urlparse(url)
    return (link.scheme in ("https", "http")
            and link.hostname in ("facebook.com", "www.facebook.com", "m.facebook.com")
            and bool(re.fullmatch(r"/share/[vr]/[\w-]+/?", link.path)))


def connection_notice(error):
    if "WinError 10013" in str(error):
        return ("Windows denied the network connection (10013). Check GrabIt's network "
                "permissions and try again.")
    return ""


UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")


def headers_for(dl: Download, extra: dict | None = None) -> dict:
    """Browser-like headers; adds Referer when the caller supplied one."""
    h = {"User-Agent": UA, "Accept": "*/*", "Accept-Encoding": "identity", "Accept-Language": "en-US,en;q=0.9"}
    ref = dl.meta.get("referer")
    if ref:
        h["Referer"] = ref
    if extra:
        h.update(extra)
    return h


class State(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    PAUSED = "paused"
    FINISHED = "finished"
    ERROR = "error"
    CANCELLED = "cancelled"


@dataclass
class Download:
    id: str
    url: str
    filename: str
    dest_dir: str
    kind: str = "file"  # "file" (HTTP engine) | "media" (yt-dlp)
    total_size: int = 0
    done: int = 0
    speed: float = 0.0
    state: State = State.PENDING
    error: str = ""
    seg_used: int = 0  # connection count used (0 = unknown / media)
    speed_history: list = field(default_factory=list, repr=False)  # ~1 Hz, 60 s window
    seg_pos: list = field(default_factory=list, repr=False)  # byte position per segment
    seg_bounds: list = field(default_factory=list, repr=False)  # (start, end) per segment
    meta: dict = field(default_factory=dict)
    created: float = field(default_factory=time.time)
    finished_at: float = 0.0
    part_path: Optional[Path] = None
    # internal
    _stop: threading.Event = field(default_factory=threading.Event)
    _next_read: float = 0
    _connections: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)


    @property
    def path(self) -> Path:
        return Path(self.dest_dir) / self.filename

    @property
    def progress(self) -> float:
        if self.total_size <= 0:
            return 0.0
        return min(1.0, self.done / self.total_size)

    @property
    def is_media(self) -> bool:
        return self.kind == "media"

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "url": self.url,
            "filename": self.filename,
            "dest_dir": self.dest_dir,
            "kind": self.kind,
            "total_size": self.total_size,
            "done": self.done,
            "speed": round(self.speed, 1),
            "state": self.state.value,
            "error": connection_notice(self.error) or self.error,
            "segments": self.seg_used,
            "connections": self._connections,
            "peak_connections": self.meta.get("peak_connections", 0),
            "fragments": self.meta.get("fragments"),
            "progress": round(self.progress, 4),
            "speed_history": list(self.speed_history[-60:]),
            "seg_pos": list(self.seg_pos),
            "bounds": list(self.seg_bounds),
            "ranges": self.meta.get("ranges"),
            "start_at": self.meta.get("start_at", 0),
            "limit": self.meta.get("speed_limit", 0),
            "threads": self.meta.get("seg_count", 1),
            "protocol": self.meta.get("protocol", ""),
            "created": self.created,
            "finished_at": self.finished_at,
            "file": self.meta.get("file", ""),
        }


def guess_filename(url: str, headers: dict | None = None) -> str:
    """Pick a sane filename from Content-Disposition, then URL path."""
    cd = (headers or {}).get("Content-Disposition", "")
    m = re.search(r'filename\*?=(?:UTF-8\'\')?"?([^";]+)"?', cd, re.I)
    if m:
        name = unquote(m.group(1)).strip()
        if name:
            return os.path.basename(name)
    path = urlparse(url).path
    name = unquote(os.path.basename(path))
    return name or "download.bin"


def unique_path(dest: Path) -> Path:
    """Avoid collisions: file.ext, file (1).ext, ..."""
    if not os.path.lexists(dest):
        return dest
    stem, suffix = dest.stem, dest.suffix
    i = 1
    while True:
        cand = dest.with_name(f"{stem} ({i}){suffix}")
        if not os.path.lexists(cand):
            return cand
        i += 1


def finish_file(source: Path, dest: Path) -> Path:
    """Publish a completed file without replacing another transfer's output."""
    while True:
        target = unique_path(dest)
        try:
            if os.name == "nt":
                source.rename(target)  # Windows rename refuses existing destinations.
                return target
            try:
                os.link(source, target)
            except OSError as error:
                if error.errno not in (errno.EOPNOTSUPP, errno.EPERM, errno.EXDEV):
                    raise
                # Downloads may be on a removable drive without hard links.
                with source.open("rb") as src, target.open("xb") as dst:
                    try:
                        shutil.copyfileobj(src, dst, 1024 * 1024)
                        dst.flush()
                    except OSError:
                        target.unlink(missing_ok=True)
                        raise
        except FileExistsError:
            continue
        source.unlink()
        return target


def safe_name(name):
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")
    if os.name == "nt":
        name = name[:220]
    if re.match(r"^(con|nul|prn|aux|com\d|lpt\d)(\.|$)", name, re.I):
        name = "_" + name
    if os.name == "posix" and len(name.encode("utf8")) > 220:
        # Preserve normal extensions and leave room for numbered duplicates.
        suffix = Path(name).suffix
        if len(suffix.encode("utf8")) > 32:
            suffix = ""
        budget = 220 - len(suffix.encode("utf8"))
        name = name.encode("utf8")[:budget].decode("utf8", "ignore") + suffix
    return name or "download.bin"


class DownloadManager:
    """One queue for scheduled, HTTP and media jobs. Only running jobs own slots."""

    def __init__(self, dest_dir="downloads", max_seg=16, slot_limit=5,
                 on_update=None, history=None, limit=0):
        self.dest_dir = Path(dest_dir)
        self.dest_dir.mkdir(parents=True, exist_ok=True)
        self.max_seg = max_seg
        self.slot_limit = slot_limit
        self.limit = limit
        self.on_update = on_update
        self.history = history
        self.media_worker = None
        self._items = {}
        self._active = set()
        self._connections = threading.BoundedSemaphore(MAX_CONNECTIONS)
        self._mu = threading.RLock()
        self._saving = threading.Lock()
        self._saved = None
        self._closing = False
        self._timer = None

    def add(self, url, filename="", dest_dir="", kind="file", meta=None):
        dl = Download(uuid.uuid4().hex[:12], url, safe_name(filename or guess_filename(url)),
                      str(Path(dest_dir or self.dest_dir).absolute()), kind, meta=dict(meta or {}))
        dl.meta.setdefault("_user_name", bool(filename))
        dl.meta.setdefault("seg_count", self.max_seg)
        dl.meta.setdefault("speed_limit", self.limit)
        dl.part_path = Path(dl.dest_dir) / (dl.id + ".part")
        with self._mu:
            self._items[dl.id] = dl
        self.dispatch()
        return dl

    def get(self, id_):
        with self._mu:
            return self._items.get(id_)

    def list(self):
        with self._mu:
            return sorted(self._items.values(), key=lambda d: -d.created)

    @property
    def slots_in_use(self):
        with self._mu:
            return len(self._active)

    def dispatch(self):
        with self._mu:
            if self._closing:
                return
            if self._timer:
                self._timer.cancel()
                self._timer = None
            next_at = None
            for dl in self._items.values():
                if len(self._active) >= self.slot_limit:
                    break
                if dl.state != State.PENDING or dl.id in self._active:
                    continue
                start = dl.meta.get("start_at", 0)
                if start > time.time():
                    next_at = min(start, next_at or start)
                    continue
                dl.meta["start_at"] = 0
                dl._stop.clear()
                dl._next_read = 0
                dl.state = State.RUNNING
                dl.error = ""
                self._active.add(dl.id)
                threading.Thread(target=self._run, args=(dl,), daemon=True).start()
            if next_at:
                self._timer = threading.Timer(max(.01, next_at - time.time()), self.dispatch)
                self._timer.daemon = True
                self._timer.start()

    def start_now(self, id_):
        with self._mu:
            dl = self.get(id_)
            if dl:
                dl.meta["start_at"] = 0
                self.dispatch()

    def pause(self, id_):
        with self._mu:
            dl = self.get(id_)
            if dl and not dl.is_media and dl.state in (State.PENDING, State.RUNNING):
                dl.state = State.PAUSED
                dl.speed = 0
                dl._stop.set()

    def resume(self, id_):
        with self._mu:
            dl = self.get(id_)
            if dl and dl.state in (State.PAUSED, State.ERROR, State.CANCELLED):
                # Older releases queued Facebook share pages as HTTP files.
                if (dl.state == State.ERROR and not dl.done and not dl.is_media
                        and facebook_video_share(dl.url) and self.media_worker):
                    dl.kind = "media"
                    dl.seg_used = dl.total_size = 0
                    dl.seg_bounds.clear()
                    dl.seg_pos.clear()
                    if dl.part_path and dl.part_path.is_file() and dl.part_path.stat().st_size == 0:
                        dl.part_path.unlink(missing_ok=True)
                dl.state = State.PENDING
                self.dispatch()

    def cancel(self, id_, delete_part=True):
        with self._mu:
            dl = self.get(id_)
            if not dl or dl.state == State.FINISHED:
                return
            dl._stop.set()
            dl.state = State.CANCELLED
            dl.speed = 0
            dl.meta["cleanup"] = delete_part
            if id_ not in self._active and delete_part:
                dl.part_path.unlink(missing_ok=True)

    def remove(self, id_):
        with self._mu:
            self.cancel(id_)
            self._items.pop(id_, None)
            self.dispatch()

    def checkpoint(self):
        if not self.history:
            return
        with self._saving:
            records = []
            for d in reversed(self.list()):
                with d._lock:
                    row = {k: v for k, v in vars(d).items()
                           if not k.startswith("_") and k not in ("part_path", "speed", "speed_history")}
                    row["meta"] = dict(d.meta)
                    records.append(row)
            payload = json.dumps(records)
            if payload == self._saved:
                return
            self.history.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.history.with_suffix(".tmp")
            tmp.write_text(payload, encoding="utf8")
            tmp.replace(self.history)
            self._saved = payload

    def restore(self, resume=True):
        if not self.history or not self.history.exists():
            return
        try:
            rows = json.loads(self.history.read_text(encoding="utf8"))
        except (UnicodeError, json.JSONDecodeError):
            self.history.rename(unique_path(self.history.with_suffix(".invalid")))
            return
        for row in rows:
            d = Download(**row)
            d.state = State(d.state)
            if not re.fullmatch("[0-9a-f]{12}", d.id):
                continue
            d.part_path = Path(d.dest_dir) / (d.id + ".part")
            if d.state == State.RUNNING or (d.state == State.PENDING and not d.meta.get("start_at")):
                d.state = State.PENDING if resume else State.PAUSED
            self._items[d.id] = d
        self.dispatch()

    def shutdown(self):
        with self._mu:
            self._closing = True
            if self._timer:
                self._timer.cancel()
            for d in self._items.values():
                if d.id in self._active:
                    d._stop.set()
        self.checkpoint()

    def _run(self, d):
        try:
            Path(d.dest_dir).mkdir(parents=True, exist_ok=True)
            if d.is_media:
                self.media_worker(d, d.meta.get("quality", "best"))
            else:
                self._http(d)
        except Exception as exc:
            with self._mu:
                if not d._stop.is_set():
                    d.error = str(exc)
                    d.state = State.ERROR
        finally:
            with self._mu:
                d.speed = 0
                self._active.discard(d.id)
                if d.meta.pop("cleanup", False):
                    d.part_path.unlink(missing_ok=True)
                self.dispatch()
            if self.on_update:
                self.on_update(d)

    def _http(self, d):
        options = dict(timeout=(10, 25), verify=d.meta.get("verify", True))
        with requests.head(d.url, headers=headers_for(d), allow_redirects=True, **options) as head:
            ok = head.status_code == 200
            total = int(head.headers.get("Content-Length", 0)) if ok else 0
            ranges = ok and head.headers.get("Accept-Ranges", "").lower() == "bytes" and total > 0
            validator = head.headers.get("ETag")
            if not validator or validator.startswith("W/"):
                validator = head.headers.get("Last-Modified")
            if ok and not d.meta["_user_name"]:
                d.filename = safe_name(guess_filename(d.url, head.headers))
        # Some CDNs omit Accept-Ranges or reject HEAD despite supporting partial GET.
        if (not ranges and not d._stop.is_set() and (d.meta["seg_count"] > 1 or d.done) and
                (not total or total >= 2 * MIN_SEGMENT or d.done)):
            with requests.get(d.url, stream=True,
                              headers=headers_for(d, {"Range": "bytes=0-0"}), **options) as probe:
                match = re.fullmatch(r"bytes 0-0/([1-9][0-9]*)", probe.headers.get("Content-Range", ""))
                if probe.status_code == 206 and match:
                    ranges = True
                    total = int(match[1])
                    validator = probe.headers.get("ETag")
                    if not validator or validator.startswith("W/"):
                        validator = probe.headers.get("Last-Modified")
                    if not d.meta["_user_name"]:
                        d.filename = safe_name(guess_filename(d.url, probe.headers))
        if d._stop.is_set():
            return
        with d._lock:
            reuse = (ranges and validator and validator == d.meta.get("validator")
                     and total == d.total_size and d.seg_bounds and d.part_path.exists()
                     and d.part_path.stat().st_size >= max((p for p, (a, _) in
                         zip(d.seg_pos, d.seg_bounds) if p > a), default=0))
            d.meta.update(ranges=ranges, validator=validator)
            d.total_size = total
            if not reuse:
                count = max(1, min(MAX_SEGMENTS, int(d.meta["seg_count"]),
                                   total // MIN_SEGMENT)) if ranges else 1
                d.seg_bounds = [(i * total // count, (i+1) * total // count) for i in range(count)]
                d.seg_pos = [a for a, _ in d.seg_bounds]
                d.done = 0
            d.seg_used = len(d.seg_bounds)
        with open(d.part_path, "r+b" if reuse else "wb", buffering=0) as output:
            sample = [time.monotonic(), d.done]
            failed = threading.Event()
            if d.seg_used == 1:
                self._segment(d, 0, output, sample, failed, options)
            else:
                self._parallel(d, output, sample, failed, options)
        with self._mu:
            if d._stop.is_set():
                return
            size = d.part_path.stat().st_size
            if d.done != size or (d.total_size and size != d.total_size):
                raise ValueError("Incomplete download")
            final = finish_file(d.part_path, d.path)
            d.filename = final.name
            d.total_size = size
            d.finished_at = time.time()
            d.state = State.FINISHED

    def _parallel(self, d, output, sample, failed, options):
        with ThreadPoolExecutor(max_workers=d.seg_used) as pool:
            tasks = [pool.submit(self._segment, d, i, output, sample, failed, options)
                     for i in range(d.seg_used)]
            try:
                for task in as_completed(tasks):
                    task.result()
            finally:
                failed.set()

    def _segment(self, d, i, output, sample, failed, options):
        if d.seg_bounds[i][1] and d.seg_pos[i] == d.seg_bounds[i][1]:
            return
        with self._connections:
            if failed.is_set() or d._stop.is_set():
                return
            with d._lock:
                d._connections += 1
                d.meta["peak_connections"] = max(d._connections, d.meta.get("peak_connections", 0))
            try:
                self._read_segment(d, i, output, sample, failed, options)
            finally:
                with d._lock:
                    d._connections -= 1

    def _read_segment(self, d, i, output, sample, failed, options):
        pos = d.seg_pos[i]
        _, end = d.seg_bounds[i]
        ranged = d.seg_used > 1 or pos > 0
        extra = {"Range": f"bytes={pos}-{end-1}"} if ranged else {}
        if ranged and d.meta["validator"] and not d.meta["validator"].startswith("W/"):
            extra["If-Range"] = d.meta["validator"]
        with requests.get(d.url, stream=True, headers=headers_for(d, extra), **options) as r:
            if r.status_code >= 400:
                raise ValueError(f"HTTP {r.status_code}")
            expected = f"bytes {pos}-{end-1}/{d.total_size}"
            if ranged and (r.status_code != 206 or r.headers.get("Content-Range") != expected):
                d.meta.update(seg_count=1, validator=None)
                raise ValueError("Server rejected the requested range. Retry to use one connection.")
            if not ranged:
                if r.status_code != 200:
                    raise ValueError(f"Unexpected HTTP {r.status_code}")
                if not d.meta["_user_name"] and "Content-Disposition" in r.headers:
                    d.filename = safe_name(guess_filename(d.url, r.headers))
                if not end:
                    end = d.total_size = int(r.headers.get("Content-Length", 0))
                    d.seg_bounds[i] = (0, end)
            d.meta["protocol"] = urlparse(r.url).scheme.upper() + " / HTTP " + str(r.raw.version / 10)
            limit = d.meta["speed_limit"]
            for chunk in r.iter_content(CHUNK):
                if d._stop.is_set() or failed.is_set():
                    return
                if end and pos + len(chunk) > end:
                    raise ValueError("Response exceeds requested size")
                if limit:
                    with d._lock:
                        now = time.monotonic()
                        d._next_read = max(now, d._next_read) + len(chunk) / limit
                        delay = d._next_read - now
                    if d._stop.wait(delay):
                        return
                with d._lock:
                    output.seek(pos)
                    output.write(chunk)
                    pos += len(chunk)
                    d.seg_pos[i] = pos
                    d.done += len(chunk)
                    now = time.monotonic()
                    elapsed = now - sample[0]
                    if elapsed >= .5:
                        d.speed = (d.done - sample[1]) / elapsed
                        sample[:] = now, d.done
                        if self.on_update:
                            self.on_update(d)
            if end and pos != end:
                raise ValueError("Incomplete response")
