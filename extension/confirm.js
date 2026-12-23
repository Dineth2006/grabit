const id = Number(new URLSearchParams(location.search).get("id"));
const buttons = document.querySelectorAll("button");
const statusLine = document.querySelector("#status");

async function init() {
  const { theme } = await chrome.storage.local.get("theme");
  document.documentElement.classList.toggle("dark",
    theme === "dark" || (theme !== "light" && matchMedia("(prefers-color-scheme: dark)").matches));
  const [item] = await chrome.downloads.search({ id });
  if (!item?.paused || item.state !== "in_progress") throw new Error("This download is no longer paused.");
  const url = new URL(item.finalUrl || item.url);
  const name = item.filename?.split(/[\\/]/).pop() || url.pathname.split("/").pop() || "Unknown file";
  document.querySelector("#name").textContent = name.replace(/[\u202a-\u202e\u2066-\u2069]/gi, "");
  document.querySelector("#source").textContent = url.origin;
  document.querySelector("#size").textContent = item.totalBytes > 0
    ? new Intl.NumberFormat().format(item.totalBytes) + " bytes" : "Unknown size";
  for (const button of buttons) {
    button.disabled = false;
    button.onclick = async event => {
      if (!event.isTrusted || button.disabled) return;
      buttons.forEach(b => b.disabled = true);
      try {
        const result = await chrome.runtime.sendMessage({ type: "decide", id, choice: button.id });
        if (result?.ok) return window.close();
        statusLine.textContent = result?.error || "Check your browser downloads.";
      } catch {
        statusLine.textContent = "Check GrabIt and the browser downloads list before retrying.";
      }
      buttons.forEach(b => b.disabled = false);
    };
  }
}
init().catch(error => { statusLine.textContent = error.message; });
