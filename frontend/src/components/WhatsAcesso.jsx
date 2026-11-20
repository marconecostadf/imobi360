import { useState } from "react";
import { toast } from "sonner";
import { MessageCircle } from "lucide-react";
import { api, errMsg, digits, waNum } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { nomeMarca } from "@/components/Marca";

export const REMETENTE = { PRIMEIRO_NOME_USUARIO: "", CARGO_USUARIO: "" };
export const setRemetente = (u) => { REMETENTE.PRIMEIRO_NOME_USUARIO = u?.primeiro_nome || ""; REMETENTE.CARGO_USUARIO = u?.cargo || ""; };
// "Sou Dionelia, Corretora da LUH Imóveis." — identificação de quem envia mensagens a clientes
export const apresentacao = () => (REMETENTE.PRIMEIRO_NOME_USUARIO ? `Sou ${REMETENTE.PRIMEIRO_NOME_USUARIO}, ${REMETENTE.CARGO_USUARIO} da ${nomeMarca()}. ` : "");
export const fillMsg = (tpl, vars) => Object.entries({ ...REMETENTE, ...vars }).reduce((s, [k, v]) => s.split(`{${k}}`).join(v ?? ""), tpl);
export const waUrl = (phone, text) => `https://wa.me/${phone ? waNum(phone) : ""}?text=${encodeURIComponent(text)}`;
export const getMensagens = () => api.get("/config/mensagens").then((r) => r.data);

export function EnviarAcessoWhats({ cred, className = "" }) {
  const [busy, setBusy] = useState(false);
  if (!cred?.temp_password) return null;
  const go = async () => {
    setBusy(true);
    try {
      const m = await getMensagens();
      const txt = fillMsg(m.acesso_whatsapp, { NOME: cred.name?.split(" ")[0], LINK_DO_SISTEMA: `${window.location.origin}/login`, EMAIL: cred.email, SENHA_PROVISORIA: cred.temp_password });
      window.open(waUrl(cred.phone, txt), "_blank");
      if (cred.id) await api.post(`/users/${cred.id}/acesso-whatsapp`);
    } catch (e) { toast.error(errMsg(e)); }
    setBusy(false);
  };
  return (
    <Button className={`bg-[#1fa855] hover:bg-[#168a45] ${className}`} onClick={go} disabled={busy} data-testid="enviar-acesso-whatsapp-btn">
      <MessageCircle className="mr-1 h-4 w-4" />Enviar acesso por WhatsApp
    </Button>
  );
}
