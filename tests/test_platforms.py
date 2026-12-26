"""Profile isolation and real filesystem behavior, with no external network."""
import errno
import os
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from app import platforms, settings
from app.engine import finish_file, safe_name
from app.platforms import linux, windows


class PlatformTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(Path, "home", return_value=self.root))
        self.enterContext(patch.dict(os.environ, GRABIT_DATA="", XDG_CONFIG_HOME="", XDG_DATA_HOME=""))

    def test_portable_autostart_uses_image_instead_of_temporary_mount(self):
        image = PurePosixPath("/home/test/GrabIt test.AppImage")
        with patch.object(linux, "appimage_path", image):
            entry = linux._startup_contents()
            self.assertIn(f'TryExec={image}\n', entry)
            self.assertIn(f'Exec="{image}" --service', entry)

    def test_windows_keeps_current_profile(self):
        data = self.root / "AppData/Roaming/GrabIt"
        self.assertEqual(windows.profile_dirs(), (data, data))
        self.assertEqual(windows.downloads(), self.root / "Downloads")

    def test_linux_profile_and_downloads(self):
        self.assertEqual(linux.profile_dirs(), (self.root / ".config/grabit", self.root / ".local/share/grabit"))
        config = self.root / "user config"
        config.mkdir()
        with patch.dict(os.environ, XDG_CONFIG_HOME=str(config), XDG_DATA_HOME="relative"):
            self.assertEqual(linux.profile_dirs(), (config / "grabit", self.root / ".local/share/grabit"))
            dirs = config / "user-dirs.dirs"
            dirs.write_text('XDG_DOWNLOAD_DIR="$HOME/My Files"\n')
            self.assertEqual(linux.downloads(), self.root / "My Files")
            dirs.write_text('XDG_DOWNLOAD_DIR="$(echo unsafe)"\n')
            self.assertEqual(linux.downloads(), self.root / "Downloads")
            dirs.write_text(f'XDG_DOWNLOAD_DIR="{self.root.as_posix()}/Custom"\n')
            self.assertEqual(linux.downloads(), self.root / "Custom")

    def test_override_and_separate_settings(self):
        with patch.dict(os.environ, GRABIT_DATA=str(self.root)):
            self.assertEqual(platforms.profile_dirs(), (self.root, self.root))
        path = self.root / "config/settings.json"
        with patch.object(settings, "SETTINGS_FILE", path):
            settings.save({"theme": "dark", "browser_prompts": False})
            self.assertEqual(settings.load()["theme"], "dark")
            self.assertFalse(settings.load()["browser_prompts"])

    def test_login_registration_uses_xdg_and_preserves_foreign_entries(self):
        with patch.dict(os.environ, XDG_CONFIG_HOME=str(self.root)), \
                patch("sys.argv", [str(self.root / "GrabIt app" / "grabit")]):
            entry = self.root / "autostart/grabit.desktop"
            self.assertFalse(linux.autostart_enabled())
            self.assertTrue(linux.set_autostart(True))
            self.assertTrue(linux.autostart_enabled())
            self.assertIn('" --service', entry.read_text())
            self.assertTrue(linux.set_autostart(False))
            self.assertFalse(entry.exists())
            entry.write_text("Unrelated entry")
            self.assertFalse(linux.set_autostart(True))
            self.assertFalse(linux.set_autostart(False))
            self.assertEqual(entry.read_text(), "Unrelated entry")

    @unittest.skipUnless(os.name == "posix", "Linux desktop integration")
    def test_desktop_notifications(self):
        with patch.object(linux, "notification_tool", return_value=None):
            self.assertFalse(linux.notify("file.zip"))
        with patch.object(linux, "notification_tool", return_value="/usr/bin/notify-send"), \
                patch("PySide6.QtCore.QProcess.startDetached", return_value=(True, 42)) as send:
            self.assertTrue(linux.notify("<report>&.pdf"))
            self.assertEqual(send.call_args.args[1][-1], "&lt;report&gt;&amp;.pdf")

    def test_wsl_fallback_only_opens_directories(self):
        with patch.dict(os.environ, WSL_DISTRO_NAME="Ubuntu"), \
                patch("shutil.which", side_effect=lambda name: name), \
                patch("subprocess.check_output", return_value="C:\\My Files\n") as convert, \
                patch("subprocess.Popen") as launch:
            file = self.root / "installer.exe"
            file.touch()
            self.assertFalse(linux.open_wsl_folder(file))
            launch.assert_not_called()
            self.assertTrue(linux.open_wsl_folder(self.root))
            self.assertEqual(convert.call_args.args[0], ["wslpath", "-w", str(self.root.resolve())])
            launch.assert_called_once_with(["explorer.exe", "C:\\My Files"])
            os.environ["WSL_DISTRO_NAME"] = ""
            self.assertFalse(linux.open_wsl_folder(self.root))

    def test_existing_file_is_preserved(self):
        target = self.root / "report.pdf"
        target.write_bytes(b"old")
        source = self.root / "job.part"
        source.write_bytes(b"new")
        new = finish_file(source, target)
        self.assertEqual(new.name, "report (1).pdf")
        self.assertEqual(new.read_bytes(), b"new")
        self.assertEqual(target.read_bytes(), b"old")
        self.assertFalse(source.exists())

    @unittest.skipUnless(os.name == "posix", "POSIX filenames")
    def test_long_unicode_and_dangling_symlink(self):
        name = safe_name("\U0001f3ac" * 300 + ".mp4")
        self.assertLessEqual(len(name.encode()), 220)
        self.assertTrue(name.endswith(".mp4"))
        target = self.root / name
        target.symlink_to(self.root / "missing")
        source = self.root / "download.part"
        source.write_bytes(b"video")
        result = finish_file(source, target)
        self.assertTrue(target.is_symlink())
        self.assertEqual(result.read_bytes(), b"video")

    @unittest.skipUnless(os.name == "posix", "POSIX filesystems")
    def test_without_hardlinks(self):
        source = self.root / "file.part"
        source.write_bytes(b"video")
        with patch("os.link", side_effect=OSError(errno.EOPNOTSUPP, "No hard links")):
            result = finish_file(source, self.root / "film.mp4")
        self.assertEqual(result.read_bytes(), b"video")
        self.assertFalse(source.exists())
