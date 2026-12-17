# GrabIt Design Tokens (v1.0 — measured from C:\dev\grabit-design, 2026-12-17)

Source of truth for the 1:1 UI rebuild. Values measured from the 10 mockup PNGs
(5 screens × dark/light, 1240×860). When mockup and code disagree, the mockup wins.

## 1. Palette

### Dark (window #15171c)
| token | hex | use |
|---|---|---|
| bg-window | #15171c | window bg, title bar |
| bg-sidebar | #191c23 | sidebar panel |
| bg-card | #20232b | stat cards, connection card, modal |
| bg-row | #1b1d24 | table rows, thread tiles, inputs |
| bg-row-hover | #22252e | row hover |
| bg-active | #2b3152 | selected row / active nav (indigo tint) |
| bg-inset | #14161b | chart fill base, darkest insets |
| border-subtle | #262a35 | card borders (1px, everywhere) |
| border-strong | #333848 | focus rings base, buttons outline |
| text-1 | #f5f6f8 | primary text, big numbers |
| text-2 | #a8abb3 | secondary (subtitles, labels) |
| text-3 | #6b6f7a | tertiary (hints, axes, counts) |
| accent | #6366f1 | indigo: logo, primary buttons, active items, progress, links |
| accent-hover | #7c7ff5 | button hover |
| accent-tint | #2b3152 | indigo-tinted fills (pills, active nav) |
| accent-text | #a5a8ff | indigo text on tint (pills, values like 72%) |
| green | #34d399 | success text, checks, complete tiles |
| green-tint | #203a33 | success pill/banner bg (banner uses this) |
| amber | #fbbf24 | paused text/progress |
| amber-tint | #3a2f16 | paused pill bg |
| red | #f87171 | error text |
| red-tint | #3b1e22 | error pill bg |

### Light (window #ffffff)
| token | hex |
|---|---|
| bg-window | #ffffff |
| bg-sidebar | #f5f6f8 |
| bg-card | #ffffff |
| bg-row | #f7f8fa |
| bg-row-hover | #f0f1f4 |
| bg-active | #edf0ff |
| border-subtle | #e5e7ec |
| border-strong | #d4d7e0 |
| text-1 | #16181d |
| text-2 | #5c6068 |
| text-3 | #9a9ea8 |
| accent / green / amber / red | same as dark |
| green-tint | #eaf6f0 |
| accent-tint | #edf0ff |

Theme modes: Light / Dark / System (Settings → Appearance; System follows OS).
Both themes must always work — every widget is themed via QSS tokens, never hardcoded.

## 2. Typography — Inter (bundle OFL Inter with app; fallback Segoe UI)

| level | size/weight | use |
|---|---|---|
| page-title | 28 / 700 | "Downloads", "Settings", "Completed" |
| page-sub | 13 / 400 text-2 | "Everything you need. Arriving faster." |
| section | 15 / 600 | "Appearance", "Performance", "Transfer speed", "Thread activity", "Connection", "Save to", "Download location" |
| stat-value | 30 / 700 text-1 | "48.6", "3 / 5", "4.25 GB", "72%" (progress = accent) |
| stat-label | 11 / 600 uppercase ls+0.5 text-3 | "DOWNLOAD SPEED", "FILE NAME", "RECENT DOWNLOADS" |
| body | 13 / 500 | row titles, setting labels, file names |
| body-sub | 12 / 400 text-2 | "releases.ubuntu.com · 4.25 GB of 5.90 GB" |
| small | 11 / 400 text-3 | "⌘ N", "Esc to cancel", axis labels, "of 5.90 GB" |
| nav | 13 / 500 | sidebar items; active = accent text + accent-tint bg |
| count | 11 / 500 text-3 | sidebar right counts (3, 28, 2, 35) |

## 3. Metrics (1240×860 canvas)

| item | value |
|---|---|
| window | 1240×860, title bar native (no mac dots on Windows) |
| sidebar | x 0–200 (200px), full height minus status bar |
| status bar | h 26, top border, bg-window: "● Connected" (green dot) left · "16 threads per file · No speed limit" · right "↓ 48.6 MB/s   GrabIt 1.4.0" |
| content | x 228–1212 (28px gutters both sides) |
| radius | cards 12 · rows 10 · buttons/inputs 8 · pills 6 · nav items 8 |
| spacing scale | 4 / 8 / 12 / 16 / 24 |
| card padding | 16 (stat cards), 20 (big panels) |
| row height | 80 (downloads table), 64 (completed list) |
| sidebar nav item | h 32, gap 4, icon 16 |
| stat cards | 3 across, h 96, gap 16 |
| filter tabs | h 36 segmented, gap 0 (one bordered group) |
| modal (new download) | 620 wide, radius 14, bg-card, 1px border-strong, top 125 |
| thread tiles | 8 cols × 2 rows, gap 12, tile h 52, radius 8 |
| progress bar | h 4, radius 2, track bg-row-hover, fill accent/amber/red |

