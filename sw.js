// Keeps a copy of the page itself, to open without a network. The network's copy comes first, so that an update shows at once.

const FILES = ["./", "style.css", "app.js", "files.js", "level.js", "vendor/codemirror.css", "vendor/codemirror.js", "vendor/marked.esm.js"];
addEventListener("install", (event) => event.waitUntil(caches.open("levelmd").then((cache) => cache.addAll(FILES)).then(() => skipWaiting())));
addEventListener("activate", (event) => event.waitUntil(clients.claim()));
addEventListener("fetch", (event) => {
  if (event.request.method !== "GET" || !event.request.url.startsWith(registration.scope)) return;
  event.respondWith(fetch(event.request).then(async (got) => { if (got.ok) await (await caches.open("levelmd")).put(event.request, got.clone()); return got; }).catch(async () => (await caches.match(event.request)) ?? Response.error()));
});
