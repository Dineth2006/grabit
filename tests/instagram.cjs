const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const location = new URL("https://www.instagram.com/reels/test/");
let receive;
let scripts = [];
const document = {
  addEventListener() {},
  querySelectorAll(selector) { return selector.startsWith("script") ? scripts : []; },
};
const chrome = { runtime: { onMessage: { addListener(cb) { receive = cb; } } } };
vm.runInNewContext(fs.readFileSync("extension/content.js", "utf8"), {
  document, chrome, window: {}, URL, location,
});
function lookup(url, quality) {
  let result;
  receive({type: "instagramSource", url, quality}, {}, value => result = value);
  return result;
}
const video = "https://a.cdninstagram.com/video.mp4?key=example";
scripts = [{textContent: JSON.stringify({
  path: "/reels/test/", feed: [{code: "other", video_url: video}],
})}];
assert.equal(lookup(location.href), null);
scripts.push({textContent: JSON.stringify({code: "test", video_url:"https://a.cdninstagram.com.example.org/file.mp4"})});
assert.equal(lookup(location.href), null);
scripts.push({textContent: JSON.stringify({items:[{code: "test", video_versions:[
  {height: 720, url: video}, {height: 1080, url: video + "2"},
]}]})});
assert.equal(lookup(location.href, "720p"), video);
assert.equal(lookup(location.href), video + "2");
assert.equal(lookup("https://www.instagram.com/reels/stale/"), undefined);
location.hostname = "instagram.com.example.org";
assert.equal(lookup(location.href), null);
console.log("Instagram content script checks passed");
