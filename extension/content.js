// GrabIt content script — IDM-style floating download button
(() => {
  if (window.__grabitLoaded) return;
  window.__grabitLoaded = true;

  const FILE_RE = /\.(zip|rar|7z|tar|gz|tgz|bz2|xz|iso|img|apk|apks|exe|msi|dmg|pkg|deb|rpm|bin|dat|pdf|docx?|xlsx?|pptx?|csv|txt|md|json|xml|mp3|wav|flac|m4a|aac|ogg|opus|mp4|mkv|avi|mov|webm|flv|m4v|vob|wmv|srt|ass|jpg|jpeg|png|gif|webp|svg|ico|tif?f|heic|epub|mobi|azw3|crdownload)(\?|#|$)/i;

  let pill = null;
  let pending = null; // {href, kind, filename, isMedia}

  // Only inspect this tab after a user request. Reels pages can include an
  // entire feed, even when the requested video is unavailable.
  function instagramSource(quality) {
    const code = location.pathname.match(/^\/(?:reels?|p|tv)\/([\w-]+)\/?$/)?.[1];
    if (!code || !/(^|\.)instagram\.com$/i.test(location.hostname)) return;
    const valid = (src) => {
      try {
        const u = new URL(src);
        return u.protocol === "https:" && /\.(cdninstagram\.com|fbcdn\.net)$/.test(u.hostname)
          && /\.mp4$/i.test(u.pathname) && !u.username && !u.password;
      } catch { return false; }
    };
    for (const script of document.querySelectorAll('script[type="application/json"]')) {
      if (!script.textContent.includes(code)) continue;
      const stack = [];
      try { stack.push(JSON.parse(script.textContent)); } catch { continue; }
      while (stack.length) {
        const item = stack.pop();
        if (!item || typeof item !== "object") continue;
        if (item.code === code || item.shortcode === code) {
          const videos = (Array.isArray(item.video_versions) ? item.video_versions : [])
            .filter(v => valid(v?.url)).sort((a, b) => b.height - a.height);
          const limit = parseInt(quality, 10);
          if (videos.length) return (videos.find(v => v.height <= limit) || videos[0]).url;
          if (valid(item.video_url)) return item.video_url;
        }
        for (const value of Object.values(item)) if (value && typeof value === "object") stack.push(value);
      }
    }
    for (const video of document.querySelectorAll("article video")) {
      const src = video.currentSrc || video.src;
      if (!valid(src)) continue;
      const links = video.closest("article").querySelectorAll("a[href]");
      if ([...links].some(a => a.pathname?.match(/^\/(?:reels?|p|tv)\/([\w-]+)\/?$/)?.[1] === code))
        return src;
    }
  }

  chrome.runtime.onMessage.addListener((msg, sender, reply) => {
    if (msg.type === "instagramSource" && msg.url === location.href)
      reply(instagramSource(msg.quality) || null);
  });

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
    if (/^https?:$/.test(location.protocol)) {
      const onVideo = v.currentTime > 0 || !v.paused;
      if (onVideo) {
        e.preventDefault();
        showAt(e.clientX, e.clientY, {
          href: instagramSource() || location.href, kind: "media", filename: "", isMedia: true,
        });
      }
    }
  }, true);
})();
