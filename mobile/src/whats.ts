// "WHATSAPP QUE USO" no app: identifica WhatsApp/Business instalados (Android) e abre a conversa direto no app escolhido.
import { Alert, Linking, Platform } from "react-native";
import { WhatsDetect } from "@/modules/whats-detect";
import { api } from "@/src/api";
import { toast } from "@/src/toast";

let USER: any = null;
export const setWhatsUser = (u: any) => { USER = u || null; };
import { PKG, NOME, decidir } from "@/src/whatsDecidir";
const RE = /^https?:\/\/(wa\.me|api\.whatsapp\.com|(?:www\.)?whatsapp\.com\/send)/i;
export const ehWhats = (url: any) => typeof url === "string" && RE.test(url);
const ORIG = Linking.openURL.bind(Linking);

export function partes(url: string) {
  const m = /^https?:\/\/wa\.me\/(\d*)/i.exec(url);
  const q = url.split("?")[1] || "";
  const ps: Record<string, string> = {};
  q.split("&").forEach((kv) => { const [k, v] = kv.split("="); if (k) ps[k] = decodeURIComponent((v || "").replace(/\+/g, " ")); });
  return { phone: ((m && m[1]) || ps.phone || "").replace(/\D/g, ""), text: ps.text || "" };
}
const appUrl = (p: string, t: string) => `whatsapp://send?${p ? `phone=${p}&` : ""}text=${encodeURIComponent(t)}`;
const webUrl = (p: string, t: string) => `https://web.whatsapp.com/send?${p ? `phone=${p}&` : ""}text=${encodeURIComponent(t)}`;

async function gravar(celular: string) {
  try { const p = await api.put("/me/whatsapp-pref", { celular, origem: "deteccao" }); if (USER) USER.whatsapp_pref = p; } catch { /* sem rede: vale para esta abertura */ }
}

const perguntar = (opcoes: string[]) => new Promise<string | null>((ok) =>
  Alert.alert("Qual WhatsApp você usa para atender clientes?", "", [...opcoes.map((o) => ({ text: NOME[o], onPress: () => ok(o) })), { text: "Cancelar", style: "cancel" as const, onPress: () => ok(null) }], { cancelable: true, onDismiss: () => ok(null) }));

export async function abrirWhats(url: string) {
  if (Platform.OS !== "android" || !WhatsDetect) return ORIG(url);
  const { phone, text } = partes(url);
  const d: any = decidir(USER?.whatsapp_pref?.celular, WhatsDetect.instalados());
  if (d.aviso) toast.error(d.aviso);
  if (d.acao === "web") return ORIG(webUrl(phone, text));
  let app = d.app;
  if (d.acao === "perguntar") {
    app = await perguntar(d.opcoes);
    if (!app) return;
  }
  if (d.gravar) await gravar(app);
  if (!WhatsDetect.abrir(PKG[app], appUrl(phone, text))) return ORIG(url);
}

// Todos os botões que abrem wa.me passam a usar a escolha (Linking.openURL de links do WhatsApp)
export function instalarWhats() {
  if ((Linking as any).__whats) return;
  (Linking as any).__whats = true;
  (Linking as any).openURL = (url: string) => (USER && ehWhats(url) ? abrirWhats(url).then(() => true) : ORIG(url));
}
