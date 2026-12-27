"""Media downloads via yt-dlp: YouTube, TikTok, X, Instagram + 1000s of sites.

Creates kind='media' entries in the shared DownloadManager and runs each job
in its own thread. Cancel is supported (yt-dlp's DownloadCancelled); HTTP
engine pause/resume does not apply to media jobs.
"""
from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import parse_qs, urlparse

import yt_dlp
from yt_dlp.utils import DownloadCancelled
from yt_dlp.postprocessor.embedthumbnail import EmbedThumbnailPP

from .engine import Download, State, finish_file, MAX_SEGMENTS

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
    """Prefer the FFmpeg binary shipped with GrabIt."""
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if Path(exe).exists():
            return exe
    except Exception:  # noqa: BLE001
        pass
    return None


def media_runtimes() -> dict:
    """Avoid yt-dlp resolving every PATH entry, including blocked junctions."""
    import nodejs_wheel

    root = Path(nodejs_wheel.__file__).parent
    node = root / ("node.exe" if os.name == "nt" else "bin/node")
    if not node.is_file():
        raise FileNotFoundError("GrabIt's media runtime is missing. Reinstall GrabIt.")
    return {"node": {"path": str(node.absolute())}}


def build_format(quality: str) -> str:
    h = HEIGHTS.get(quality, None)
    if h == "audio":
        return "bestaudio/best"
    if h is None:
        return "bestvideo+bestaudio/best"
    return f"bestvideo[height<={h}]+bestaudio/best[height<={h}]/best"


