"use strict";
const VERSION="sugio-shell-group-v1";
const SHELL=["/","/static/style.css","/static/app.js","/static/manifest.webmanifest","/static/icon.svg"];
self.addEventListener("install",e=>e.waitUntil(caches.open(VERSION).then(c=>c.addAll(SHELL)).then(()=>self.skipWaiting())));
self.addEventListener("activate",e=>e.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith("sugio-shell-")&&k!==VERSION).map(k=>caches.delete(k)))).then(()=>self.clients.claim())));
self.addEventListener("fetch",e=>{
 const u=new URL(e.request.url);
 if(e.request.method!=="GET"||u.origin!==self.location.origin||!SHELL.includes(u.pathname))return;
 e.respondWith(fetch(e.request).catch(()=>caches.match(u.pathname).then(response=>response||Response.error())));
});
