/* Okaeshi offline support: keeps the app usable without internet */
const V='okaeshi-v4';
const CORE=['./','./index.html','./favicon.svg','./manifest.webmanifest','./icon-192.png','./icon-512.png','./apple-touch-icon.png','./promptpay.png','./truemoney.png'];
const SKIP=/tesseract|tessdata|goatcounter|zgo\.at|frankfurter/;
self.addEventListener('install',e=>{e.waitUntil(caches.open(V).then(c=>c.addAll(CORE)).then(()=>self.skipWaiting()))});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!=V).map(k=>caches.delete(k)))).then(()=>self.clients.claim()))});
self.addEventListener('fetch',e=>{const r=e.request;if(r.method!='GET'||SKIP.test(r.url))return;const u=new URL(r.url);
 if(r.mode=='navigate'){e.respondWith(fetch(new Request(r.url,{cache:'no-cache',credentials:'same-origin'})).then(res=>{const c=res.clone();caches.open(V).then(x=>x.put('./index.html',c));return res}).catch(()=>caches.match('./index.html')));return}
 if(u.origin==location.origin&&u.pathname.endsWith('/news.json')){e.respondWith(fetch(r).then(res=>{const c=res.clone();caches.open(V).then(x=>x.put('./news.json',c));return res}).catch(()=>caches.match('./news.json')));return}
 const ok=u.origin==location.origin||/fonts\.(googleapis|gstatic)\.com|cdn\.jsdelivr\.net\/npm\/jsqr/.test(r.url);if(!ok)return;
 e.respondWith(caches.open(V).then(c=>c.match(r).then(hit=>{const net=fetch(r).then(res=>{if(res&&(res.ok||res.type=='opaque'))c.put(r,res.clone());return res}).catch(()=>hit);return hit||net})))});
