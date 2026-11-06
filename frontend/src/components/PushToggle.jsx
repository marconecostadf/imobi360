import { useEffect, useState } from "react";
import { toast } from "sonner";
import { BellRing } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { Button } from "@/components/ui/button";

const b64ToUint8 = (s) => {
  const pad = "=".repeat((4 - (s.length % 4)) % 4);
  const raw = atob((s + pad).replace(/-/g, "+").replace(/_/g, "/"));
  return Uint8Array.from([...raw].map((c) => c.charCodeAt(0)));
};

export default function PushToggle() {
  const supported = "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;
  const [on, setOn] = useState(false);
  useEffect(() => {
    if (!supported) return;
    navigator.serviceWorker.ready.then((r) => r.pushManager.getSubscription()).then((s) => setOn(!!s && Notification.permission === "granted")).catch(() => {});
  }, [supported]);
  if (!supported) return null;
  const ativar = async () => {
    try {
      const perm = await Notification.requestPermission();
      if (perm !== "granted") return toast.error("Permissão de notificação negada no navegador");
      const reg = await navigator.serviceWorker.ready;
      const { data } = await api.get("/push/public-key");
      const sub = (await reg.pushManager.getSubscription()) || (await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: b64ToUint8(data.key) }));
      await api.post("/push/subscribe", { subscription: sub.toJSON() });
      setOn(true);
      await api.post("/push/test");
      toast.success("Notificações ativadas neste dispositivo");
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Button size="sm" variant={on ? "ghost" : "outline"} onClick={ativar} data-testid="push-toggle-btn" title={on ? "Notificações ativas neste dispositivo" : "Ativar notificações no celular"}>
      <BellRing className={`h-4 w-4 ${on ? "text-emerald-600" : ""}`} /><span className="ml-1 hidden md:inline">{on ? "Push ativo" : "Ativar avisos"}</span>
    </Button>
  );
}
