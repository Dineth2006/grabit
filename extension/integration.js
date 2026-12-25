// Keep browser status separate from download decisions and file URLs.
function detectedBrowser() {
  const ua = navigator.userAgent;
  if (/Edg\//.test(ua)) return "edge";
  if (navigator.brave) return "brave";
  if (/OPRGX|Opera GX/i.test(ua)) return "gx";
  if (/OPR\//.test(ua)) return "opera";
  if (/Vivaldi/i.test(ua)) return "vivaldi";
  const brands = navigator.userAgentData?.brands || [];
  if (/Linux/.test(ua) && brands.some(b => b.brand === "Chromium") &&
      !brands.some(b => b.brand === "Google Chrome")) return "chromium";
  return "chrome";
}

async function diskVersion() {
  // Only setup writes this marker. Store installations update through the store.
  try {
    if ((await chrome.management.getSelf()).installType !== "development") return "";
    const read = async file => {
      const res = await fetch(chrome.runtime.getURL(file), { cache: "no-store" });
      return (await res.json()).version;
    };
    const marker = await read("grabit-bundle.json");
    return marker && marker === await read("manifest.json") ? marker : "";
  } catch { return ""; }
}

async function reloadWhenIdle(version, target, repair) {
  const attempt = "reload-" + version + "-" + target;
  if (!repair && Date.now() - ((await chrome.storage.local.get(attempt))[attempt] || 0) < 600000) return;
  if (handling.size || (await chrome.runtime.getContexts({contextTypes:["TAB","POPUP"]}))
      .some(c => c.documentUrl?.startsWith(chrome.runtime.getURL("confirm.html")) ||
                 c.documentUrl?.startsWith(chrome.runtime.getURL("popup.html")))) return;
  await chrome.storage.session.remove("repairPending");
  await chrome.storage.local.set({[attempt]: Date.now()});
  chrome.runtime.reload();
}

let checking;
function checkConnection() {
  if (!checking) checking = reportConnection().finally(() => { checking = null; });
  return checking;
}

async function reportConnection() {
  const version = chrome.runtime.getManifest().version;
  const { browserName, askBeforeDownload } = await chrome.storage.local.get(["browserName", "askBeforeDownload"]);
  const browser = browserName || detectedBrowser();
  const port = await findPort();
  if (!port) return { ok:false, browser, version };
  const disk = await diskVersion();
  const result = await api(port, "/api/browser", {
    browser, version, bundled: Boolean(disk), ask: askBeforeDownload !== false,
  });
  if (!result.ok) return {ok:false, browser, version};
  await chrome.storage.local.set({ desktopPrompts: result.prompts });
  const update = disk === result.version &&
    disk.localeCompare(version, "en", {numeric:true}) > 0;
  if (result.command === "manage") {
    const scheme = browser === "edge" ? "edge" : "chrome";
    await chrome.tabs.create({ url: scheme + "://extensions/?id=" + chrome.runtime.id });
  } else if (result.command === "repair") {
    cachedPort = null;
    await chrome.storage.session.set({ repairPending:true });
  }
  const repair = (await chrome.storage.session.get("repairPending")).repairPending;
  if (update || repair) await reloadWhenIdle(version, disk, repair);
  return {ok:true, browser, version, desktop:result.version, prompts:result.prompts, bundled:Boolean(disk)};
}

function heartbeat() { checkConnection().catch(() => { cachedPort = null; }); }
chrome.alarms.onAlarm.addListener(alarm => {
  if (alarm.name === "grabit-connection") heartbeat();
});
chrome.alarms.create("grabit-connection", {periodInMinutes: 1});
heartbeat();
setInterval(heartbeat, 10000);
