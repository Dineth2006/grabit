const $ = id => document.getElementById(id);

function send(msg) {
  return new Promise(res => chrome.runtime.sendMessage(msg, res));
}

function fmt(n) {
  if (!n) return "";
  for (const u of ["B", "KB", "MB", "GB"]) {
    if (n < 1024) return (n < 10 ? n.toFixed(1) : n.toFixed(0)) + " " + u;
    n /= 1024;
  }
  return (n / 1024).toFixed(1) + " TB";
}

async function refreshJobs() {
  const j = await send({ type: "list" });
  const box = $("jobs");
  box.innerHTML = "";
  if (!j || !j.ok) { if (j && j.error) box.innerHTML = `<div class="job"><span class="err">${j.error}</span></div>`; return; }
  for (const d of j.downloads.slice(0, 20)) {
    const el = document.createElement("div");
    el.className = "job";
    const cls = d.state === "finished" ? "fin" : d.state === "error" ? "err" : d.state === "running" ? "run" : "";
    const pct = Math.round(d.progress * 100);
    el.innerHTML = `<span class="n">${d.filename || d.url}</span>
      <span class="s ${cls}">${d.state === "running" ? pct + "%" : d.state}</span>`;
    box.appendChild(el);
  }
}

async function init() {
  const ping = await send({ type: "ping" });
  const st = $("state");
  st.textContent = ping && ping.port ? `● :${ping.port}` : "app off";
  st.className = ping && ping.port ? "on" : "off";
  if (!ping || !ping.port) {
    $("msg").textContent = "Start the GrabIt app to enable downloads.";
  }
  $("url").value = location.href.startsWith("chrome") ? "" : "";
  try {
    const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
    if (tabs[0] && tabs[0].url && !tabs[0].url.startsWith("chrome")) {
      $("url").value = tabs[0].url;
      window.__tabUrl = tabs[0].url;
    }
  } catch {}
  refreshJobs();
  setInterval(refreshJobs, 2000);

  $("add").onclick = async () => {
    const url = $("url").value.trim();
    if (!url) return;
    const q = $("quality").value;
    const res = await send({ type: "add", url, quality: q || undefined,
                             referer: window.__tabUrl || "" });
    $("msg").textContent = res && res.ok ? "✓ Added to GrabIt" : "✗ " + (res && res.error || "failed");
    $("msg").className = res && res.ok ? "fin" : "err";
    if (res && res.ok) $("url").value = "";
  };
  $("url").addEventListener("keydown", e => { if (e.key === "Enter") $("add").click(); });

  // ---- routing: auto-send browser downloads to GrabIt ----
  let tabHost = "";
  try {
    const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
    if (tabs[0] && tabs[0].url) tabHost = new URL(tabs[0].url).hostname;
  } catch {}
  const route = await send({ type: "getRoute" });
  $("routeAll").checked = !!(route && route.all);
  const paintRouted = () => {
    const s = (route && route.sites) || [];
    $("routed").textContent = s.length ? "auto-routing: " + s.slice(0, 4).join(", ")
      + (s.length > 4 ? ` +${s.length - 4} more` : "") : "";
  };
  paintRouted();
  $("routeAll").onchange = async () => {
    await send({ type: "setRoute", all: $("routeAll").checked });
  };
  $("routeSite").onclick = async () => {
    if (!tabHost) { $("msg").textContent = "Open a web page first."; return; }
    await send({ type: "routeSite", host: tabHost });
    const r = await send({ type: "getRoute" });
    route.sites = r && r.sites ? r.sites : [];
    paintRouted();
  };
}
init();
