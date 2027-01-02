// Bo cong cu QC xuong - luu san cac trang de mo duoc khi mat mang.
// Cach hoat dong: thu lay ban moi tren mang trong 3 giay; mang cham hoac mat mang thi dung ngay ban da luu
// (ban moi van duoc tai ngam va luu lai cho lan mo sau).
const KHO = 'qcx-v37', CHO_MS = 3000;
const TRANG = ['./', 'index.html', 'manifest.webmanifest', 'icons/icon-192.png', 'font/be-vietnam-pro-400.woff2', 'font/be-vietnam-pro-600.woff2', 'cong-cu/tinh-toan.html', 'cong-cu/marking-pro.html', 'cong-cu/pdf-xuong.html', 'cong-cu/ve-cad.html', 'cong-cu/thep-3d.html', 'cong-cu/nha-3d.html', 'cong-cu/khoi-3d.html', 'cong-cu/vat-tu.html', 'cong-cu/bai-hoc.html', 'cong-cu/khai-trien.html', 'cong-cu/kiem-moi-han.html', 'cong-cu/phieu-loi.html', 'cong-cu/co-khi.html', 'cong-cu/ky-thuat-han.html', 'cong-cu/do-kich-thuoc.html', 'cong-cu/son.html', 'cong-cu/nde.html', 'cong-cu/dong-hang.html', 'cong-cu/dung-cu-do.html', 'cong-cu/tra-cuu.html', 'cong-cu/nghiem-thu.html', 'cong-cu/ket-cau.html', 'cong-cu/dung-sai.html'];
self.addEventListener('install', e => { e.waitUntil(caches.open(KHO).then(c => Promise.all(TRANG.map(u => c.add(u).catch(() => null)))).then(() => self.skipWaiting())); });
self.addEventListener('activate', e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== KHO).map(k => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener('fetch', e => {
  const r = e.request; if (r.method !== 'GET' || new URL(r.url).origin !== location.origin) return;
  e.respondWith((async () => {
    const kho = await caches.open(KHO), daLuu = await kho.match(r, { ignoreSearch: true });
    const mang = fetch(r).then(res => { if (res && res.ok) kho.put(r, res.clone()); return res; });
    if (!daLuu) return mang.catch(() => kho.match('index.html'));
    const cho = new Promise(ok => setTimeout(() => ok(null), CHO_MS));
    const kq = await Promise.race([mang.catch(() => null), cho]);
    if (kq && kq.ok) return kq;
    e.waitUntil(mang.catch(() => null));
    return daLuu;
  })());
});
