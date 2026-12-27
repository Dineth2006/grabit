"""End-to-end Qt test with a temporary profile and a loopback download."""
import json
import sys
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

from app import platforms, settings
from app.api_server import ApiServer
from app.version import AUTHOR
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
            self.enterContext(patch.dict(os.environ, XDG_CONFIG_HOME=str(root / "config")))
            if sys.platform.startswith("linux"):
                self.enterContext(patch("app.browsers.detect", return_value={"chromium": Path("/usr/bin/chromium")}))
            mgr = DownloadManager(root)
            media = MediaManager(root)
            media.set_manager(mgr)
            self.enterContext(patch("app.updater.Updater.automatic"))
            self.window = GrabItWindow(mgr, media, None)
            if sys.platform.startswith("linux"):
                area = self.window.screen().availableGeometry()
                self.assertLessEqual(self.window.width(), area.width())
                self.assertLessEqual(self.window.height(), area.height())
            else:
                self.window.resize(1240, 860)
            self.window.show()
            self.wait(lambda: self.js('!!document.querySelector("main .metrics")'))
            if sys.platform.startswith("linux"):
                self.wait(lambda: self.js('wizard.open'))
                self.assertTrue(self.js('wizard.getBoundingClientRect().bottom <= innerHeight'))
                self.assertTrue(self.js('wizard.scrollWidth <= wizard.clientWidth'))
                self.js('$("#wizard [data-value=dark]").click()')
                self.assertTrue(self.js('document.documentElement.classList.contains("dark")'))
                self.js('$("[data-action=nextStep]").click()')
                self.js('$("#setup-slots").value=3; $("#setup-slots").dispatchEvent(new Event("change",{bubbles:true}))')
                self.js('$("[data-action=nextStep]").click()')
                self.assertFalse(self.js('$("[data-browser=chromium]").checked'))
                self.js('$("[data-browser=chromium]").click()')
                self.js('$("[data-action=nextStep]").click()')
                self.assertFalse(self.js('$("[data-draft=autostart]").checked'))
                self.js('$("[data-draft=autostart]").click()')
                with patch("app.browsers.open_setup") as launch:
                    self.js('$("[data-action=nextStep]").click()')
                    self.wait(lambda: launch.called and self.js('!wizard.open'))
                    launch.assert_called_once_with("chromium")
                self.assertEqual(settings.load()["slots"], 3)
                self.assertTrue(settings.load()["setup_complete"])
                self.assertTrue(settings.autostart_enabled())
                self.assertEqual(mgr.list(), [])
                self.js('beginSetup(); $("#wizard [data-value=light]").click(); $("[data-action=skipSetup]").click()')
                self.wait(lambda: self.js('!wizard.open'))
                self.assertEqual(settings.load()["theme"], "dark")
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
            self.assertTrue(self.js('Array.from(document.querySelectorAll(".controls svg")).every(s => getComputedStyle(s).display === "none")'))
            if not platforms.WINDOWS:
                self.js('$("#settings [data-action=beginSetup]").click()')
                self.wait(lambda: self.js('wizard.open'))
                self.js('$("#wizard [data-action=skipSetup]").click()')
                self.wait(lambda: self.js('!wizard.open && page === "settings"'))
            for tab in ("completed", "scheduled", "files", "downloads"):
                self.js(f'$("aside [data-value={tab}]").click()')
                self.assertTrue(self.js(f'page === "{tab}" && settings.hidden && !main.hidden'))
                self.js('$("aside [data-action=settings]").click()')
            self.js('document.querySelector("[data-value=dark]").click()')
            self.wait(lambda: profile.exists() and json.loads(profile.read_text())["theme"] == "dark")
            self.wait(lambda: self.js('document.documentElement.classList.contains("dark")'))
            self.js(r'document.querySelector("[data-value=\"Browser integration\"]").click()')
            if platforms.WINDOWS:
                self.assertGreaterEqual(self.js('document.querySelectorAll(".integrationRow").length'), 6)
            self.assertTrue(self.js('!!document.querySelector("[data-action=browserFolder]")'))
            for expected in (False, True):
                self.js('document.querySelector("[data-pref=browser_prompts]").click()')
                self.wait(lambda: json.loads(profile.read_text())["browser_prompts"] == expected)
            self.js('section="General"; showSettings()')
            self.assertTrue(self.js('!!document.querySelector("[data-pref=autostart]")'))
            if sys.platform.startswith("linux"):
                self.js('$("#settings [data-pref=autostart]").click()')
                self.wait(lambda: not settings.autostart_enabled())
            self.assertEqual(self.js('!!document.querySelector("[data-pref=start_minimized]")'),
                             self.window.tray is not None)
            self.js('section="About GrabIt"; showSettings()')
            self.assertIn(AUTHOR, self.js('$("#settings").textContent'))
            self.assertIn("GPL-3.0-only", self.js('$("#settings").textContent'))
            if platforms.WINDOWS or self.window.bridge.updater is not None:
                offer = {"version": "99.0.0", "size": 1000}
                with patch("app.updater.fetch_manifest", return_value=offer), \
                        patch("app.updater.download") as download:
                    self.js('$("[data-action=checkUpdate]").click()')
                    self.wait(lambda: self.js('popup.open && !!$("[data-action=installUpdate]")'))
                    self.js('$(".updateActions [data-action=dismiss]").click()')
                    self.wait(lambda: self.js('!popup.open'))
                    download.assert_not_called()
                    if not platforms.WINDOWS:
                        download.return_value = root / "update.deb"
                        self.js('$("[data-action=checkUpdate]").click()')
                        self.wait(lambda: self.js('popup.open && !!$("[data-action=installUpdate]")'))
                        self.js('$("[data-action=installUpdate]").click()')
                        self.wait(lambda: self.js('popup.open && popup.textContent.includes("update.deb")'))
                        download.assert_called_once()
                        self.js('$("#popup [data-action=dismiss]").click()')
                        self.wait(lambda: self.js('!popup.open'))
            else:
                self.assertFalse(self.js('!!document.querySelector("[data-action=checkUpdate]")'))
                self.assertIsNone(self.window.bridge.updater)
                with self.assertRaises(ValueError):
                    self.window.bridge.handle("installUpdate", "")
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
            playlist = [
                dict(url=f"https://example.org/{i}", title=f"Episode {i}", media=True,
                     group="Sample collection", artist="GrabIt", duration=125)
                for i in range(1, 4)]
            with patch("app.gui.inspect_media", return_value=(playlist, True, [])):
                api = self.window.api = ApiServer(mgr, media)
                api.review_link = lambda link: self.window.bridge.result.emit(json.dumps({"browserLink": link}))
                api.request_review("https://www.youtube.com/playlist?list=PLtest", folder, "audio")
                self.wait(lambda: api.reviews()[0]["state"] == "choosing")
                self.assertEqual(self.js('$("#reviewQuality").value'), "audio")
                self.js('popup.close()')
                self.wait(lambda: not api.reviews())
                self.assertFalse(mgr.list())
                self.js('newDownload(); $("#url").value="https://www.youtube.com/playlist?list=PLtest"; start(Date.now()/1000 + 300)')
                self.wait(lambda: self.js('!!$("#pickCount")'))
                self.assertEqual(self.js('$("#pickCount").textContent'), "3 of 3 selected")
                self.assertFalse(mgr.list())
                self.js('popup.querySelectorAll("[data-pick]")[1].click()')
                self.assertEqual(self.js('$("[data-action=togglePicks]").textContent'), "Select all")
                self.js('$("#reviewQuality").value="audio"; $("[data-action=confirmPicks]").click()')
                self.wait(lambda: self.js('!popup.open && scheduled.length === 2'))
                self.assertEqual({d.url for d in mgr.list()}, {playlist[0]["url"], playlist[2]["url"]})
                for job in mgr.list():
                    self.assertEqual(job.meta["quality"], "audio")
                    mgr.remove(job.id)
            self.js('newDownload(true)')
            self.js(f'$("#url").value="{url}\\n{url}"; detect(); $("[data-action=queue]").click()')
            self.js('$("#delay").value=300; $("[data-action=queue]").click()')
            self.wait(lambda: self.js('!!$("#pickCount")'))
            self.assertFalse(mgr.list())
            self.assertEqual(self.js('$("[data-action=togglePicks]").textContent'), "Deselect all")
            self.js('$("[data-action=togglePicks]").click()')
            self.assertTrue(self.js('$("[data-action=confirmPicks]").disabled'))
            self.js('$("[data-action=togglePicks]").click(); $("[data-action=confirmPicks]").click()')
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

