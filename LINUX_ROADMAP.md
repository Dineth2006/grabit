# GrabIt Linux roadmap

Target release **v1.4.0** · Branch **feature/linux-support** · Base **v1.3.0**

Fedora Workstation and Fedora KDE on x86-64 come first. A friend will test the RPM on real Fedora hardware. No VM required. Stay on this branch between sessions. Keep Windows and Linux on the same engine and UI. Leave the public version and release tags alone until the release is approved.

| Day | Goal | Status |
| --- | --- | --- |
| 1 | Platform paths, desktop capabilities, file handling and regression tests | Complete |
| 2 | Launch the full Linux UI under Ubuntu WSLg and exercise media runtimes | Complete |
| 3 | Fedora container build, RPM and tester handoff | Next |
| 4 | First launch, browser discovery, login startup and desktop integration | Planned |
| 5 | Fedora hardware feedback, fixes and retesting | Planned |
| 6 | Debian package and AppImage | Planned |
| 7 | Linux update verification and automated builds | Planned |
| 8 | Windows and Linux release candidate, final checks and approval | Planned |

## Day 1 handoff

- Windows keeps its existing profile, startup registry entry and installer updater.
- Linux defaults to ~/.config/grabit/settings.json and ~/.local/share/grabit/ for downloads.json and api_port.txt. Absolute XDG_CONFIG_HOME and XDG_DATA_HOME overrides are supported. GRABIT_DATA overrides both roots for an isolated profile.
- The Linux download default uses the configured XDG download directory plus GrabIt, falling back to ~/Downloads/GrabIt. GRABIT_DEST can redirect the test queue.
- Manual browser setup and live connection reports remain available. Linux skips Windows browser discovery, registry operations and installer updates. Tray-dependent controls are hidden when Qt has no tray.
- HTTP and media downloads share collision protection. Tests include Unicode, broken symlinks, duplicate names, filesystems without hard links and stale browser events. Keep explicit user approval for every browser handoff.
- Windows Qt tested with Linux controls simulated and the tray disabled. Ubuntu WSL ran backend tests with Python 3.14.4 and requests.

## Day 2 handoff

Ubuntu 26.04 on WSL 2 ran the real Qt application as a regular user over WSLg Wayland. The Windows virtual environment is separate. Linux uses ~/.venvs/grabit with Python 3.14.4, PySide6 6.12.1, the project requirements, Node 24.19.0 and FFmpeg 9.0.2. The sandbox stayed enabled. This Ubuntu image needed these additional runtime packages.

```bash
sudo apt-get install --no-install-recommends libxkbcommon-x11-0 libxcb-cursor0 libxcb-icccm4 libxcb-keysyms1 libxcb-shape0 libxcb-xinerama0 libnss3 libasound2t64 libxss1 libxkbfile1
```

- Scoped mouse event handling to the Linux window after reproducing a Qt WebEngine crash with a global event filter. Verified startup, both themes, resize, title bar double-click handling, folder picker, close without tray, and theme and scheduled queue restoration after a fresh process start.
- Ubuntu lacks a desktop file manager here. Folder actions can launch Explorer through WSL when xdg-open is missing. Tested path translation and simulated the Explorer launch. Native Fedora file-manager integration is still pending.
- A local HLS stream went through GrabIt and yt-dlp. FFmpeg decoded the saved MP4. No live social-media accounts or remote downloads were needed for the test.
- The Wayland suite passed 28 tests with one Windows-only skip. Windows passed 27 with two POSIX-only skips. All three extension suites passed. WSLg reported graphics driver warnings, but both captured themes rendered correctly. Check graphics and scaling again on real Fedora hardware.

### Run from this Windows checkout in PowerShell

```powershell
wsl.exe -d Ubuntu --exec bash -lc 'cd /mnt/c/dev/grabit && ~/.venvs/grabit/bin/python -B -m app.main'
```

For test runs, set GRABIT_DATA and GRABIT_DEST to disposable folders in Ubuntu before launching. Avoid routing real extension traffic into test sessions.

## Resume on Day 3

1. Confirm the feature branch and Docker Linux engine are available. Check which Fedora version, CPU architecture and desktop the tester uses. Target x86-64 Fedora Workstation and KDE first.
2. Create the Fedora container build and an RPM. The Windows PyInstaller spec references Windows executables and DLLs. Include the PNG icon, desktop entry, bundled UI, fonts, extension, runtime dependencies and licenses.
3. Exercise installation, startup, updates and removal in a clean environment. Include the RPM checksum, install/remove steps, testing checklist and privacy-safe feedback instructions. Keep distribution and publication subject to approval.

## Repeatable checks

Run from the repository root with the appropriate interpreter. Use the matching virtual environment. On WSLg set QT_QPA_PLATFORM=wayland for visible desktop tests.

```sh
python -B -m unittest discover -s tests -v
node --check app/ui/app.js
node tests/instagram.cjs
node tests/integration.cjs
node tests/manual.cjs
```

Ubuntu WSL backend subset from PowerShell

```powershell
wsl.exe -d Ubuntu --exec python3 -B -m unittest -v tests.test_engine tests.test_platforms tests.test_browsers tests.test_manual
```
