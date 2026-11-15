import { api } from "@/lib/api";
import { isIOS, plataforma, nomeAparelho } from "@/version";

const b64ToUint8 = (s) => {
  const pad = "=".repeat((4 - (s.length % 4)) % 4);
  const raw = atob((s + pad).replace(/-/g, "+").replace(/_/g, "/"));
  return Uint8Array.from([...raw].map((c) => c.charCodeAt(0)));
};

export const pushSuportado = () => "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;

// granted | denied | default | unsupported | ios_nao_instalado
export const estadoPush = () => {
  if (isIOS() && plataforma() === "web") return "ios_nao_instalado";
  if (!pushSuportado()) return "unsupported";
  return Notification.permission;
};

export const assinaturaAtual = async () => {
  if (!pushSuportado()) return null;
  const reg = await navigator.serviceWorker.ready;
  return reg.pushManager.getSubscription();
};

export async function ativarPush() {
  const est = estadoPush();
  if (est === "ios_nao_instalado") throw new Error("No iPhone, instale o app na tela inicial pelo Safari (Compartilhar → Adicionar à Tela de Início) para receber notificações.");
  if (est === "unsupported") throw new Error("Este navegador não suporta notificações.");
  const perm = await Notification.requestPermission();
  if (perm !== "granted") {
    await api.post("/push/estado", { permissao: perm, plataforma: plataforma() }).catch(() => {});
    throw new Error(perm === "denied" ? "Notificações bloqueadas. Libere nas configurações do navegador/aparelho (ícone de cadeado ao lado do endereço → Notificações → Permitir)." : "Permissão não concedida.");
  }
  const reg = await navigator.serviceWorker.ready;
  const { data } = await api.get("/push/public-key");
  const sub = (await reg.pushManager.getSubscription()) || (await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: b64ToUint8(data.key) }));
  await api.post("/push/subscribe", { subscription: sub.toJSON(), nome: nomeAparelho(), plataforma: plataforma() });
  return sub;
}

// Re-inscreve em silêncio a cada abertura (a assinatura pode mudar) e informa o estado ao servidor.
export async function sincronizarPush() {
  const est = estadoPush();
  try {
    if (est === "granted") {
      const sub = await assinaturaAtual();
      if (sub) await api.post("/push/subscribe", { subscription: sub.toJSON(), nome: nomeAparelho(), plataforma: plataforma() });
      else await ativarPush();
    } else await api.post("/push/estado", { permissao: est, plataforma: plataforma() });
  } catch { /* silencioso */ }
}
