import { useEffect, useState } from "react";
import { Pressable, Text, View } from "react-native";
import { Check, Send } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { brl } from "@/src/format";
import { toIso } from "@/src/leads";
import { DataHora } from "@/src/components/AgendaKit";
import { C } from "@/src/theme";
import { Btn, Input, Label, P, Select, Sheet, s } from "@/src/ui";
import { toast } from "@/src/toast";
import { clienteOpts } from "@/src/components/ClienteSelect";

type P_ = { leadId?: string; clienteId?: string; loteamentoId?: string; loteId?: string };

/** "Solicitar orçamento ao SDR" (lead, cliente ou espelho) — só com a permissão orcamento.solicitar. */
export function SolicitarOrcamentoBtn(p: P_) {
  const { can } = useAuth();
  const [open, setOpen] = useState(false);
  if (!can("orcamento.solicitar")) return null;
  return (
    <>
      <Btn variant="outline" label="Solicitar orçamento ao SDR" icon={<Send size={16} color={C.onSurface} />} onPress={() => setOpen(true)} testID="solicitar-orcamento-btn" />
      {open && <Form {...p} onClose={() => setOpen(false)} />}
    </>
  );
}

function Form({ leadId, clienteId, loteamentoId, loteId, onClose }: P_ & { onClose: () => void }) {
  const { user } = useAuth();
  const [f, setF] = useState<any>({ alvo: leadId ? `lead:${leadId}` : clienteId ? `cli:${clienteId}` : "", loteamento_id: loteamentoId || "", lote_ids: loteId ? [loteId] : [], entrada: "", prazo: "", observacoes: "", d: "", t: "18:00", sdr_id: "" });
  const [ops, setOps] = useState<any>({ leads: [], clientes: [], lots: [], sdrs: [], loteamentos: [] });
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    Promise.all([api.get("/leads", { corretor_id: user.id }).catch(() => []), api.get("/people", { tipo: "cliente" }).catch(() => []), api.get("/solicitacoes-sdrs").catch(() => []), api.get("/loteamentos").catch(() => [])])
      .then(([l, c, sd, lt]) => setOps((o: any) => ({ ...o, leads: l, clientes: c, sdrs: sd, loteamentos: lt.filter((x: any) => x.motor) })));
  }, [user.id]);
  useEffect(() => {
    if (f.loteamento_id) api.get("/lots", { loteamento_id: f.loteamento_id }).then((r: any[]) => setOps((o: any) => ({ ...o, lots: r.filter((x) => x.status === "disponivel" || (x.status === "reservado" && x.reserva?.corretor_id === user.id)) }))).catch(() => {});
  }, [f.loteamento_id, user.id]);
  const sv = (k: string) => (v: any) => setF((x: any) => ({ ...x, [k]: v }));
  const tog = (id: string) => setF((x: any) => ({ ...x, lote_ids: x.lote_ids.includes(id) ? x.lote_ids.filter((i: string) => i !== id) : [...x.lote_ids, id] }));
  const save = async () => {
    const [tipo, id] = f.alvo.split(":");
    setBusy(true);
    try {
      const d = await api.post("/solicitacoes", { lead_id: tipo === "lead" ? id : null, cliente_id: tipo === "cli" ? id : null, loteamento_id: f.loteamento_id, lote_ids: f.lote_ids,
        entrada: f.entrada, prazo: f.prazo, observacoes: f.observacoes, prazo_retorno: f.d ? toIso(f.d, f.t) : null, sdr_id: f.sdr_id || null });
      toast.success(`Solicitação #${d.numero} enviada`); onClose();
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <Sheet visible onClose={onClose} title="Solicitar orçamento ao SDR" testID="solicitar-orcamento-dialog">
      <Select label="Cliente / lead" value={f.alvo} onChange={sv("alvo")} testID="sol-alvo-select" searchable searchPlaceholder="Buscar por nome, CPF ou telefone"
        options={[...ops.leads.filter((l: any) => l.status !== "perdido").map((l: any) => ({ value: `lead:${l.id}`, label: `Lead · ${l.nome}`, search: (l.telefone || "").replace(/\D/g, "") })), ...clienteOpts(ops.clientes, "Cliente · ", (c) => `cli:${c.id}`)]} />
      <Select label="Loteamento" value={f.loteamento_id} onChange={(v) => setF((x: any) => ({ ...x, loteamento_id: v, lote_ids: [] }))} options={ops.loteamentos.map((l: any) => ({ value: l.id, label: l.nome }))} testID="sol-loteamento-select" />
      {!!f.loteamento_id && <>
        <Label>Lotes ({f.lote_ids.length} selecionado(s))</Label>
        <View style={s.grid2} testID="sol-lotes-lista">
          {ops.lots.map((x: any) => {
            const on = f.lote_ids.includes(x.id);
            return (
              <Pressable key={x.id} onPress={() => tog(x.id)} style={[s.half, s.row, { minHeight: 40 }]} testID={`sol-lote-${x.id}`}>
                <View style={{ width: 20, height: 20, borderRadius: 5, borderWidth: 1.5, borderColor: on ? C.brandPrimary : C.borderStrong, backgroundColor: on ? C.brandPrimary : "transparent", alignItems: "center", justifyContent: "center" }}>{on && <Check size={12} color="#FFF" strokeWidth={3} />}</View>
                <Text style={[s.p, { fontSize: 12, flex: 1 }]}>{x.quadra}/{x.lote} · {brl(x.valor_final)}{x.status === "reservado" ? " (sua reserva)" : ""}</Text>
              </Pressable>
            );
          })}
          {!ops.lots.length && <P muted testID="sol-sem-lotes">Nenhum lote disponível neste loteamento.</P>}
        </View>
      </>}
      <View style={s.grid2}>
        <Input style={s.half} label="Entrada desejada (% ou R$)" value={f.entrada} onChange={sv("entrada")} testID="sol-entrada-input" />
        <Input style={s.half} label="Prazo (meses)" value={f.prazo} onChange={sv("prazo")} keyboardType="number-pad" testID="sol-prazo-input" />
      </View>
      <Select label="SDR" value={f.sdr_id} onChange={sv("sdr_id")} placeholder="Fila de SDRs da equipe" options={ops.sdrs.map((x: any) => ({ value: x.id, label: x.name }))} testID="sol-sdr-select" />
      <Input label="Observações" value={f.observacoes} onChange={sv("observacoes")} testID="sol-obs-input" />
      <Label>Retorno desejado até</Label>
      <DataHora d={f.d} t={f.t} setD={sv("d")} setT={sv("t")} testid="sol-prazo" />
      <Btn label="Enviar solicitação" onPress={save} loading={busy} disabled={!f.alvo || !f.lote_ids.length} testID="sol-enviar-btn" />
    </Sheet>
  );
}
