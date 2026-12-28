# GrabIt 1.4.3 on Debian and AppImage

For public downloads see the [installation instructions](../../README.md#install-on-linux). The steps below use local x86-64 builds with checksum sidecars. Use one format at a time. They share your GrabIt settings and queue with other Linux builds. Quit GrabIt before switching. Use a separate test account if you have important transfers.

## Debian 13

Copy the .deb and its matching .sha256 to an empty folder on a standard Debian 13 desktop. Open a terminal there. The checksum detects corruption. Verify the sender separately before installing.

```sh
sha256sum -c *.deb.sha256
sudo apt install ./grabit_*_amd64.deb
grabit
```

APT installs Python 3.13 and the required desktop libraries. You can also launch from the applications menu. Use the AppImage on Ubuntu 26.04, which has a different system Python.

## AppImage

Place the .AppImage and matching .sha256 in a permanent folder on a Linux filesystem. Run these commands from that folder as your normal user.

```sh
sha256sum -c *.AppImage.sha256
chmod +x GrabIt-*.AppImage
./GrabIt-*.AppImage
```

The image includes Python, Qt, Node, FFmpeg and [X11 helper libraries](x11-packages) from Ubuntu 22.04. The AppImage startup test omits these helpers from its host package list and requires libxkbcommon-x11 to be absent on the host. It targets x86-64 Linux desktops with glibc 2.35 or newer and the required graphics, audio, NSS and X11 or Wayland libraries. See [dependencies](dependencies) for the Debian package names. Offline launches were verified on Ubuntu 22.04 with Xvfb and Ubuntu 26.04 with WSLg. Older distributions and other architectures are unverified.

If FUSE is unavailable, extract once in a fresh directory and keep the extracted folder in place.

```sh
./GrabIt-*.AppImage --appimage-extract
./squashfs-root/AppRun
```

Start at login uses the AppImage path or the extracted AppRun path. Disable it before moving the file, then enable it from the new location. Settings → Browser integration opens a persistent extension copy under the XDG data directory (normally ~/.local/share/grabit/extension-1.4.3-1). Load it manually in a test profile. After a version change, select the new folder. Automatic extension updates are unavailable for unpacked installs.

## Desktop and transfer checks

- In Settings, switch directly to Downloads, Completed, Scheduled and All files. Check that the sidebar stays usable.
- In General, try Windows and macOS buttons on both sides. The macOS circles should stay symbol-free on hover. Test minimize, maximize, restore and close. Reopen GrabIt to confirm it remembers your choices.
- If your desktop has a tray, enable Close to system tray. Close and reopen the window. This should be independent of Start at login.
- Use the included sample with 16 threads selected. Check the live connection count in Downloads and the peak in Completed. Record the peak and whether the file checksum matches.

## Check and remove

Try the [local sample](../fedora/sample.py) with `python3.13 sample.py` on Debian or `python3 sample.py` on Ubuntu. Paste the printed URL into New download. Pause, resume and compare the finished file with the printed SHA-256. Test the browser with the same URL. Confirm that old downloads stay untouched and new transfers only enter GrabIt with approval. Press Ctrl+C in the sample terminal when finished.

Report the distro, desktop, display scaling, package format and symptoms. Remove personal details from logs or screenshots. Before removal, disable Start at login, remove the test extension and quit GrabIt. Use `sudo apt remove grabit` for Debian or delete the AppImage or extracted folder. User data, extension copies and downloads remain.

## Build both formats

Run from the repository root in PowerShell with Docker Desktop in Linux mode.

```powershell
New-Item -ItemType Directory -Force output | Out-Null
docker build -t grabit-builder:debian13 packaging/debian
docker run --rm -v "${PWD}:/src:ro" -v "${PWD}/output:/out" grabit-builder:debian13
```

The outputs are in output/debian. Both formats use [shared staging](../stage.sh), the Fedora version and wheel constraints, and a separate Debian revision. Increment the revision in build.sh for changed builds. The AppImage runtime is pinned by GitHub asset ID and SHA-256. If upstream replaces the asset, supply a verified matching file through APPIMAGE_RUNTIME or review and update both pins. For offline packaging, mount the matching Python 3.13 wheels, set PIP_NO_INDEX=1 and PIP_FIND_LINKS, and provide APPIMAGE_RUNTIME and APPIMAGE_PYTHON inside the container. The latter must be the exact SHA-256-pinned python-build-standalone tarball in build.sh. The AppImage cannot use the Debian 13 interpreter because that requires GLIBC_2.38.

On an isolated test desktop run `python3.13 packaging/fedora/smoke.py` for the installed package or `python3 packaging/fedora/smoke.py /absolute/path/to/GrabIt.AppImage` for the portable build. The check uses a temporary profile and forcibly stops its own launches. Keep WebEngine sandboxing enabled.

Before distribution, review dependency licenses, notices and source obligations, complete hardware testing and arrange package signing. The app checks the signed GitHub release manifest. Installation remains manual.
