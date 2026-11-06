self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", () => {});
self.addEventListener("push", (e) => {
  const d = e.data ? e.data.json() : { title: "Central de Vendas", body: "" };
  e.waitUntil(self.registration.showNotification(d.title, { body: d.body, icon: "/icon.svg", data: d.link }));
});
self.addEventListener("notificationclick", (e) => {
  e.notification.close();
  e.waitUntil(self.clients.openWindow(e.notification.data || "/"));
});
