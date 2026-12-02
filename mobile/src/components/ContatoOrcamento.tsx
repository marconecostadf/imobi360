import { useEffect, useRef, useState } from "react";
import { Alert, Platform } from "react-native";
import { api } from "@/src/api";
import { PhoneInput } from "@/src/components/PhoneInput";
import { Input, P } from "@/src/ui";
import { toast } from "@/src/toast";

const dg = (v: any) => String(v || "").replace(/\D/g, "");
const mudou = (c: any) => (dg(c.whatsapp) && dg(c.whatsapp) !== dg((c.base || c.cad).whatsapp)) || (c.email.trim() && c.email.trim() !== (c.base || c.cad).email);

/** WhatsApp e e-mail da simulação preenchidos pelo cadastro do cliente/lead (editáveis). Espelha frontend/src/components/ContatoOrcamento.jsx. */
export function useContato(cli: string) {
  const [c, setC] = useState({ whatsapp: "", email: "", cad: { whatsapp: "", email: "" }, base: null as any });
  const inicial = useRef<any>(null);
  const prev = useRef("");
  useEffect(() => {
    if (!cli) { prev.current = ""; return; }
    const q = cli.startsWith("lead:") ? { lead_id: cli.slice(5) } : { cliente_id: cli };
    api.get("/orcamento-contato", q).then((cad: any) => setC((x) => {
      const ini = inicial.current;
      inicial.current = null;
      if (ini) { const v = { whatsapp: ini.whatsapp || cad.whatsapp, email: ini.email || cad.email }; return { ...v, cad, base: v }; }
      if (prev.current && prev.current !== cli && mudou(x)) toast.info("Cliente trocado: WhatsApp e e-mail substituídos pelos dados do novo cliente.");
      return { whatsapp: cad.whatsapp, email: cad.email, cad, base: null };
    })).catch(() => {}).finally(() => { prev.current = cli; });
  }, [cli]);
  return {
    c, setC,
    carregar: (o: any) => { inicial.current = { whatsapp: o.cliente_whatsapp || "", email: o.cliente_email || "" }; },
    corpo: () => ({ cliente_whatsapp: c.whatsapp || null, cliente_email: c.email.trim() || null }),
    // Ao salvar: se o usuário alterou o contato, pergunta se atualiza o cadastro (padrão: Não).
    salvar: (): Promise<boolean> => {
      if (!cli || !mudou(c)) return Promise.resolve(false);
      if (Platform.OS === "web") return Promise.resolve(window.confirm("Atualizar também no cadastro do cliente?\n\nOK = Sim · Cancelar = Não"));
      return new Promise((res) => Alert.alert("Atualizar também no cadastro do cliente?", "O WhatsApp/e-mail desta simulação é diferente do cadastro.",
        [{ text: "Não", style: "cancel", onPress: () => res(false) }, { text: "Sim", onPress: () => res(true) }], { cancelable: true, onDismiss: () => res(false) }));
    },
  };
}

export function ContatoCampos({ k }: { k: ReturnType<typeof useContato> }) {
  const { c, setC } = k;
  return (
    <>
      <PhoneInput label="WhatsApp do cliente" value={c.whatsapp} onChange={(v) => setC({ ...c, whatsapp: v })} testID="orc-cliente-whatsapp" />
      <Input label="E-mail do cliente" value={c.email} onChange={(v: string) => setC({ ...c, email: v })} keyboardType="email-address" autoCapitalize="none" testID="orc-cliente-email" />
      {(!c.cad.whatsapp || !c.cad.email) && <P muted testID="orc-contato-dica">Cliente sem {[!c.cad.whatsapp && "WhatsApp", !c.cad.email && "e-mail"].filter(Boolean).join(" e ")} no cadastro</P>}
    </>
  );
}
