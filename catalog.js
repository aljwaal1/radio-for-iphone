'use strict';
function safeStreamURL(value){
  if(typeof value!=='string'||!value.trim()||value.length>2048)return null;
  try{
    const url=new URL(value,location.href);
    const local=/^(localhost|127\.0\.0\.1|\[::1\])$/.test(url.hostname)&&url.origin===location.origin;
    return (url.protocol==='https:'||(url.protocol==='http:'&&local))&&!url.username&&!url.password&&!url.hash
      ?url.href:null;
  }catch(_){return null;}
}
// Promote newly verified links only at the next attempt; never interrupt healthy audio.
function prioritizeVerifiedStream(streams,next,value){
  const url=safeStreamURL(value);
  if(!url)return;
  const index=streams.indexOf(url);
  if(index>=0&&index<=next)return;
  if(index>next)streams.splice(index,1);
  streams.splice(next,0,url);
}
function createLinkCatalog({getIds,onUpdated}){
  const storageKey='radio-jordan-stream-feed-v1';
  let pending=null,lastSync=-Infinity;
  const minInterval=5*60*1000;
  // The feed-only branch avoids rebuilding Pages for each audio URL change.
  const published=location.hostname==='aljwaal1.github.io'&&location.pathname.startsWith('/radio-for-iphone/');
  const remoteFeed='https://raw.githubusercontent.com/aljwaal1/radio-for-iphone/radio-link-feed/streams.v1.json';
  function decode(data){
    if(data?.version!==1||!data.stations||Array.isArray(data.stations)||typeof data.stations!=='object')return null;
    const result=Object.create(null);
    for(const id of getIds()){
      const entry=data.stations[id];
      const url=safeStreamURL(entry?.url);
      if(url&&typeof entry.verifiedAt==='string'&&Number.isFinite(Date.parse(entry.verifiedAt)))
        result[id]={url,verifiedAt:entry.verifiedAt};
    }
    return result;
  }
  function fromStorage(){
    try{return decode(JSON.parse(localStorage.getItem(storageKey)))||Object.create(null);}
    catch(_){return Object.create(null);}
  }
  let lastGood=fromStorage();
  function cached(){return lastGood;}
  async function fetchFeed(url){
    const controller=new AbortController();
    const timeout=setTimeout(()=>controller.abort(),6500);
    try{
      const response=await fetch(url,{cache:'no-store',signal:controller.signal});
      if(!response.ok)return null;
      const decoded=decode(await response.json());
      return decoded&&Object.keys(decoded).length?decoded:null;
    }catch(_){return null;}
    finally{clearTimeout(timeout);}
  }
  function refresh(force=false){
    if(pending)return pending;
    if(!force&&Date.now()-lastSync<minInterval)return Promise.resolve('skipped');
    pending=(async()=>{
      lastSync=Date.now();
      let decoded=published?await fetchFeed(remoteFeed):null;
      // Do not write a bundled fallback over an already known remote catalogue.
      if(!decoded&&(!published||!Object.keys(lastGood).length))decoded=await fetchFeed('./streams.v1.json');
      if(!decoded)return 'offline';
      const next=Object.assign(Object.create(null),lastGood);
      let changed=false;
      for(const [id,entry] of Object.entries(decoded)){
        if(!next[id]||Date.parse(entry.verifiedAt)>Date.parse(next[id].verifiedAt)){
          next[id]=entry;
          changed=true;
        }
      }
      if(changed){
        lastGood=next;
        try{localStorage.setItem(storageKey,JSON.stringify({version:1,stations:next}));}catch(_){}
        onUpdated(next);
      }
      return 'ok';
    })().finally(()=>{pending=null;});
    return pending;
  }
  return {cached,refresh};
}

const SAVED_DIRECTORY_LIMIT=80;
const DIRECTORY_CATEGORIES=new Set(['talk','music','news','quran']);
function savedDirectoryRecord(record){
  if(!record || typeof record.id!=='string'||!/^api-[a-z0-9-]{1,60}$/i.test(record.id))return null;
  const name=typeof record.name==='string'?record.name.trim().slice(0,80):'';
  const category=DIRECTORY_CATEGORIES.has(record.category)?record.category:'talk';
  if(typeof record.url!=='string'||!/^https:\/\//i.test(record.url))return null;
  const url=safeStreamURL(record.url);
  return name&&url?{id:record.id,name,url,category}:null;
}
function restoreSavedDirectory(records,favorites,recent,knownIds){
  const selected=new Set([...favorites,...recent]);
  const seen=new Set(knownIds);
  const result=[];
  for(const record of Array.isArray(records)?records.slice(0,SAVED_DIRECTORY_LIMIT):[]){
    const entry=savedDirectoryRecord(record);
    if(!entry||!selected.has(entry.id)||seen.has(entry.id))continue;
    seen.add(entry.id);
    result.push({id:entry.id,name:entry.name,category:entry.category,emoji:'📡',color:'#475569',
      freq:'من دليل المحطات',queries:[entry.name],streams:[entry.url],status:'unknown',fromDirectory:true});
  }
  return result;
}
function directoryStoragePayload(stations,favorites,recent){
  const result=[];
  for(const id of new Set([...favorites,...recent])){
    const station=stations.get(id);
    if(!station?.fromDirectory)continue;
    const record=savedDirectoryRecord({id,name:station.name,url:station.streams?.[0],category:station.category});
    if(record)result.push(record);
    if(result.length>=SAVED_DIRECTORY_LIMIT)break;
  }
  return result;
}
