import { useState } from "react";
import { AlertTriangle, RotateCcw } from "lucide-react";
import { toast } from "sonner";
import { api, errMsg, fmtDateTime } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";

export const cardReentrada = (ld) => (ld.reentrada || ld.transferencia_pendente ? "border-2 border-red-500 bg-red-50" : "");

export function ReentradaBadge({ ld }) {
  if (ld.transferencia_pendente) return <span className="mt-1 inline-block rounded-md bg-red-600 px-2 py-0.5 text-[10px] font-bold leading-tight text-white" data-testid={`badge-transf-pendente-${ld.id}`}>Transferência pendente</span>;
  if (ld.reentrada) return <span className="mt-1 inline-flex items-center gap-1 rounded-md bg-red-600 px-2 py-0.5 text-[10px] font-bold leading-tight text-white" title={`${ld.reentrada.produto} – ${fmtDateTime(ld.reentrada.em)}`} data-testid={`badge-reentrada-${ld.id}`}><RotateCcw className="h-3 w-3 shrink-0" />{ld.reentrada.contato ? "Cliente chamou de novo" : "Entrou novamente"} · {fmtDateTime(ld.reentrada.em)}</span>;
  if (ld.selo) return <span className="mt-1 inline-block rounded-md bg-amber-100 px-2 py-0.5 text-[10px] font-semibold text-amber-900" data-testid={`badge-selo-${ld.id}`}>{ld.selo}</span>;
  return null;
}

const OPS = [["manter", "Manter com o corretor atual"], ["transferir_manter", "Transferir e manter o agendamento"], ["transferir_cancelar", "Transferir e cancelar o agendamento"]];

export function TransferenciaPendenteBox({ ld, onDone }) {
  const { user } = useAuth();
  const [obs, setObs] = useState("");
  const [busy, setBusy] = useState(false);
  const tp = ld.transferencia_pendente;
  if (!tp) return null;
  const gestor = ["GERENTE", "ADMIN", "DIRETOR"].includes(user?.role);
  const decidir = async (op) => {
    setBusy(true);
    try { const { data } = await api.post(`/leads/${ld.id}/transferencia-pendente`, { opcao: op }); toast.success(data.ofertado_a ? `Transferido – oferecido a ${data.ofertado_a}` : "Decisão registrada"); onDone?.(); } catch (e) { toast.error(errMsg(e)); }
    setBusy(false);
  };
  const enviar = async () => {
    try { await api.post(`/leads/${ld.id}/transferencia-pendente/observacao`, { texto: obs }); setObs(""); toast.success("Observação enviada ao gerente"); onDone?.(); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <div className="space-y-2 rounded-xl border-2 border-red-500 bg-red-50 p-3 text-sm" data-testid="transf-pendente-box">
      <p className="flex items-center gap-1 font-bold text-red-800"><AlertTriangle className="h-4 w-4" />Transferência pendente – agendamento em aberto</p>
      <p>Novo interesse em <b>{tp.produto?.nome}</b>, que {tp.corretor_nome} não atende. Agendamento: <b>{fmtDateTime(tp.agenda?.inicio)}</b> – {tp.agenda?.tipo || "visita"}. Pendente desde {fmtDateTime(tp.desde)}.</p>
      {(tp.observacoes || []).map((o, i) => <p key={i} className="text-xs" data-testid={`transf-obs-${i}`}><b>{o.por}</b> ({fmtDateTime(o.em)}): {o.texto}</p>)}
      {gestor && <div className="flex flex-wrap gap-2">{OPS.map(([k, l]) => <Button key={k} size="sm" variant={k === "manter" ? "outline" : "default"} disabled={busy} onClick={() => decidir(k)} data-testid={`transf-decidir-${k}`}>{l}</Button>)}</div>}
      <div className="flex gap-2">
        <Textarea rows={2} value={obs} onChange={(e) => setObs(e.target.value)} placeholder="Observação para o gerente (ex.: cliente confirmou a visita)" data-testid="transf-obs-input" />
        <Button size="sm" variant="outline" disabled={!obs.trim()} onClick={enviar} data-testid="transf-obs-enviar">Enviar</Button>
      </div>
    </div>
  );
}
