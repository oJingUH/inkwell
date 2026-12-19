/* Inkwell service worker — app shell stale-while-revalidate, /api/* never cached. */
const CACHE = 'inkwell-shell-v19';
const SHELL = [
  '/',
  '/style.css',
  '/app.js',
  '/mascot.js',
  '/manifest.webmanifest',
  '/assets/inky-sheet.png',
  '/assets/inky.json',
  '/assets/characters/inky.json',
  '/assets/characters/mochi.json',
  '/assets/characters/bloop.json',
  '/assets/characters/watt.json',
  '/assets/characters/pip.json',
  '/assets/characters/mochi.png',
  '/assets/characters/bloop.png',
  '/assets/characters/watt.png',
  '/assets/characters/pip.png',
  '/icons/icon-192.png',
  '/icons/icon-512.png'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE)
      .then((c) => c.addAll(SHELL))
      .catch(() => {})
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith('/api/')) return; // network only, never cached
  const isAsset = url.pathname.startsWith('/assets/') || url.pathname.startsWith('/icons/');

  if (isAsset) {
    // cache-first for static assets
    event.respondWith(
      caches.match(req).then((hit) => hit || fetch(req).then((res) => {
        if (res && res.ok) {
          const copy = res.clone();
          caches.open(CACHE).then((c) => c.put(req, copy)).catch(() => {});
        }
        return res;
      }))
    );
    return;
  }

  // stale-while-revalidate for the shell
  event.respondWith(
    caches.match(req).then((hit) => {
      const network = fetch(req).then((res) => {
        if (res && res.ok) {
          const copy = res.clone();
          caches.open(CACHE).then((c) => c.put(req, copy)).catch(() => {});
        }
        return res;
      }).catch(() => hit);
      return hit || network;
    })
  );
});
