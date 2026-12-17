// GrabIt background service worker
const PORTS = Array.from({ length: 10 }, (_, i) => 8787 + i);

let cachedPort = null;

async function findPort() {
  if (cachedPort) return cachedPort;
  for (const p of PORTS) {
    try {
      const r = await fetch(`http://127.0.0.1:${p}/api/health`, { signal: AbortSignal.timeout(400) });
      const j = await r.json();
      if (j.ok) { cachedPort = p; return p; }
    } catch { /* try next */ }
  }
  return null;
}

async function api(port, path, body) {
  const r = await fetch(`http://127.0.0.1:${port}${path}`, {
    method: body ? "POST" : "GET",
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  return r.json();
}

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  (async () => {
    try {
      if (msg.type === "ping") {
        sendResponse({ ok: true, port: await findPort() });
      } else if (msg.type === "add") {
        const port = await findPort();
        if (!port) throw new Error("GrabIt app is not running");
        const res = await api(port, "/api/add", {
          url: msg.url,
          kind: msg.kind,           // "file" | "media" | undefined -> auto
          quality: msg.quality,
          filename: msg.filename || "",
          referer: msg.referer || "",
        });
        if (!res.ok) throw new Error(res.error || "add failed");
        updateBadge();
        sendResponse(res);
      } else if (msg.type === "list") {
        const port = await findPort();
        sendResponse(port ? await api(port, "/api/list") : { ok: false, error: "app not running" });
      } else if (msg.type === "routeSite") {
        const { route_sites } = await chrome.storage.local.get("route_sites");
        const sites = new Set(route_sites || []);
        if (msg.host) {
          sites.add(msg.host);
          if (sites.size > 50) sites.delete(sites.values().next().value);
        }
        await chrome.storage.local.set({ route_sites: [...sites] });
        sendResponse({ ok: true });
      } else if (msg.type === "getRoute") {
        const cfg = await chrome.storage.local.get(["route_all", "route_sites"]);
        sendResponse({ ok: true, all: !!cfg.route_all, sites: cfg.route_sites || [] });
      } else if (msg.type === "setRoute") {
        await chrome.storage.local.set({
          route_all: msg.all,
          ...(msg.sites !== undefined ? { route_sites: msg.sites } : {}),
        });
        sendResponse({ ok: true });
      }
    } catch (e) {
      sendResponse({ ok: false, error: e.message });
    }
  })();
  return true; // async
});

// refresh badge with active download count
async function updateBadge() {
  const port = cachedPort || (await findPort());
  if (!port) { chrome.action.setBadgeText({ text: "" }); return; }
  try {
    const j = await api(port, "/api/list");
    const n = (j.downloads || []).filter(d => d.state === "running").length;
    chrome.action.setBadgeText({ text: n ? String(n) : "" });
    chrome.action.setBadgeBackgroundColor({ color: "#2563eb" });
  } catch { chrome.action.setBadgeText({ text: "" }); }
}
chrome.action.onClicked.addListener(() => { /* popup handles it */ });
setInterval(updateBadge, 4000);

// ---- catch-all: route real browser file downloads through GrabIt ----
const reqRef = new Map(); // url -> {ref, t}  (webRequest initiator ~ referer origin)

chrome.webRequest.onBeforeRequest.addListener((d) => {
  if (!d.initiator) return;
  if (reqRef.size > 1000) reqRef.clear();
  reqRef.set(d.url, { ref: d.initiator, t: Date.now() });
}, { urls: ["http://*/*", "https://*/*"] });

chrome.downloads.onCreated.addListener((item) => {
  (async () => {
    try {
      if (!item.url || !/^https?:/i.test(item.url)) return;   // skip blob/data/chrome
      const cfg = await chrome.storage.local.get(["route_all", "route_sites"]);
      const sites = cfg.route_sites || [];
      if (!cfg.route_all && !sites.length) return;
      let host;
      try { host = new URL(item.url).hostname; } catch { return; }
      if (!cfg.route_all && !sites.some(s => host === s || host.endsWith("." + s))) return;
      const port = await findPort();
      if (!port) return;   // GrabIt not running -> let the browser keep the download
      const entry = reqRef.get(item.url);
      const referer = entry && Date.now() - entry.t < 600000 ? entry.ref : "";
      const fname = (item.filename || "").split(/[\\/]/).pop() || "";
      await chrome.downloads.cancel(item.id);
      const res = await api(port, "/api/add",
        { url: item.url, kind: "file", filename: fname, referer });
      if (res && res.ok) updateBadge();
    } catch { /* keep the browser download */ }
  })();
});
