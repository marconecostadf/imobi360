import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import { Field } from "@/components/Kit";
import { PhoneInput } from "@/components/PhoneField";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";

const dg = (v) => String(v || "").replace(/\D/g, "");
const mudou = (c) => (dg(c.whatsapp) && dg(c.whatsapp) !== dg((c.base || c.cad).whatsapp)) || (c.email.trim() && c.email.trim() !== (c.base || c.cad).email);

/** WhatsApp e e-mail da simulação preenchidos pelo cadastro do cliente/lead (editáveis). */
export function useContato(cli) {
  const [c, setC] = useState({ whatsapp: "", email: "", cad: { whatsapp: "", email: "" }, base: null });
  const inicial = useRef(null);
  const prev = useRef("");
  const [ask, setAsk] = useState(null);
  useEffect(() => {
    if (!cli) { prev.current = ""; return; }
    const params = cli.startsWith("lead:") ? { lead_id: cli.slice(5) } : { cliente_id: cli };
    api.get("/orcamento-contato", { params }).then(({ data: cad }) => setC((x) => {
      const ini = inicial.current;
      inicial.current = null;
      if (ini) { const v = { whatsapp: ini.whatsapp || cad.whatsapp, email: ini.email || cad.email }; return { ...v, cad, base: v }; }
      if (prev.current && prev.current !== cli && mudou(x)) toast.info("Cliente trocado: WhatsApp e e-mail substituídos pelos dados do novo cliente (o que foi digitado foi descartado).");
      return { whatsapp: cad.whatsapp, email: cad.email, cad, base: null };
    })).catch(() => {}).finally(() => { prev.current = cli; });
  }, [cli]);
  return {
    c, setC, ask, setAsk,
    carregar: (o) => { inicial.current = { whatsapp: o.cliente_whatsapp || "", email: o.cliente_email || "" }; },
    corpo: () => ({ cliente_whatsapp: c.whatsapp || null, cliente_email: c.email.trim() || null }),
    // Ao salvar: se o usuário alterou o contato, pergunta se atualiza o cadastro (padrão: Não).
    salvar: () => (cli && mudou(c) ? new Promise((res) => setAsk(() => (v) => { setAsk(null); res(v); })) : Promise.resolve(false)),
  };
}

export function ContatoCampos({ k }) {
  const { c, setC, ask } = k;
  return (
    <div className="space-y-2" data-testid="orc-contato">
      <Field label="WhatsApp do cliente"><PhoneInput value={c.whatsapp} onChange={(v) => setC({ ...c, whatsapp: v })} testid="orc-cliente-whatsapp" /></Field>
      <Field label="E-mail do cliente"><Input type="email" value={c.email} onChange={(e) => setC({ ...c, email: e.target.value })} data-testid="orc-cliente-email" /></Field>
      {(!c.cad.whatsapp || !c.cad.email) && <p className="text-xs text-muted-foreground" data-testid="orc-contato-dica">Cliente sem {[!c.cad.whatsapp && "WhatsApp", !c.cad.email && "e-mail"].filter(Boolean).join(" e ")} no cadastro</p>}
      {ask && <Dialog open onOpenChange={() => ask(false)}>
        <DialogContent data-testid="orc-atualizar-cadastro-dialog">
          <DialogHeader><DialogTitle>Atualizar também no cadastro do cliente?</DialogTitle></DialogHeader>
          <p className="text-sm">O WhatsApp/e-mail desta simulação é diferente do cadastro do cliente.</p>
          <div className="flex justify-end gap-2"><Button autoFocus onClick={() => ask(false)} data-testid="orc-atualizar-nao">Não</Button><Button variant="outline" onClick={() => ask(true)} data-testid="orc-atualizar-sim">Sim</Button></div>
        </DialogContent>
      </Dialog>}
    </div>
  );
}
