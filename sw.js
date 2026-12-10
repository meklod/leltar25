'use strict';
const CACHE='leltar25-pwa-v2';
const base=self.registration.scope;
const app=new URL('index.html',base).href;
const assets=['manifest.webmanifest','leltar-icon-192.png','leltar-icon-512.png','leltar-icon-180.png'].map(x=>new URL(x,base).href);
self.addEventListener('install',e=>e.waitUntil((async()=>{const c=await caches.open(CACHE);await c.addAll([app,...assets].map(u=>new Request(u,{cache:'reload'})));await self.skipWaiting()})()));
self.addEventListener('activate',e=>e.waitUntil((async()=>{for(const k of await caches.keys())if(k.startsWith('leltar25-pwa-')&&k!==CACHE)await caches.delete(k);await self.clients.claim()})()));
self.addEventListener('fetch',e=>{
 const r=e.request,u=new URL(r.url);if(r.method!=='GET'||u.origin!==self.location.origin)return;
 const path=u.origin+u.pathname;
 if(r.mode==='navigate'&&(path===base||path===app)){
  e.respondWith((async()=>{const c=await caches.open(CACHE);try{const response=await fetch(r,{cache:'no-store'});if(response.ok&&response.headers.get('content-type')?.includes('text/html')){await c.put(app,response.clone());return response}throw new Error('Navigation unavailable')}catch(err){const saved=await c.match(app);if(saved)return saved;return new Response('A katalógus most nem elérhető. Próbáld újra online.',{status:503,headers:{'Content-Type':'text/plain; charset=utf-8'}})}})());return;
 }
 if(assets.includes(path)){e.respondWith((async()=>{const c=await caches.open(CACHE);try{const response=await fetch(r);if(response.ok)await c.put(path,response.clone());return response}catch(err){return (await c.match(path))||Response.error()}})())}
});