## 4. Components (exact shapes)

- **Primary button** (indigo): h 34, radius 8, accent bg, white 13/600, icon 14 left.
  Ghost button: bg-row, 1px border-subtle, text-1. Both: hover brightens 6%.
- **Status pill**: h 22, radius 6, tint bg, 11/500 tint-text:
  Downloading=accent-tint/accent-text · Paused=amber-tint/amber · Link expired=red-tint/red · Complete=green-tint/green.
- **Icon square** (file type): 36×36 radius 8, bg = 12% tint of type color, glyph 16:
  iso/exe=indigo, video=amber, zip=indigo, audio=green, pdf=red, doc=blue, image=purple.
- **Segmented tabs**: container bg-row radius 8 p 2; active segment bg-card radius 6 text-1; inactive text-2; count suffix text-3.
- **Search box**: h 34, radius 8, bg-row, border-subtle, magnifier 14 text-3, placeholder text-3, "⌘F" right hint.
- **Dropdown**: h 34, radius 8, bg-row, border-subtle, value left 13, chevron 12 text-3.
- **Toggle**: w 36 h 20 radius 10; off bg-row-hover text-3 knob; on accent bg white knob.
- **Sparkline** (stat card): 20 bars, w 3 gap 3, h up to 28, accent @ 70% opacity, bars = speed history.
- **Speed chart** (transfer details): h ~150, y gridlines 0/10/20/30 (adaptive), gridline 1px border-subtle,
  axis labels 10px text-3; line 2px accent + vertical gradient fill accent 25%→0; x labels "60s ago / 30s / Now";
  title row: "Transfer speed" 15/600 left, current "24.8 MB/s" accent 13 right. MUST be live (engine speed ring-buffer, 60 s window, 1 s ticks).
- **Thread tile**: bg-row radius 8 p 10; "01" text-3 11 left, "100%" right (green=complete / accent=downloading);
  bottom mini bar h 3 (green full / accent partial). Legend: ● Downloading (accent) ● Complete (green).
- **Green banner** (completed): h 70, radius 12, bg green-tint, 1px border green 25%; circle-check 28 left;
  "28 files, ready to go" 15/600; sub 12 text-2; right "100% complete" green 12/600.
- **Theme cards** (settings): w ~240 h ~110, radius 10, bg-row; mini preview = 4 stacked rounded bars (accent + grey)
  on light/dark/duo mock; selected = 1px accent border + accent check-circle bottom-right; label below-left 13/500.
- **Setting row**: label 13/600 text-1 + sub 12 text-2 below; control right-aligned; row min-h 56; divider border-subtle 1px after groups.
- **Breadcrumbs**: "← All downloads  /  Transfer details" 13 text-2, hover text-1, 16px gap.
- **Modal dim**: bg-window @ 60% black over whole window; modal centered.

## 5. Screen inventories (EVERY element that must exist)

### Downloads
Header "Downloads" + sub; top-right: [⏸ Pause all] [↓ + New download]. 3 stat cards:
Download speed (big value + "MB/s" + "↑ 12.4% this session" green + sparkline) · Active downloads ("3 / 5" + "2 slots available") ·
Connections ("48 / 64" + "16 threads per download"). Filter tabs: All downloads(n) / Active(n) / Paused(n) + search right.
Table header: FILE NAME | SPEED | TIME LEFT | STATUS. Rows (card per row): icon square, title, "host · done of total",
speed right, time-left right, status pill, pause/play + ⋯ actions, progress bar + % right.
Selected row = bg-active. Footer: "5 downloads · 3 active, 1 paused, 1 needs attention" + "When finished: Do nothing ⌄".

### Transfer details (opens on row click / ⋯ → details)
Breadcrumbs. Header: icon square 44 + title 20/600 + "host · Added today at 10:42 AM"; right [⏸ Pause download] [×].
Stat strip card (4 stats, dividers): Downloaded "4.25 GB"/"of 5.90 GB" · Download speed "24.8 MB/s"/"No speed limit" ·
Time remaining "1m 08s"/"Resumable download" · Progress "72%" accent/"12 threads downloading".
Transfer speed card (LIVE chart, 60s). Connection card: Protocol "HTTPS / HTTP 2", Server host, Range requests "Supported" green,
Resume support "Available" green, Max. threads "16 connections". Thread activity: "16 segments · Downloading in parallel" +
legend + 16 tiles LIVE (per-segment progress from engine). Save to bar: folder icon + "Save to" + full path + "Show in Finder" (indigo link).

