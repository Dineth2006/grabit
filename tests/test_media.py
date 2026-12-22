"""Exercise the real yt-dlp runtime lookup without depending on YouTube."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import yt_dlp
from yt_dlp_ejs.yt import solver

from app.engine import Download, State
from app.ytdlp import MediaManager


class MediaTests(unittest.TestCase):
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
            runtime = ydl._js_runtimes["node"].info
            self.assertTrue(runtime.supported)
            self.assertTrue(Path(runtime.path).is_absolute())
            self.assertTrue(solver.core() and solver.lib())
            self.assertTrue(Path(ydl.params["ffmpeg_location"]).is_file())
            output = Path(ydl.params["outtmpl"]["default"]).parent / "test.mp4"
            output.write_bytes(b"test")
            return {}

        with tempfile.TemporaryDirectory() as folder, \
                patch.dict(os.environ, PATH=search_path), \
                patch("os.path.realpath", restricted), \
                patch.object(yt_dlp.YoutubeDL, "extract_info", extract):
            job = Download("media", "https://www.youtube.com/watch?v=test",
                           "video", folder, kind="media")
            MediaManager(folder)._run(job, "best")
            self.assertEqual(job.state, State.FINISHED, job.error)
            self.assertEqual(job.path.read_bytes(), b"test")
            self.assertEqual(os.environ["PATH"], search_path)
