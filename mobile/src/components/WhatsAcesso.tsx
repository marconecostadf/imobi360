import { useState } from "react";
import { Linking, Platform } from "react-native";
import { MessageCircle } from "lucide-react-native";
import { api, BASE, errMsg } from "@/src/api";
import { digits } from "@/src/format";
import { Btn } from "@/src/ui";
import { toast } from "@/src/toast";

// Mesmo comportamento do web (components/WhatsAcesso.jsx): wa.me com 55 + DDD + número e texto codificado.
export const fillMsg = (tpl: string, vars: Record<string, any>) => Object.entries(vars).reduce((s, [k, v]) => s.split(`{${k}}`).join(v ?? ""), tpl || "");
export const waUrl = (phone: string | undefined, text: string) => `https://wa.me/${phone ? `55${digits(phone).replace(/^55(?=\d{10,11}$)/, "")}` : ""}?text=${encodeURIComponent(text)}`;
export const getMensagens = () => api.get("/config/mensagens");
export const openUrl = (url: string) => (Platform.OS === "web" ? window.open(url, "_blank") : Linking.openURL(url).catch(() => toast.error("Não foi possível abrir o WhatsApp")));

/** "Enviar acesso por WhatsApp": abre a conversa com a mensagem pronta e registra o envio no histórico do usuário. */
export function EnviarAcessoBtn({ cred }: { cred: any }) {
  const [busy, setBusy] = useState(false);
  if (!cred?.temp_password) return null;
  const go = async () => {
    setBusy(true);
    try {
      const m = await getMensagens();
      openUrl(waUrl(cred.phone, fillMsg(m.acesso_whatsapp, { NOME: cred.name?.split(" ")[0], LINK_DO_SISTEMA: `${BASE}/login`, EMAIL: cred.email, SENHA_PROVISORIA: cred.temp_password })));
      if (cred.id) await api.post(`/users/${cred.id}/acesso-whatsapp`);
    } catch (e) { toast.error(errMsg(e)); }
    setBusy(false);
  };
  return <Btn variant="whatsapp" label="Enviar acesso por WhatsApp" loading={busy} icon={<MessageCircle size={18} color="#FFFFFF" />} onPress={go} testID="enviar-acesso-whatsapp-btn" />;
}
