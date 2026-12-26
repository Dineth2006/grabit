import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import requests
from urllib.parse import parse_qs, urlsplit

from app import browsers, api_server
from app.version import __version__


class BrowserTests(unittest.TestCase):
    @unittest.skipUnless(browsers.os.name == "nt", "Windows installation paths")
    def test_candidates_and_setup(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            exe = root / "Programs" / browsers.BROWSERS["gx"][2]
            exe.parent.mkdir(parents=True)
            exe.touch()
            with patch.dict("os.environ", LOCALAPPDATA=folder), patch("subprocess.Popen") as launch:
                self.assertEqual(browsers.detect()["gx"], exe)
                browsers.open_setup("gx", manual=True)
                cmd = launch.call_args.args[0]
                self.assertEqual(cmd[0], str(exe))
                guide = urlsplit(cmd[1])
                self.assertEqual(guide.scheme, "file")
                self.assertEqual(parse_qs(guide.fragment)["folder"], [str(browsers.extension_dir())])
                self.assertEqual(parse_qs(guide.fragment)["address"], ["opera://extensions"])
                with patch.dict(browsers.STORE_IDS, chrome="a" * 32):
                    browsers.open_setup("gx")
                    self.assertEqual(launch.call_args.args[0][1],
                                     "https://chromewebstore.google.com/detail/" + "a" * 32)
                with patch.object(browsers, "detect", return_value={}):
                    with self.assertRaises(ValueError):
                        browsers.open_setup("chrome")

    @unittest.skipUnless(browsers.sys.platform.startswith("linux"), "Linux executables")
    def test_linux_native_discovery_and_guide(self):
        with tempfile.TemporaryDirectory() as folder, \
                patch.dict(browsers.os.environ, PATH=folder), patch("subprocess.Popen") as launch:
            self.assertFalse(any(browsers.detect().values()))
            for key, names in browsers.LINUX_COMMANDS.items():
                exe = Path(folder, names[-1])
                exe.touch()
                self.assertFalse(browsers.detect()[key])
                exe.chmod(0o755)
                self.assertEqual(browsers.detect()[key], exe)
                launch.assert_not_called()
                browsers.open_setup(key)
                command = launch.call_args.args[0]
                self.assertEqual(command[0], str(exe))
                fragment = parse_qs(urlsplit(command[1]).fragment)
                self.assertEqual(fragment["address"], [browsers.BROWSERS[key][1]])
                self.assertEqual(fragment["folder"], [str(browsers.extension_dir())])
                launch.reset_mock()

    def test_status_is_live_and_commands_are_one_shot(self):
        c = browsers.Connections()
        origin = "chrome-extension://" + "b" * 32
        data = dict(browser="edge", version=__version__, ask=False)
        self.assertFalse(any(b["installed"] for b in c.snapshot({})))
        with self.assertRaises(ValueError):
            c.report(data, "https://example.com")
        with self.assertRaises(ValueError):
            c.report(dict(data, version="garbage"), origin)
        with patch("app.browsers.time.monotonic", return_value=50):
            self.assertEqual(c.report(data, origin), "")
            entry = next(row for row in c.snapshot({}) if row["key"] == "edge")
            self.assertFalse(entry["ask"])
            self.assertEqual(entry["version"], __version__)
            c.request("edge", "repair")
            self.assertEqual(c.report(data, origin), "repair")
            self.assertEqual(c.report(data, origin), "")
            c.request("edge", "manage")
        with patch("app.browsers.time.monotonic", return_value=155):
            self.assertFalse(any(b["version"] for b in c.snapshot({})))
            with self.assertRaises(ValueError):
                c.request("edge", "manage")
            self.assertEqual(c.report(data, origin), "")

    def test_browser_report_only_returns_connection_state(self):
        with tempfile.TemporaryDirectory() as folder, patch.multiple(
                api_server, BASE_PORT=0, USER_DATA=Path(folder)), patch.object(
                api_server.settings, "load", return_value={"browser_prompts": False}):
            manager = Mock()
            api = api_server.ApiServer(manager, Mock())
            api.start()
            try:
                url = f"http://127.0.0.1:{api._httpd.server_port}/api/browser"
                report = dict(browser="edge", version=__version__, ask=True)
                for origin in ("", "https://example.org"):
                    response = requests.post(url, headers={"Origin": origin}, json=report, timeout=3)
                    self.assertEqual(response.status_code, 403)
                headers = {"Origin": "chrome-extension://" + "a" * 32}
                response = requests.post(url, headers=headers, json=report, timeout=3)
                self.assertEqual(response.json(), dict(
                    ok=True, prompts=False, version=__version__, command=""))
                self.assertEqual(manager.mock_calls, [])
            finally:
                api.stop()

    def test_busy_port_is_skipped(self):
        from http.server import ThreadingHTTPServer
        with ThreadingHTTPServer(("127.0.0.1", 0), None) as occupied:
            with tempfile.TemporaryDirectory() as folder, patch.multiple(
                    api_server, BASE_PORT=occupied.server_port, PORT_SPAN=1, USER_DATA=Path(folder)):
                api = api_server.ApiServer(None, None)
                try:
                    with self.assertRaises(RuntimeError):
                        api.start()
                finally:
                    api.stop()

    def test_extension_matches(self):
        manifest = json.loads((browsers.extension_dir() / "manifest.json").read_text())
        self.assertEqual(manifest["version"], __version__)
