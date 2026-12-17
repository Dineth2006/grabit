"""Media downloads via yt-dlp: YouTube, TikTok, X, Instagram + 1000s of sites.

Creates kind='media' entries in the shared DownloadManager and runs each job
in its own thread. Cancel is supported (yt-dlp's DownloadCancelled); HTTP
engine pause/resume does not apply to media jobs.
"""
from __future__ import annotations

import os
import shutil
import threading
import time
from pathlib import Path
from typing import Callable, Optional

import yt_dlp
from yt_dlp.utils import DownloadCancelled

from .engine import Download, State, unique_path

HEIGHTS = {
    "best": None,
    "4k": 2160,
    "1440p": 1440,
    "1080p": 1080,
    "720p": 720,
    "480p": 480,
    "360p": 360,
    "audio": "audio",
}

QUALITY_LABELS = {
    "best": "Best",
    "1080p": "1080p",
    "720p": "720p",
    "480p": "480p",
    "360p": "360p",
    "audio": "Audio (mp3)",
}


def ffmpeg_exe() -> str | None:
    """PATH ffmpeg first, else the static binary bundled with imageio-ffmpeg."""
    p = shutil.which("ffmpeg")
    if p:
        return p
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if Path(exe).exists():
            return exe
    except Exception:  # noqa: BLE001
        pass
    return None


def ffmpeg_available() -> bool:
    return ffmpeg_exe() is not None


def build_format(quality: str) -> str:
    h = HEIGHTS.get(quality, None)
    if h == "audio":
        return "bestaudio/best"
    if h is None:
        return "bestvideo+bestaudio/best"
    return f"bestvideo[height<={h}]+bestaudio/best[height<={h}]/best"


class MediaManager:
    def __init__(self, dest_dir: str = "downloads",
                 on_update: Optional[Callable[[Download], None]] = None):
        self.dest_dir = Path(dest_dir)
        self.dest_dir.mkdir(parents=True, exist_ok=True)
        self.on_update = on_update

    def _emit(self, dl: Download) -> None:
        if self.on_update:
            self.on_update(dl)

    def add(self, url: str, quality: str = "best", dest_dir: str = "",
            filename: str = "", meta: dict | None = None) -> Download:
        from .engine import DownloadManager  # avoid circular import at module load
        # caller is expected to pass the manager via set_manager()
        if self._mgr is None:
            raise RuntimeError("MediaManager.set_manager() not called")
        dl = self._mgr.add(url, filename=filename, dest_dir=dest_dir,
                           kind="media", meta=meta or {})
        if not dl.filename or dl.filename == "untitled":
            dl.filename = f"video-{time.strftime('%H%M%S')}"
        stop = threading.Event()
        dl.meta["_stop"] = stop
        t = threading.Thread(target=self._run, args=(dl, quality), daemon=True)
        t.start()
        return dl

    def set_manager(self, mgr) -> None:
        self._mgr = mgr

    def cancel(self, id_: str) -> None:
        dl = self._mgr.get(id_) if self._mgr else None
        if dl and dl.is_media and dl.state in (State.RUNNING, State.PENDING):
            ev = dl.meta.get("_stop")
            if ev:
                ev.set()

    # ---------- worker ----------

    def _run(self, dl: Download, quality: str) -> None:
        stop: threading.Event = dl.meta["_stop"]
        audio_only = HEIGHTS.get(quality) == "audio"
        has_ff = ffmpeg_available()

        out_dir = Path(dl.dest_dir)
        out_dir.mkdir(parents=True, exist_ok=True)

        fmt = build_format(quality)
        if not has_ff and "+" in fmt:
            # no ffmpeg -> can't merge video+audio; use single-file format
            h = HEIGHTS.get(quality)
            fmt = f"best[height<={h}]/best" if h else "best"
            audio_only = False

        last_emit = [0.0]

        def hook(d: dict) -> None:
            if stop.is_set():
                raise DownloadCancelled("cancelled by user")
            status = d.get("status")
            if status == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                if total:
                    dl.total_size = int(total)
                dl.done = int(d.get("downloaded_bytes") or 0)
                sp = d.get("speed")
                if sp:
                    dl.speed = float(sp)
                now = time.time()
                if now - last_emit[0] >= 0.5:
                    last_emit[0] = now
                    self._emit(dl)
            elif status == "finished":
                total = d.get("total_bytes") or 0
                if total:
                    dl.done = int(total)

        opts = {
            "outtmpl": str(out_dir / "%(title)s [%(id)s].%(ext)s"),
            "format": fmt,
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
            "noprogress": True,
            "retries": 3,
            "fragment_retries": 5,
            "progress_hooks": [hook],
            "windowsfilenames": True,
        }
        ff = ffmpeg_exe()
        if ff:
            opts["ffmpeg_location"] = ff
        if not audio_only:
            if has_ff:
                opts["merge_output_format"] = "mp4"
        else:
            opts["postprocessors"] = [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
            }]

        try:
            # unique per-job subdir -> yt-dlp never sees stale same-name files
            job_dir = out_dir / dl.id
            job_dir.mkdir(parents=True, exist_ok=True)
            opts["outtmpl"] = str(job_dir / "%(title)s [%(id)s].%(ext)s")
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(dl.url, download=True)
                if info and info.get("_type") == "playlist":
                    dl.meta["entries"] = len(info.get("entries") or [])
            if stop.is_set():
                dl.state = State.CANCELLED
                dl.error = "cancelled"
                return
            produced = _find_newest(job_dir, since=dl.created)
            if produced is None:
                raise RuntimeError("download finished but no output file found")
            final = unique_path(out_dir / produced.name)
            os.replace(produced, final)
            try:  # tidy up the job dir
                job_dir.rmdir()
            except OSError:
                pass
            dl.meta["file"] = str(final)
            dl.filename = final.name
            dl.total_size = final.stat().st_size
            dl.done = dl.total_size
            dl.state = State.FINISHED
            dl.finished_at = time.time()
        except DownloadCancelled:
            dl.state = State.CANCELLED
            dl.error = "cancelled"
        except yt_dlp.utils.DownloadError as e:
            _fail(self, dl, str(e))
        except Exception as e:  # noqa: BLE001
            _fail(self, dl, f"{type(e).__name__}: {e}")
        finally:
            dl.speed = 0.0
            self._emit(dl)


def _fail(mm: "MediaManager", dl: Download, msg: str) -> None:
    dl.state = State.ERROR
    dl.error = msg[:500]


def _find_newest(d: Path, since: float) -> Optional[Path]:
    """Best-effort: newest media file in dest_dir created after `since`."""
    exts = {".mp4", ".mkv", ".webm", ".m4a", ".mp3", ".opus", ".flac", ".wav"}
    best = None
    best_t = 0.0
    for p in d.iterdir():
        if p.suffix.lower() in exts and p.stat().st_mtime >= since - 5:
            if p.stat().st_mtime > best_t:
                best_t = p.stat().st_mtime
                best = p
    return best
