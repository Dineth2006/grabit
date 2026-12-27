"use strict";
const $ = (selector) => document.querySelector(selector);
const main = $("main"),
  popup = $("#popup"),
  settings = $("#settings"),
  menu = $("#menu");
const paths = {
  downloads: "M9 2v9m-4-4 4 4 4-4M3 11v5h12v-5",
  completed: "m4 9 3 3 7-7",
  scheduled: "M9 5v4l3 2M9 1.5a7.5 7.5 0 1 0 .01 0",
  files: "M2.5 4h5l1.6 1.5H16V15H2.5Z",
  plus: "M9 3v12M3 9h12",
  settings:
    "M7 2h4l.6 2 2-.1 2.1 3-1 2 1 2-2 3-2-.1L11 16H7l-.7-2.2-2 .1-2-3L3 9l-.8-2.1 2-3 2 .1ZM9 6a3 3 0 1 0 .01 0",
  help: "M9 1.5a7.5 7.5 0 1 0 .01 0M7 7a2 2 0 1 1 3 1.7L9 10m0 2.5v.1",
  search: "M8 2a5.5 5.5 0 1 0 .01 0M12 12l3.5 3.5",
  pause: "M6 4v10M12 4v10",
  play: "M6 4v10l8-5Z",
  retry: "M4 7a5 5 0 0 1 10 1m-3 0h3V5M14 11a5 5 0 0 1-10-1m3 0H4v3",
  more: "M4 9h.01M9 9h.01M14 9h.01",
  close: "m4.5 4.5 9 9m0-9-9 9",
  back: "M14 9H4m4-4L4 9l4 4",
  document: "M4 1.5h6.5l3.5 4v11H4ZM10.5 2v4H14",
  archive: "M3 2h12v14H3ZM8 2v3h3v3H7v3h4v5",
  video: "M2 3h14v12H2ZM5 3v12m8-12v12M2 7h3m8 0h3M2 11h3m8 0h3",
  audio:
    "M7 13V4l9-2v9M7 7l9-2M4.5 11a2.4 2.4 0 1 0 .01 0M13.5 9a2.4 2.4 0 1 0 .01 0",
};
const icon = (name, size = 18) =>
  `<svg width="${size}" height="${size}" viewBox="0 0 18 18" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linejoin="round" stroke-linecap="round"><path d="${paths[name]}"/></svg>`;
