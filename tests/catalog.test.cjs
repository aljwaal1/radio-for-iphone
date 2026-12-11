const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const source=fs.readFileSync(require.resolve('../catalog.js'),'utf8');
const URL_BASE='https://aljwaal1.github.io/radio-for-iphone/';
const row=(url,verifiedAt='2026-12-10T12:00:00Z')=>({url,verifiedAt});
const feed=stations=>({version:1,stations});
const a=row('https://audio.example/a');const b=row('https://audio.example/b');
function setup({saved, replies}){
  let raw=saved?JSON.stringify(saved):null;
  const calls=[],updates=[];
  const ctx=vm.createContext({URL,AbortController,setTimeout,clearTimeout,location:new URL(URL_BASE),localStorage:{getItem:()=>raw,setItem:(_,v)=>{raw=v;}},fetch:async(url)=>{calls.push(url);const r=replies.shift();if(r instanceof Error)throw r;return {ok:r!==null,json:async()=>r};}});
  vm.runInContext(source,ctx);
  const api=ctx.createLinkCatalog({getIds:()=>['a','b'],onUpdated:v=>updates.push(v)});
  return {api,calls,updates,read:()=>JSON.parse(raw)};
}
test('partial feed updates only stations with newer verified timestamps',async()=>{
  const next=row('https://audio.example/new-a','2026-12-11T12:00:00Z');
  const {api,read}=setup({saved:feed({a,b}),replies:[feed({a:next})]});
  assert.equal(await api.refresh(true),'ok');
  assert.deepEqual(read(),feed({a:next,b}));
});
test('rollbacks and invalid empty responses preserve the last good selection',async()=>{
  const stale=row('https://audio.example/stale','2026-12-09T12:00:00Z');
  const {api,read}=setup({saved:feed({a,b}),replies:[feed({b:stale}),feed({a:{url:'javascript:0',verifiedAt:a.verifiedAt}})]});
  assert.equal(await api.refresh(true),'ok');
  assert.equal(await api.refresh(true),'offline');
  assert.deepEqual(read(),feed({a,b}));
});
test('first use falls back to the shipped feed if remote returns an unusable payload',async()=>{
  const {api,read,calls}=setup({replies:[feed({unknown:a}),feed({a,b})]});
  assert.equal(await api.refresh(true),'ok');
  assert.deepEqual(read(),feed({a,b}));
  assert.equal(calls[1],'./streams.v1.json');
});
test('with no hardware storage the in-session cache still survives partial feed and fetch errors',async()=>{
  const updates=[];
  const replies=[feed({a,b}),feed({b:row('https://audio.example/new-b','2026-12-12T12:00:00Z')}),null];
  const ctx=vm.createContext({URL,AbortController,setTimeout,clearTimeout,location:new URL(URL_BASE),localStorage:{getItem(){throw Error();},setItem(){throw Error();}},fetch:async()=>{const r=replies.shift();return {ok:r!==null,json:async()=>r};}});
  vm.runInContext(source,ctx);
  const api=ctx.createLinkCatalog({getIds:()=>['a','b'],onUpdated:v=>updates.push(v)});
  assert.equal(await api.refresh(true),'ok');
  assert.equal(await api.refresh(true),'ok');
  assert.equal(await api.refresh(true),'offline');
  assert.equal(api.cached().a.url,a.url);
  assert.equal(updates[1].a.url,a.url);
});
test('a newly verified endpoint gets first retry without replaying a failed current endpoint',()=>{
  const ctx=vm.createContext({URL,location:new URL(URL_BASE)});
  vm.runInContext(source,ctx);
  const items=[a.url,b.url,'https://audio.example/c'];
  ctx.prioritizeVerifiedStream(items,1,items[2]);
  assert.deepEqual(items,[a.url,'https://audio.example/c',b.url]);
  ctx.prioritizeVerifiedStream(items,2,items[1]);
  assert.deepEqual(items,[a.url,'https://audio.example/c',b.url]);
  ctx.prioritizeVerifiedStream(items,3,'https://audio.example/new');
  assert.equal(items[3],'https://audio.example/new');
});
