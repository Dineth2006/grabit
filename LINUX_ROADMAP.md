# GrabIt Linux roadmap

Target release **v1.4.0** · Branch **feature/linux-support** · Base **v1.3.0**

Fedora Workstation and Fedora KDE on x86-64 come first. A friend will test the RPM on real Fedora hardware. No VM required. Stay on this branch between sessions. Keep Windows and Linux on the same engine and UI. Leave the public version and release tags alone until the release is approved.

| Day | Goal | Status |
| --- | --- | --- |
| 1 | Platform paths, desktop capabilities, file handling and regression tests | Complete |
| 2 | Launch the full Linux UI under Ubuntu WSLg and exercise media runtimes | Next |
| 3 | Fedora container build, RPM and tester handoff | Planned |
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
- Windows Qt tested with Linux controls simulated and the tray disabled. Ubuntu WSL ran backend tests with Python 3.14.4 and requests. The native Linux GUI, real Linux media tools, Fedora desktop and RPM remain untested.

## Resume on Day 2

1. Check the active branch and working tree. In Ubuntu, keep the Linux virtual environment in the Linux home directory, separate from the Windows .venv. Check WSLg display variables and availability of the pinned dependencies in requirements.txt. Verify Qt WebEngine libraries, Node, FFmpeg and yt-dlp.
2. Launch with a disposable GRABIT_DATA and GRABIT_DEST as the regular WSL user. Use python -B -m app.main. Keep Chromium sandboxing enabled. Avoid connecting the live Windows extension to test sessions.
3. Check themes, scaling, file dialogs, opening the downloads folder, closing without a tray and restoring a queue after restart. Use controlled local test files. Run the full Python suite in Linux before moving to packaging.
4. Keep the Windows PyInstaller spec and Inno installer working. The current spec references Windows executables and DLLs. Prepare a Linux build path on Day 3. Include the PNG icon, bundled UI, fonts, extension, runtime dependencies and licenses.
5. Prepare an RPM, checksum, install/remove steps, checklist and privacy-safe feedback instructions before sending anything to the Fedora tester. Keep publication and distribution subject to approval.

## Repeatable checks

Run from the repository root with the appropriate interpreter. Use the Windows virtual environment for the full suite until Day 2.

```sh
python -B -m unittest discover -s tests -v
node --check app/ui/app.js
node tests/integration.cjs
node tests/manual.cjs
```

Ubuntu WSL backend subset from PowerShell

```powershell
wsl.exe -d Ubuntu --exec python3 -B -m unittest -v tests.test_engine tests.test_platforms tests.test_browsers tests.test_manual
```
