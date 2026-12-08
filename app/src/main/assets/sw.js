// Service worker de la version web : garde l'appli (pas les données) pour l'ouvrir sans connexion.
// Les données chiffrées restent lues sur le réseau, avec la copie de l'appli en secours.
const CACHE = "ttpf-v1";
const FICHIERS = ["./", "index.html", "config.js", "manifest.webmanifest", "icones/icone-192.png", "icones/icone-512.png"];
self.addEventListener("install", e => { e.waitUntil(caches.open(CACHE).then(c => c.addAll(FICHIERS)).then(() => self.skipWaiting())); });
self.addEventListener("activate", e => { e.waitUntil(caches.keys().then(k => Promise.all(k.filter(x => x !== CACHE).map(x => caches.delete(x)))).then(() => self.clients.claim())); });
self.addEventListener("fetch", e => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.origin !== location.origin) return; // données : réseau direct
  e.respondWith(fetch(e.request).then(r => { const c = r.clone(); caches.open(CACHE).then(x => x.put(e.request, c)); return r; })
    .catch(() => caches.match(e.request).then(r => r || caches.match("index.html"))));
});
