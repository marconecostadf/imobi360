import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { api, errMsg } from "@/lib/api";
import { registrarVencidos } from "@/lib/agendaVencida";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";

export const OPCOES = [["visitou", "Realizado/Compareceu"], ["no_show", "Não compareceu"], ["cancelado", "Cancelado pelo cliente"], ["remarcado", "Remarcado (para o novo agendamento)"]];

function Linha({ a, v, setV }) {
  return (
    <div className="space-y-2 rounded-lg border p-3" data-testid={`venc-${a.id}`}>
      <p className="text-sm font-semibold">{a.resumo}</p>
      <div className="flex flex-wrap gap-2">{OPCOES.map(([k, l]) => (
        <button key={k} type="button" onClick={() => setV({ ...v, status: k })} className={`rounded-full border px-3 py-1 text-xs ${v.status === k ? "border-primary bg-primary text-primary-foreground" : ""}`} data-testid={`venc-${a.id}-${k}`}>{l}</button>))}</div>
      <Textarea rows={2} placeholder="Observação (opcional)" value={v.obs || ""} onChange={(e) => setV({ ...v, obs: e.target.value })} data-testid={`venc-${a.id}-obs`} />
    </div>);
}

// Janela obrigatória (montada uma vez no App): status real dos agendamentos vencidos ainda "Agendado"
export function AgendaVencidaHost() {
  const [d, setD] = useState(null);
  const [vals, setVals] = useState({});
  const [busy, setBusy] = useState(false);
  const res = useRef(null);
  useEffect(() => registrarVencidos((det) => new Promise((ok) => { res.current = ok; setVals({}); setD(det); })), []);
  const fechar = (r) => { setD(null); res.current?.(r); res.current = null; };
  const salvar = async () => {
    setBusy(true);
    try {
      for (const a of d.vencidos) {
        const v = vals[a.id];
        if (v.status === "remarcado" || v.feito) continue;
        await api.post(`/agenda/${a.id}/status`, { status: v.status, observacao: (v.obs || "").trim() || "Status atualizado antes de novo agendamento", realizado_em: v.status === "visitou" ? a.inicio : null });
        setVals((x) => ({ ...x, [a.id]: { ...x[a.id], feito: true } }));
        v.feito = true;
      }
      const rem = d.vencidos.filter((a) => vals[a.id].status === "remarcado");
      fechar({ remarcar_de: rem.map((a) => a.id), remarcar_obs: Object.fromEntries(rem.map((a) => [a.id, vals[a.id].obs || ""])) });
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  if (!d) return null;
  const pronto = d.vencidos.every((a) => vals[a.id]?.status);
  return (
    <Dialog open onOpenChange={() => !busy && fechar(null)}><DialogContent className="max-h-[85vh] max-w-lg overflow-y-auto" data-testid="agenda-vencida-dialog">
      <DialogHeader><DialogTitle>Atualize o agendamento anterior</DialogTitle></DialogHeader>
      <p className="text-sm" data-testid="agenda-vencida-msg">{d.message}</p>
      {d.vencidos.map((a) => <Linha key={a.id} a={a} v={vals[a.id] || {}} setV={(v) => setVals((x) => ({ ...x, [a.id]: v }))} />)}
      <div className="flex justify-end gap-2">
        <Button variant="outline" disabled={busy} onClick={() => fechar(null)} data-testid="agenda-vencida-cancelar">Cancelar</Button>
        <Button disabled={!pronto || busy} onClick={salvar} data-testid="agenda-vencida-salvar">{busy ? "Salvando…" : "Salvar e continuar o agendamento"}</Button>
      </div>
    </DialogContent></Dialog>);
}
