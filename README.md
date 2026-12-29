<p align="center">
  <img src="assets/grabit.png" width="76" height="76" alt="">
</p>

<h1 align="center">GrabIt</h1>

<p align="center">
  A Windows and Linux download manager for files and media, with an optional Chrome and Edge extension.
</p>

<p align="center">
  <a href="https://github.com/Dineth2006/grabit/releases/latest"><strong>Download the latest release</strong></a>
  · <a href="#connect-a-browser">Connect your browser</a>
  · <a href="#troubleshooting">Troubleshooting</a>
  · <a href="#code-signing-policy">Code signing policy</a>
  · <a href="#development">Development</a>
</p>

GrabIt puts direct links, browser downloads, and supported media pages in one queue. Paste a batch of URLs, start them now or schedule them for later, and open any transfer to see its speed, remaining time, and progress by connection.

## Install on Linux

Choose one x86-64 package. Download it from the official release, quit GrabIt and open a terminal in the download folder. Review the package manager transaction before approving it.

| Desktop | Download | Install and launch |
| --- | --- | --- |
| Fedora 45 Workstation or KDE | [RPM](https://github.com/Dineth2006/grabit/releases/download/v1.4.4/grabit-1.4.4-1.fc45.x86_64.rpm) | Run `sudo dnf install ./grabit-1.4.4-1.fc45.x86_64.rpm`, then `grabit`. |
| Debian 13 | [DEB](https://github.com/Dineth2006/grabit/releases/download/v1.4.4/grabit_1.4.4-1_amd64.deb) | Run `sudo apt install ./grabit_1.4.4-1_amd64.deb`, then `grabit`. |
| Compatible Linux desktops, including Ubuntu 22.04 and 26.04 | [AppImage](https://github.com/Dineth2006/grabit/releases/download/v1.4.4/GrabIt-1.4.4-1-x86_64.AppImage) | Save in a permanent folder, run `chmod +x GrabIt-1.4.4-1-x86_64.AppImage`, then `./GrabIt-1.4.4-1-x86_64.AppImage`. |

Run the app as your normal user. The first-launch guide covers appearance, downloads, browsers and optional login startup. Reopen it in **Settings > General**. Choose **Settings > Browser integration > Open folder** to load the bundled extension. After replacing an AppImage, select its new extension folder and re-enable login startup if the path changed.

The Linux files have a signed update manifest but no individual package signatures. For a manual install, compare `sha256sum` for your download with the digest on the GitHub release page. The AppImage passed offline startup checks on Ubuntu 22.04 in a container and Ubuntu 26.04 under WSL. Fedora and Debian were tested in containers. Physical Fedora desktop testing is still outstanding.

## Install on Windows

| GrabIt v1.4.4                                                                                             | What to download                                                                                   |
| --------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------- |
| [Windows installer](https://github.com/Dineth2006/grabit/releases/download/v1.4.4/GrabIt-Setup-1.4.4.exe) | Includes the desktop app, its runtime, and the browser extension files. Start here on x64 Windows. |
| [Extension ZIP](https://github.com/Dineth2006/grabit/releases/download/v1.4.4/GrabIt-Extension-1.4.4.zip) | Optional separate copy for Chrome or Edge. Requires the desktop app.                               |

1. Run `GrabIt-Setup-1.4.4.exe` from the [official release](https://github.com/Dineth2006/grabit/releases/tag/v1.4.4). Setup installs for the current Windows user. No separate Python installation is needed.
2. Launch **GrabIt** and press **Ctrl+N**. Paste a direct HTTP or HTTPS file link and confirm the destination.
3. Select **Start download**. Open **Completed** when it finishes, then choose **Open file** or **Reveal**.

The default save folder is `%USERPROFILE%\Downloads\GrabIt`. Change it in **Settings → General**. The same panel offers Light, Dark, and System appearance modes.

> **Windows publisher warning**
>
> The v1.4.4 installer has no Windows publisher certificate, so Windows may show an unknown publisher warning. GrabIt separately verifies signed update information for in-app upgrades. See [Updates](#updates).

## Connect a browser

### Guided setup

Select any detected browsers on the **Browser integration** page in Setup. Leave everything unchecked to skip this step. Setup opens a guide in each selected browser so you can approve installation. It checks standard Windows locations for Chrome, Edge, Brave, Opera, Opera GX and Vivaldi.

For a new browser later, open **Settings → Browser integration → Rescan** and choose **Connect**. On Chromium 116 or later, open the extension popup and use **Reconnect** to refresh status. If the browser appears under the wrong name, choose it in the popup. Status reflects the last report per browser and expires after approximately 95 seconds. **Manage** opens extension details and **Repair** requests a reload when the popup and confirmation windows are closed. If the extension is missing or disabled, use the guide.

### Manual installation

The extension is optional. Setup copies its files to your PC. You enable it in each browser where you want to use it.

1. Start GrabIt. Choose **Manual installation** in Setup, use **Open folder** in Browser integration, or open `%LOCALAPPDATA%\Programs\GrabIt\extension` if you used the default install location.
2. Go to `chrome://extensions` in Chrome or `edge://extensions` in Edge. Other compatible browsers have an extensions manager in their menu.
3. Turn on **Developer mode**, select **Load unpacked**, and choose the folder containing `manifest.json`. If you downloaded the ZIP separately, extract it to a permanent folder first.
4. Pin GrabIt to the toolbar. Open the popup and look for the green **Connected** indicator. Refresh any tabs that were open before installation.

### Choose which downloads go to GrabIt

- **One link at a time.** Click a recognized file link to display the floating prompt. Choose **GrabIt** to send it to the app or **Open** to open it in a new tab. Press **Esc** to dismiss the prompt.
- **From the toolbar.** Edit the current tab’s URL or paste another link, choose a media quality if needed, and select **Start download**. The popup also shows recent transfer progress.

**Ask before downloading** is on by default. The extension uses the browser’s downloads permission to pause eligible new HTTP and HTTPS transfers. Check the source and file name in the confirmation window.

- **Download with GrabIt** sends this file to the desktop queue once. The browser copy is cancelled after GrabIt accepts the request.
- **Use browser** resumes the browser transfer without adding it to GrabIt.
- **Cancel** stops the transfer. Closing the window leaves the file paused in your browser’s downloads list.

Switch off **Ask before downloading** for manual links only. Older automatic routing preferences are ignored. The browser can start receiving data before it reports a new transfer. Fast downloads may finish first. Private downloads and downloads flagged by the browser stay under browser control.

After upgrading, reload the unpacked extension in Chrome or Edge and refresh open tabs. Update both components together. The desktop app rejects automatic requests from older extensions.

## Manage downloads

| View                 | What you can do                                                                                                              |
| -------------------- | ---------------------------------------------------------------------------------------------------------------------------- |
| **Downloads**        | Filter active and paused jobs, search by name or URL, pause or resume file downloads, and retry failures.                    |
| **Transfer details** | Click a row to inspect the last minute of speed samples, connection information, destination, and progress for each segment. |
| **Scheduled**        | Review upcoming jobs, start one early, or remove it from the queue.                                                          |
| **Completed**        | Sort and filter history, preview supported images and PDFs, and open files or reveal their folders.                          |
| **All files**        | Browse files in the current download folder and its subfolders, including files outside GrabIt history.                      |

**Clearing completed history keeps your files.** Deleting a file from **All files** removes it from disk after confirmation. **Size verified** means the file’s current size matches the recorded byte count. It does not check the file contents.

### Playlists, batches and scheduling

Paste a supported playlist link into **Single URL** and start or schedule it to review the entries. All available items start checked. Clear individual checkboxes or use **Deselect all**, then **Select all** to restore the full list. Only confirmed items enter the queue. Radio mixes are limited to the first 100 entries.

Choose MP3 for audio or a video quality for the selected media. GrabIt embeds available thumbnails in MP3 and compatible video files such as MP4 and MKV. Artwork display depends on your player.

Press **Ctrl+N**, select **Batch URLs**, and paste one link per line. Choose a destination, thread count, and speed limit. Select **Add to queue**, choose the next available slot, a delay, or a specific date and time, then review and confirm the selected items. You can mix playlists and direct links in one batch.

GrabIt must be running when a scheduled download starts. If the PC is off or GrabIt has quit, overdue jobs start the next time GrabIt runs. **Settings → Scheduler** sets the default delay. Under **When finished**, choose to do nothing, show completed downloads, or open the folder.

### Background operation and shortcuts

- **Settings → General → Start with Windows** starts GrabIt in the background at sign-in. Launching GrabIt again opens the window for that profile.
- **Settings → General → Window controls** lets you choose Windows buttons or macOS traffic lights on either side. Switch directly from Settings to any sidebar view.
- **Close to system tray** keeps GrabIt running when you close its window. Opening GrabIt manually always shows the window. Use **Quit GrabIt** from the tray to exit.
- **Settings → Notifications** controls completion alerts.

| Shortcut   | Action                                             |
| ---------- | -------------------------------------------------- |
| **Ctrl+N** | Open the New download popup                        |
| **Ctrl+F** | Focus search in the current list                   |
| **Esc**    | Dismiss a popup or menu, or leave transfer details |

## How transfers work

GrabIt selects a download engine using the link’s host. Both engines share the queue. The defaults are **5 simultaneous jobs**, **up to 16 threads per file**, and **no speed limit**. Adjust them in **Settings → Connection**. A speed limit applies to each download individually.

### Direct files

For a file with a known size and server support for HTTP byte ranges, GrabIt splits the file into segments and writes each segment to its position in a temporary `.part` file. The engine uses fewer threads for small files and caps concurrent HTTP segment requests at 64 across the queue. If the server omits range support from its headers, GrabIt probes a one-byte range. Servers without range support use a single stream. The download list shows active connections and the number of segments. Completed files show peak connections. The dashboard counts direct file transfers separately from media. Supported fragmented media downloads can fetch multiple fragments at once and show fragment progress. Speed-limited media uses one worker.

GrabIt saves segment positions so it can reuse partial data after a pause or restart. It checks the server’s reported length and a strong ETag or Last-Modified value before resuming. If it cannot establish that the file is unchanged, it starts over. Enable **Resume interrupted downloads on launch** in General settings to restart interrupted jobs automatically.

After a successful transfer, GrabIt renames the partial file. If the target filename already exists, it adds a number such as `report (1).pdf`.

### Media pages

For recognized media hosts, GrabIt passes the page URL to [yt-dlp](https://github.com/yt-dlp/yt-dlp). The desktop popup offers quality choices and audio-only extraction. GrabIt includes [Node.js](assets/Node-LICENSE.txt) and yt-dlp’s matching JavaScript components for YouTube. The installed app uses its own runtime, so you don’t need to install Node.js or change your Windows PATH. FFmpeg handles merging and conversion. Available formats depend on the source.

Media jobs support cancellation. The HTTP engine’s pause, resume, and segment controls apply to direct files. Browser-only sessions, expired links, or restricted media can prevent a download. Use GrabIt only for content you have permission to download.

GrabIt checks URLs against yt-dlp’s site extractors and recognizes HLS (`.m3u8`) and DASH (`.mpd`) links. When a single URL returns an HTML page, choose **Find media** in the desktop download dialog to look for embedded audio or video, or leave **Save HTML** selected to save the page itself. Direct file links still use the HTTP engine. DRM-protected streams are unsupported.

**Instagram Reels in v1.3.0**. Try the post link first. If Instagram returns no media, open that exact post in Chrome or Edge, sign in if needed, play the Reel and select **Start download** in the GrabIt toolbar popup. Reload the extension and refresh the tab after upgrading. The extension looks for a matching video URL on the page and sends it to the local app without reading browser cookies. Like other download links, this URL may be temporary and is stored in local history. If it expires, start again from the post. Some posts expose no usable video even when playback works.

## Updates

**Linux.** Packaged Linux builds offer stable updates in the same format. Select **Download and verify** to save a checked package under `$XDG_DATA_HOME/grabit/updates` (normally `~/.local/share/grabit/updates`). Quit GrabIt before installing with DNF or APT. For AppImage, move the verified file to a permanent location, make it executable and reselect the extension folder if its path changed. The app never requests root access.

The packaged desktop app checks [GitHub Releases](https://github.com/Dineth2006/grabit/releases) at startup and every 12 hours while running. **Settings → About GrabIt** lets you check manually or disable automatic checks.

1. GrabIt fetches `update.json` and verifies its Ed25519 signature with the public key bundled in the app.
2. If a newer stable version exists, choose **Later**, **Download and install** on Windows or **Download and verify** on Linux. GrabIt waits for approval before downloading the installer.
3. After approval, GrabIt checks the installer’s size and SHA-256 digest against the signed release information. Pause active transfers or let them finish before installing.

The background-only service does not display update prompts. Open the desktop window to check for updates. Upgrading from 1.2.x requires one manual **Reload** on the extensions page and a refresh of your open tabs. From 1.3.0, an extension loaded directly from the installed extension folder tries to reload when idle after a matching desktop update. Check the reported version in Settings and reload manually if necessary. If you installed from a separate ZIP, replace that copy with the new extracted files first.

## Privacy and local data

GrabIt stores its profile under `%USERPROFILE%\AppData\Roaming\GrabIt` by default.

| File             | Contents                                                             |
| ---------------- | -------------------------------------------------------------------- |
| `settings.json`  | Appearance, destination, limits, and other preferences               |
| `downloads.json` | Transfer history, URLs, paths, scheduling data, and resume positions |
| `api_port.txt`   | The local API port while GrabIt is running                           |

The extension runs on HTTP and HTTPS pages to recognize links. It stores the theme in browser-local storage. When you request a download, it can send the URL, filename, and referring page to the desktop app. GrabIt contacts the download source to inspect or retrieve the file. Update checks contact GitHub.

**Keep your profile private.** Download links and referring URLs may contain access tokens. Remove sensitive URLs and personal paths before sharing logs, screenshots, or bug reports.

## Troubleshooting

| Problem                                  | What to check                                                                                                                         |
| ---------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| The extension says **App offline**       | Start GrabIt, reopen the popup, and check that `api_port.txt` exists. The [health check](#local-http-api) below tests the connection. |
| YouTube reports WinError 448 | In **Settings → About GrabIt**, check for updates, install v1.3.0 or later, then retry the download. Leave Windows folder permissions unchanged. |
| A download uses one thread               | The file may be small, its size unknown, or the server may not support ranges. Check **Transfer details**.                            |
| A paused file starts over                | The server may have changed the file or omitted the information needed to resume safely.                                              |
| A link expires or returns HTTP 403       | Get a fresh link from the source. If it requires a signed-in browser session, use the browser’s own download option.                  |
| A scheduled download did not start       | Check the scheduled time, available slots, and whether the app or background service is running.                                      |
| The extension still shows an old version | Verify the folder loaded by the browser, click **Reload** on the extensions page, and refresh the website.                            |

To uninstall, remove the unpacked extension from each browser, turn off **Start with Windows**, quit GrabIt, and uninstall it through Windows **Installed apps**. Check the profile folder separately if you want to remove saved history and preferences.

## Development

The desktop shell uses Python, PySide6, Qt WebEngine, and a local HTML/CSS/JavaScript interface. Qt WebChannel connects the desktop interface to Python. The Manifest V3 browser extension communicates with the same download manager through a loopback HTTP API.

### Run from source

Use PowerShell on Windows with Git and Python 3.14 x64, the version used by the release workflow.

```powershell
git clone https://github.com/Dineth2006/grabit.git
cd grabit
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m app.main
```

You can also run [start-grabit.bat](start-grabit.bat). It creates the virtual environment and installs dependencies on first launch. To test the extension from source, load the [extension](extension/) directory unpacked.

For an isolated development profile, set the following variables before launching. This example runs the background service without a window.

```powershell
$env:GRABIT_DATA = Join-Path $env:TEMP 'GrabIt-dev-profile'
$env:GRABIT_DEST = Join-Path $env:TEMP 'GrabIt-dev-downloads'
.\.venv\Scripts\python.exe -m app.main --service
```

### Local HTTP API

GrabIt binds to the first available port from `127.0.0.1:8787` through `127.0.0.1:8796`. Run this PowerShell check while GrabIt is open.

```powershell
$dataDir = if ($env:GRABIT_DATA) { $env:GRABIT_DATA } else {
    Join-Path $env:USERPROFILE 'AppData\Roaming\GrabIt'
}
$port = (Get-Content -Raw (Join-Path $dataDir 'api_port.txt')).Trim()
$base = "http://127.0.0.1:$port"
Invoke-RestMethod "$base/api/health"
(Invoke-RestMethod "$base/api/list").downloads |
    Select-Object id, filename, state, progress
```

POST requests accept JSON. Since v1.2.4, `/api/add` and `/api/resume` require `"intent": "manual"` in the body. This rejects legacy automatic requests. It does not authenticate a local client. The `id` returned by `/api/add` identifies the job for subsequent actions.

| Method | Endpoint                     | Purpose or input                                                                                  |
| ------ | ---------------------------- | ------------------------------------------------------------------------------------------------- |
| GET    | `/`, `/api/health`           | Application identity and version, or a health check                                               |
| POST   | `/api/browser`               | Extension-origin status report. Returns desktop version, prompt preference and any pending action |
| GET    | `/api/list`                  | Jobs, progress, theme, version, and default thread count                                          |
| GET    | `/api/probe`                 | Inspect a URL using the `url` and optional `referer` query parameters                             |
| POST   | `/api/add`                   | Required `url` and `intent`. Optional `kind` (`file` or `media`), `filename`, `dest`, `quality`, and `referer` |
| POST   | `/api/pause`, `/api/resume`  | Pause or resume an HTTP job by `id`. Resume requires `intent`                                                               |
| POST   | `/api/cancel`, `/api/remove` | Cancel a job or remove its record by `id`                                                         |

The API limits additions to 20 per 60 seconds. It rejects requests with a non-extension `Origin` header. Except for `/api/browser`, it accepts requests without an origin and does not require an API token, so other local programs can access it. Keep the API on loopback.

### Test and build

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
```

Tests use temporary directories, a loopback HTTP server, and an offscreen Qt window. They cover segmented transfers, restart recovery, scheduling, the desktop workflow, and update verification.

For a desktop-only build, run [build.bat](build.bat). Keep `dist\GrabIt\GrabIt.exe` together with its `_internal` directory.

For a full Windows package, install Node.js and Inno Setup 6.7 or later, then run the following from the repository root.

```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller
.\tools\build.ps1
```

See the [store submission guide](docs/store-submission.md) and [privacy policy](docs/privacy.md) for the optional store packages and disabled-by-default submission jobs.

The build checks JavaScript syntax, runs tests, and creates the installer and extension ZIP in `output\<version>\`. On the authorized signing PC, `.\tools\signing.ps1 Sign` creates the signed `update.json` for those exact files. Keep private signing material out of the repository.

### Publish a release

The [release workflow](.github/workflows/release.yml) builds Windows and Linux on version tags, pushes to `feature/linux-support` and manual runs. Only a pushed release tag can publish. A regular push to `master` does not publish an update.

1. Set the same new version in [app/version.py](app/version.py) and [extension/manifest.json](extension/manifest.json). Set the Debian revision in [build.sh](packaging/debian/build.sh). For stable releases clear `PREVIEW` to an empty string and set the [RPM spec](packaging/fedora/grabit.spec) Version to the same number without a preview suffix. Keep package revision 1 for each new version.
2. Test and commit the reviewed changes. An administrator can then publish a new tag. For example, for version `1.3.0` run the commands below from the intended release commit.

   ```powershell
   git push origin master
   git tag -a v1.3.0 -m "GrabIt 1.3.0"
   git push origin v1.3.0
   ```

3. Follow the [Actions run](https://github.com/Dineth2006/grabit/actions/workflows/release.yml). The Windows job builds and tests both packages. The publish job uses the `release` environment’s `GRABIT_SIGNING_KEY` to sign the manifest and publishes the installer, extension, RPM, DEB, AppImage and signed manifest.
4. Verify the assets on [GitHub Releases](https://github.com/Dineth2006/grabit/releases). Browser store submissions are separate. Ship corrections under a new version so existing installations can detect them.

### Project map

| Path                                                                     | Responsibility                                             |
| ------------------------------------------------------------------------ | ---------------------------------------------------------- |
| [app/main.py](app/main.py), [app/gui.py](app/gui.py), [app/ui/](app/ui/) | Startup, tray, desktop window, and interface               |
| [app/engine.py](app/engine.py), [app/ytdlp.py](app/ytdlp.py)             | Job queue, HTTP segments, persistence, and media transfers |
| [app/api_server.py](app/api_server.py), [extension/](extension/)         | Local HTTP API and browser integration                     |
| [app/settings.py](app/settings.py), [app/updater.py](app/updater.py)     | Preferences, startup settings, and signed update checks    |
| [tests/](tests/), [tools/](tools/), [installer.iss](installer.iss)       | Test suite, packaging, signing, and Windows setup          |

## Support and credits

[Open an issue](https://github.com/Dineth2006/grabit/issues) with your GrabIt version, Windows version, browser if relevant, steps to reproduce, and what you expected to happen. Use a public example link when possible.

GrabIt uses [PySide6](https://www.qt.io/qt-for-python), [Requests](https://requests.readthedocs.io/), [yt-dlp](https://github.com/yt-dlp/yt-dlp), [FFmpeg](https://ffmpeg.org/), [cryptography](https://cryptography.io/), and [Inter](extension/OFL.txt). Each dependency has its own license. See [third-party notices](THIRD_PARTY_NOTICES.md).

## License

Copyright 2026 R.H.B.Dineth Indusara. GrabIt's original desktop, extension and build code is free software under the [GNU General Public License, version 3 only](LICENSE) (GPL-3.0-only), without warranty. Bundled components retain their own licenses. For source matching a release, open its tag on the [releases page](https://github.com/Dineth2006/grabit/releases) and download the source archive.

## Code signing policy

Windows signing through SignPath is planned for a future release. The current public Windows release is unsigned. See the [code signing policy](docs/CODE_SIGNING.md) for roles, privacy and verification details.
