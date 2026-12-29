"""Exercise the real yt-dlp runtime lookup without depending on YouTube."""
import os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import subprocess
from threading import Thread

from mutagen.id3 import ID3
from mutagen.mp4 import MP4
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import yt_dlp
from yt_dlp_ejs.yt import solver

from app.engine import Download, State
from app.ytdlp import MediaManager, media_template, inspect_media, ffmpeg_exe


class MediaTests(unittest.TestCase):
    def test_playlist_metadata_and_positions(self):
        url = "https://example.org/playlist"
        def inspect(ydl, link, download):
            self.assertFalse(download)
            self.assertFalse(ydl.params["noplaylist"])
            return {"title": "Example", "entries": [
                {"_type": "url", "title": "One", "url": "https://example.org/one"},
                None, {"availability": "private"},
                {"title": "Four", "url": "https://cdn.example.org/temporary"}]}
        with patch.object(yt_dlp.YoutubeDL, "extract_info", inspect):
            items, playlist, notices = inspect_media(url)
        self.assertIn("2 unavailable", notices[0])
        self.assertTrue(playlist)
        self.assertEqual([i["title"] for i in items], ["One", "Four"])
        self.assertEqual(items[0]["url"], "https://example.org/one")
        self.assertEqual((items[1]["url"], items[1]["position"]), (url, 4))

    def test_embedded_artwork_on_local_media(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        # One silent clip, served locally with the application's own icon.
        clip = folder / "source.mp4"
        subprocess.run([ffmpeg_exe(), "-loglevel", "error", "-f", "lavfi", "-i",
                        "color=black:s=64x64", "-f", "lavfi", "-i", "anullsrc",
                        "-t", "1", "-c:v", "libx264", "-c:a", "aac", str(clip)], check=True)
        art = (Path(__file__).resolve().parents[1] / "assets/grabit.png").read_bytes()
        (folder / "cover.png").write_bytes(art)
        server = self.enterContext(ThreadingHTTPServer(
            ("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(folder))))
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        base = f"http://127.0.0.1:{server.server_port}/"

        def extract(ydl, url, download):
            info = dict(id="local", title="Silent clip", url=base + "source.mp4",
                        ext="mp4", thumbnail=base + "cover.png", extractor="test",
                        extractor_key="Test", webpage_url=url)
            if url == base + "collection":
                info = dict(info, _type="playlist", entries=[
                    dict(info, title=f"Clip {i}", id=str(i)) for i in (1, 2, 3)])
            return ydl.process_ie_result(info, download=download)

        with patch.object(yt_dlp.YoutubeDL, "extract_info", extract):
            for quality in ("audio", "best"):
                job = Download(quality, base, "sample", str(folder), kind="media")
                MediaManager(folder)._run(job, quality)
                self.assertEqual(job.state, State.FINISHED, job.error)
                if quality == "audio":
                    self.assertEqual(job.path.suffix, ".mp3")
                    self.assertEqual(ID3(job.path).getall("APIC")[0].data, art)
                else:
                    self.assertEqual(MP4(job.path)["covr"][0], art)
                self.assertFalse((folder / quality).exists())

            previous = set(folder.glob("*.mp4"))
            job = Download("pick", base + "collection", "sample", str(folder),
                           kind="media", meta={"position": 2})
            MediaManager(folder)._run(job, "best")
            self.assertEqual(job.state, State.FINISHED, job.error)
            self.assertIn("Clip 2", job.filename)
            self.assertEqual(set(folder.glob("*.mp4")) - previous, {job.path})

    def test_signed_cdn_names_and_long_titles(self):
        folder = Path.cwd() / "Downloads" / "100% complete" / "78694d90fcd8"
        cdn = "https://scontent.example.cdninstagram.com/" + "a" * 110 + ".mp4?token=private"
        for url in (cdn, "https://example.org/video"):
            opts = {"outtmpl": media_template(folder, url), "windowsfilenames": os.name == "nt"}
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = {"title": "\U0001F3AC" * 180, "id": cdn, "ext": "mp4"}
                path = Path(ydl.prepare_filename(info))
                self.assertEqual(path.parent, folder)
                self.assertNotIn("private", path.name)
                if url == cdn:
                    self.assertEqual(path.name, "Instagram video [78694d90fcd8].mp4")
                part = str(path) + ".part-Frag123456"
                if os.name == "nt":
                    self.assertLess(len(part.encode("utf-16-le")) // 2, 260)
                else:
                    self.assertLessEqual(len(Path(part).name.encode("utf8")), 255)
                self.assertNotEqual(ydl.prepare_filename(dict(info, playlist_index=1)),
                                    ydl.prepare_filename(dict(info, playlist_index=2)))

    def test_blocked_path_entry_does_not_break_runtime_discovery(self):
        blocked = os.path.abspath("blocked-junction")
        search_path = blocked + os.pathsep + os.environ.get("PATH", "")
        realpath = os.path.realpath

        def restricted(path, *args, **kwargs):
            if path == blocked:
                error = OSError("Untrusted mount point")
                error.winerror = 448
                raise error
            return realpath(path, *args, **kwargs)

        def extract(ydl, url, download):
            # Stop at the network boundary, after actually launching Node.
            self.assertEqual(ydl.params["concurrent_fragment_downloads"], 8)
            ydl.params["progress_hooks"][0]({"status": "downloading", "fragment_count": 20, "fragment_index": 3})
            runtime = ydl._js_runtimes["node"].info
            self.assertTrue(runtime.supported)
            self.assertTrue(Path(runtime.path).is_absolute())
            self.assertTrue(solver.core() and solver.lib())
            self.assertTrue(Path(ydl.params["ffmpeg_location"]).is_file())
            output = Path(ydl.params["outtmpl"]["default"]).parent / "test.mp4"
            output.write_bytes(b"test")
            ydl.params["post_hooks"][0](str(output))
            return {}

        with tempfile.TemporaryDirectory() as folder, \
                patch.dict(os.environ, PATH=search_path), \
                patch("os.path.realpath", restricted), \
                patch.object(yt_dlp.YoutubeDL, "extract_info", extract):
            job = Download("media", "https://www.youtube.com/watch?v=test",
                           "video", folder, kind="media")
            job.meta["seg_count"] = 8
            MediaManager(folder)._run(job, "best")
            self.assertEqual(job.state, State.FINISHED, job.error)
            self.assertEqual(job.to_dict()["fragments"], [3, 20])
            self.assertEqual(job.path.read_bytes(), b"test")
            self.assertEqual(os.environ["PATH"], search_path)

    def test_routing(self):
        from app.api_server import looks_like_media
        for url in ("https://www.instagram.com/reels/DfukHEXz3_Y/",
                    "https://www.facebook.com/share/v/abc123/?mibextid=example",
                    "https://m.facebook.com/share/r/abc123",
                    "https://www.instagram.com/share/reel/example/",
                    "https://soundcloud.com/example/song",
                    "https://example.org/live.m3u8?i=1", "https://example.org/a.mpd"):
            self.assertTrue(looks_like_media(url), url)
        for url in ("https://instagram.com.example.org/test.zip",
                    "https://facebook.com.example.org/share/v/abc123/",
                    "https://example.org/share/v/abc123/",
                    "https://www.dropbox.com/s/example/notes.pdf?dl=1",
                    "https://example.org/test.mp4", "https://example.org/get?id=42"):
            self.assertFalse(looks_like_media(url), url)

    def test_instagram_transport_and_empty_response(self):
        from yt_dlp.extractor.instagram import InstagramIE
        with yt_dlp.YoutubeDL({"quiet": True}) as ydl:
            self.assertTrue(InstagramIE(ydl)._can_impersonate)
        with tempfile.TemporaryDirectory() as folder, patch.object(
            yt_dlp.YoutubeDL, "extract_info",
            side_effect=yt_dlp.utils.DownloadError("Instagram sent an empty media response")
        ):
            job = Download("ig", "https://www.instagram.com/reels/test/", "reel", folder, kind="media")
            MediaManager(folder)._run(job, "best")
            self.assertEqual(job.state, State.ERROR)
            self.assertIn("GrabIt extension", job.error)
            self.assertEqual(list(Path(folder).iterdir()), [])

    def test_multi_item_outputs_and_uncommon_extensions(self):
        def extract(ydl, url, download):
            folder = Path(ydl.params["outtmpl"]["default"]).parent
            for name in ("first.mov", "second.ogg"):
                path = folder / name
                path.write_bytes(b"media")
                ydl.params["post_hooks"][0](str(path))
            return {}

        with tempfile.TemporaryDirectory() as folder, patch.object(yt_dlp.YoutubeDL, "extract_info", extract):
            job = Download("multi", "https://example.org/", "test", folder, kind="media")
            MediaManager(folder)._run(job, "best")
            self.assertEqual(job.state, State.FINISHED, job.error)
            self.assertEqual(sorted(p.name for p in Path(folder).iterdir()), ["first.mov", "second.ogg"])
