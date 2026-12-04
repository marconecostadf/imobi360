// Versão do build no endereço do service worker (/sw.js?v=BUILD): cada publicação instala um service worker novo com cache próprio.
const V = new URL(self.location.href).searchParams.get("v") || "1";
const CACHE = `imobi-offline-${V}`;
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k.startsWith("imobi-offline-") && k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim())));
// Sem internet: telas do app abrem pelo cache (rede primeiro; sem rede, última versão guardada). A API nunca é cacheada.
self.addEventListener("fetch", (e) => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.origin !== self.location.origin || u.pathname.startsWith("/api/") || u.pathname === "/version.json") return;
  e.respondWith(fetch(e.request).then((r) => { if (r.ok) { const c = r.clone(); caches.open(CACHE).then((k) => k.put(e.request.mode === "navigate" ? "/" : e.request, c)); } return r; })
    .catch(() => caches.match(e.request.mode === "navigate" ? "/" : e.request).then((r) => r || caches.match("/"))));
});
self.addEventListener("message", (e) => {
  if (e.data === "SKIP_WAITING") self.skipWaiting();
  if (e.data === "LIMPAR_CACHE") e.waitUntil(caches.keys().then((ks) => Promise.all(ks.map((k) => caches.delete(k)))));
});
self.addEventListener("push", (e) => {
  const d = e.data ? e.data.json() : { title: "Imobi360", body: "" };
  const badge = typeof d.unread === "number" && self.navigator.setAppBadge ? (d.unread ? self.navigator.setAppBadge(d.unread) : self.navigator.clearAppBadge()).catch(() => {}) : Promise.resolve();
  e.waitUntil(Promise.all([badge, self.registration.showNotification(d.title, { body: d.body, icon: d.icon || "/icon-192.png", badge: "/badge-96.png", data: d.link || "/", tag: d.id || String(Date.now()) })]));
});
self.addEventListener("notificationclick", (e) => {
  e.notification.close();
  const url = new URL(e.notification.data || "/", self.location.origin).href;
  e.waitUntil(self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((cs) => {
    const c = cs.find((x) => x.url.startsWith(self.location.origin));
    if (!c) return self.clients.openWindow(url);
    return c.focus().then(() => (c.navigate ? c.navigate(url) : Promise.reject())).catch(() => self.clients.openWindow(url));
  }));
});
