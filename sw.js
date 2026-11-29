// Bo cong cu QC xuong - luu san cac trang de mo duoc khi mat mang.
// Cach hoat dong: co mang thi lay ban moi nhat va cap nhat kho luu; mat mang thi dung ban da luu.
const KHO = 'qcx-v1';
const TRANG = ['./', 'index.html', 'manifest.webmanifest', 'icons/icon-192.png', 'cong-cu/tinh-toan.html', 'cong-cu/marking-pro.html', 'cong-cu/pdf-xuong.html', 'cong-cu/ve-cad.html', 'cong-cu/thep-3d.html', 'cong-cu/nha-3d.html'];
self.addEventListener('install', e => { e.waitUntil(caches.open(KHO).then(c => Promise.all(TRANG.map(u => c.add(u).catch(() => null)))).then(() => self.skipWaiting())); });
self.addEventListener('activate', e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== KHO).map(k => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener('fetch', e => {
  const r = e.request; if (r.method !== 'GET' || new URL(r.url).origin !== location.origin) return;
  e.respondWith(fetch(r).then(res => { if (res && res.ok) { const cp = res.clone(); caches.open(KHO).then(c => c.put(r, cp)); } return res; }).catch(() => caches.match(r, { ignoreSearch: true }).then(m => m || caches.match('index.html'))));
});
