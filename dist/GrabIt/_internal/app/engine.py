"""Core download engine: segmented HTTP downloads with pause/resume."""
from __future__ import annotations

import os
import re
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import urlparse, unquote

import requests

CHUNK = 256 * 1024  # 256 KB read chunks
MIN_SEGMENT = 1 * 1024 * 1024  # only segment if file >= 1 MB
MAX_SEGMENTS = 16
PROGRESS_HZ = 5.0  # progress callback rate per download

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")


def headers_for(dl: Download, extra: dict | None = None) -> dict:
    """Browser-like headers; adds Referer when the caller supplied one."""
    h = {"User-Agent": UA, "Accept": "*/*", "Accept-Language": "en-US,en;q=0.9"}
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
    _pause: threading.Event = field(default_factory=threading.Event, repr=False)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)
    _executor: Optional[ThreadPoolExecutor] = field(default=None, repr=False)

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
            "error": self.error,
            "segments": self.seg_used,
            "progress": round(self.progress, 4),
            "speed_history": list(self.speed_history[-60:]),
            "seg_pos": list(self.seg_pos),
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
    if not dest.exists():
        return dest
    stem, suffix = dest.stem, dest.suffix
    i = 1
    while True:
        cand = dest.with_name(f"{stem} ({i}){suffix}")
        if not cand.exists():
            return cand
        i += 1


