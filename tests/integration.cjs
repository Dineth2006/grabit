const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const local = {}, session = {};
const storage = obj => ({
  get: async () => ({...obj}),
  set: async fields => Object.assign(obj, fields),
  remove: async field => delete obj[field],
});
let reloads = 0, action = "", contexts = [], marker = null, installType = "development";
let report, opened;
const chrome = {
  storage:{ local:storage(local),session:storage(session) },
  alarms:{ onAlarm:{addListener(){}}, create(){} },
  tabs:{ async create({url}){opened=url;} },
  runtime:{
    id:"test",getURL:x=>"chrome-extension://test/"+x,
    getManifest:()=>({version:"1.3.0"}), getContexts:async()=>contexts,
    reload:()=>reloads++,
  },
  management:{ getSelf:async()=>({installType}) },
};
const ctx = vm.createContext({
  chrome, navigator:{userAgent:"Mozilla/5.0 Edg/134"}, setInterval(){},
  cachedPort:null, handling:new Set(), findPort:async()=>8787,
  async fetch(url){
    if(url.endsWith("grabit-bundle.json") && !marker) throw new Error("unbundled");
    return {json:async()=>({version:marker})};
  },
  async api(port,path,data){
    assert.equal(path,"/api/browser");
    report=data;
    return {ok:true,version:"1.4.0",prompts:false,command:action};
  },
});
vm.runInContext(fs.readFileSync("extension/integration.js","utf8"),ctx);
(async()=>{
  await ctx.checkConnection();
  assert.equal(report.browser,"edge");
  ctx.navigator.userAgent = "Mozilla/5.0 (X11; Linux x86_64) Chrome/138";
  ctx.navigator.userAgentData = {brands:[{brand:"Chromium"}]};
  assert.equal(ctx.detectedBrowser(),"chromium");
  ctx.navigator.userAgentData.brands.push({brand:"Google Chrome"});
  assert.equal(ctx.detectedBrowser(),"chrome");
  assert.equal(local.desktopPrompts,false);
  assert.equal(reloads,0);
  local.browserName="gx";
  action="manage";
  await ctx.checkConnection();
  assert.equal(report.browser,"gx");
  assert.equal(opened,"chrome://extensions/?id=test");
  action="";
  installType="normal";
  marker="1.4.0";
  await ctx.checkConnection();
  assert.equal(reloads,0);
  installType="development";
  contexts=[{documentUrl:chrome.runtime.getURL("confirm.html?id=1")}];
  await ctx.checkConnection();
  assert.equal(reloads,0);
  contexts=[];
  await ctx.checkConnection();
  await ctx.checkConnection();
  assert.equal(reloads,1);
  action="repair";
  await ctx.checkConnection();
  assert.equal(reloads,2);
  console.log("Connection, repair and safe reload checks passed");
})().catch(error=>{console.error(error);process.exitCode=1;});
