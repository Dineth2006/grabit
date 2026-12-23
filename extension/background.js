// GrabIt background service worker
const PORTS = Array.from({ length: 10 }, (_, i) => 8787 + i);

let cachedPort = null;

async function findPort() {
  const order = cachedPort ? [cachedPort, ...PORTS.filter(p=>p!==cachedPort)] : PORTS;
  for (const p of order) {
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
      if (msg.type === "connection" && sender.id === chrome.runtime.id) {
        sendResponse(await checkConnection());
      } else if (msg.type === "ping") {
        sendResponse({ ok: true, port: await findPort() });
      } else if (msg.type === "decide") {
        sendResponse(await decide(msg, sender));
      } else if (msg.type === "add") {
        if (sender.id !== chrome.runtime.id || msg.intent !== "manual")
          throw new Error("Use Start download in the updated GrabIt extension.");
        const port = await findPort();
        if (!port) throw new Error("GrabIt app is not running");
        const res = await api(port, "/api/add", {
          intent: "manual",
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
    chrome.action.setBadgeBackgroundColor({ color: "#4b5eef" });
  } catch { chrome.action.setBadgeText({ text: "" }); }
}
chrome.action.onClicked.addListener(() => { /* popup handles it */ });
setInterval(updateBadge, 4000);

// The browser can replay old onCreated events when it loads its history.
// Only pause a fresh live transfer. Never submit anything from this listener.
const handling = new Set();
const pendingKey = id => "approval-" + id;
const promptUrl = id => chrome.runtime.getURL("confirm.html?id=" + id);

function eligible(item) {
  return item && item.state === "in_progress" && !item.incognito &&
    !item.byExtensionId && !item.endTime && item.danger === "safe" &&
    /^https?:\/\//i.test(item.url) && (!item.finalUrl || /^https?:\/\//i.test(item.finalUrl));
}

async function lookup(id) {
  return (await chrome.downloads.search({ id }))[0];
}

chrome.downloads.onCreated.addListener(async item => {
  const age = Date.now() - Date.parse(item.startTime);
  if (!eligible(item) || item.paused || !(age >= 0 && age < 10000) || handling.has(item.id)) return;
  const id = item.id;
  const key = pendingKey(id);
  handling.add(id);
  try {
    const prefs = await chrome.storage.local.get(["askBeforeDownload", "desktopPrompts"]);
    if (prefs.askBeforeDownload === false || prefs.desktopPrompts === false) return;
    if ((await chrome.storage.session.get(key))[key]) return;
    const current = await lookup(id);
    if (!eligible(current) || current.paused || current.startTime !== item.startTime ||
        current.url !== item.url || Date.now() - Date.parse(current.startTime) >= 10000) return;
    await chrome.downloads.pause(id);
    await chrome.storage.session.set({ [key]: current.startTime });
    await chrome.windows.create({ type: "popup", url: promptUrl(id), width: 490, height: 385 });
  } catch {
    // Fast files may already have finished. Never auto-start a fallback.
    // A paused item remains available in the browser's downloads list.
  } finally {
    handling.delete(id);
  }
});

chrome.downloads.onChanged.addListener(delta => {
  if ((delta.state && delta.state.current !== "in_progress") || delta.paused?.current === false)
    chrome.storage.session.remove(pendingKey(delta.id));
});

async function decide({ id, choice }, sender) {
  if (!Number.isInteger(id) || sender.id !== chrome.runtime.id || sender.url !== promptUrl(id) ||
      !["cancel", "browser", "grabit"].includes(choice) || handling.has(id))
    throw new Error("Invalid or duplicate decision.");
  handling.add(id);
  const key = pendingKey(id);
  try {
    const start = (await chrome.storage.session.get(key))[key];
    if (!start) throw new Error("This request is no longer active.");
    const port = choice === "grabit" && await findPort();
    if (choice === "grabit" && !port) throw new Error("Open GrabIt first or choose Use browser.");
    const item = await lookup(id);
    if (!eligible(item) || !item.paused || item.startTime !== start)
      throw new Error("This download changed. Check your browser downloads.");
    if (choice === "grabit") {
      // Consume before posting. An uncertain response must never cause a retry.
      await chrome.storage.session.remove(key);
      const result = await api(port, "/api/add", {
        intent: "manual", kind: "file", url: item.url,
        filename: item.filename?.split(/[\\/]/).pop() || "", referer: item.referrer || "",
      });
      if (!result.ok) throw new Error("GrabIt declined the request. Check your browser downloads.");
      try { await chrome.downloads.cancel(id); }
      catch { throw new Error("Sent to GrabIt. Check the paused browser copy before continuing."); }
    } else if (choice === "browser") {
      await chrome.downloads.resume(id);
    } else {
      await chrome.downloads.cancel(id);
    }
    await chrome.storage.session.remove(key);
    return { ok: true };
  } finally {
    handling.delete(id);
  }
}

importScripts("integration.js");
