'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const html=process.env.RADIO_TEST_HTML || fs.readFileSync(path.join(__dirname,'../index.html'),'utf8');
const code=html.slice(html.indexOf('const bar=document'),html.indexOf("if('serviceWorker'in navigator)"));
class Element extends EventTarget {
  constructor(){super();this.attributes={};this.classList={toggle(){}};this.textContent='';this.paused=true;}
  setAttribute(k,v){this.attributes[k]=v;}
  removeAttribute(k){delete this.attributes[k];}
  hasAttribute(k){return k==='src'?Boolean(this.src):Object.hasOwn(this.attributes,k);}
  load(){}
  pause(){this.paused=true;this.dispatchEvent(new Event('pause'));}
  contains(){return false;}
}
function boot(){
  const window=new EventTarget(),document=new EventTarget(), elements=new Map(), navigator={onLine:true,mediaSession:{setActionHandler(action,cb){this[action]=cb;}}};
  document.visibilityState='visible';
  document.getElementById=id=>{if(!elements.has(id)) elements.set(id,new Element()); return elements.get(id);};
  const player=document.getElementById('player'),playURLs=[],resolvers=[];
  player.play=()=>{player.paused=false;playURLs.push(player.src);
    if(player.pending) return new Promise(resolve=>resolvers.push(resolve));
    return Promise.resolve();
  };
  player.removeAttribute=k=>{if(k==='src')player.src='';};
  let now=1,tickers=0;
  let ctx=vm.createContext({window,document,navigator,player,AbortController,URL,MediaMetadata:class{},Date:{now:()=>now}, statusEl:new Element(), grid:{querySelectorAll(){return[];}}, fav:new Set(), stations:[{id:'id',name:'Station',streams:['https://radio.invalid/cue']},{id:'other',name:'Other',streams:['https://radio.invalid/other']}], links:{}, safeStreamURL:s=>s, render(){},rememberPlayback(){},prioritizeVerifiedStream(){},setTimeout:()=>++tickers,clearTimeout(){},setInterval:()=>++tickers,clearInterval(){},setNow:x=>{now=x;}});
  vm.runInContext('let playback=null;\n'+code,ctx);
  const call=src=>vm.runInContext(src,ctx);
  const start=async()=>{call("play('id')");await new Promise(setImmediate);assert.equal(call('playback.phase'),'playing');};
  const offline=()=>{navigator.onLine=false;window.dispatchEvent(new Event('offline'));};
  const online=()=>{navigator.onLine=true;window.dispatchEvent(new Event('online'));};
  return {window,document,navigator,player,playURLs,resolvers,call,start,offline,online,sleep(){const el=document.getElementById('sleepMinutes');el.value='15';el.dispatchEvent(new Event('change'));}};
}
test('lock-screen Pause during lost connectivity cancels autoplay and retains the sleep clock',async()=>{
  const r=boot();await r.start();r.sleep();r.offline();
  r.navigator.mediaSession.pause();
  assert.equal(r.call('playback.phase'),'paused');
  assert.equal(r.navigator.mediaSession.playbackState,'paused');
  assert.equal(r.document.getElementById('sleepMinutes').value,'15');
  r.online();await new Promise(setImmediate);
  assert.equal(r.playURLs.length,1);
  r.navigator.mediaSession.play();await new Promise(setImmediate);
  assert.equal(r.call('playback.phase'),'playing');
  assert.equal(r.playURLs.length,2);
});
test('a late play promise is ignored after Pause then Stop', async()=>{
 const r=boot();await r.start();r.sleep();r.offline();r.player.pending=true;r.online();
 assert.equal(r.playURLs.length,2);
 r.navigator.mediaSession.pause();
 assert.equal(r.call('playback.phase'),'paused');
 r.navigator.mediaSession.stop();
 r.resolvers[0]();await new Promise(setImmediate);
 assert.equal(r.call('playback'),null);
 assert.equal(r.navigator.mediaSession.playbackState,'none');
 assert.equal(r.document.getElementById('sleepMinutes').value,'0');
 r.online();r.navigator.mediaSession.play();
 await new Promise(setImmediate);assert.equal(r.playURLs.length,2);
});
test('sleep deadline while waiting wins over restored connectivity',async()=>{
 const r=boot();await r.start();r.sleep();r.offline();
 r.call('setNow(900001)');r.online();await new Promise(setImmediate);
 assert.equal(r.call('playback'),null);assert.equal(r.playURLs.length,1);
});
test('a user intentionally resuming while offline waits and reconnects once',async()=>{
 const r=boot();await r.start();r.offline();r.navigator.mediaSession.pause();
 r.navigator.mediaSession.play();await new Promise(setImmediate);
 assert.equal(r.playURLs.length,1);assert.equal(r.call('playback.networkRetry'),true);
 r.online();await new Promise(setImmediate);
 assert.equal(r.call('playback.phase'),'playing');assert.equal(r.playURLs.length,2);
});

test('in-app toggle can pause a reconnect without stopping the session',async()=>{
 const r=boot();await r.start();r.offline();
 const button=r.document.getElementById('togglePlayback');
 assert.equal(button.attributes['aria-disabled'],'false');
 assert.equal(button.textContent,'إيقاف مؤقت');
 button.dispatchEvent(new Event('click'));r.online();
 await new Promise(setImmediate);
 assert.equal(r.call('playback.phase'),'paused');assert.equal(r.playURLs.length,1);
 button.dispatchEvent(new Event('click'));await new Promise(setImmediate);
 assert.equal(r.call('playback.phase'),'playing');assert.equal(r.playURLs.length,2);
});