def media_template(job_dir: Path, url: str) -> str:
    """Leave space for temporary, fragment and merge suffixes."""
    host = urlparse(url).hostname or ""
    # Generic extraction can use a signed CDN URL for both title and ID.
    # Never include those opaque values in a local filename.
    if host.endswith((".cdninstagram.com", ".fbcdn.net")):
        label = "Instagram video" if host.endswith(".cdninstagram.com") else "Media"
        stem = f"{label} [{job_dir.name}]"
    else:
        if os.name == "nt":
            units = len(str(job_dir.absolute()).encode("utf-16-le")) // 2
            budget = min(96, (259 - units - 48) // 2)
        else:
            # Linux limits each filename component in bytes, up to four per character.
            budget = (255 - 55) // 4
        if budget < 16:
            stem = "media-%(autonumber)s"
        else:
            id_chars = min(24, budget // 3)
            stem = f"%(title).{budget - id_chars}s [%(id).{id_chars}s]"
    # Different playlist entries can share the same shortened title and ID.
    return str(job_dir).replace("%", "%%") + os.sep + "%(playlist_index&{} - |)s" + stem + ".%(ext)s"


class CoverArt(EmbedThumbnailPP):
    """Run after conversion. A broken thumbnail must not discard playable media."""
    def run(self, info):
        if info.get("ext") in ("mp3", "mp4", "m4v", "mov", "mkv", "m4a"):
            try:
                return super().run(info)
            except DownloadCancelled:
                raise
            except Exception as error:
                self.report_warning(f"Could not embed cover: {error}")
        return [t["filepath"] for t in info.get("thumbnails") or [] if t.get("filepath")], info


def inspect_media(url):
    """Read metadata only. Retain stable item links, never temporary stream URLs."""
    options = dict(extract_flat="in_playlist", skip_download=True, quiet=True,
                   no_warnings=True, socket_timeout=12, retries=1, extractor_retries=1,
                   js_runtimes=media_runtimes(), noplaylist=False)
    # Radio mixes can generate more entries indefinitely.
    if parse_qs(urlparse(url).query).get("list", [""])[0].startswith("RD"):
        options["playlistend"] = 100
    with yt_dlp.YoutubeDL(options) as ydl:
        info = ydl.extract_info(url, download=False)
    if not info:
        raise ValueError("No media found")
    if "entries" not in info:
        return [dict(url=url, title=info.get("title"), media=True)], False, []
    items = []
    entries = list(info["entries"] or [])
    for index, entry in enumerate(entries, 1):
        if not entry or entry.get("availability") in ("private", "needs_auth", "premium_only", "subscriber_only"):
            continue
        link = entry.get("url") if entry.get("_type") in ("url", "url_transparent") else None
        item = dict(media=True, group=info.get("title") or "Playlist",
                    title=entry.get("title") or f"Item {index}",
                    artist=entry.get("artist") or entry.get("uploader") or "",
                    duration=entry.get("duration"))
        if link and link != url and urlparse(link).scheme in ("http", "https"):
            item["url"] = link
        else:
            # Carousels and some playlists expose entries only by source position.
            item.update(url=url, position=entry.get("playlist_index") or index)
        items.append(item)
    notices = []
    unavailable = len(entries) - len(items)
    if unavailable:
        notices.append(f"Skipped {unavailable} unavailable playlist " +
                       ("item." if unavailable == 1 else "items."))
    if options.get("playlistend") and len(entries) >= options["playlistend"]:
        notices.append("Radio mixes are limited to the first 100 items.")
    return items, True, notices


class MediaManager:
    def __init__(self, dest_dir: str = "downloads",
                 on_update: Optional[Callable[[Download], None]] = None):
        self.dest_dir = Path(dest_dir)
        self.dest_dir.mkdir(parents=True, exist_ok=True)
        self.on_update = on_update
        self._mgr = None

    def _emit(self, dl: Download) -> None:
        if self.on_update:
            self.on_update(dl)

    def add(self, url: str, quality: str = "best", dest_dir: str = "",
            filename: str = "", meta: dict | None = None) -> Download:
        # caller is expected to pass the manager via set_manager()
        if self._mgr is None:
            raise RuntimeError("MediaManager.set_manager() not called")
        return self._mgr.add(url, filename=filename, dest_dir=dest_dir,
                             kind="media", meta={**(meta or {}), "quality": quality})

    def set_manager(self, mgr):
        self._mgr = mgr
        mgr.media_worker = self._run

    def cancel(self, id_: str) -> None:
        self._mgr.cancel(id_)

    def _run(self, dl: Download, quality: str) -> None:
        stop = dl._stop
        audio_only = HEIGHTS.get(quality) == "audio"
        ff = ffmpeg_exe()

        out_dir = Path(dl.dest_dir)
        out_dir.mkdir(parents=True, exist_ok=True)

        fmt = build_format(quality)
        if not ff and "+" in fmt:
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
                if d.get("fragment_count"):
                    dl.meta["fragments"] = [d.get("fragment_index", 0), d["fragment_count"]]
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

        outputs = []
        opts = {
            "format": fmt,
            "js_runtimes": media_runtimes(),
            # Record actual final files after conversion or merging, including carousels.
            "post_hooks": [outputs.append],
            "updatetime": False,
            "noplaylist": not dl.meta.get("position"),
            "writethumbnail": bool(ff),
            "quiet": True,
            "ratelimit": dl.meta.get("speed_limit") or None,
            "no_warnings": True,
            "noprogress": True,
            "retries": 3,
            "fragment_retries": 5,
            # yt-dlp applies rate limits per worker. Respect capped transfers.
            "concurrent_fragment_downloads": (1 if dl.meta.get("speed_limit") else
                                              max(1, min(MAX_SEGMENTS, dl.meta.get("seg_count", 1)))),
            "progress_hooks": [hook],
            "windowsfilenames": os.name == "nt",
        }
        if dl.meta.get("position"):
            opts["playlist_items"] = str(int(dl.meta["position"]))
        elif dl.meta.get("reviewed"):
            # A selected URL may redirect to another collection at download time.
            opts["playlist_items"] = "1"
        if ff:
            opts["ffmpeg_location"] = ff
        if not audio_only:
            if ff:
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
            opts["outtmpl"] = media_template(job_dir, dl.url)
            with yt_dlp.YoutubeDL(opts) as ydl:
                if ff:
                    ydl.add_post_processor(CoverArt(ydl))
                info = ydl.extract_info(dl.url, download=True)
                if info and info.get("_type") == "playlist":
                    dl.meta["entries"] = len(info.get("entries") or [])
            if stop.is_set():
                dl.state = State.CANCELLED
                dl.error = "cancelled"
                return
            files = list(dict.fromkeys(Path(name) for name in outputs))
            if not files or any(p.parent != job_dir or not p.is_file() for p in files):
                raise RuntimeError("download finished but no output file found")
            for produced in files:
                final = finish_file(produced, out_dir / produced.name)
            # The completed row opens the last item, as in earlier releases.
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
    host = urlparse(dl.url).hostname or ""
    if (host == "instagram.com" or host.endswith(".instagram.com")) and any(
        hint in msg.lower() for hint in ("empty media response", "login required",
                                         "log in", "restricted video", "registered users")
    ):
        msg = ("Instagram didn't provide this video. Open the exact post in Chrome or Edge, "
               "sign in if needed, play it and use the GrabIt extension. "
               "If it doesn't play or no matching video is available, GrabIt can't save it.")
    dl.error = msg[:500]
    try:
        (Path(dl.dest_dir) / dl.id).rmdir()
    except OSError:
        pass  # Keep incomplete downloads for retry.
