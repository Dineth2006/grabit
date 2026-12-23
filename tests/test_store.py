import os
import unittest
from unittest.mock import Mock, patch

from tools import store


def reply(**data):
    return Mock(status_code=200, headers={"Location": "op-1"}, json=lambda: data)


@patch("tools.store.time.sleep")
@patch("tools.store.requests.request")
@patch("tools.store.required", return_value="test")
class StoreTests(unittest.TestCase):
    def test_chrome_waits_for_upload(self, required, request, sleep):
        request.side_effect = [reply(access_token="test"), reply(uploadState="IN_PROGRESS"),
                               reply(lastAsyncUploadState="SUCCEEDED"), reply()]
        store.chrome(b"zip")
        self.assertTrue(request.call_args.args[1].endswith(":publish"))
        self.assertEqual(request.call_args_list[1].kwargs["data"], b"zip")

    def test_edge_waits_for_both_operations(self, required, request, sleep):
        request.side_effect = [reply(), reply(status="Running"), reply(status="Succeeded"),
                               reply(), reply(status="Succeeded")]
        store.edge(b"zip")
        self.assertTrue(request.call_args_list[1].args[1].endswith("/draft/package/operations/op-1"))
        self.assertTrue(request.call_args.args[1].endswith("/submissions/operations/op-1"))

    def test_failed_upload_stops_submission(self, required, request, sleep):
        request.side_effect = [reply(), reply(status="Failed")]
        with self.assertRaises(RuntimeError):
            store.edge(b"zip")
        self.assertEqual(request.call_count, 2)

    def test_wrong_tag_never_submits(self, required, request, sleep):
        with patch.dict(os.environ, GITHUB_REF="refs/tags/v1.2.4"):
            with self.assertRaises(ValueError):
                store.run("chrome", "1.3.0")
        request.assert_not_called()
