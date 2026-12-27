"""Verify old browser notifications cannot create or restart jobs."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import requests

from app import api_server


class ManualDownloadTests(unittest.TestCase):
    def test_history_replay_cannot_consume_slots_or_start_jobs(self):
        manager, media = Mock(), Mock()
        manager.add.return_value = media.add.return_value = Mock(id="abc", kind="file", filename="demo")
        with tempfile.TemporaryDirectory() as folder, patch.object(api_server, "USER_DATA", Path(folder)), \
                patch.object(api_server, "BASE_PORT", 0):
            api = api_server.ApiServer(manager, media)
            api.start()
            self.addCleanup(api.stop)
            port = api._httpd.server_port
            origin = "chrome-extension://" + "a" * 32

            def submit(action, data, source=origin):
                return requests.post(f"http://127.0.0.1:{port}/api/{action}", json=data,
                                     headers={"Origin": source}, timeout=3)

            old = dict(url="https://example.org/demo.zip", filename="demo.zip", kind="file", referer="")
            for _ in range(40):
                self.assertEqual(submit("add", old).status_code, 403)
            self.assertEqual(submit("resume", {"id": "abc"}).status_code, 403)
            manual = dict(old, intent="manual")
            self.assertEqual(submit("add", manual, "https://example.org").status_code, 403)
            manager.add.assert_not_called()
            media.add.assert_not_called()
            manager.resume.assert_not_called()
            self.assertEqual(submit("add", manual).status_code, 200)
            manager.add.assert_called_once()
            self.assertEqual(manager.add.call_args.kwargs["meta"]["source"], origin)
            self.assertEqual(submit("add", dict(manual, kind="media")).status_code, 200)
            media.add.assert_called_once()
            api.review_link = Mock()
            response = submit("add", dict(manual, kind="media", quality="audio",
                                          url="https://www.youtube.com/playlist?list=PLtest"))
            self.assertTrue(response.json()["review"])
            self.assertEqual(api.review_link.call_args.args[0]["quality"], "audio")
            link = api.review_link.call_args.args[0]
            duplicate = submit("add", dict(manual, kind="media", url=link["url"]))
            self.assertTrue(duplicate.json()["duplicate"])
            api.review_link.assert_called_once()
            manager.list.return_value = []
            manager.max_seg = 16
            for state in ("checking", "choosing"):
                api.review_state(link["reviewId"], state)
                result = requests.get(f"http://127.0.0.1:{port}/api/list", timeout=3).json()
                self.assertEqual(result["reviews"][0]["state"], state)
                self.assertEqual(result["downloads"], [])
            api.review_state(link["reviewId"], "closed")
            self.assertFalse(api.reviews())
            self.assertTrue(api.request_review(link["url"], folder, "best"))
            media.add.assert_called_once()
