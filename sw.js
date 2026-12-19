const PREFIX='radio-jordan-pro-';
const CACHE=PREFIX+'shell-v14-pause-reconnect';
const ASSETS=['./','./index.html','./explapp-base.v1.css','./explapp-ios.v1.css','./stations.js','./catalog.js','./manifest.json','./icon-192.svg','./icon-512.svg'];
self.addEventListener('install',event=>{
  event.waitUntil(caches.open(CACHE).then(cache=>cache.addAll(ASSETS)));
  // Don't replace the controlling worker mid-broadcast.
});
self.addEventListener('activate',event=>{
  event.waitUntil((async()=>{
    const keys=await caches.keys();
    await Promise.all(keys.filter(key=>key.startsWith(PREFIX)&&key!==CACHE).map(key=>caches.delete(key)));
    await self.clients.claim();
  })());
});
self.addEventListener('fetch',event=>{
  const {request}=event;
  const url=new URL(request.url);
  if(request.method!=='GET'||url.origin!==location.origin||!url.href.startsWith(self.registration.scope))return;
  if(request.destination==='audio'||request.destination==='video'||request.headers.has('range'))return;
  const assets=ASSETS.map(path=>new URL(path,self.registration.scope).href);
  if(!assets.includes(url.href)&&request.mode!=='navigate')return;
  event.respondWith(fetch(request).catch(async()=>{
    const cache=await caches.open(CACHE);
    return (await cache.match(request))||(request.mode==='navigate'
      ?(await cache.match(new URL('./index.html',self.registration.scope).href)):null)||Response.error();
  }));
});
