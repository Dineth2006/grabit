# GrabIt Linux roadmap

Target release **v1.4.0** · Branch **feature/linux-support** · Base **v1.3.0**

Fedora Workstation and Fedora KDE on x86-64 come first. A friend will test the RPM on real Fedora hardware. No VM required. Stay on this branch between sessions. Keep Windows and Linux on the same engine and UI. Leave the public version and release tags alone until the release is approved.

| Goal | Status |
| --- | --- |
| Platform paths, desktop capabilities, file handling and regression tests | Complete |
| Launch the full Linux UI under Ubuntu WSLg and exercise media runtimes | Complete |
| Fedora container build, RPM and tester handoff | Complete |
| First launch, browser discovery, login startup and desktop integration | Complete |
| Fedora hardware feedback, fixes and retesting | In progress (awaiting hardware feedback) |
| Debian package and AppImage | Local previews built and tested |
| Linux update verification and automated builds | Implemented locally, hosted run pending |
| Windows and Linux release candidate, final checks and approval | RC1 in testing, approval pending |

## Cross-platform compatibility

- Windows keeps its existing profile, startup registry entry and installer updater.
- Linux defaults to ~/.config/grabit/settings.json and ~/.local/share/grabit/ for downloads.json and api_port.txt. Absolute XDG_CONFIG_HOME and XDG_DATA_HOME overrides are supported. GRABIT_DATA overrides both roots for an isolated profile.
- The Linux download default uses the configured XDG download directory plus GrabIt, falling back to ~/Downloads/GrabIt. GRABIT_DEST can redirect the test queue.
- Manual browser setup and live connection reports remain available. Linux skips Windows browser discovery, registry operations and installer updates. Tray-dependent controls are hidden when Qt has no tray.
- HTTP and media downloads share collision protection. Tests include Unicode, broken symlinks, duplicate names, filesystems without hard links and stale browser events. Keep explicit user approval for every browser handoff.
- Windows Qt tested with Linux controls simulated and the tray disabled. Ubuntu WSL ran backend tests with Python 3.14.4 and requests.

## Ubuntu WSLg verification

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

## Fedora 45 preview

The [Fedora build instructions](packaging/fedora/README.md) cover x86-64 packaging. Use the tester ZIP for 1.4.0~alpha1-4.fc45 under output/fedora. The earlier revision exposed a stale socket after a forced stop. Linux now uses an abstract local socket, and the restart test passes.

- Tested in a separate Fedora 45 container with two CPUs, a 3 GiB limit and Xvfb. Confirmed install, upgrade, file integrity, second launch, recovery after termination, removal with personal data retained, and reinstall.
- The installed package passed 28 Python tests with one Windows-only skip. Idle proportional memory measured about 466 MiB across the desktop app and WebEngine processes in one sample.
- The unsigned ZIP includes an RPM, checksum, [tester guide](packaging/fedora/TESTING.md), read-only diagnostics and a loopback sample server. It has not been sent or published. Confirm actual desktop edition, native graphics, browser handoff and resource usage with the tester.

## Linux desktop integration

- The first interactive launch presents a four-step guide. It keeps changes in memory until Finish setup. Skip setup and Escape discard edits. Reopen the guide in Settings → Advanced. Existing preview users see their preferences prefilled.
- GrabIt checks PATH for native Chrome, Chromium, Edge, Brave, Opera and Vivaldi. Browser choices start unchecked. Setup opens a local guide for each selected browser. Manual installation remains available. Sandboxed browser editions may need a separate accessible copy. Firefox integration is pending.
- Start at login is opt-in. GrabIt writes an XDG autostart entry under the user's configuration directory and starts the background service. Turn it off before removing the RPM. Completion alerts use notify-send when available and fall back to the tray.
- Tested upgrading from build 2 to build 3 on Fedora 45. Validated the generated desktop entry, launched it under a private desktop session, confirmed a local download triggered a notification with Dunst, and opened the app over the running service. Browser discovery and launching used test executables and mocks. Native browser permission dialogs, login after reboot and GNOME/KDE appearance still need real hardware.
- Fedora and Ubuntu each passed 31 tests, with one Windows-only skip. Windows passed 28, with four Linux-only skips. All three extension suites passed.

## Fedora preview validation

- Upgraded the unsigned RPM from build 3 to build 4 in Fedora 45 and verified the installed files. On a virtual 1366 x 768 display at 150% scaling, the old minimum window size exceeded the available 911 x 512 logical pixels. The Linux window now uses the available desktop area and the UI compacts at smaller sizes.
- Ran the [local sample](packaging/fedora/sample.py) with the installed transfer engine. Paused and resumed a 12 MiB download over 12 segments and verified the final SHA-256.
- Still awaiting the first physical desktop test. Virtual display checks do not verify native graphics, desktop panels, real browser prompts or laptop performance.

## Debian and portable previews

The [build and testing guide](packaging/debian/README.md) covers both unsigned x86-64 formats in output/debian. The Windows release and Fedora RPM version are unchanged.

- Installed the Debian 13 package with APT in a clean container. Verified its files, launch, single-instance behavior, restart after forced termination and removal.
- Ran the extracted AppImage on Debian 13 and mounted the AppImage on Ubuntu 26.04 WSLg. Confirmed that the extension folder survives a restart. On Fedora 45 the extracted Python runtime imported GrabIt and located the media tools. A physical desktop check remains open.
- The installed Debian and extracted AppImage suites each passed 32 tests with one platform skip. Windows passed 29 with four skips. All three extension suites passed.

## Release candidate verification

Local RC1 checks passed on Windows (32 tests, four platform skips), Ubuntu WSL, the installed Fedora RPM, extracted Debian package and extracted AppImage (35 tests each, one platform skip). The three Node extension suites and actionlint passed. The packaged Windows service reported 1.4.0 with an empty isolated queue and accepted the extension handshake. Linux container tests ran with an offscreen display, isolated networking and the Qt WebEngine sandbox disabled for the test process. Package signature and dependency checks were skipped for the local unsigned RPM install in the builder container. This does not validate a clean DNF installation.

RC1 supersedes the alpha packages for new tests. Use the Fedora tester ZIP ending in `1.4.0~rc1-1.fc45.x86_64-tester.zip`. Keep existing alpha feedback and reproduce reported failures on RC1. Test the Windows installer in a separate profile. Verify queue retention, startup, extension handoff and browser confirmation on upgrade.

Check Settings > About GrabIt in each package. Declining an update must leave the filesystem unchanged. The Linux updater verifies the same signed manifest as Windows, selects its build format and checks size and SHA-256 before saving the package. It hands installation to the user. RC1 accepts final 1.4.0 when published. Preview signing is blocked. See [release instructions](README.md#publish-a-release).

## Next steps

Collect Fedora hardware feedback using the tester guide. Check first-run setup, display scaling, login startup, notifications, browser approval and download behavior. Retest fixes across the package formats before a public release.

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
