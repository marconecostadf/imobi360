import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Send } from "lucide-react";
import { api, errMsg, brl } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { NativeSelect, TextField, Field } from "@/components/Kit";
import { BuscaCliente, clienteOpts } from "@/components/ClienteSelect";
import { DateInput } from "@/components/Inputs";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";

export function SolicitarOrcamentoBtn({ leadId, clienteId, loteamentoId, loteId, size = "sm", variant = "outline" }) {
  const [open, setOpen] = useState(false);
  const { can } = useAuth();
  if (!can("orcamento.solicitar")) return null;
  return (
    <>
      <Button size={size} variant={variant} onClick={() => setOpen(true)} data-testid="solicitar-orcamento-btn"><Send className="mr-1 h-4 w-4" />Solicitar orçamento ao SDR</Button>
      {open && <SolicitarOrcamento open onClose={() => setOpen(false)} leadId={leadId} clienteId={clienteId} loteamentoId={loteamentoId} loteId={loteId} />}
    </>
  );
}

function SolicitarOrcamento({ open, onClose, leadId, clienteId, loteamentoId, loteId }) {
  const { user } = useAuth();
  const [f, setF] = useState({ alvo: leadId ? `lead:${leadId}` : clienteId ? `cli:${clienteId}` : "", loteamento_id: loteamentoId || "", lote_ids: loteId ? [loteId] : [], entrada: "", prazo: "", observacoes: "", d: "", t: "18:00", sdr_id: "" });
  const [ops, setOps] = useState({ leads: [], clientes: [], lots: [], sdrs: [], loteamentos: [] });
  useEffect(() => {
    Promise.all([api.get("/leads", { params: { corretor_id: user.id } }).catch(() => ({ data: [] })), api.get("/people", { params: { tipo: "cliente" } }).catch(() => ({ data: [] })),
      api.get("/solicitacoes-sdrs"), api.get("/loteamentos")]).then(([l, c, s, lt]) => setOps((o) => ({ ...o, leads: l.data, clientes: c.data, sdrs: s.data, loteamentos: lt.data.filter((x) => x.motor) })));
  }, [user.id]);
  useEffect(() => {
    f.loteamento_id && api.get("/lots", { params: { loteamento_id: f.loteamento_id } }).then((r) => setOps((o) => ({ ...o, lots: r.data.filter((x) => x.status === "disponivel" || (x.status === "reservado" && x.reserva?.corretor_id === user.id)) })));
  }, [f.loteamento_id, user.id]);
  const s = (k) => (v) => setF((x) => ({ ...x, [k]: v }));
  const toggle = (id) => setF((x) => ({ ...x, lote_ids: x.lote_ids.includes(id) ? x.lote_ids.filter((i) => i !== id) : [...x.lote_ids, id] }));
  const save = async () => {
    const [tipo, id] = f.alvo.split(":");
    try {
      const { data } = await api.post("/solicitacoes", { lead_id: tipo === "lead" ? id : null, cliente_id: tipo === "cli" ? id : null, loteamento_id: f.loteamento_id, lote_ids: f.lote_ids,
        entrada: f.entrada, prazo: f.prazo, observacoes: f.observacoes, prazo_retorno: f.d ? new Date(`${f.d}T${f.t}`).toISOString() : null, sdr_id: f.sdr_id || null });
      toast.success(`Solicitação #${data.numero} enviada`); onClose();
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Dialog open={open} onOpenChange={onClose}>
      <DialogContent className="max-h-[90vh] max-w-2xl overflow-y-auto" data-testid="solicitar-orcamento-dialog">
        <DialogHeader><DialogTitle>Solicitar orçamento ao SDR</DialogTitle></DialogHeader>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Cliente / lead"><BuscaCliente value={f.alvo} onChange={s("alvo")} testid="sol-alvo-select"
            opcoes={[...clienteOpts(ops.leads.filter((l) => !["perdido"].includes(l.status)).map((l) => ({ ...l, whatsapp: l.telefone })), { etiqueta: "Lead", valor: (l) => `lead:${l.id}` }), ...clienteOpts(ops.clientes, { etiqueta: "Cliente", valor: (c) => `cli:${c.id}` })]} /></Field>
          <NativeSelect label="Loteamento" value={f.loteamento_id} onChange={(v) => setF((x) => ({ ...x, loteamento_id: v, lote_ids: [] }))} options={ops.loteamentos.map((l) => ({ value: l.id, label: l.nome }))} testid="sol-loteamento-select" />
        </div>
        {f.loteamento_id && (
          <Field label={`Lotes (${f.lote_ids.length} selecionado(s))`}>
            <div className="grid max-h-48 grid-cols-2 gap-1 overflow-y-auto rounded-lg border p-2 sm:grid-cols-3" data-testid="sol-lotes-lista">
              {ops.lots.map((x) => (
                <label key={x.id} className="flex items-center gap-2 text-xs"><Checkbox checked={f.lote_ids.includes(x.id)} onCheckedChange={() => toggle(x.id)} data-testid={`sol-lote-${x.id}`} />{x.quadra}/{x.lote} · {brl(x.valor_final)}{x.status === "reservado" ? " (sua reserva)" : ""}</label>
              ))}
              {!ops.lots.length && <p className="col-span-full text-xs text-muted-foreground" data-testid="sol-sem-lotes">Nenhum lote disponível neste loteamento.</p>}
            </div>
          </Field>
        )}
        <div className="grid gap-3 sm:grid-cols-3">
          <TextField label="Entrada desejada (% ou R$)" value={f.entrada} onChange={s("entrada")} testid="sol-entrada-input" />
          <TextField label="Prazo (meses)" value={f.prazo} onChange={s("prazo")} testid="sol-prazo-input" />
          <NativeSelect label="SDR" value={f.sdr_id} onChange={s("sdr_id")} placeholder="Fila de SDRs da equipe" options={ops.sdrs.map((x) => ({ value: x.id, label: x.name }))} testid="sol-sdr-select" />
        </div>
        <Field label="Observações"><Input value={f.observacoes} onChange={(e) => s("observacoes")(e.target.value)} data-testid="sol-obs-input" /></Field>
        <Field label="Retorno desejado até">
          <div className="flex gap-2"><div className="flex-1"><DateInput value={f.d} onChange={s("d")} min={new Date().toISOString().slice(0, 10)} testid="sol-prazo-date" /></div>
            <Input type="time" className="w-28" value={f.t} onChange={(e) => s("t")(e.target.value)} data-testid="sol-prazo-time" /></div>
        </Field>
        <DialogFooter><Button onClick={save} disabled={!f.alvo || !f.lote_ids.length} data-testid="sol-enviar-btn">Enviar solicitação</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
