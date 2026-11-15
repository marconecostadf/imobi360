import { useState } from "react";
import { Linking, Platform } from "react-native";
import { Send } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { fmtDateTime } from "@/src/format";
import { Btn, P } from "@/src/ui";
import { toast } from "@/src/toast";

export const AUTO_ST: Record<string, string> = { enviado: "Link enviado", recebido: "Recebido – aguardando validação", devolvido: "Devolvido ao cliente", validado: "Validado", expirado: "Link expirado" };

export function abrirUrl(url?: string | null) {
  if (!url) return;
  if (Platform.OS === "web") window.open(url, "_blank");
  else Linking.openURL(url).catch(() => toast.error("Não foi possível abrir o WhatsApp"));
}

type P = { leadId?: string; pessoaId?: string; nome?: string; telefone?: string; testID?: string; small?: boolean; onDone?: () => void };
/** "Enviar link de cadastro pelo WhatsApp": gera o link único (POST /autocadastros) e abre a conversa com a mensagem pronta. */
export function AutoLinkBtn({ leadId, pessoaId, nome, telefone, testID = "autocadastro-link-btn", small, onDone }: P) {
  const { can } = useAuth();
  const [busy, setBusy] = useState(false);
  if (!can("pessoas.editar")) return null;
  const go = async () => {
    setBusy(true);
    try {
      const body = leadId ? { lead_id: leadId } : pessoaId ? { pessoa_id: pessoaId } : { nome: nome || "", telefone: telefone || "" };
      const d = await api.post("/autocadastros", body);
      toast.success(`Link gerado — válido até ${fmtDateTime(d.expires_at)}`);
      abrirUrl(d.whatsapp_url);
      onDone?.();
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const falta = !leadId && !pessoaId && (!(nome || "").trim() || (telefone || "").replace(/\D/g, "").length < 10);
  return (
    <>
      <Btn small={small} variant="whatsapp" label="Enviar link de cadastro pelo WhatsApp" icon={<Send size={16} color="#FFFFFF" />} onPress={go} loading={busy} disabled={falta} testID={testID} />
      {falta && <P muted testID={`${testID}-dica`}>Preencha o nome e o WhatsApp do cliente para habilitar o envio.</P>}
    </>
  );
}