class DownloadManager:
    """Owns all active downloads; thread-safe public API."""

    def __init__(self, dest_dir: str = "downloads", max_seg: int = 16,
                 slot_limit: int = 5,
                 on_update: Optional[Callable[[Download], None]] = None):
        self.dest_dir = Path(dest_dir)
        self.dest_dir.mkdir(parents=True, exist_ok=True)
        self.max_seg = max_seg
        self.slot_limit = max(1, slot_limit)
        self._in_use = 0  # slots held by queued/running/paused _run threads
        self._slot_cond = threading.Condition()
        self.on_update = on_update
        self._items: dict[str, Download] = {}
        self._lim: dict[str, tuple[float, float]] = {}  # id -> (t, tokens)
        self._mu = threading.Lock()
        self._spd: dict[str, tuple[float, int]] = {}
        self._last_notify: dict[str, float] = {}

    # ---------- public API ----------

    def add(self, url: str, filename: str = "", dest_dir: str = "",
            kind: str = "file", meta: dict | None = None) -> Download:
        dl = Download(
            id=uuid.uuid4().hex[:12],
            url=url,
            filename=filename or guess_filename(url),
            dest_dir=str(Path(dest_dir) or self.dest_dir),
            kind=kind,
            meta=dict(meta or {}),
        )
        dl.meta.setdefault("_user_name", bool(filename))
        if dl.kind == "media":
            # yt-dlp jobs run by ytdlp.py; engine only tracks them
            dl.state = State.RUNNING
            with self._mu:
                self._items[dl.id] = dl
            return dl

        dl.part_path = Path(dl.dest_dir) / (dl.filename + ".part")
        dl._pause.set()
        t = threading.Thread(target=self._run, args=(dl,), daemon=True)
        dl.state = State.PENDING  # becomes RUNNING once a slot is acquired
        with self._mu:
            self._items[dl.id] = dl
        t.start()
        return dl

    def get(self, id_: str) -> Optional[Download]:
        with self._mu:
            return self._items.get(id_)

    def list(self) -> list[Download]:
        with self._mu:
            return sorted(self._items.values(), key=lambda d: -d.created)

    def start_now(self, id_: str) -> None:
        """Release a scheduled job: its waiting thread wakes within 0.5 s."""
        dl = self.get(id_)
        if dl is not None and not dl.is_media:
            dl.meta["start_at"] = 0

    def pause(self, id_: str) -> None:
        dl = self.get(id_)
        if dl and dl.state == State.RUNNING and not dl.is_media:
            dl.state = State.PAUSED
            dl._pause.clear()

    def resume(self, id_: str) -> None:
        # The original _run thread is still alive, blocked on _pause —
        # waking it continues the download in place (no second thread).
        dl = self.get(id_)
        if dl and dl.state == State.PAUSED and not dl.is_media:
            dl._pause.set()
            dl.state = State.RUNNING

    def cancel(self, id_: str, delete_part: bool = True) -> None:
        dl = self.get(id_)
        if not dl:
            return
        dl._stop.set()
        dl._pause.set()  # unblock any paused workers
        if delete_part and dl.part_path and dl.part_path.exists():
            try:
                dl.part_path.unlink()
            except OSError:
                pass
        dl.state = State.CANCELLED
        dl.speed = 0.0
        self._notify(dl)

    def remove(self, id_: str) -> None:
        with self._mu:
            dl = self._items.pop(id_, None)
        if dl is not None and not dl.is_media:
            dl._stop.set()  # stop any queued/running worker thread

    # ---------- global concurrency slots ----------

    @property
    def slots_in_use(self) -> int:
        with self._slot_cond:
            return self._in_use

    def _acquire_slot(self, dl: Download) -> bool:
        """Block until a slot frees; False if the job was cancelled."""
        with self._slot_cond:
            while self._in_use >= self.slot_limit:
                if dl._stop.is_set():
                    return False
                dl.state = State.PENDING
                dl.speed = 0.0
                self._emit(dl)
                self._slot_cond.wait(0.5)
            if dl._stop.is_set():
                return False
            self._in_use += 1
            dl.state = State.RUNNING
            dl.speed = 0.0
            self._emit(dl)
            return True

    def _release_slot(self) -> None:
        with self._slot_cond:
            self._in_use = max(0, self._in_use - 1)
            self._slot_cond.notify_all()

    # ---------- engine internals ----------

    def _emit(self, dl: Download) -> None:
        if self.on_update:
            self.on_update(dl)

    def _notify(self, dl: Download) -> None:
        dl.speed_history.append(dl.speed)
        if len(dl.speed_history) > 60:
            del dl.speed_history[:-60]
        self._emit(dl)

    def _throttle(self, dl: Download, nbytes: int) -> None:
        """Token-bucket pace control for per-job speed limits (bytes/s; 0 = off)."""
        limit = dl.meta.get("speed_limit", 0)
        if not limit:
            return
        now = time.time()
        t, tokens = self._lim.get(dl.id, (now, 0.0))
        tokens = min(float(limit), tokens + (now - t) * float(limit))
        deficit = nbytes - tokens
        if deficit > 0:
            time.sleep(deficit / float(limit))
            now = time.time()
        self._lim[dl.id] = (now, max(0.0, tokens - nbytes))

    def _worker_range(self, dl: Download, start: int, end: int, out_f,
                      done_counter: list, idx: int = 0) -> None:
        """Download bytes [start, end) of dl.url into the shared part file."""
        sess = requests.Session()
        pos = start
        t_last = time.time()
        range_hdr = f"bytes={start}-{end - 1}"
        while pos < end:
            if dl._stop.is_set():
                return
            dl._pause.wait()
            if dl._stop.is_set():
                return
            try:
                resp = sess.get(dl.url,
                                headers=headers_for(dl,
                                                    {"Range": range_hdr} if range_hdr else {}),
                                stream=True,
                                timeout=(15, 60),
                                verify=dl.meta.get("verify", True))
            except requests.RequestException as e:
                raise RuntimeError(f"network error: {e}") from e
            if resp.status_code == 416:  # range not satisfiable -> done
                return
            if resp.status_code not in (200, 206):
                raise RuntimeError(f"HTTP {resp.status_code}")
            if resp.status_code == 200:  # server ignored range
                pos = start
                range_hdr = ""
            for chunk in resp.iter_content(CHUNK):
                if not chunk:
                    continue
                if dl._stop.is_set():
                    return
                dl._pause.wait()
                with dl._lock:
                    out_f.seek(pos)
                    out_f.write(chunk)
                pos += len(chunk)
                self._throttle(dl, len(chunk))
                with done_counter[0]:
                    done_counter[1] += len(chunk)
                    dl.done = done_counter[1]
                now = time.time()
                if now - t_last >= 0.5:
                    t0, b0 = self._spd.get(dl.id, (now, done_counter[1]))
                    if now - t0 > 0:
                        dl.speed = 0.7 * dl.speed + 0.3 * ((done_counter[1] - b0) / (now - t0))
                    self._spd[dl.id] = (now, done_counter[1])
                    t_last = now
                    if idx < len(dl.seg_pos):
                        dl.seg_pos[idx] = pos
                    if now - self._last_notify.get(dl.id, 0.0) >= 1.0:
                        self._last_notify[dl.id] = now
                        self._notify(dl)
            if pos >= end:
                break
            range_hdr = f"bytes={pos}-{end - 1}"
        if idx < len(dl.seg_pos):
            dl.seg_pos[idx] = end
        sess.close()

    def _wait_until(self, dl: Download) -> bool:
        """Sleep until a scheduled start time; False if cancelled meanwhile.
        start_at is re-read every pass so start_now() releases it live."""
        while True:
            start_at = float(dl.meta.get("start_at", 0) or 0)
            if dl._stop.is_set():
                return False
            if start_at <= 0 or time.time() >= start_at:
                return True
            dl.state = State.PENDING
            time.sleep(min(0.5, max(0.1, start_at - time.time())))

    def _run(self, dl: Download) -> None:
        if not self._wait_until(dl):
            return
        if not self._acquire_slot(dl):
            return
        sess = requests.Session()
        try:
            # ---- probe: size + range support (HEAD, fallback GET) ----
            probe = None
            try:
                probe = sess.head(dl.url, headers=headers_for(dl),
                                  allow_redirects=True, timeout=20,
                                  verify=dl.meta.get("verify", True))
            except requests.RequestException:
                probe = None
            if probe is None or probe.status_code >= 400:
                if probe is not None:
                    probe.close()
                probe = sess.get(dl.url, headers=headers_for(dl), stream=True,
                                 timeout=20,
                                 verify=dl.meta.get("verify", True))
                if probe.status_code >= 400:
                    code = probe.status_code
                    probe.close()
                    raise RuntimeError(f"HTTP {code}")
            head = probe
            if not dl.meta.get("_user_name"):
                # let Content-Disposition win over the URL-path guess
                dl.filename = guess_filename(dl.url, dict(head.headers))
            total = int(head.headers.get("Content-Length") or 0)
            ranges_ok = head.headers.get("Accept-Ranges", "") == "bytes"
            head.close()  # headers captured; fresh request below
            dl.total_size = total

            # ---- resume from existing part file ----
            done = 0
            if dl.part_path and dl.part_path.exists():
                done = dl.part_path.stat().st_size
                if total and done >= total:
                    done = 0
                    dl.part_path.unlink()
            dl.done = done

            # ---- segment plan ----
            remaining = max(0, total - done) if total else 0
            segs: list[tuple[int, int]] = []
            if total and ranges_ok and remaining >= MIN_SEGMENT:
                n = max(1, min(self.max_seg, remaining // MIN_SEGMENT))
                hint = dl.meta.get("seg_count")
                if hint:
                    n = max(1, min(n, int(hint)))
                size = remaining // n
                for i in range(n):
                    s = done + i * size
                    e = done + (i + 1) * size if i < n - 1 else total
                    if s < e:
                        segs.append((s, e))
            else:
                # single stream (no size or no range support): plain GET from offset
                if done:
                    segs.append((done, 0))  # marker: resume offset, open-ended
                else:
                    segs.append((0, 0))

            dl.state = State.RUNNING
            dl.seg_used = len(segs)
            dl.seg_pos = [s for s, _ in segs]
            dl.seg_bounds = [(s, e) for s, e in segs]
            self._notify(dl)

            # ---- download ----
            done_counter: list = [dl._lock, done]
            if len(segs) > 1:
                if not dl.part_path.exists() and total:
                    with open(dl.part_path, "wb") as f:
                        f.truncate(total)  # sparse; workers write in place
                with open(dl.part_path, "r+b") as out_f:
                    with ThreadPoolExecutor(max_workers=len(segs)) as ex:
                        futures = [ex.submit(self._worker_range, dl, s, e,
                                             out_f, done_counter, i)
                                   for i, (s, e) in enumerate(segs)]
                        for f in futures:
                            f.result()  # raise first error
            else:
                s, _ = segs[0]
                headers = {"Range": f"bytes={s}-"} if s else {}
                mode = "r+b" if (dl.part_path and dl.part_path.exists()) else "wb"
                with open(dl.part_path, mode) as out_f:
                    if s:
                        out_f.seek(s)
                    self._worker_stream(dl, s, out_f, done_counter, headers)

            if dl._stop.is_set():
                return

            # ---- finalize ----
            # A server that answers 200 (ignoring Range) makes the worker
            # rewrite from its segment start, which can overgrow the part
            # file past total. Trim it so the final file is exactly total.
            if total and dl.part_path is not None \
                    and dl.part_path.stat().st_size > total:
                with open(dl.part_path, "r+b") as f:
                    f.truncate(total)
            final = unique_path(dl.path)
            os.replace(dl.part_path, final)
            dl.filename = final.name
            dl.total_size = final.stat().st_size
            dl.done = dl.total_size
            dl.speed = 0.0
            dl.state = State.FINISHED
            dl.finished_at = time.time()
        except RuntimeError as e:
            self._fail(dl, str(e))
        except Exception as e:  # noqa: BLE001
            self._fail(dl, f"{type(e).__name__}: {e}")
        finally:
            sess.close()
            self._release_slot()
            self._notify(dl)

    def _worker_stream(self, dl: Download, offset: int, out_f,
                       done_counter: list, headers: dict) -> None:
        """Single-connection download (resumable if headers carry a Range)."""
        t_last = time.time()
        for chunk in requests.get(dl.url, headers=headers_for(dl, headers),
                                  stream=True,
                                  timeout=(15, 120),
                                  verify=dl.meta.get("verify", True)
                                  ).iter_content(CHUNK):
            if not chunk:
                continue
            if dl._stop.is_set():
                return
            dl._pause.wait()
            with dl._lock:
                out_f.write(chunk)
            with done_counter[0]:
                done_counter[1] += len(chunk)
                dl.done = done_counter[1]
            now = time.time()
            if now - t_last >= 0.5:
                t0, b0 = self._spd.get(dl.id, (now, done_counter[1]))
                if now - t0 > 0:
                    dl.speed = 0.7 * dl.speed + 0.3 * ((done_counter[1] - b0) / (now - t0))
                self._spd[dl.id] = (now, done_counter[1])
                t_last = now
                if now - self._last_notify.get(dl.id, 0.0) >= 1.0:
                    self._last_notify[dl.id] = now
                    self._notify(dl)

    def _fail(self, dl: Download, msg: str) -> None:
        dl.state = State.ERROR
        dl.error = msg
        dl.speed = 0.0
