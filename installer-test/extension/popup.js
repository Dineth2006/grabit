// GrabIt popup — v1.0 design. Talks to the background service worker,
// which proxies the local app API (ping / add / list / route settings).
const $ = id => document.getElementById(id);

function send(msg) {
  return new Promise(res => chrome.runtime.sendMessage(msg, res));
}

function fmt(n) {
  if (!n) return "";
  for (const u of ["B", "KB", "MB", "GB"]) {
    if (n < 1024) return (n < 10 ? n.toFixed(1) : Math.round(n)) + " " + u;
    n /= 1024;
  }
  return (n / 1024).toFixed(1) + " TB";
}

let toastTimer = null;
function toast(text, ok) {
  const t = $("toast");
  t.textContent = text;
  t.className = "show " + (ok ? "ok" : "err");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { t.className = ""; }, 2600);
}

function esc(s) {
  return String(s || "").replace(/[&<>"']/g,
    c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
}

// ---------- connection state ----------

async function refreshStatus() {
  const ping = await send({ type: "ping" }).catch(() => null);
  const st = $("state");
  if (ping && ping.port) {
    st.textContent = "● Connected : " + ping.port;
    st.className = "pill on";
  } else {
    st.textContent = "● App offline";
    st.className = "pill off";
  }
  return ping && ping.port;
}

// ---------- jobs ----------

const RANK = { running: 0, pending: 1, paused: 2, error: 3, finished: 4, cancelled: 5 };

async function refreshJobs() {
  const j = await send({ type: "list" }).catch(() => null);
  const box = $("jobs");
  const dl = (j && j.ok && j.downloads) || [];
  $("jcount").textContent = dl.length ? `${dl.length} in list` : "";
  if (!dl.length) {
    box.innerHTML = '<div class="empty">No downloads yet — paste a link above</div>';
    return;
  }
  const sorted = [...dl].sort((a, b) =>
    (RANK[a.state] ?? 9) - (RANK[b.state] ?? 9) || (b.created || 0) - (a.created || 0));
  box.innerHTML = sorted.slice(0, 12).map(d => {
    const pct = Math.round((d.progress || 0) * 100);
    const stCls = { running: "run", paused: "pau", finished: "fin", error: "err" }[d.state] || "";
    let right;
    if (d.state === "running") {
      right = d.speed > 0 ? `${pct}% · ${fmt(d.speed)}/s` : pct + "%";
    } else if (d.state === "finished") {
      right = "done · " + fmt(d.total_size || d.done);
    } else if (d.state === "error") {
      right = "failed";
    } else {
      right = d.state;
    }
    const width = d.state === "finished" ? 100 : Math.min(100, pct);
    return `<div class="job ${d.state}">
      <div class="top"><span class="n" title="${esc(d.filename || d.url)}">${esc(d.filename || d.url)}</span></div>
      <div class="bar"><i style="width:${width}%"></i></div>
      <div class="meta"><span>${esc(d.state)}${d.state === "paused" ? "" : ""}</span><span class="st ${stCls}">${esc(right)}</span></div>
    </div>`;
  }).join("");
}

// ---------- routing ----------

let route = { all: false, sites: [] };

function paintChips() {
  const box = $("chips");
  box.innerHTML = route.sites.map(s =>
    `<span class="chip">${esc(s)}<button data-site="${esc(s)}" title="Stop routing ${esc(s)}">×</button></span>`
  ).join("");
  box.querySelectorAll("button").forEach(b => {
    b.onclick = async () => {
      route.sites = route.sites.filter(x => x !== b.dataset.site);
      await send({ type: "setRoute", sites: route.sites });
      paintChips();
      toast("Stopped routing " + b.dataset.site, true);
    };
  });
}

// ---------- init ----------

async function init() {
  await refreshStatus();

  // prefill with the active tab's URL
  let tabUrl = "";
  try {
    const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
    if (tabs[0] && tabs[0].url && !tabs[0].url.startsWith("chrome")) tabUrl = tabs[0].url;
  } catch {}
  if (tabUrl) $("url").value = tabUrl;

  $("add").onclick = async () => {
    const url = $("url").value.trim();
    if (!url) return;
    const res = await send({
      type: "add", url, quality: $("quality").value || undefined,
      referer: tabUrl || "",
    });
    if (res && res.ok) {
      toast("✓ Sent to GrabIt", true);
      $("url").value = "";
      refreshJobs();
    } else {
      toast("✗ " + ((res && res.error) || "failed to reach GrabIt"), false);
    }
  };
  $("url").addEventListener("keydown", e => { if (e.key === "Enter") $("add").click(); });

  route = await send({ type: "getRoute" }).catch(() => route);
  $("routeAll").checked = !!route.all;
  paintChips();
  $("routeAll").onchange = async () => {
    route.all = $("routeAll").checked;
    await send({ type: "setRoute", all: route.all });
    toast(route.all ? "Routing all downloads" : "Route-all off", true);
  };
  $("routeSite").onclick = async () => {
    let host = "";
    try { host = new URL(tabUrl || location.href).hostname; } catch {}
    if (!host || host.startsWith("127.")) { toast("Open a web page first", false); return; }
    if (!route.sites.includes(host)) route.sites.push(host);
    await send({ type: "routeSite", host });
    const r = await send({ type: "getRoute" });
    route.sites = (r && r.sites) || route.sites;
    paintChips();
    toast("Routing " + host, true);
  };

  refreshJobs();
  setInterval(refreshJobs, 2500);
  setInterval(refreshStatus, 10000);
}
init();
