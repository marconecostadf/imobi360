self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", () => {});
self.addEventListener("message", (e) => {
  if (e.data === "SKIP_WAITING") self.skipWaiting();
  if (e.data === "LIMPAR_CACHE") e.waitUntil(caches.keys().then((ks) => Promise.all(ks.map((k) => caches.delete(k)))));
});
self.addEventListener("push", (e) => {
  const d = e.data ? e.data.json() : { title: "Central de Vendas", body: "" };
  e.waitUntil(self.registration.showNotification(d.title, { body: d.body, icon: d.icon || "/icon-192.png", badge: "/icon-192.png", data: d.link || "/", tag: d.id || String(Date.now()) }));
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
