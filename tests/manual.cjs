const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const manifest = JSON.parse(fs.readFileSync("extension/manifest.json"));
assert(manifest.permissions.includes("downloads"));
let receive, created, changed;
const adds = [], prompts = [], paused = [], cancelled = [], resumed = [];
const live = new Map(), session = {};
const prefs = {route_all:true, route_sites:["example.org"]};
const chrome = {
  runtime: {id:"test", getURL:path=>"chrome-extension://test/"+path, onMessage:{addListener(fn){receive=fn;}}},
  action: {onClicked:{addListener(){}},setBadgeText(){},setBadgeBackgroundColor(){}},
  storage:{
    local:{async get(){return prefs;}},
    session:{
      async get(k){return {[k]:session[k]};},
      async set(values){Object.assign(session, values);},
      async remove(k){delete session[k];},
    },
  },
  windows:{async create(opts){prompts.push(opts.url);}},
  downloads:{
    onCreated:{addListener(fn){created=fn;}},
    onChanged:{addListener(fn){changed=fn;}},
    async search({id}){return live.has(id)?[live.get(id)]:[];},
    async pause(id){paused.push(id); live.get(id).paused=true;},
    async cancel(id){cancelled.push(id); live.delete(id);},
    async resume(id){resumed.push(id); live.get(id).paused=false;},
  },
};
async function fetch(url, opts) {
  if(url.endsWith("/api/add")) adds.push(JSON.parse(opts.body));
  return {json:async()=>({ok:true,downloads:[]})};
}
vm.runInNewContext(fs.readFileSync("extension/background.js","utf8"),
  {chrome, fetch, AbortSignal, setInterval(){}, importScripts(){}});
const send = (msg,id="test",url="") => new Promise(resolve=>receive(msg,{id,url},resolve));
const decide = (id,choice) => send({type:"decide",id,choice},"test",chrome.runtime.getURL("confirm.html?id="+id));
function item(id, props={}) {
  const d = {id, state:"in_progress", paused:false, startTime:new Date().toISOString(),
    url:"https://example.org/file.zip",filename:"C:\\Downloads\\file.zip", danger:"safe", ...props};
  live.set(id,d);
  return {...d};
}
(async()=>{
  for (let i=0; i<40; i++) await created(item(100+i,{startTime:new Date(0).toISOString()}));
  for(const props of [{state:"complete"},{state:"interrupted"},{paused:true},{danger:"dangerous"},
    {startTime:"invalid"},{url:"blob:example"},{incognito:true},{byExtensionId:"other"}])
    await created(item(0,props));
  prefs.askBeforeDownload=false;
  await created(item(1));
  prefs.askBeforeDownload=true;
  prefs.desktopPrompts=false;
  await created(item(1));
  prefs.desktopPrompts=true;
  assert.deepEqual(paused,[]);
  const fresh=item(2);
  await Promise.all([created(fresh),created(fresh)]);
  assert.deepEqual(paused,[2]);
  assert.equal(prompts.length,1);
  assert.equal(adds.length,0);
  assert.equal((await send({type:"decide",id:2,choice:"grabit"})).ok,false);
  assert.equal((await decide(2,"cancel")).ok,true);
  assert.deepEqual(cancelled,[2]);
  await created(item(3));
  await decide(3,"browser");
  assert.deepEqual(resumed,[3]);
  await created(item(4));
  live.get(4).state="complete";
  assert.equal((await decide(4,"grabit")).ok,false);
  await created(item(5));
  changed({id:5,paused:{current:false}});
  assert.equal((await decide(5,"grabit")).ok,false);
  await created(item(6)); // No decision, like closing the window
  assert.equal(live.get(6).paused,true);
  assert.equal(adds.length,0);
  await created(item(7));
  await Promise.all([decide(7,"grabit"),decide(7,"grabit")]);
  assert.equal((await decide(7,"grabit")).ok,false);
  assert.equal(adds.length,1);
  assert.equal(adds[0].intent,"manual");
  assert.equal(adds[0].filename,"file.zip");
  assert.deepEqual(cancelled,[2,7]);
  const request={type:"add",url:"https://example.org/demo.zip"};
  assert.equal((await send(request)).ok,false);
  request.intent="manual";
  assert.equal((await send(request,"other")).ok,false);
  assert.equal((await send(request)).ok,true);
  assert.equal(adds.length,2);
  console.log("Download confirmation, history replay and manual link checks passed");
})().catch(e=>{console.error(e);process.exitCode=1});