const esc = (v) =>
  String(v ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
const btn = (action, label, cls = "", value = "", title = "") =>
  `<button class="${cls}" data-action="${action}" data-value="${esc(value)}" title="${esc(title)}">${label}</button>`;
const bar = (n) => `<div class="bar"><div style="width:${n}%"></div></div>`;
const options = (items, selected) =>
  items
    .map(
      ([v, t]) =>
        `<option value="${esc(v)}" ${v == selected ? "selected" : ""}>${esc(t)}</option>`,
    )
    .join("");
const select = (id, items, value, attr = "") =>
  `<select aria-label="${id}" id="${id}" ${attr}>${options(items, value)}</select>`;
const choices = (values) => values.map((v) => [v, v]);
const finishOptions = choices(["Do nothing", "Show completed", "Open folder"]);
const threads = [1, 2, 4, 8, 16].map((n) => [
  n,
  n + " thread" + (n === 1 ? "" : "s"),
]);
const limits = [0, 0.5, 1, 2, 5, 10, 20, 50].map((n) => [
  n,
  n ? n + " MB/s" : "Unlimited",
]);
const nav = {
  downloads: "Downloads",
  completed: "Completed",
  scheduled: "Scheduled",
  files: "All files",
};
let bridge,
  state,
  prefs,
  page = "downloads",
  selected = "",
  tab = 0,
  query = "",
  sort = "Date added",
  section = "General";
let jobs,
  running,
  paused,
  finished,
  scheduled,
  speed,
  preview = "",
  image = "",
  toastTimer;
const send = (action, value = "") =>
  bridge.command(action, JSON.stringify(value));
const fmt = (n) => {
  let k = 0;
  while (n >= 1024 && k < 4) {
    n /= 1024;
    k++;
  }
  return (
    (k ? +n.toFixed(k > 2 ? 2 : 1) : n) + " " + ["B", "KB", "MB", "GB", "TB"][k]
  );
};
const rate = (n) => fmt(n) + "/s";
const pct = (d) => Math.floor(d.progress * 100);
function host(url) {
  try {
    return new URL(url).hostname;
  } catch {
    return "";
  }
}
function date(t) {
  const d = new Date(t * 1000),
    today = new Date(),
    yesterday = new Date();
  yesterday.setDate(today.getDate() - 1);
  const day =
    d.toDateString() === today.toDateString()
      ? "Today"
      : d.toDateString() === yesterday.toDateString()
        ? "Yesterday"
        : d.toLocaleDateString();
  return (
    day +
    ", " +
    d.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" })
  );
}
function eta(d) {
  if (d.state === "paused") return "Paused";
  if (!d.speed || !d.total_size) return "—";
  const n = Math.max(0, Math.ceil((d.total_size - d.done) / d.speed));
  return Math.floor(n / 60) + "m " + String(n % 60).padStart(2, "0") + "s";
}
function category(name) {
  const ext = name.toLowerCase().split(".").pop();
  if (/^(zip|rar|7z|tar|gz|xz|dmg|iso|bz2)$/.test(ext)) return "Archives";
  if (/^(mp4|mkv|webm|mov|avi)$/.test(ext)) return "Video";
  if (/^(pdf|docx?|xlsx?|pptx?|txt|md|csv)$/.test(ext)) return "Documents";
  return "Other";
}
function fileIcon(name, size = 20) {
  const type = /\.(mp3|wav|flac|m4a|ogg)$/i.test(name)
    ? "audio"
    : { Archives: "archive", Video: "video" }[category(name)] || "document";
  return `<i class="fileicon">${icon(type, size)}</i>`;
}
let pressed = false,
  pendingState;
document.addEventListener("pointerdown", () => {
  pressed = true;
});
function release() {
  pressed = false;
  if (pendingState) {
    const data = pendingState;
    pendingState = null;
    update(data);
  }
}
document.addEventListener("pointerup", () => setTimeout(release, 0));
document.addEventListener("pointercancel", release);
window.addEventListener("blur", release);
function update(data) {
  if (pressed) {
    pendingState = data;
    return;
  }
  const previousBrowsers = JSON.stringify(state?.browsers);
  state = JSON.parse(data);
  prefs = state.prefs;
  const controls = $(".controls");
  controls.dataset.style = prefs.control_style;
  controls.dataset.side = prefs.control_side;
  controls.classList.toggle("maximized", state.maximized);
  controls.querySelector('[data-value="maximize"]').title = state.maximized ? "Restore" : "Maximize";
  document.documentElement.classList.toggle(
    "dark",
    (draft || prefs).theme === "dark" || ((draft || prefs).theme === "system" && state.dark),
  );
  scheduled = state.jobs.filter(
    (d) => d.start_at > Date.now() / 1000 && d.state === "pending",
  );
  finished = state.jobs.filter((d) => d.state === "finished");
  jobs = state.jobs.filter(
    (d) => d.state !== "finished" && !scheduled.includes(d),
  );
  running = jobs.filter((d) => d.state === "running");
  paused = jobs.filter((d) => d.state === "paused");
  speed = running.reduce((s, d) => s + d.speed, 0);
  shell();
  if (page !== "settings" && !main.childElementCount) render();
  else refresh();
  if (!state.windows && !prefs.setup_complete && !setupStarted) beginSetup();
  if (wizard.open && previousBrowsers !== JSON.stringify(state.browsers)) {
    for (const key of selectedBrowsers)
      if (!state.browsers.some(b => b.key === key && b.installed && !b.version)) selectedBrowsers.delete(key);
    if (step >= 2) showStep();
  }
  if (page === "settings" && (settings.dataset.prefs !== JSON.stringify(prefs) ||
      (section === "Browser integration" && settings.dataset.browsers !== JSON.stringify(state.browsers))))
    showSettings();
  nextBrowserLink();
}
function shell() {
  const counts = [
    running.length,
    finished.length,
    scheduled.length,
    state.files.length,
  ];
  const [used, total] = state.storage;
  const current = page === "transfer" ? "downloads" : page;
  $("aside").innerHTML =
    `<div class="logo"><i>${icon("downloads")}</i>GrabIt</div><h5>DOWNLOAD MANAGER</h5>
 ${Object.entries(nav)
   .map(([k, v], i) =>
     btn(
       "nav",
       icon(k) + v + "<span>" + counts[i] + "</span>",
       k === current ? "active" : "",
       k,
     ),
   )
   .join("")}
 <hr>${btn("new", icon("plus") + "New download", "primary")}<small>Ctrl N</small>
 <div class="storage"><div class="flex">${icon("files", 15)}Local storage</div><div class="accent">${bar(total ? (100 * used) / total : 0)}</div><small>${Math.round(used / 2 ** 30)} GB of ${Math.round(total / 2 ** 30)} GB used</small></div>
 ${btn("settings", icon("settings") + "Settings", "bottom " + (current === "settings" ? "active" : ""))}
 ${btn("help", icon("help") + "Help & shortcuts", "bottom")}`;
  $("footer").innerHTML =
    `<span><span class="green">●</span>  Connected</span>Up to ${prefs.threads} threads per file  ·  ${prefs.limit ? prefs.limit + " MB/s" : "No speed limit"}<b>↓  ${rate(speed)}</b><small>GrabIt ${state.version}${state.preview ? " " + esc(state.preview) : ""}</small>`;
}
function navigate(key, id = "") {
  page = key;
  selected = id;
  tab = 0;
  query = "";
  menu.hidden = true;
  shell();
  render();
}
const title = (label, sub, actions = "") =>
  `<div class="title"><div><h1>${label}</h1><p>${sub}</p></div><div class="flex">${actions}</div></div>`;
const search = (text) =>
  `<label class="search">${icon("search")}<input type="search" placeholder="Search ${text}" value="${esc(query)}">${page === "downloads" ? "<small>Ctrl F</small>" : ""}</label>`;
const newButton = btn(
  "new",
  icon("plus") + "New download",
  "primary",
  "",
  "New download",
);
const empty = (text) =>
  `<div class="empty">${text}${query || tab ? "" : newButton}</div>`;
function render() {
  main.hidden = page === "settings";
  settings.hidden = !main.hidden;
  if (main.hidden) {
    main.replaceChildren();
    settings.scrollTop = 0;
    return showSettings();
  }
  settings.replaceChildren();
  main.scrollTop = 0;
  if (page === "downloads" || page === "scheduled") {
    const plan = page === "scheduled";
    main.innerHTML =
      title(
        nav[page],
        plan
          ? "Downloads set to start later."
          : "Everything you need. Arriving faster.",
        (plan ? "" : btn("pauseAll", "")) + newButton,
      ) +
      (plan ? "" : '<div class="metrics"></div>') +
      `<div class="tools"><div class="tabs"></div>${search(nav[page].toLowerCase())}</div>
    <div class="columns"><span>FILE NAME</span><span>${plan ? "START DATE" : "SPEED"}</span><span>${plan ? "" : "TIME LEFT"}</span><span>STATUS</span></div>
    <div class="list"></div><div class="listfoot between"><span></span>When finished:  ${select("finish", finishOptions, prefs.finish, 'data-pref="finish"')}</div>`;
  } else if (page !== "transfer") library();
  refresh();
}
function refresh() {
  if (page === "settings") return;
  if (page === "transfer") details();
  else if (page === "completed" || page === "files") refreshLibrary();
  else refreshJobs();
}
function metric(label, n, unit, note, extra = "") {
  return `<div class="metric">${label}<div><strong>${n}</strong><span>${unit}</span></div><small>${note}</small>${extra}</div>`;
}
function refreshJobs() {
  const plan = page === "scheduled",
    all = plan ? scheduled : jobs;
  if (!plan) {
    const slots = prefs.slots,
      count = running.length;
    const speeds = state.speeds.slice(-16),
      peak = Math.max(1, ...speeds);
    const spark = `<div class="spark">${speeds.map((n) => `<div style="height:${Math.max(2, (21 * n) / peak)}px"></div>`).join("")}</div>`;
    const [num, unit] = rate(speed).split(" ");
    const base = speeds.find((n) => n > 0);
    const delta = base ? Math.round(100 * (speed / base - 1)) : 0;
    $(".metrics").innerHTML =
      metric(
        "Download speed",
        num,
        unit,
        base
          ? `<span class="green micro">${delta < 0 ? "↓" : "↑"} ${Math.abs(delta)}% this session</span>`
          : "",
        spark,
      ) +
      metric(
        "Active downloads",
        count,
        "/ " + slots,
        Math.max(0, slots - count) + " slots available",
      ) +
      metric(
        "File connections",
        running.reduce((a, d) => a + liveThreads(d), 0),
        "/ " + state.max_connections,
        "Up to " + prefs.threads + " per file",
      );
    const pause = $('[data-action="pauseAll"]');
    const canPause = all.some(
      (d) => !isMedia(d) && ["running", "pending"].includes(d.state),
    );
    pause.innerHTML =
      canPause || !paused.length
        ? icon("pause") + "Pause all"
        : icon("play") + "Resume all";
    pause.disabled = !canPause && !paused.length;
    $(".tabs").innerHTML = ["All downloads", "Active", "Paused"]
      .map((t, i) =>
        btn(
          "tab",
          t + "<span>" + [all, running, paused][i].length + "</span>",
          i === tab ? "active" : "",
          i,
        ),
      )
      .join("");
  } else $(".tabs").style.visibility = "hidden";
  const list = [all, running, paused][tab].filter(matches);
  if (!list.some((d) => d.id === selected)) selected = list[0]?.id || "";
  $(".list").innerHTML =
    list.map((d) => job(d, plan)).join("") ||
    empty(
      query || tab
        ? "No matching downloads"
        : plan
          ? "No scheduled downloads"
          : "Paste a link to start your first download.",
    );
  $(".listfoot span").textContent = plan
    ? all.length + " scheduled"
    : `${all.length} downloads  ·  ${running.length} active, ${paused.length} paused, ${all.filter((d) => d.state === "error").length} need attention`;
  $("#finish").value = prefs.finish;
}
const matches = (d) =>
  (d.filename + " " + (d.url || d.path))
    .toLowerCase()
    .includes(query.toLowerCase());
const isMedia = (d) => d.kind === "media";
const liveThreads = (d) =>
  d.state === "running" && !isMedia(d) ? d.connections : 0;
function activity(d) {
  if (isMedia(d))
    return d.fragments ? d.fragments.join(" / ") + " fragments" : "Media stream";
  if (d.state !== "running")
    return d.peak_connections ? "Peak: " + d.peak_connections + (d.peak_connections === 1 ? " connection" : " connections") : "No active connections";
  if (!d.bounds.length) return "Connecting";
  return liveThreads(d) + " / " + d.bounds.length + " connections";
}
function actionFor(d) {
  if (["error", "cancelled"].includes(d.state))
    return ["resume", "retry", "Retry"];
  if (d.state === "paused") return ["resume", "play", "Resume"];
  if (d.state === "finished") return ["open", "completed", "Open file"];
  if (d.start_at > Date.now() / 1000) return ["start_now", "play", "Start now"];
  return isMedia(d)
    ? ["cancel", "close", "Cancel"]
    : ["pause", "pause", "Pause"];
}
function job(d, plan) {
  const [action, symbol, tip] = actionFor(d);
  const color =
    { paused: "amber", error: "red", cancelled: "red" }[d.state] || "accent";
  const label = plan
    ? "Scheduled"
    : {
        running: "Downloading",
        pending: "Queued",
        paused: "Paused",
        cancelled: "Cancelled",
        error: /HTTP (403|404|410)/.test(d.error) ? "Link expired" : "Failed",
      }[d.state];
  return `<div class="job ${selected === d.id ? "selected" : ""}" data-id="${d.id}" tabindex="0">
 <div class="info ${color}">${fileIcon(d.filename)}<div>
 <div class="ellipsis name" title="${esc(d.filename)}">${esc(d.filename)}</div>
 <p class="ellipsis">${d.state === "running" ? activity(d) + " &middot; " : ""}${esc(host(d.url))}  ·  ${fmt(d.done)} of ${d.total_size ? fmt(d.total_size) : "unknown size"}</p>
 <div class="flex progress">${bar(pct(d))}<span>${pct(d)}%</span></div></div></div>
 <div>${plan ? date(d.start_at) : d.speed ? rate(d.speed) : "—"}</div><div class="sub">${plan ? "" : eta(d)}</div>
 <span class="badge ${color}" title="${esc(d.error)}">${label}</span>
 ${btn(action, icon(symbol), "plain " + (color === "red" ? "red" : ""), d.id, tip)}
 ${btn("more", icon("more"), "plain", d.id, "More actions")}</div>`;
}

function library() {
  const local = page === "files";
  main.innerHTML =
    title(
      nav[page],
      local ? "Files in your downloads folder." : "All done. All in one place.",
      btn("folder", icon("files") + "Open downloads folder"),
    ) +
    `<div class="summary flex"></div>
 <div class="tools"><div class="tabs categories"></div>${search(local ? "files" : "completed files")}</div>
 <div class="library"><div class="results"><div class="between micro">${local ? "LOCAL FILES" : "RECENT DOWNLOADS"}
 ${select("sort", choices(["Date added", "File name", "File size"]), sort)}</div><div class="list"></div></div>
 <div class="panel preview"></div></div>
 <div class="history"><div class="between"><span></span>${local ? "" : btn("clear", "Clear completed history", "plain")}</div>
 <small>${local ? esc(prefs.dest) : "Clearing history won’t delete your files."}</small></div>`;
}
function refreshLibrary() {
  const local = page === "files",
    all = local ? state.files : finished;
  const categories = ["All files", "Archives", "Video", "Documents", "Other"];
  $(".summary").innerHTML =
    `<i>${icon("completed", 20)}</i><div><h3>${all.length} files, ready to go</h3>
 <p>${fmt(all.reduce((s, d) => s + d.total_size, 0))} ${local ? "in local storage" : "downloaded"}</p></div>
 <span class="green">${local || !all.length ? "" : "100% complete"}</span>`;
  $(".categories").innerHTML = categories
    .map((t, i) => btn("tab", t, i === tab ? "active" : "", i))
    .join("");
  const list = all
    .filter(
      (d) => matches(d) && (!tab || category(d.filename) === categories[tab]),
    )
    .sort((a, b) =>
      sort === "File name"
        ? a.filename.localeCompare(b.filename)
        : sort === "File size"
          ? b.total_size - a.total_size
          : b.finished_at - a.finished_at,
    );
  const file = list.find((d) => d.id === selected) || list[0];
  selected = file?.id || "";
  $(".list").innerHTML =
    list
      .map(
        (
          d,
        ) => `<div class="complete flex ${selected === d.id ? "selected" : ""}" data-id="${d.id}" tabindex="0">
 ${fileIcon(d.filename, 18)}<div class="ellipsis"><div class="ellipsis">${esc(d.filename)}</div><p>${fmt(d.total_size)}  ·  ${date(d.finished_at)}</p></div>
 <span class="${d.matches === false ? "red" : "green"}">${icon(d.matches === false ? "close" : "completed", 16)}</span>
 ${btn("more", icon("more"), "plain", d.id, "More actions")}</div>`,
      )
      .join("") || empty("No files found");
  $(".history span").textContent =
    `Showing ${list.length} of ${all.length} files`;
  if (!file) {
    preview = "";
    $(".preview").innerHTML = "";
    return;
  }
  const key = file.path + file.finished_at;
  if (preview !== key) {
    preview = key;
    image = "";
    send("preview", file.id);
  }
  const ext = file.filename.split(".").pop().toUpperCase();
  $(".preview").innerHTML =
    `<div class="thumb">${image ? `<img alt="" src="${image}">` : fileIcon(file.filename, 58)}</div>
 <h3 class="ellipsis" title="${esc(file.filename)}">${esc(file.filename)}</h3><p>${esc(ext)} ${category(file.filename) === "Documents" ? "document" : "file"}</p>
 ${pairs([
   ["File size", fmt(file.total_size)],
   ...(!local && file.peak_connections ? [["Peak connections", file.peak_connections]] : []),
   [local ? "Modified" : "Downloaded", date(file.finished_at)],
   ["Saved in", esc(file.dest_dir.split(/[\\/]/).pop())],
   ...(local
     ? []
     : [
         [
           "Integrity check",
           file.matches
             ? '<span class="green">Size verified</span>'
             : '<span class="red">Missing or changed</span>',
         ],
       ]),
 ])}
 <div class="flex">${btn("open", "Open file", "primary", file.id)}${btn("reveal", icon("files", 16) + "Reveal", "", file.id)}</div>`;
}
const pairs = (rows) =>
  `<dl>${rows.map(([a, b]) => `<dt>${a}</dt><dd class="ellipsis">${b}</dd>`).join("")}</dl>`;
function chart(d) {
  const points = d.speed_history.map((n) => n / 2 ** 20);
  const max = Math.max(3, 3 * Math.ceil(Math.max(0, ...points) / 3));
  const line = points
    .map(
      (y, i) =>
        `${565 * (1 - (points.length - 1 - i) / 59)},${96 - (96 * y) / max}`,
    )
    .join(" ");
  const start = 565 * (1 - (points.length - 1) / 59);
  return `<div class="panel chart"><div class="between"><h4>Transfer speed</h4><strong class="accent">${rate(d.speed)}</strong></div>
 <small>MB/s</small><div class="plot">
 ${[0, 1, 2, 3].map((i) => `<div style="top:${i * 32}px"><span>${((3 - i) * max) / 3}</span></div>`).join("")}
 <svg width="100%" height="96" viewBox="0 0 565 96" preserveAspectRatio="none">
 ${points.length ? `<polygon fill="var(--tint)" points="${start},96 ${line} 565,96"/><polyline fill="none" stroke="var(--accent)" stroke-width="2" points="${line}"/>` : ""}</svg>
 <div class="between">60s ago<span>30s</span>Now</div></div></div>`;
}
function details() {
  const d = state.jobs.find((d) => d.id === selected);
  if (!d) return navigate("downloads");
  const [action, symbol, tip] = actionFor(d);
  const resumable = d.ranges
    ? "Resumable download"
    : d.ranges === false
      ? "Single connection"
      : "—";
  const metrics = [
    [
      "Downloaded",
      fmt(d.done),
      "of " + (d.total_size ? fmt(d.total_size) : "unknown size"),
    ],
    [
      "Download speed",
      rate(d.speed),
      d.limit ? rate(d.limit) + " limit" : "No speed limit",
    ],
    ["Time remaining", eta(d), resumable],
    ["Progress", pct(d) + "%", activity(d)],
  ];
  main.innerHTML = `<div class="flex crumbs">${btn("nav", icon("back", 16) + "All downloads", "plain", "downloads")}　<span class="micro">/</span>　<b>Transfer details</b></div>
 <div class="transfer flex">${fileIcon(d.filename, 22)}<div class="ellipsis"><h2 class="ellipsis">${esc(d.filename)}</h2><p>${esc(host(d.url))}  ·  Added ${date(d.created)}</p></div>
 ${btn(action, icon(symbol) + tip + (tip === "Open file" ? "" : " download"), "", d.id)}${btn("nav", icon("close"), "", "downloads", "Back")}</div>
 <div class="panel numbers">${metrics.map(([a, b, c]) => `<div><b>${a}</b><h2>${b}</h2><small>${c}</small></div>`).join("")}</div>
 <div class="graphs">${chart(d)}<div class="panel connection"><h4>Connection</h4>
 ${pairs([
   ["Protocol", esc(d.protocol || "—")],
   ["Server", esc(host(d.url))],
   [
     "Range requests",
     d.ranges
       ? '<span class="green">Supported</span>'
       : d.ranges === false
         ? "Unsupported"
         : "—",
   ],
   ["Resume support", d.ranges ? '<span class="green">Available</span>' : "—"],
   [isMedia(d) ? "Fragment limit" : "Thread limit", isMedia(d) && d.limit ? "1 (speed limited)" : d.threads],
 ])}</div></div>
 <div class="between"><h3>${isMedia(d) ? "Media download" : "Thread activity"}</h3><small ${isMedia(d) ? "hidden" : ""}><span class="accent">●  Downloading</span>　　　　　　　　 <span class="green">●  Complete</span>　　 </small></div>
 <p>${isMedia(d) ? "" : d.bounds.length + " segments · "}${esc(d.error || (isMedia(d) ? activity(d) : d.state !== "running" ? d.state :
   !d.bounds.length ? "Checking server" : !d.ranges ? "Server did not confirm byte ranges" :
   d.bounds.length < d.threads ? "Fewer segments for this file size" :
   d.connections > 1 ? "Downloading in parallel" : "Downloading"))}</p>
 <div class="threads">${d.bounds
   .map(([a, b], i) => {
     const n = b > a ? Math.floor((100 * (d.seg_pos[i] - a)) / (b - a)) : 0;
     return `<div class="thread ${n === 100 ? "done green" : "accent"}"><div class="between"><span class="sub">${String(i + 1).padStart(2, "0")}</span>${n}%</div>${bar(n)}</div>`;
   })
   .join("")}</div>
 <div class="savepath flex">${icon("files")}<div class="ellipsis"><small>Save to</small><p class="ellipsis" title="${esc(d.path)}">${esc(d.path)}</p></div>
 ${btn("reveal", "Show in Explorer", "plain accent", d.id)}</div>`;
}

const slotOptions = [1, 2, 3, 4, 5, 6, 8, 10].map(n => [n, n === 1 ? "1 download" : n + " downloads"]);
function themeOptions(theme, action) {
  return `<div class="themes">${["Light", "Dark", "System"]
   .map((t) => {
     const key = t.toLowerCase(),
       chosen = key === theme;
     return btn(
       action,
       `<div class="sample ${key}"><i></i><i></i><i></i></div><div class="between">${t}<i>${chosen ? icon("completed", 14) : ""}</i></div>`,
       chosen ? "chosen" : "",
       key,
     );
   })
   .join("")}</div>`;
}

const wizard = $("#wizard");
const steps = ["Appearance", "Downloads", "Browsers", "Desktop"];
let draft = null, step = 0, selectedBrowsers = new Set(), setupStarted = false;

function beginSetup() {
  setupStarted = true;
  draft = { ...prefs };
  selectedBrowsers.clear();
  step = 0;
  send("browserScan", "silent");
  showStep();
  wizard.showModal();
}

function showStep() {
  const row = (text, note, input) =>
    `<label class="setting between"><div><b>${text}</b><p>${note}</p></div>${input}</label>`;
  const toggle = key => `<input type="checkbox" data-draft="${key}" ${draft[key] ? "checked" : ""}>`;
  const pick = (key, items) => select("setup-" + key, items, draft[key], `data-draft="${key}"`);
  const available = state.browsers.filter(b => b.installed);
  const browserRows = available.map(b => row(esc(b.name),
    b.version ? "Connected · v" + esc(b.version) : "Open setup guide after finishing",
    b.version ? icon("completed") : `<input type="checkbox" data-browser="${b.key}"
      ${selectedBrowsers.has(b.key) ? "checked" : ""}>`)).join("");
  const pages = [
    ["Welcome to GrabIt", "Choose a theme. System follows your desktop appearance.",
      themeOptions(draft.theme, "draftTheme") +
      `<div class="setupHint flex">${icon("settings")}You can change these choices later in Settings.</div>`],
    ["Set up downloads", "Choose where to save files and how much bandwidth to use.",
      `<div class="location flex"><div class="field">${icon("files")}
       <span class="ellipsis" title="${esc(draft.dest)}">${esc(draft.dest)}</span></div>
       ${btn("browse", "Change…", "", "setup")}</div>` +
      row("Threads per download", "Maximum connections per file when the server supports byte ranges.", pick("threads", threads)) +
      row("Simultaneous downloads", "Limit how many files run together.", pick("slots", slotOptions)) +
      row("Speed limit", "Choose a limit per download.", pick("limit", limits))],
    ["Connect browsers", "Select browsers to open their guides. Approve the extension in each browser.",
      (browserRows || "<p class='setupHint'>No supported native browser detected. You can load the extension manually in a compatible Chromium browser.</p>") +
      `<div class="flex setupManual">${btn("browserFolder", icon("files") + "Open extension folder")}
       ${btn("browserCopy", "Copy path")}${btn("browserScan", "Rescan")}</div>` +
      row("Ask before downloading", "Off keeps transfers in the browser. You can still send links manually.", toggle("browser_prompts"))],
    ["Make GrabIt yours", "Choose how GrabIt works with your Linux desktop.",
      row("Start at login", "Run in the background. Open GrabIt from the applications menu.", toggle("autostart")) +
      (state.canNotify ? row("Download complete", "Show a desktop notification.", toggle("notifications")) :
        "<p>Desktop notifications are unavailable in this session.</p>") +
      `<div class="setupHint">${icon("files")}<span>${esc(draft.dest)}</span>
        <p>Up to ${draft.threads} threads per file · ${draft.slots} at a time · ${selectedBrowsers.size} browser guides selected</p></div>`]
  ];
  const [heading, sub, body] = pages[step];
  wizard.innerHTML = `<div class="setupSteps flex">${steps.map((label, i) =>
      `<span class="flex ${i <= step ? "reached" : ""}" ${i === step ? 'aria-current="step"' : ""}>
      <i>${i < step ? icon("completed", 14) : i + 1}</i>${label}</span>`).join("")}</div>
    <h2 id="wizardTitle" tabindex="-1">${heading}</h2><p>${sub}</p>
    <div class="setupBody">${body}</div>
    <div class="actions flex">${btn("skipSetup", "Skip setup", "plain")}
    ${step ? btn("previousStep", "Back") : ""}
    ${btn("nextStep", step === steps.length - 1 ? "Finish setup" : "Continue", "primary")}</div>`;
  $("#wizardTitle").focus();
}

wizard.oncancel = event => {
  event.preventDefault();
  saveSetup(true);
};
wizard.onchange = event => {
  const {draft: key, browser} = event.target.dataset;
  if (browser) {
    if (event.target.checked) selectedBrowsers.add(browser);
    else selectedBrowsers.delete(browser);
  } else if (key) {
    draft[key] = event.target.type === "checkbox" ? event.target.checked : +event.target.value;
  }
};
function saveSetup(skip) {
  if (wizard.dataset.saving || !draft) return;
  wizard.dataset.saving = skip ? "skip" : "finish";
  send("finishSetup", skip ? {} : draft);
}


function browserPanel() {
  const list = state.browsers.filter(b => state.windows || b.installed).sort((a, b) => Number(b.installed) - Number(a.installed));
  const rows = list.map(b => {
    const live = Boolean(b.version);
    const older = live && b.version.localeCompare(state.version, "en", { numeric: true }) < 0;
    const label = older ? "Update available" : live ? "Connected" : b.installed ? "Not connected" : "Not detected";
    const detail = live ? "v" + b.version + " · " + (b.ask && prefs.browser_prompts ? "Ask first" : "Manual only")
      : b.installed ? (b.store ? "Store installation" : "Guided setup") : "";
    const actions = live
      ? btn("browserRepair", older && b.bundled ? "Reload" : "Repair", "plain accent", b.key) +
        btn("browserManage", "Manage", "", b.key)
      : b.installed ? btn("browserConnect", "Connect", "", b.key) : "";
    return `<div class="integrationRow flex"><div class="browserMark">${esc(b.name === "Opera GX" ? "GX" : b.name[0])}</div>
      <div class="browserName"><b>${esc(b.name)}</b><small>${esc(detail)}</small></div>
      <span class="connectionLabel ${older ? "amber" : live ? "green" : "sub"}">${label}</span>
      <div class="flex">${actions}</div></div>`;
  }).join("");
  return `<div class="between"><div><h3>Browser integration</h3>
    <p>Open GrabIt in a browser to check its connection and version.</p></div>
    ${btn("browserScan", "Rescan")}</div>
    ${rows ? `<div class="browserList">${rows}</div>` : "<p>No active connections. Use manual installation below.</p>"}
    <p>Repair reconnects the extension. If it’s missing or outdated, reload it from the extensions page.</p>`;
}

function showSettings() {
  settings.dataset.prefs = JSON.stringify(prefs);
  settings.dataset.browsers = JSON.stringify(state.browsers);
  const sections = [
    "General",
    "Downloads",
    "Browser integration",
    "Connection",
    "Scheduler",
    "Notifications",
    "About GrabIt",
  ];
  const row = (name, note, control) =>
    `<div class="setting between"><div><b>${name}</b><p>${note}</p></div>${control}</div>`;
  const pref = (key, values) =>
    select(key, values, prefs[key], `data-pref="${key}"`);
  const toggle = (key) =>
    `<input type="checkbox" aria-label="${key}" data-pref="${key}" ${prefs[key] ? "checked" : ""}>`;
  const appearance = `<h3>Appearance</h3><p>Choose how GrabIt looks on your desktop.</p>
 ${themeOptions(prefs.theme, "theme")}`;
  const location = `<h3>Download location</h3><p>New files are saved here by default.</p>
 <div class="location flex"><div class="field">${icon("files")}<span class="ellipsis">${esc(prefs.dest)}</span></div>${btn("browse", "Change…", "", "settings")}</div>`;
  const performance = `<h3>Performance</h3><p>Large files can use multiple connections when the server supports byte ranges.</p>
 ${row("Threads per download", "Maximum per file. Small files and some streams use fewer.", pref("threads", threads))}
 ${row(
   "Simultaneous downloads",
   "Limit how many files download at once.",
   pref(
     "slots",
     slotOptions,
   ),
 )}
 ${row("Download speed limit", "Use your full available bandwidth.", pref("limit", limits))}`;
  const resume = row(
    "Resume interrupted downloads on launch",
    "",
    toggle("resume"),
  );
  const contents = {
    General: [
      appearance,
      `<h3>Window controls</h3>
       ${row("Button style", "Choose how the title bar buttons look.", pref("control_style", [["windows", "Windows"], ["mac", "macOS"]]))}
       ${row("Position", "Place the buttons on either side of the title bar.", pref("control_side", [["left", "Left"], ["right", "Right"]]))}`,
      `<h3>Startup and closing</h3>
       ${row(state.windows ? "Start with Windows" : "Start at login", "Run GrabIt in the background when you sign in.", toggle("autostart"))}
       ${state.tray ? row("Close to system tray", "Keep downloads running when you close the window. Choose Quit GrabIt in the tray to exit.", toggle("start_minimized")) : ""}`,
      ...(!state.windows ? [row("Setup guide", "Review your preferences and connect browsers.", btn("beginSetup", "Open setup"))] : []),
      location, performance, resume,
    ],
    Downloads: [
      location,
      resume,
      row(
        "When finished",
        "After the queue completes.",
        pref("finish", finishOptions),
      ),
    ],
    Connection: [performance],
    "Browser integration": [
      browserPanel(),
      row("Ask before downloading", "Allow confirmation prompts in connected browsers. Turning this off leaves transfers in the browser.", toggle("browser_prompts")),
      `<div class="between manualHead"><h3>Manual installation</h3><div class="flex">
        ${btn("browserCopy", "Copy path")}${btn("browserFolder", icon("files") + "Open folder")}</div></div>
       <p class="extensionPath">${esc(state.extensionFolder)}</p>
       <p>In any compatible Chromium browser, open Extensions, enable Developer mode and choose Load unpacked. Select the folder above, then pin GrabIt. If you already added it, click Reload and refresh your open tabs.</p>`,
    ],
    Scheduler: [
      "<h3>Scheduler</h3>",
      row(
        "Default queue delay",
        "Choose when queued links start.",
        pref("delay", delays),
      ),
    ],
    Notifications: [
      "<h3>Notifications</h3>",
      row(
        "Download complete",
        state.canNotify ? "Show a desktop notification." : "Notifications are unavailable in this session.",
        state.canNotify ? toggle("notifications") : "",
      ),
    ],
    "About GrabIt": [
      `<h3>GrabIt ${state.version}${state.preview ? " " + esc(state.preview) : ""}</h3><p>Desktop download manager</p>`,
      row("Developer", esc(state.author), "Dineth2006"),
      row("License", "GNU General Public License, version 3 only", "GPL-3.0-only"),
      ...(state.updatesAvailable ? [row(
        "Check for updates automatically",
        "GrabIt will ask before downloading a new version.",
        toggle("updates"),
      ),
      row(
        "Stable releases",
        "Updates come from Dineth2006/grabit on GitHub.",
        btn("checkUpdate", "Check for updates"),
      )] : ["<p>Linux development build. In-app updates are unavailable.</p>"]),
    ],
  };
  settings.innerHTML =
    title(
      "Settings",
      "GrabIt but your way!",
    ) +
    `<div class="settingsBody"><nav>${sections.map((t) => btn("section", t, t === section ? "active" : "", t)).join("")}</nav>
 <section>${contents[section].join("<hr>")}<div class="between saved"><span class="flex"><span class="green">${icon("completed", 15)}</span> All changes saved</span>${btn("reset", "Restore defaults", "plain")}</div></section></div>`;

}
const delays = [
  [0, "Next available slot"],
  [300, "In 5 minutes"],
  [1800, "In 30 minutes"],
  [3600, "In 1 hour"],
  [86400, "In 24 hours"],
];
const mediaFormats = [
  ["best", "Best quality"], ["audio", "Audio only (MP3)"],
  ...choices(["4k", "1440p", "1080p", "720p", "480p", "360p"]),
];
let review = null, nextScan = 0;
let batch = false,
  probeTimer;
function newDownload(multiple = false) {
  batch = multiple;
  review = null;
  popup.className = "new";
  popup.innerHTML = `<h2>New download</h2><p>Paste a link. GrabIt takes care of the rest.</p>
 ${btn("dismiss", icon("close"), "plain close", "", "Close")}
 <div class="tabs">${btn("mode", "Single URL", !batch ? "active" : "", "single")}${btn("mode", "Batch URLs", batch ? "active" : "", "batch")}</div>
 <label>Download URL${batch ? "s · one per line" : ""}
 ${batch ? '<textarea id="url" placeholder="https://…"></textarea>' : '<input id="url" type="url" placeholder="https://…">'}</label>
 <div class="detected flex"></div>
 <label>Save to</label><div class="location flex"><div class="field">${icon("files")}<input id="dest" value="${esc(prefs.dest)}"></div>${btn("browse", "Browse…", "", "new")}</div>
 <div class="two"><label>Parallel threads${select(
   "count",
   threads.map(([k, v]) => [k, v + (k === 16 ? " (recommended)" : "")]),
   prefs.threads,
 )}</label>
 <label>Speed limit${select("speed", limits, prefs.limit)}</label></div>
 <div class="note flex"></div>
 <div class="actions flex"><small>Esc to cancel</small>${btn("queue", icon("scheduled") + "Add to queue")}${btn("start", icon("downloads") + "Start download", "primary")}</div>`;
  if (!popup.open) popup.showModal();
  $("#url").focus();
  $("#url").oninput = detect;
  detect();
}
function urls() {
  return $("#url")
    .value.split(/\r?\n/)
    .map((t) => t.trim())
    .filter(Boolean);
}
function detect() {
  clearTimeout(probeTimer);
  const links = urls();
  const valid =
    links.length && links.every((u) => /^https?:\/\//i.test(u) && host(u));
  for (const b of popup.querySelectorAll(".actions button"))
    b.disabled = !valid;
  $(".detected").textContent = !valid
    ? "Enter an HTTP or HTTPS link."
    : batch
      ? links.length + " links to review"
      : "Checking file…";
  $(".note").textContent = "";
  $('[data-action="queue"]').innerHTML = icon("scheduled") + "Add to queue";
  $('[data-action="start"]').innerHTML = icon(batch ? "files" : "downloads") + (batch ? "Review batch" : "Start download");
  if (valid && !batch)
    probeTimer = setTimeout(() => send("probe", links[0]), 320);
}
function detected(url, info) {
  if (!$("#url") || $("#delay") || batch || urls()[0] !== url) return;
  const ranges = info.accept_ranges === "bytes" || info.status === 206;
  const name = info.filename || url.split("/").pop();
  const type =
    category(name) === "Archives"
      ? name.split(".").pop().toUpperCase() + " archive"
      : category(name);
  const html = /^text\/html\b/i.test(info.content_type || "");
  const playlistHint = info.media && /[?&]list=|\/(playlists?|sets)\//i.test(url);
  if (playlistHint) $('[data-action="start"]').innerHTML = icon("files") + "Review playlist";
  const desc = html ? "Web page" : info.media
    ? "Media page"
    : info.error
      ? "Could not check file"
      : [
          info.content_length ? fmt(info.content_length) : "Unknown size",
          type,
          ranges ? "Resume supported" : "Single connection",
        ].join("  ·  ");
  $(".detected").innerHTML =
    fileIcon(name) +
    `<div class="ellipsis"><b>${esc(name)}</b><p>${esc(desc)}</p></div>
 ${html ? select("pageMode", [["file", "Save HTML"], ["media", "Find media"]], "file") : info.media ? select("quality", mediaFormats, "best") : info.error ? "" : '<span class="green">' + icon("completed") + "</span>"}`;
  $(".note").innerHTML = html
    ? "Choose Find media to try embedded video or audio on this page."
    : info.media
    ? "If this link contains a playlist, you can choose items before downloading."
    : info.error
      ? "Could not reach server. You can still try downloading."
      : ranges
        ? '<span class="green">' +
          icon("completed", 15) +
          "</span> This server supports multi-threaded downloads."
        : "This server will use one connection.";
}
function reviewState(state) {
  if (review?.externalId) send("reviewState", {id: review.externalId, state});
}
function start(at = 0, external = null) {
  if (review || !urls().length) return;
  clearTimeout(probeTimer);
  review = {
    id: ++nextScan, externalId: external?.reviewId, urls: urls(), dest: external?.dest || $("#dest").value,
    threads: +$("#count").value, limit: +$("#speed").value, at,
    mediaPage: !!external || $("#pageMode")?.value === "media",
    quality: external?.quality || $("#quality")?.value || "best",
    form: document.createDocumentFragment(),
  };
  while (popup.firstChild) review.form.append(popup.firstChild);
  popup.className = "picker";
  popup.innerHTML = `<div class="scanLinks flex">${icon("search", 23)}<div><h2>Checking links</h2>
    <p>Looking for playlists and available items\u2026</p></div>${btn("dismiss", "Cancel")}</div>`;
  reviewState("checking");
  send("inspectLinks", {id: review.id, urls: review.urls, mediaPage: review.mediaPage});
}
function submitSelection(items) {
  if (!items.length || review.sending) return;
  review.sending = true;
  const {dest, threads, limit, at, quality} = review;
  send("add", {items, dest, threads, limit, at, quality: $("#reviewQuality")?.value || quality});
}
function showReview(result) {
  if (!popup.open || !review || review.id !== result.review) return;
  const {items, errors, playlist} = result;
  if (!batch && !playlist && !errors.length && items.length === 1)
    return submitSelection(items);
  review.items = items;
  reviewState(items.length ? "choosing" : "unavailable");
  const media = items.some(item => item.media);
  const title = playlist && review.urls.length === 1 ? "Choose playlist items" : "Review downloads";
  const rows = items.map((item, i) => {
    const seconds = Math.round(item.duration);
    const duration = seconds > 0 ? Math.floor(seconds / 60) + ":" + String(seconds % 60).padStart(2, "0") : "";
    const sub = [item.artist, item.group || host(item.url), duration].filter(Boolean).join("  \u00b7  ");
    return `<label class="pickRow"><input type="checkbox" checked data-pick="${i}">
      <span class="pickNumber">${String(i+1).padStart(2, "0")}</span>
      <span class="pickText"><b class="ellipsis" title="${esc(item.title)}">${esc(item.title)}</b>
      <small class="ellipsis">${esc(sub)}</small></span></label>`;
  }).join("");
  popup.innerHTML = `<h2>${title}</h2>${btn("dismiss", icon("close"), "plain close", "", "Cancel")}
    <p>${items.length ? "Choose what to save. Unchecked items will be skipped." : "No available items. Go back to check the links or try again."}</p>
    ${result.notices.length ? `<div class="scanError">${esc(result.notices.join(" "))}</div>` : ""}
    ${errors.length ? `<div class="scanError">Could not read ${errors.length} link(s) from ${esc([...new Set(errors.map(host))].join(", "))}. These links will be skipped.</div>` : ""}
    <div class="between pickHead"><b id="pickCount" aria-live="polite"></b>${btn("togglePicks", "Deselect all", "plain accent")}</div>
    <div class="pickList">${rows}</div>
    ${media ? `<div class="between pickFormat"><div><b>Media format</b><p>GrabIt embeds available artwork in supported formats.</p></div>
      ${select("reviewQuality", mediaFormats, review.quality)}</div>` : ""}
    <div class="actions flex">${btn("editLinks", icon("back", 15) + "Back", "plain")}
      <small class="ellipsis" title="${esc(review.dest)}">${esc(review.at ? date(review.at) : review.dest)}</small>
      ${btn("confirmPicks", icon(review.at ? "scheduled" : "downloads") + (review.at ? "Schedule selected" : "Download selected"), "primary")}</div>`;
  updatePicks();
}
function updatePicks() {
  const count = popup.querySelectorAll("[data-pick]:checked").length;
  const total = review.items.length;
  $("#pickCount").textContent = count + " of " + total + " selected";
  const toggle = $('[data-action="togglePicks"]');
  toggle.disabled = !total;
  toggle.textContent = count === total ? "Deselect all" : "Select all";
  $('[data-action="confirmPicks"]').disabled = !count;
}
function dialog(name, content) {
  popup.className = "small";
  popup.innerHTML = `<h2>${name}</h2>${btn("dismiss", icon("close"), "plain close", "", "Close")}${content}`;
  popup.showModal();
}
function more(button, id) {
  const file = state.files.find((f) => f.id === id);
  const d = state.jobs.find((f) => f.id === id);
  const item = (a, t) => btn(a, t, "", id);
  menu.innerHTML = file
    ? item("open", "Open file") +
      item("reveal", "Reveal") +
      item("delete", "Delete file…")
    : item("details", "Transfer details") +
      item("reveal", "Show in Explorer") +
      (d.state === "finished"
        ? item("open", "Open file")
        : item("cancel", "Cancel download")) +
      item("remove", "Remove from history");
  menu.hidden = false;
  const rect = button.getBoundingClientRect();
  menu.style.left = rect.right - menu.offsetWidth + "px";
  menu.style.top =
    Math.min(rect.bottom, innerHeight - menu.offsetHeight - 12) + "px";
}
function toast(text) {
  const box = $("#toast") || document.createElement("div");
  box.id = "toast";
  (wizard.open ? wizard : popup.open ? popup : document.body).append(box);
  box.hidden = false;
  box.textContent = text;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    box.hidden = true;
    document.body.append(box);
  }, 4000);
}
document.addEventListener("click", (event) => {
  const b = event.target.closest("[data-action]");
  menu.hidden = true;
  if (!b) {
    const row = event.target.closest("[data-id]");
    if (row) {
      selected = row.dataset.id;
      if (row.classList.contains("job")) navigate("transfer", selected);
      else refreshLibrary();
    }
    return;
  }
  const { action: a, value: v } = b.dataset;
  switch (a) {
    case "beginSetup": beginSetup(); break;
    case "draftTheme":
      draft.theme = v;
      document.documentElement.classList.toggle("dark", v === "dark" || (v === "system" && state.dark));
      showStep();
      break;
    case "nextStep":
      if (step === steps.length - 1) saveSetup(false);
      else { step++; showStep(); }
      break;
    case "previousStep": step--; showStep(); break;
    case "skipSetup": saveSetup(true); break;
    case "nav":
      navigate(v);
      break;
    case "new":
      newDownload();
      break;
    case "mode":
      newDownload(v === "batch");
      break;
    case "start":
      start();
      break;
    case "editLinks":
      reviewState("closed");
      popup.className = "new";
      popup.replaceChildren(review.form);
      review = null;
      $("#url").focus();
      break;
    case "togglePicks": {
      const selectAll = !!popup.querySelector("[data-pick]:not(:checked)");
      for (const input of popup.querySelectorAll("[data-pick]")) input.checked = selectAll;
      updatePicks();
      break;
    }
    case "confirmPicks":
      submitSelection([...popup.querySelectorAll("[data-pick]:checked")].map(input => review.items[input.dataset.pick]));
      break;
    case "queue":
      if (!$("#delay")) {
        $(".note").innerHTML =
          "Start  " +
          select("delay", [...delays, [-1, "Choose date…"]], prefs.delay) +
          '<input hidden type="datetime-local" id="custom">';
        b.innerHTML = icon("scheduled") + "Confirm queue";
      } else {
        const delay = +$("#delay").value,
          at =
            delay < 0
              ? Date.parse($("#custom").value) / 1000
              : delay
                ? Date.now() / 1000 + delay
                : 0;
        if (delay < 0 && !(at > Date.now() / 1000))
          return toast("Choose a future date and time.");
        start(at);
      }
      break;
    case "tab":
      tab = +v;
      selected = "";
      refresh();
      break;
    case "dismiss":
      b.closest("dialog").close();
      break;
    case "installUpdate":
      popup.close();
      send("installUpdate");
      break;
    case "settings":
      section = "General";
      navigate("settings");
      break;
    case "section":
      settings.scrollTop = 0;
      section = v;
      showSettings();
      if (v === "Browser integration") send("browserScan", "silent");
      break;
    case "theme":
      send("settings", { theme: v });
      break;
    case "details":
      navigate("transfer", v);
      break;
    case "more":
      more(b, v);
      break;
    case "pauseAll": {
      const targets = jobs.filter(
        (d) => !isMedia(d) && ["pending", "running"].includes(d.state),
      );
      for (const d of targets.length ? targets : paused)
        send(targets.length ? "pause" : "resume", d.id);
      break;
    }
    case "clear":
      dialog(
        "Clear completed history?",
        "<p>Your files will stay on disk.</p>" +
          btn("confirm", "Clear history", "primary"),
      );
      break;
    case "confirm":
      send("clear");
      popup.close();
      break;
    case "help":
      dialog(
        "Help & shortcuts",
        "<p>Ctrl N　　 New download</p><p>Ctrl F　　 Search</p><p>Esc　　　 Close popup or details</p><p>Click a download to see transfer details. Choose Add to queue to schedule it for later.</p>",
      );
      break;
    default:
      send(a, v);
  }
});
document.addEventListener("input", (e) => {
  if (e.target.type === "search") {
    query = e.target.value;
    refresh();
  }
});
document.addEventListener("change", (e) => {
  const t = e.target,
    k = t.dataset.pref;
  if (k)
    send("settings", {
      [k]:
        t.type === "checkbox" ? t.checked : ["finish", "control_style", "control_side"].includes(k) ? t.value : +t.value,
    });
  if (t.hasAttribute("data-pick")) updatePicks();
  if (t.id === "sort") {
    sort = t.value;
    refreshLibrary();
  }
  if (t.id === "delay") $("#custom").hidden = t.value !== "-1";
});
document.addEventListener("keydown", (e) => {
  if (popup.open || wizard.open) {
    if (
      e.key === "Enter" &&
      e.target.id === "url" &&
      !batch &&
      !$('[data-action="start"]').disabled
    )
      start();
    return;
  }
  if (e.ctrlKey && e.key.toLowerCase() === "n") {
    e.preventDefault();
    newDownload();
  }
  if (e.ctrlKey && e.key.toLowerCase() === "f") {
    e.preventDefault();
    $(".search input")?.select();
  }
  if (e.key === "Enter" && e.target.dataset.id) e.target.click();
  if (e.key === "Escape") {
    if (!menu.hidden) menu.hidden = true;
    else if (page === "settings" || page === "transfer") navigate("downloads");
  }
});
popup.onclose = () => {
  // A close event may be delivered after another dialog has opened.
  if (popup.open) return;
  clearTimeout(probeTimer);
  reviewState("closed");
  if (review) send("cancelScan");
  review = null;
  popup.replaceChildren();
  nextBrowserLink();
};
const browserLinks = [];
function nextBrowserLink() {
  if (!state || popup.open || wizard.open || !browserLinks.length) return;
  const link = browserLinks.shift();
  newDownload();
  $("#url").value = link.url;
  detect();
  start(0, link);
}
wizard.addEventListener("close", nextBrowserLink);
new QWebChannel(qt.webChannelTransport, (channel) => {
  bridge = channel.objects.desktop;
  bridge.changed.connect(update);
  bridge.error.connect(text => {
    delete wizard.dataset.saving;
    if (review?.sending) {
      review.sending = false;
      if (!review.items) popup.close();
    }
    toast(text);
  });
  bridge.result.connect((data) => {
    const r = JSON.parse(data);
    if (r.review) showReview(r);
    if (r.browserLink) {
      browserLinks.push(r.browserLink);
      nextBrowserLink();
    }
    if (r.setupSaved) {
      const finish = wizard.dataset.saving === "finish";
      delete wizard.dataset.saving;
      wizard.close();
      draft = null;
      document.documentElement.classList.toggle("dark", prefs.theme === "dark" || (prefs.theme === "system" && state.dark));
      if (finish) {
        for (const key of selectedBrowsers)
          if (state.browsers.some(b => b.key === key && b.installed && !b.version)) send("browserConnect", key);
      }
      send("ready");
    }
    if (r.folder && wizard.open) { draft.dest = r.folder; showStep(); }
    if (r.browserMessage) toast(r.browserMessage);
    if (r.updateStatus) toast(r.updateStatus);
    if (r.verifiedPackage) {
      dialog("Update verified", `<p>Saved to</p><p style="overflow-wrap:anywhere">${esc(r.verifiedPackage)}</p>
        <p>Quit GrabIt before installing. Open the package with your software installer, or make the AppImage executable and launch it from its permanent location.</p>
        ${btn("dismiss", "Done", "primary")}`);
    }
    if (r.updateAvailable) {
      const offer = () =>
        dialog(
          "GrabIt " + esc(r.updateAvailable) + " is available",
          `<p>${state.windows ? "Download the installer and restart GrabIt?" : "Download and verify the package for manual installation?"} (${fmt(r.size)})</p>
        <div class="flex updateActions">${btn("dismiss", "Later")}${btn("installUpdate", state.windows ? "Download and install" : "Download and verify", "primary")}</div>`,
        );
      if (popup.open) popup.addEventListener("close", offer, { once: true });
      else offer();
    }
    if (r.added) popup.close();
    if (r.page) navigate(r.page);
    if (r.folder && !wizard.open && $("#dest")) $("#dest").value = r.folder;
    if (r.info) detected(r.url, r.info);
    if (r.preview === selected && $(".preview")) {
      image = r.image;
      refreshLibrary();
    }
  });
  send("ready");
});
