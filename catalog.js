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
  function cached(){
    try{return decode(JSON.parse(localStorage.getItem(storageKey)))||Object.create(null);}
    catch(_){return Object.create(null);}
  }
  function refresh(force=false){
    if(pending)return pending;
    if(!force&&Date.now()-lastSync<minInterval)return Promise.resolve('skipped');
    const controller=new AbortController();
    pending=(async()=>{
      lastSync=Date.now();
      const timeout=setTimeout(()=>controller.abort(),6500);
      try{
        let response;
        if(published){
          response=await fetch(remoteFeed,{cache:'no-store',signal:controller.signal}).catch(()=>null);
          // Use the shipped catalogue only until an enabled feed has been received.
          if(!response?.ok && Object.keys(cached()).length)throw new Error('remote feed unavailable');
        }
        if(!response?.ok)response=await fetch('./streams.v1.json',{cache:'no-store',signal:controller.signal});
        if(!response.ok)throw new Error('link feed unavailable');
        const decoded=decode(await response.json());
        if(!decoded)throw new Error('invalid link feed');
        try{localStorage.setItem(storageKey,JSON.stringify({version:1,stations:decoded}));}catch(_){}
        onUpdated(decoded);
        return 'ok';
      }catch(_){return 'offline';}
      finally{clearTimeout(timeout);}
    })().finally(()=>{pending=null;});
    return pending;
  }
  return {cached,refresh};
}
