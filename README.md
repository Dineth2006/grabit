# GrabIt

A free, open-source IDM-style download manager for Windows. Native app
(PySide6) + browser extension. Multi-threaded HTTP downloads, resume, and
video-site downloads via yt-dlp.

## What it does

- **Multi-threaded file downloads** — any `.zip`, `.exe`, `.mp4`, `.pdf`,
  `.iso`, etc. from any website, fetched with up to **16 parallel
  connections** (segmented Range requests) for big files, with resume.
- **Video-site downloads** — YouTube, Instagram, TikTok, and other
  hosts via yt-dlp, with quality selection (Best / 1080p / 720p / 480p /
  360p / Audio).
- **AI auto-matching** — the client inspects each URL and picks the right
  engine automatically: media hosts → yt-dlp, plain file URLs → the
  multi-threaded HTTP engine. You just hand it a link.
- **Floating download button (like IDM)** — click a file link on any page
  and a pill appears: **⬇ GrabIt** sends it to the app, **Open** opens it
  in a new tab.
- **Catch-all routing** — once you grab a file from a site (or toggle it
  in the popup), every normal browser download from that site is
  intercepted and routed through GrabIt's multi-threaded engine instead of
  Chrome/Edge's own downloader.
- **Service mode** — run headless (`--service`) so the browser extension
  works even when the window is closed. "Start with Windows" setting
  registers it to auto-launch in the background.
- **Appearance** — choose Light, Dark or System under Settings → General.
- **Transfers** — use Ctrl+N for a link or batch. Add to queue lets you
  pick the next slot, a delay or a start time. Click a row for live speed,
  connection details and progress for each segment. Ctrl+F focuses search.
- **History** — Completed lists finished jobs and previews PDFs and images.
  Size verified means the local file length matches the recorded transfer
  length. Clear completed history leaves files on disk. All files scans
  the current download folder, including files outside GrabIt history.

Settings and transfer history (including URLs and destination paths) are
stored locally in the GrabIt profile. Set `GRABIT_DATA` to change the profile.
A scheduled job runs while the app or background service is running.
Overdue scheduled jobs start on the next launch. Automatic HTTP resume
requires byte ranges and a matching strong ETag or Last-Modified value.
If the server cannot confirm the file identity, the transfer starts over.

## Run the app

Double-click **start-grabit.bat** (creates a venv on first run), or:

```
cd C:\dev\grabit
.venv\Scripts\python.exe -m app.main
```

Downloads go to `Downloads\GrabIt` (override with `GRABIT_DEST`).
The app starts a local API on `127.0.0.1:8787` (next free port 8787–8796
if taken; the port is also written to `%APPDATA%\GrabIt\api_port.txt`).

### Service mode (background, no window)

```
.venv\Scripts\python.exe -m app.main --service
```

Enable **Settings → Advanced → Start with Windows** to launch the service
at login. Launching GrabIt again opens the window for that profile.

## Load the extension (Chrome / Edge)

1. Open `chrome://extensions` (or `edge://extensions`)
2. Enable **Developer mode** (top right)
3. **Load unpacked** → select the `C:\dev\grabit\extension` folder
4. The GrabIt icon appears in the toolbar.

### The floating download button (like IDM)

While the app is running, on any page:

- Click a link that points at a file (`.zip`, `.exe`, `.mp4`, `.pdf`, …) or
  a link with a `download` attribute → a pill appears where you clicked:
  **⬇ GrabIt** sends it to the app, **Open** opens it in a new tab.
- Click a playing video on a supported site (YouTube, TikTok, …) → same
  pill, handed to the app as a media download.
- Esc or clicking elsewhere dismisses the pill.

### Catch-all routing (route browser downloads through GrabIt)

- The first time you grab a file from a site, that site is added to an
  auto-route list — future downloads from it are intercepted automatically.
- In the toolbar popup: toggle **"Route all downloads"** (every site) or
  click **"Route this site's downloads"** for the current tab's host.
- Interception works by cancelling the browser download the moment it
  starts and re-issuing the same URL (with its referer) to GrabIt's
  multi-threaded engine. If GrabIt isn't running, the browser download is
  left alone.

### Toolbar popup

Click the extension icon: paste any URL, pick a quality
(Best / 1080p / 720p / 480p / 360p / Audio), **Start download**. The popup also lists
active jobs; the icon shows a live count badge.

## HTTP API (localhost only)

| Method | Path         | Body                                            |
|--------|--------------|-------------------------------------------------|
| GET    | `/api/health`| —                                               |
| GET    | `/api/list`  | —                                               |
| POST   | `/api/add`   | `{url, kind?: "file"\|"media", quality?, filename?, referer?}` |
| POST   | `/api/pause` | `{id}`                                          |
| POST   | `/api/resume`| `{id}`                                          |
| POST   | `/api/cancel`| `{id}`                                          |

`kind` is auto-detected (media hosts → yt-dlp, otherwise HTTP engine).
`referer` is sent by the extension so hotlink-protected file URLs
(e.g. Pixabay) resolve correctly.

## Security model

- The API binds **127.0.0.1 only** — devices on your WiFi/LAN can never
  reach it (loopback traffic never leaves the machine).
- Any request carrying a **non-extension Origin** (i.e. any website the
  user visits) gets `403 forbidden origin` on every endpoint, and CORS
  headers are echoed only for `chrome-extension://` origins. This stops a
  malicious web page from using the visitor's browser to hit the API.
- `POST /api/add` is rate-limited to **20 adds per 60 s** (429 beyond
  that), which blunts local-process spam.
- Residual risk: a local *non-browser* client (curl, a script, malware
  already on the PC) has no Origin header and is still accepted. If that
  matters later, the fix is native messaging (no open port at all) — see
  the planned-updates note in the project skill.

## Build the standalone .exe

```
build.bat
```

Produces `dist\GrabIt\GrabIt.exe` (one-dir build, with the PySide6 and Qt WebEngine
runtime bundled). Test with `dist\GrabIt\GrabIt.exe` (GUI) or
`dist\GrabIt\GrabIt.exe --service` (headless).

## Build and publish a release

See [RELEASING.md](RELEASING.md) for local packaging, signing, and GitHub setup.
Run the following in PowerShell after installing the build dependencies.

```powershell
.\tools\build.ps1
.\tools\signing.ps1 Sign
```

The Windows installer, extension ZIP and signed update manifest go in
`output\<version>\`. Setup installs GrabIt for the current Windows user.
For manual extension installation, follow [the browser setup guide](extension/SETUP.txt).

In **Settings → About GrabIt**, you can turn off automatic release checks
or check manually. GrabIt requests approval before downloading an update.

## Test

Run `.venv\Scripts\python.exe -B -m unittest discover -s tests -v` from the
project root. The tests use temporary directories, an offscreen Qt window
and a local HTTP server.

## Layout

```
app/engine.py      multi-segment HTTP download engine (resume, 16-way)
app/ytdlp.py       yt-dlp media downloads, per-job dirs, unique names
app/api_server.py  localhost HTTP API (stdlib, threaded), auto-matching
app/gui.py         PySide6 window and private Qt WebChannel bridge
app/ui/            bundled desktop UI, themes and popup dialogs
app/main.py        entry point (python -m app.main, --service flag)
app/settings.py    settings.json + Windows autostart ("service") helpers
entry.py           PyInstaller entry point
build.bat          builds dist\GrabIt\GrabIt.exe
installer.iss      Inno Setup script -> versioned output directory
extension/         MV3 Chrome/Edge extension (floating button + popup)
```
