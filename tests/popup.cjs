const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const url = "https://example.org/playlist";
const elements = {};
function element(id) {
  return elements[id] ||= {
    value: "", textContent: id === "add" ? "Start download" : "",
    validity: { valid: true },
    addEventListener(event, handler) { this[event] = handler; },
  };
}
let poll, respond, adds = 0;
const list = { ok: true, reviews: [], downloads: [] };
const chrome = {
  tabs: { query: async () => [{ url }] },
  storage: { local: { get: async () => ({}) } },
  runtime: {
    getManifest: () => ({ version: "1.4.1" }),
    sendMessage: async msg => {
      if (msg.type === "list") return list;
      if (msg.type !== "add") return { ok: false };
      adds++;
      return new Promise(resolve => { respond = resolve; });
    },
  },
};
async function openPopup() {
  vm.runInNewContext(fs.readFileSync("extension/popup.js", "utf8"), {
    chrome, URL, document: { getElementById: element, documentElement: { classList: { toggle() {} } } },
    matchMedia: () => ({}), setInterval: fn => { poll = fn; },
    setTimeout() {}, clearTimeout() {},
  });
  await new Promise(resolve => setImmediate(resolve));
}
(async () => {
  await openPopup();
  const click = () => elements.add.onclick({ isTrusted: true });
  const first = click();
  assert.match(elements.jobs.innerHTML, /Checking download info/);
  await click();
  assert.equal(adds, 1);
  list.reviews = [{ url, state: "checking" }];
  respond({ ok: true, review: true });
  await first;
  list.reviews[0].state = "choosing";
  await openPopup();
  assert.match(elements.jobs.innerHTML, /Waiting for your selection/);
  assert.equal(elements.add.disabled, true);
  await click();
  assert.equal(adds, 1);
  list.reviews = [];
  list.downloads = [{ state: "running", filename: "Clip", done: 10, progress: .5 }];
  await poll();
  assert.match(elements.jobs.innerHTML, /50%/);
  assert.doesNotMatch(elements.jobs.innerHTML, /Waiting/);
  assert.equal(elements.add.disabled, false);
  console.log("Popup progress and duplicate submission checks passed");
})().catch(error => { console.error(error); process.exitCode = 1; });