### New download (modal, 620px)
"New download" + ×; "Paste a link. GrabIt takes care of the rest."
Tabs: Single URL / Batch URLs. "Download URL" label + input (focus = accent border).
Preflight card: icon square + filename + "2.80 GB · ZIP archive · Resume supported" + green ✓ (LIVE via /api/probe:
size, type, Range/resume support; "This server supports multi-threaded downloads." green line).
"Save to" + path row + [Browse...]. Two dropdowns: "Parallel threads" (16 threads (recommended) / 8 / 4 / 1) ·
"Speed limit" (Unlimited / 1 / 5 / 10 / 25 / 50 MB/s). Footer: "Esc to cancel" · [🕐 Add to queue] ghost · [↓ Start download] primary.
Esc closes. Batch tab: multiline textarea + same footer.

### Completed
Header "Completed" + "All done. All in one place." + [📁 Open downloads folder] ghost top-right.
Green banner (see components). Filter chips: All files (active) / Archives / Video / Documents / Other + search right.
Left: "RECENT DOWNLOADS" + "Date added ⌄" sort; rows (64h): icon square, title, "size · relative date", green ✓, ⋯;
selected = bg-active. Right detail panel (card): preview block (PDF cover mock for pdfs / generic icon tile), filename 15/600 +
type sub; rows: File size / Downloaded / Saved in / Integrity check ("Verified" green — REAL hash check on demand);
[Open file] primary + [📁 Reveal] ghost. Footer: "Showing 6 most recent of 28 files" + "Clearing history won't delete your files." |
"Clear completed history" text-button. History persists across restarts (JSON in data dir).

### Settings (section list left: General/Downloads/Connection/Scheduler/Notifications/Advanced/About GrabIt)
- **General**: Appearance (Light/Dark/System theme cards) · Download location (path row + [Change...]) ·
  Performance: Threads per download ("16 threads") · Simultaneous downloads ("5 downloads") · Download speed limit ("Unlimited") ·
  toggle "Resume interrupted downloads on launch" (on). Bottom bar: "✓ All changes saved" green · "Restore defaults" right.
- **Downloads**: "When finished" dropdown (Do nothing / Open file / Open folder / Play video / Notify),
  "Show notifications when a download finishes" toggle, "Confirm before deleting downloads" toggle,
  "Move deleted files to trash" toggle, "Keep .part files" toggle.
- **Connection**: "Max connections per file" (16 threads dropdown), "Use HTTP/2 when available" toggle,
  "Verify server certificates" toggle (on), "Proxy" input + (None/System/Manual dropdown).
- **Scheduler**: "Scheduled downloads" list (mock rows: name, schedule, [pause]/[⋯]) + [Add scheduled download] primary;
  "Wake computer to run scheduled downloads" toggle; "Time zone" dropdown.
- **Notifications**: "Download finished" toggle (on), "Download failed" toggle (on), "Sound" dropdown (Default/None),
  "Play sound" toggle, [Test notification] ghost.
- **Advanced**: "Resume support policy" dropdown (Auto/Always ask), "Hash check on completion" dropdown (Never/ZIP/All),
  "Data directory" path row + [Open...], "Export settings" / "Import settings" ghost buttons.
- **About GrabIt**: logo 48 + "GrabIt" 18/700 + "Free & open-source download manager"; rows: Version "1.4.0",
  Engine "Segmented HTTP + yt-dlp", FFmpeg "bundled 7.1"; [Check for updates] primary + "You're up to date" sub;
  links: GitHub repository · License (MIT) · Report an issue.

### Status bar (all screens)
"● Connected" (green dot = API/service alive) · "16 threads per file · No speed limit" (live from settings) ·
right: "↓ 48.6 MB/s" (LIVE total speed) + "GrabIt 1.4.0".

## 6. Live-data requirements (graphs & widgets must FUNCTION)
- Sparkline bars ← engine speed history ring-buffer (per app, 1 s ticks, last 20).
- Transfer speed chart ← per-job speed history (60 s window), auto-scaling y-axis.
- Thread tiles ← per-segment done/total from engine (16 segs), live 1 s refresh.
- Stat cards ← totals across jobs; "48 / 64" = active segments / (simultaneous × threads).
- Status bar speed = Σ job speeds. "Connected" = service/API reachable.
- Preflight card ← /api/probe (HEAD: size, Range, content-type → "ZIP archive · Resume supported").
- Integrity check (Completed) ← real hash (sha256) computed on demand for files ≤ 2 GB, "Verified" green.
- "↑ 12.4% this session" ← session speed trend (start-vs-now), real.
