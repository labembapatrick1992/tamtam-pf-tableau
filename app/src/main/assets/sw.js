// Service worker de la version web : garde l'appli (pas les données) pour l'ouvrir sans connexion.
// Les données chiffrées restent lues sur le réseau, avec la copie de l'appli en secours.
const CACHE = "ttpf-v11"; // changer ce nom force les appareils à reprendre tous les fichiers
const FICHIERS = ["./", "index.html", "config.js", "manifest.webmanifest", "icones/icone-192.png", "icones/icone-512.png"];
self.addEventListener("install", e => { e.waitUntil(caches.open(CACHE).then(c => c.addAll(FICHIERS.map(f => new Request(f, { cache: "reload" })))).then(() => self.skipWaiting())); });
self.addEventListener("activate", e => { e.waitUntil(caches.keys().then(k => Promise.all(k.filter(x => x !== CACHE).map(x => caches.delete(x)))).then(() => self.clients.claim())); });
self.addEventListener("fetch", e => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.origin !== location.origin) return; // données : réseau direct
  // cache: "no-cache" : toujours redemander au serveur, sinon le navigateur ressert l'ancienne page jusqu'à 10 min
  e.respondWith(fetch(e.request, { cache: "no-cache" }).then(r => { const c = r.clone(); caches.open(CACHE).then(x => x.put(e.request, c)); return r; })
    .catch(() => caches.match(e.request).then(r => r || caches.match("index.html"))));
});
