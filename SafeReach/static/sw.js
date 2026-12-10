/* sw.js - service worker: keeps the app pages working without internet. */
const CACHE = "safereach-v3";
const SHELL = [
  "/", "/map", "/alert",
  "/static/css/style.css", "/static/js/app.js",
  "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css",
  "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"
];

self.addEventListener("install", event => {
  // Save the main pages; a failed file must not stop the install.
  event.waitUntil(caches.open(CACHE).then(c => Promise.all(SHELL.map(u => c.add(u).catch(() => {})))));
  self.skipWaiting();
});

self.addEventListener("activate", event => {
  event.waitUntil(caches.keys()
    .then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener("fetch", event => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  // data, admin and account pages are never cached here (they hold private information)
  if (url.pathname.startsWith("/api/") || url.pathname.startsWith("/admin") ||
      ["/login", "/register", "/account", "/logout"].includes(url.pathname)) return;

  // Map tiles: use the saved copy if we have one, otherwise download and keep it.
  if (url.hostname.endsWith("tile.openstreetmap.org")) {
    event.respondWith(caches.match(req).then(hit => hit || fetch(req).then(res => {
      if (res.ok) { const copy = res.clone(); caches.open(CACHE).then(c => c.put(req, copy)); }
      return res;
    }).catch(() => Response.error())));
    return;
  }

  // Everything else: try the network first, fall back to the saved copy when offline.
  event.respondWith(fetch(req).then(res => {
    if (res.ok && (res.type === "basic" || url.hostname === "unpkg.com")) {
      const copy = res.clone();
      caches.open(CACHE).then(c => c.put(req, copy));
    }
    return res;
  }).catch(() => caches.match(req, {ignoreSearch: true}).then(hit => hit || caches.match("/") || new Response("Offline", {status: 503}))));
});
