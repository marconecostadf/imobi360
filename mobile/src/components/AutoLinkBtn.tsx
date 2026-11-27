import { useState } from "react";
import { Linking, Platform, Text } from "react-native";
import * as Clipboard from "expo-clipboard";
import { abrirWhats } from "@/src/whats";
import { PhoneInput } from "@/src/components/PhoneInput";
import { Send } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { fmtDateTime } from "@/src/format";
import { Btn, Input, P, Sheet } from "@/src/ui";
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

// Status do link: enviado → aberto → preenchido
export const stLink = (a: any) => (a.status === "enviado" && a.aberto_em ? "Link aberto" : a.status === "recebido" ? "Preenchido – aguardando validação" : AUTO_ST[a.status] || a.status);

/** "ENVIAR LINK DO AUTOCADASTRO" (tela Autocadastros): mesmo link/mensagem do AutoLinkBtn, com Copiar link e WhatsApp. */
export function EnviarLinkAutocadastro({ onDone }: { onDone?: () => void }) {
  const { can } = useAuth();
  const [open, setOpen] = useState(false);
  const [nome, setNome] = useState("");
  const [tel, setTel] = useState("");
  const [res, setRes] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  if (!can("pessoas.editar")) return null;
  const telOk = tel.replace(/\D/g, "").length >= 10;
  const telParcial = tel.replace(/\D/g, "").length > 3 && !telOk;
  const fechar = () => { setOpen(false); setNome(""); setTel(""); setRes(null); };
  const copiar = async (link: string) => { await Clipboard.setStringAsync(link); toast.success("Link copiado"); };
  const gerar = async (canal: string) => {
    setBusy(true);
    try {
      const d = await api.post("/autocadastros", { nome, telefone: telOk ? tel : "", canal, origem: "tela_autocadastro" });
      setRes(d);
      if (canal === "whatsapp") { toast.success(`Link gerado — válido até ${fmtDateTime(d.expires_at)}`); abrirWhats(d.whatsapp_url); } else await copiar(d.link);
      onDone?.();
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <>
      <Btn label="ENVIAR LINK DO AUTOCADASTRO" icon={<Send size={16} color="#FFFFFF" />} onPress={() => setOpen(true)} testID="autocadastro-enviar-link-btn" />
      <Sheet visible={open} onClose={fechar} title="Enviar link do autocadastro" testID="autocadastro-enviar-link-dialog">
        <Input label="Nome do cliente" value={nome} onChange={(v: any) => { setNome(v); setRes(null); }} testID="autocadastro-link-nome" />
        <PhoneInput label="WhatsApp do cliente" value={tel} onChange={(v: any) => { setTel(v); setRes(null); }} testID="autocadastro-link-telefone" />
        <P muted>O link é único, abre o formulário de autocadastro sem login e vale pelo prazo definido em Configurações.</P>
        {!!res && <Text selectable style={{ fontSize: 12, marginVertical: 6 }} testID="autocadastro-link-gerado">{res.link}{"\n"}Válido até {fmtDateTime(res.expires_at)}</Text>}
        <Btn variant="outline" label="Copiar link" loading={busy} disabled={!nome.trim() || telParcial} onPress={() => (res ? copiar(res.link) : gerar("copiar"))} testID="autocadastro-link-copiar" />
        <Btn variant="whatsapp" label="Enviar pelo WhatsApp" loading={busy} disabled={!nome.trim() || !telOk} onPress={() => (res?.whatsapp_url ? abrirWhats(res.whatsapp_url) : gerar("whatsapp"))} testID="autocadastro-link-whatsapp" />
        {!telOk && <P muted testID="autocadastro-link-dica">Para enviar pelo WhatsApp, informe o nome e o WhatsApp do cliente.</P>}
      </Sheet>
    </>
  );
}
