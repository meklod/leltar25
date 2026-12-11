'use strict';
const CACHE='leltar25-pwa-v422';
const base=self.registration.scope;
const app=new URL('index.html',base).href;
const assets=['manifest.webmanifest','leltar-icon-192.png','leltar-icon-512.png','leltar-icon-180.png'].map(x=>new URL(x,base).href);
const dataFiles=['catalog-live.json','sync-status.json'].map(x=>new URL(x,base).href);
async function cacheJSON(path,response,cache){
 if(!response.ok)return;
 try{
  const d=await response.clone().json();
  const stamp=Date.parse(path.endsWith('catalog-live.json')?d.updated_at:d.checked_at);
  if(!Number.isFinite(stamp))return;
  if(path.endsWith('catalog-live.json')&&(!Array.isArray(d.items)||(!d.items.length&&d.schema!==2)))return;
  if(path.endsWith('sync-status.json')&&!['success','failure'].includes(d.outcome))return;
  const previous=await cache.match(path);
  if(previous){try{const old=await previous.json();const oldStamp=Date.parse(path.endsWith('catalog-live.json')?old.updated_at:old.checked_at);if(oldStamp>stamp)return}catch(e){}}
  await cache.put(path,response.clone());
 }catch(e){}
}
self.addEventListener('install',e=>e.waitUntil((async()=>{
 const c=await caches.open(CACHE);
 await c.addAll([app,...assets].map(u=>new Request(u,{cache:'reload'})));
 await Promise.allSettled(dataFiles.map(async u=>{const r=await fetch(u,{cache:'no-store'});await cacheJSON(u,r,c)}));
 await self.skipWaiting();
})()));
self.addEventListener('activate',e=>e.waitUntil((async()=>{for(const k of await caches.keys())if(k.startsWith('leltar25-pwa-')&&k!==CACHE)await caches.delete(k);await self.clients.claim()})()));
self.addEventListener('fetch',e=>{
 const r=e.request,u=new URL(r.url);if(r.method!=='GET'||u.origin!==self.location.origin)return;
 const path=u.origin+u.pathname;
 if(r.mode==='navigate'&&(path===base||path===app)){
  e.respondWith((async()=>{const c=await caches.open(CACHE);try{const response=await fetch(r,{cache:'no-store'});if(response.ok&&response.headers.get('content-type')?.includes('text/html')){await c.put(app,response.clone());return response}throw new Error('Navigation unavailable')}catch(err){const saved=await c.match(app);if(saved)return saved;return new Response('A katalógus most nem elérhető. Próbáld újra online.',{status:503,headers:{'Content-Type':'text/plain; charset=utf-8'}})}})());return;
 }
 if(dataFiles.includes(path)){
  e.respondWith((async()=>{const c=await caches.open(CACHE);try{const response=await fetch(r,{cache:'no-store'});if(!response.ok)throw Error('Data unavailable');await cacheJSON(path,response,c);return (await c.match(path))||response}catch(err){return (await c.match(path))||new Response('{}',{status:503,headers:{'Content-Type':'application/json'}})}})());return;
 }
 if(u.pathname.startsWith(new URL('assets/previews/',base).pathname)){
  e.respondWith((async()=>{const c=await caches.open(CACHE),saved=await c.match(r);if(saved)return saved;const response=await fetch(r);if(response.ok)await c.put(r,response.clone()).catch(()=>{});return response})());return;
 }
 if(assets.includes(path)){e.respondWith((async()=>{const c=await caches.open(CACHE);try{const response=await fetch(r);if(response.ok)await c.put(path,response.clone());return response}catch(err){return (await c.match(path))||Response.error()}})())}
});
