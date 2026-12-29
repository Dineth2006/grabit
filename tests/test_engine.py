"""Exercise real HTTP transfers on loopback only."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic, sleep, time
import unittest
from unittest.mock import patch

from app.engine import DownloadManager, State

PAYLOAD = bytes(range(251)) * 9000


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def respond(self, body):
        if self.path == "/missing":
            self.send_error(404)
            return
        start, end = 0, len(PAYLOAD)-1
        ranged = self.headers.get("Range") and self.path not in ("/ignore", "/stream")
        if ranged:
            start, end = map(int, self.headers["Range"][6:].split("-"))
            self.server.offsets.append(start)
        self.send_response(206 if ranged else 200)
        if self.path not in ("/stream", "/hidden"):
            self.send_header("Accept-Ranges", "bytes")
        if ranged:
            self.send_header("Content-Range", f"bytes {start}-{end}/{len(PAYLOAD)}")
        self.send_header("ETag", '"test"')
        self.send_header("Content-Length", str(end-start+1))
        self.end_headers()
        if body:
            try:
                self.wfile.write(PAYLOAD[start:end+1])
            except OSError:
                pass

    def do_GET(self):
        self.respond(True)

    def do_HEAD(self):
        if self.path == "/nohead":
            self.send_error(405)
            return
        self.respond(False)


class Transfers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.server.offsets = []
        cls.url = "http://127.0.0.1:%d/" % cls.server.server_port
        Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.history = self.folder / "jobs.json"
        self.mgr = DownloadManager(temp.name, history=self.history)

    def wait(self, predicate):
        end = monotonic()+8
        while not predicate():
            self.assertLess(monotonic(), end)
            sleep(.01)

    def test_destination_collision_and_history(self):
        items = [self.mgr.add(self.url+"a.bin") for _ in range(2)]
        self.wait(lambda: not self.mgr.slots_in_use)
        self.assertNotEqual(items[0].path, items[1].path)
        self.mgr.shutdown()
        self.mgr.restore()
        for d in self.mgr.list():
            self.assertEqual(d.path.parent, self.folder)
            self.assertEqual(d.seg_used, 8)
            self.assertEqual(d.state, State.FINISHED)
            self.mgr.remove(d.id)
            self.assertEqual(d.path.read_bytes(), PAYLOAD)

    def test_retry_failed_facebook_share_as_media(self):
        calls = []
        def media(job, quality):
            calls.append((job.kind, quality))
            job.state = State.FINISHED

        self.mgr.media_worker = media
        job = self.mgr.add("https://www.facebook.com/share/v/test123/",
                           meta={"start_at": time() + 300, "quality": "720p"})
        job.meta["start_at"] = 0
        job.state = State.ERROR
        job.seg_bounds = [(0, 0)]
        job.error = "HTTPSConnectionPool [WinError 10013] denied"
        self.assertIn("Windows denied", job.to_dict()["error"])
        self.mgr.resume(job.id)
        self.wait(lambda: not self.mgr.slots_in_use)
        self.assertEqual(calls, [("media", "720p")])
        self.assertEqual(job.seg_bounds, [])
        self.mgr.shutdown()

    def test_resume_segments_after_restart(self):
        d = self.mgr.add(self.url+"file", meta={"speed_limit": 2**20})
        self.wait(lambda: d.done > 131072)
        self.mgr.pause(d.id)
        self.wait(lambda: not self.mgr.slots_in_use)
        offsets = list(d.seg_pos)
        self.mgr.shutdown()
        self.server.offsets.clear()
        other = DownloadManager(self.folder, history=self.history)
        other.restore()
        restored = other.get(d.id)
        self.assertEqual(restored.state, State.PAUSED)
        other.resume(d.id)
        self.wait(lambda: not other.slots_in_use)
        self.assertEqual(sorted(self.server.offsets), offsets)
        self.assertEqual(restored.path.read_bytes(), PAYLOAD)

    def test_sixteen_connections(self):
        content = PAYLOAD * 2
        with patch(__name__ + ".PAYLOAD", content):
            d = self.mgr.add(self.url + "large", meta={"seg_count": 16, "speed_limit": 2**21})
            self.wait(lambda: d.to_dict()["connections"] == 16)
            self.wait(lambda: not self.mgr.slots_in_use)
            self.assertEqual(d.path.read_bytes(), content)
            self.assertEqual(d.to_dict()["peak_connections"], 16)

    def test_hidden_ranges_and_live_counts(self):
        for route in ("hidden", "nohead"):
            d = self.mgr.add(self.url + route, meta={"seg_count": 4, "speed_limit": 2**21})
            self.wait(lambda: d.to_dict()["connections"] == 4)
            self.wait(lambda: not self.mgr.slots_in_use)
            self.assertEqual(d.seg_used, 4)
            self.assertEqual(d.to_dict()["connections"], 0)
            self.assertEqual(d.to_dict()["peak_connections"], 4)
            self.assertEqual(d.path.read_bytes(), PAYLOAD)

    def test_schedule_slots_and_stream_limit(self):
        self.mgr.slot_limit = 1
        later = self.mgr.add(self.url+"later", meta={"start_at": time()+120})
        start = monotonic()
        first = self.mgr.add(self.url+"stream", meta={"speed_limit": 2**21})
        self.mgr.start_now(later.id)
        self.assertEqual(later.state, State.PENDING)
        self.wait(lambda: not self.mgr.slots_in_use)
        self.assertGreaterEqual(monotonic()-start, 1)
        self.assertEqual(first.seg_used, 1)
        self.assertEqual(first.path.read_bytes(), PAYLOAD)
        self.assertEqual(later.path.read_bytes(), PAYLOAD)

    def test_bad_responses_never_finalized(self):
        for path in ("ignore", "missing"):
            d = self.mgr.add(self.url+path)
            self.wait(lambda: not self.mgr.slots_in_use)
            self.assertEqual(d.state, State.ERROR)
            self.assertFalse(d.path.exists())
            self.mgr.remove(d.id)
            self.assertFalse(d.part_path.exists())

