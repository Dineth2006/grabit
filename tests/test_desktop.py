"""End-to-end Qt test with a temporary profile and a loopback download."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic
import unittest
from unittest.mock import patch
from http.server import ThreadingHTTPServer

from test_engine import Handler, PAYLOAD

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from app import settings
from app.engine import DownloadManager
from app.gui import GrabItWindow
from app.ytdlp import MediaManager


class Desktop(unittest.TestCase):
    def wait(self, predicate):
        end = monotonic() + 10
        while not predicate():
            self.assertLess(monotonic(), end)
            QTest.qWait(30)

    def js(self, script):
        result = []
        self.window.view.page().runJavaScript(script, 0, result.append)
        self.wait(lambda: result)
        return result[0]

    def test_download_and_settings(self):
        app = QApplication.instance() or QApplication([])
        with TemporaryDirectory() as folder:
            server = self.enterContext(ThreadingHTTPServer(("127.0.0.1", 0), Handler))
            root = Path(folder)
            server.offsets = []
            Thread(target=server.serve_forever, daemon=True).start()
            self.addCleanup(server.shutdown)
            profile = root / "settings.json"
            self.enterContext(patch.multiple(settings, USER_DATA=root, SETTINGS_FILE=profile))
            mgr = DownloadManager(root)
            media = MediaManager(root)
            media.set_manager(mgr)
            self.window = GrabItWindow(mgr, media, None)
            self.window.resize(1240, 860)
            self.window.show()
            self.wait(lambda: self.js('!!document.querySelector("main .metrics")'))
            self.js('document.querySelector("[data-action=settings]").click()')
            self.assertTrue(self.js('!settings.hidden && main.hidden && !document.querySelector("dialog[open]")'))
            self.assertTrue(self.js('!!$("#settings [data-pref=autostart]")'))
            self.assertFalse(self.js('!!$("#settings [data-value=Advanced]")'))
            self.assertEqual(self.js('!!$("#settings [data-pref=start_minimized]")'), self.window.tray is not None)
            for key, value in (("control_side", "left"), ("control_style", "mac")):
                self.js(f'$("#{key}").value="{value}"; $("#{key}").dispatchEvent(new Event("change", {{bubbles:true}}))')
                self.wait(lambda: self.js(f'prefs.{key} === "{value}"'))
                self.assertEqual(json.loads(profile.read_text())[key], value)
            self.assertTrue(self.js('$(".controls").getBoundingClientRect().left === 0'))
            for tab in ("completed", "scheduled", "files", "downloads"):
                self.js(f'$("aside [data-value={tab}]").click()')
                self.assertTrue(self.js(f'page === "{tab}" && settings.hidden && !main.hidden'))
                self.js('$("aside [data-action=settings]").click()')
            self.js('document.querySelector("[data-value=dark]").click()')
            self.wait(lambda: profile.exists() and json.loads(profile.read_text())["theme"] == "dark")
            self.wait(lambda: self.js('document.documentElement.classList.contains("dark")'))
            self.js(r'document.querySelector("[data-value=\"Browser integration\"]").click()')
            self.assertGreaterEqual(self.js('document.querySelectorAll(".integrationRow").length'), 6)
            self.assertTrue(self.js('!!document.querySelector("[data-action=browserFolder]")'))
            for expected in (False, True):
                self.js('document.querySelector("[data-pref=browser_prompts]").click()')
                self.wait(lambda: json.loads(profile.read_text())["browser_prompts"] == expected)
            self.js('section="About GrabIt"; showSettings()')
            offer = {"version": "99.0.0", "size": 1000}
            with patch("app.updater.fetch_manifest", return_value=offer), \
                    patch("app.updater.download") as download:
                self.js('$("[data-action=checkUpdate]").click()')
                self.wait(lambda: self.js('popup.open && !!$("[data-action=installUpdate]")'))
                self.js('$(".updateActions [data-action=dismiss]").click()')
                self.wait(lambda: self.js('!popup.open'))
                download.assert_not_called()
            self.js('document.querySelector("[data-action=new]").click()')
            self.assertTrue(self.js('popup.open'))
            url = f"http://127.0.0.1:{server.server_port}/desktop.zip"
            self.js(f'$("#url").value="{url}"; detect()')
            self.wait(lambda: self.js('$(".detected").textContent.includes("Resume supported")'))
            self.js('document.querySelector("[data-action=start]").click()')
            self.wait(lambda: (root / "desktop.zip").exists())
            self.wait(lambda: self.js('!popup.open && finished.length===1'))
            self.js('document.querySelector("[data-value=completed]").click()')
            self.assertIn("desktop.zip", self.js('$(".preview").textContent'))
            self.assertIn("Peak connections", self.js('$(".preview").textContent'))
            self.js('$("[data-action=clear]").click(); $("[data-action=confirm]").click()')
            self.wait(lambda: not mgr.list())
            self.assertEqual((root / "desktop.zip").read_bytes(), PAYLOAD)
            self.js('newDownload(true)')
            self.js(f'$("#url").value="{url}\\n{url}"; detect(); $("[data-action=queue]").click()')
            self.js('$("#delay").value=300; $("[data-action=queue]").click()')
            self.wait(lambda: self.js('page==="scheduled" && scheduled.length===2'))
            self.assertEqual(mgr.slots_in_use, 0)
            self.js('$(".job [data-action=start_now]").click()')
            self.wait(lambda: self.js('finished.length === 1 && finished[0].filename === "desktop (1).zip"'))
            self.assertEqual((root / "desktop (1).zip").read_bytes(), PAYLOAD)
            self.window.timer.stop()
            self.window.hide()
            self.window.deleteLater()
            QTest.qWait(100)
            mgr.shutdown()

