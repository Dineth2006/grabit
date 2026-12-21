// GrabIt content script — IDM-style floating download button
(() => {
  if (window.__grabitLoaded) return;
  window.__grabitLoaded = true;

  const FILE_RE = /\.(zip|rar|7z|tar|gz|tgz|bz2|xz|iso|img|apk|apks|exe|msi|dmg|pkg|deb|rpm|bin|dat|pdf|docx?|xlsx?|pptx?|csv|txt|md|json|xml|mp3|wav|flac|m4a|aac|ogg|opus|mp4|mkv|avi|mov|webm|flv|m4v|vob|wmv|srt|ass|jpg|jpeg|png|gif|webp|svg|ico|tif?f|heic|epub|mobi|azw3|crdownload)(\?|#|$)/i;
  const MEDIA_HOSTS = ["youtube.com", "youtu.be", "tiktok.com", "instagram.com",
    "facebook.com", "fb.watch", "twitter.com", "x.com", "twitch.tv", "vimeo.com",
    "dailymotion.com", "reddit.com", "netflix.com", "bilibili.com", "crunchyroll.com"];

  let pill = null;
  let pending = null; // {href, kind, filename, isMedia}

  function isMediaHost(url) {
    try { return MEDIA_HOSTS.some(h => new URL(url).hostname.includes(h)); }
    catch { return false; }
  }

  function sendToBackground(msg) {
    return new Promise(res => chrome.runtime.sendMessage(msg, res));
  }

  function hide() {
    if (pill) { pill.remove(); pill = null; }
    pending = null;
    document.removeEventListener("keydown", onKey, true);
    document.removeEventListener("mousedown", onDocDown, true);
  }

  function onKey(e) { if (e.key === "Escape") hide(); }
  function onDocDown(e) { if (pill && !pill.contains(e.target)) hide(); }

  function label(text) {
    pill && pill.classList.remove("busy");
    [...pill.children].forEach(c => c.remove());
    const t = document.createElement("span");
    t.id = "gi-label";
    t.textContent = text;
    pill.appendChild(t);
  }

  function button(text, cls, fn) {
    const b = document.createElement("button");
    b.id = cls === "primary" ? "gi-go" : "gi-alt";
    b.textContent = text;
    b.onclick = fn;
    pill.appendChild(b);
    return b;
  }

  function showAt(x, y, p) {
    hide();
    pending = p;
    pill = document.createElement("div");
    pill.id = "gi-pill";
    document.documentElement.appendChild(pill);
    // clamp into viewport
    const current=pill;
    chrome.storage.local.get("theme").then(({theme})=>{
      current.dataset.theme=theme||"system";
    });
    const w = Math.min(324, innerWidth-16), h = 48;
    x = Math.min(Math.max(8, x - w / 2), window.innerWidth - w - 8);
    y = Math.max(8, y - h - 14);
    if (y < 8) y = Math.min(y + h + 28, window.innerHeight - h - 8);
    pill.style.left = x + "px";
    pill.style.top = y + "px";
    pill.style.width = w + "px";

    const name = p.filename || (p.isMedia ? "video" : "download");
    const sub = document.createElement("span");
    sub.id = "gi-sub";
    sub.textContent = name.length > 28 ? name.slice(0, 26) + "…" : name;
    pill.appendChild(sub);

    button("↓  GrabIt", "primary", async () => {
      label("Sending…");
      pill.classList.add("busy");
      const res = await sendToBackground({
        type: "add", url: p.href, kind: p.kind, filename: p.filename,
        referer: location.href,
      });
      if (pill !== current) return;
      if (res && res.ok) {
        // IDM-style: once you grab a file here, route future downloads
        // from this site through GrabIt automatically.
        sendToBackground({ type: "routeSite", host: location.hostname });
        label("✓ Sent to GrabIt"); setTimeout(hide, 1400);
      }
      else { label("✗ " + (res && res.error || "failed")); setTimeout(hide, 2500); }
    });
    button("Open", "alt", () => { window.open(p.href, "_blank", "noopener"); hide(); });

    document.addEventListener("keydown", onKey, true);
    setTimeout(() => document.addEventListener("mousedown", onDocDown, true), 0);
  }

  // ---- intercept anchor clicks ----
  document.addEventListener("click", (e) => {
    const a = e.target.closest ? e.target.closest("a[href]") : null;
    if (!a) return;
    let href;
    try { href = a.href; } catch { return; }
    if (!href || !/^https?:/i.test(href)) return;

    if (FILE_RE.test(href)) {
      e.preventDefault();
      e.stopPropagation();
      const name = decodeURIComponent(href.split("?")[0].split("#")[0].split("/").pop() || "");
      showAt(e.clientX, e.clientY, {
        href, kind: "file", filename: name, isMedia: false,
      });
    } else if (a.hasAttribute("download")) {
      e.preventDefault();
      e.stopPropagation();
      showAt(e.clientX, e.clientY, {
        href, kind: "file", filename: a.getAttribute("download") || "", isMedia: false,
      });
    }
  }, true);

  // ---- intercept video clicks (IDM does this too) ----
  document.addEventListener("click", (e) => {
    const v = e.target.closest ? e.target.closest("video") : null;
    if (!v || !v.src || !v.src.startsWith("blob:")) {
      if (v && v.src && FILE_RE.test(v.src)) {
        e.preventDefault();
        const name = v.src.split("/").pop().split("?")[0] || "video";
        showAt(e.clientX, e.clientY, {
          href: v.src, kind: "file", filename: name, isMedia: false,
        });
      }
      return;
    }
    // blob source -> try the page itself as a media page
    if (isMediaHost(location.href) && !location.hash.startsWith("#/")) {
      const onVideo = v.currentTime > 0 || !v.paused;
      if (onVideo) {
        e.preventDefault();
        showAt(e.clientX, e.clientY, {
          href: location.href, kind: "media", filename: "", isMedia: true,
        });
      }
    }
  }, true);
})();
