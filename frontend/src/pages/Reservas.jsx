import { useEffect, useState } from "react";
import { toast } from "sonner";
import { useNavigate } from "react-router-dom";
import { FileText } from "lucide-react";
import { api, errMsg, fmtDateTime, brl, tempoRestante, useTick } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { PageHead, Card, Empty, TextField } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { ResBadge, VincularClienteDialog, podeVincular } from "@/pages/Espelho";
import { FiltrosLista, VAZIO, filtrar } from "@/components/FiltrosLista";

const ST = [["ativa,pendente", "Ativas"], ["pendente", "Pendentes"], ["vendida", "Vendidas"], ["expirada,cancelada,recusada", "Encerradas"]];

function PainelGestor({ items }) {
  const ativas = items.filter((r) => r.status === "ativa" && r.tipo !== "contrato" && r.expires_at).sort((a, b) => a.expires_at.localeCompare(b.expires_at));
  const grupos = Object.entries(ativas.reduce((g, r) => ({ ...g, [r.corretor_name]: [...(g[r.corretor_name] || []), r] }), {}));
  if (!grupos.length) return null;
  const urg = (r) => new Date(r.expires_at) - new Date() <= (r.aviso_min || (r.cliente_id ? 30 : 10)) * 6e4;
  return (
    <Card className="rise mb-5 border" data-testid="painel-reservas-gestor">
      <h2 className="mb-3 font-display text-base font-bold">Painel de Reservas – vencendo por corretor</h2>
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        {grupos.map(([nome, rs]) => (
          <div key={nome} className="rounded-lg border p-3" data-testid={`painel-corretor-${nome}`}>
            <p className="mb-2 text-sm font-bold">{nome} <span className="font-normal text-muted-foreground">({rs.length})</span></p>
            {rs.map((r) => (
              <div key={r.id} className={`flex justify-between gap-2 rounded px-2 py-1 text-xs ${urg(r) ? "bg-red-100 text-red-800" : ""}`} data-testid={`painel-reserva-${r.quadra}-${r.lote}`}>
                <span>{r.loteamento_nome} · {r.quadra}/{r.lote} · {r.cliente_nome || "sem cliente"}</span>
                <b className="tabular whitespace-nowrap">{tempoRestante(r.expires_at)}</b>
              </div>
            ))}
          </div>
        ))}
      </div>
    </Card>
  );
}

export default function Reservas() {
  const { user, can } = useAuth();
  const nav = useNavigate();
  const [st, setSt] = useState("ativa,pendente");
  const [all, setItems] = useState([]);
  const [f, setF] = useState(VAZIO);
  const items = filtrar(all, f, () => "", (r) => r.created_at);
  const [prazo, setPrazo] = useState("");
  const [act, setAct] = useState(null);
  const [val, setVal] = useState("");
  const [un, setUn] = useState("dias");
  const [vinc, setVinc] = useState(null);
  useTick();
  const load = () => api.get("/reservas", { params: { status: st } }).then((r) => setItems(r.data));
  useEffect(() => { load(); }, [st]); // eslint-disable-line
  const run = async (fn, msg) => { try { await fn(); toast.success(msg); setAct(null); setVal(""); load(); } catch (e) { toast.error(errMsg(e)); } };
  const confirm = () => {
    const r = act.r;
    if (act.kind === "prorrogar") return run(() => api.post(`/reservas/${r.id}/prorrogar`, un === "ilimitado" ? { ilimitado: true } : { [un === "h" ? "horas" : "dias"]: Number(val) }), un === "ilimitado" ? "Reserva com prazo ilimitado" : "Reserva prorrogada");
    if (act.kind === "cancelar") return run(() => api.post(`/reservas/${r.id}/cancelar`, { motivo: val }), "Reserva cancelada");
    const renov = act.kind === "aprovar" && r.tipo === "renovacao" && prazo && Number(prazo) !== r.prazo_min;
    if (act.kind === "aprovar" || act.kind === "recusar") return run(() => api.post(`/reservas/${r.id}/decidir`, { aprovar: act.kind === "aprovar", motivo: val, ...(renov ? { prazo_min: Number(prazo) } : {}) }), act.kind === "aprovar" ? "Reserva aprovada" : "Reserva recusada");
  };
  return (
    <div data-testid="reservas-page">
      <PageHead title="Reservas" sub="Reservas com ou sem cliente (com prazo), extras e renovações (aprovação do gerente) e por contrato." />
      <div className="mb-4 flex flex-wrap gap-2">
        {ST.map(([k, l]) => <button key={k} onClick={() => setSt(k)} data-testid={`reservas-filter-${l.toLowerCase()}`} className={`rounded-full border px-3 py-1 text-xs font-semibold ${st === k ? "bg-primary text-white" : "bg-card"}`}>{l}</button>)}
      </div>
      <FiltrosLista f={f} setF={setF} prefix="reservas" semSituacao ativo={st !== "ativa,pendente" || !!(f.de || f.ate)} onLimpar={() => { setSt("ativa,pendente"); setF(VAZIO); }} />
      {can("reserva.prorrogar") && st.includes("ativa") && <PainelGestor items={items} />}
      {items.length === 0 ? <Empty>Nenhuma reserva.</Empty> : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {items.map((r) => {
            return (
              <Card key={r.id} className={`rise ${r.status === "ativa" || r.status === "pendente" ? "st-reservado" : r.status === "vendida" ? "st-vendido" : ""} border`} data-testid={`reserva-card-${r.quadra}-${r.lote}`}>
                <div className="flex items-start justify-between">
                  <div>
                    <p className="text-xs font-semibold uppercase opacity-70">{r.loteamento_nome}</p>
                    <p className="font-display text-xl font-bold">{r.organizacao} {r.quadra} · Lote {r.lote}</p>
                  </div>
                  <span className="rounded-full bg-white/70 px-2 py-0.5 text-[10px] font-bold uppercase">{r.tipo === "renovacao" ? "renovação" : r.tipo} · {r.status}</span>
                </div>
                {["ativa", "pendente"].includes(r.status) && <div className="mt-2"><ResBadge r={r} /></div>}
                <div className="mt-3 space-y-0.5 text-sm text-slate-700">
                  <p data-testid={`reserva-cliente-${r.quadra}-${r.lote}`}>Cliente: <b>{r.cliente_nome || "sem cliente"}</b> <span className="text-xs opacity-70">({r.cliente_id ? "reserva com cliente" : "reserva sem cliente"})</span></p>
                  <p>Corretor: {r.corretor_name}</p>
                  <p className="text-xs opacity-70">Criada em {fmtDateTime(r.created_at)}</p>
                  <p>Valor: <span className="tabular">{brl(r.valor)}</span></p>
                  {r.justificativa && <p data-testid={`reserva-justificativa-${r.quadra}-${r.lote}`}>Justificativa da renovação: <i>{r.justificativa}</i></p>}
                  {r.approved_by && <p>Autorizada por: {r.approved_by}</p>}
                  {r.status === "ativa" && can("lote.status") && !["emitida", "assinada", "aprovada"].includes(r.proposta?.status) && <p className="text-xs text-amber-800" data-testid={`reserva-vender-aviso-${r.quadra}-${r.lote}`}>{r.proposta ? "Proposta ainda não emitida (em aprovação/ajuste): " : ""}"Marcar vendido" libera depois que a proposta for emitida.</p>}
                  {r.status === "ativa" && r.expires_at && <p className="tabular text-xs" data-testid={`reserva-vence-${r.quadra}-${r.lote}`}>Vence: {fmtDateTime(r.expires_at)} (em {tempoRestante(r.expires_at)})</p>}
                  {r.status === "ativa" && !r.expires_at && ["simples", "extra", "renovacao"].includes(r.tipo) && <p className="text-xs font-semibold" data-testid={`reserva-ilimitada-${r.quadra}-${r.lote}`}>Prazo ilimitado (sem vencimento)</p>}
                </div>
                <details className="mt-2 text-xs"><summary className="cursor-pointer">Histórico</summary>{r.historico?.map((x, i) => <p key={i}>{fmtDateTime(x.data)} · {x.acao} · {x.usuario} {x.obs && `— ${x.obs}`}</p>)}</details>
                <div className="mt-4 flex flex-wrap gap-2">
                  {r.status === "pendente" && can("reserva.aprovar") && <>
                    <Button size="sm" onClick={() => { setPrazo(r.prazo_min ? String(r.prazo_min) : ""); setAct({ kind: "aprovar", r }); }} data-testid={`reserva-aprovar-${r.quadra}-${r.lote}`}>Aprovar</Button>
                    <Button size="sm" variant="outline" onClick={() => setAct({ kind: "recusar", r })} data-testid={`reserva-recusar-${r.quadra}-${r.lote}`}>Recusar</Button>
                  </>}
                  {can("reserva.criar") && podeVincular(r, user, can) && <Button size="sm" variant="outline" onClick={() => setVinc(r)} data-testid={`reserva-vincular-${r.quadra}-${r.lote}`}>Vincular cliente</Button>}
                  {r.status === "ativa" && r.tipo !== "contrato" && can("reserva.prorrogar") && <Button size="sm" variant="outline" onClick={() => { setVal("1"); setUn("dias"); setAct({ kind: "prorrogar", r }); }} data-testid={`reserva-prorrogar-${r.quadra}-${r.lote}`}>Prorrogar</Button>}
                  {r.proposta ? <Button size="sm" variant="outline" onClick={() => nav(`/propostas/${r.proposta.id}`)} data-testid={`reserva-ver-proposta-${r.quadra}-${r.lote}`}><FileText className="mr-1 h-4 w-4" />Proposta nº {r.proposta.numero}</Button>
                    : r.status === "ativa" && can("propostas.emitir") && (r.corretor_id === user.id || can("lote.status")) && <Button size="sm" variant="outline" onClick={() => nav(`/propostas/nova?l=${r.loteamento_id}&lote=${r.lote_id}${r.cliente_id ? `&cli=${r.cliente_id}` : ""}`)} data-testid={`reserva-emitir-proposta-${r.quadra}-${r.lote}`}><FileText className="mr-1 h-4 w-4" />Emitir proposta</Button>}
                  {r.status === "ativa" && can("lote.status") && (["emitida", "assinada", "aprovada"].includes(r.proposta?.status)
                    ? <Button size="sm" className="bg-red-600 hover:bg-red-700" onClick={() => run(() => api.post(`/reservas/${r.id}/vender`), "Lote marcado como vendido")} data-testid={`reserva-vender-${r.quadra}-${r.lote}`}>Marcar vendido</Button>
                    : <Button size="sm" disabled title="Emita a proposta antes de marcar como vendido" className="bg-red-600" data-testid={`reserva-vender-${r.quadra}-${r.lote}`}>Marcar vendido</Button>)}
                  {["ativa", "pendente"].includes(r.status) && (r.corretor_id === user.id || can("lote.status")) && <Button size="sm" variant="ghost" onClick={() => setAct({ kind: "cancelar", r })} data-testid={`reserva-cancelar-${r.quadra}-${r.lote}`}>Cancelar</Button>}
                </div>
              </Card>
            );
          })}
        </div>
      )}
      {vinc && <VincularClienteDialog reserva={vinc} open={!!vinc} onClose={(ok) => { setVinc(null); if (ok) load(); }} />}
      <Dialog open={!!act} onOpenChange={() => setAct(null)}>
        <DialogContent data-testid="reserva-action-dialog">
          <DialogHeader><DialogTitle className="capitalize">{act?.kind} reserva</DialogTitle></DialogHeader>
          {act?.kind === "prorrogar" ? (
            <div className="space-y-2">
              <div className="flex items-end gap-2">
                {un !== "ilimitado" && <div className="flex-1"><TextField label={un === "h" ? "Horas adicionais" : "Dias adicionais"} type="number" value={val} onChange={setVal} testid="reserva-horas-input" /></div>}
                <select className="h-9 rounded-md border px-2 text-sm" value={un} onChange={(e) => setUn(e.target.value)} data-testid="reserva-prorrogar-unidade">
                  <option value="dias">dias</option><option value="h">horas</option><option value="ilimitado">prazo ilimitado</option>
                </select>
              </div>
              {un === "ilimitado" && <p className="text-xs text-muted-foreground">A reserva fica sem vencimento até alguém cancelar, vender ou emitir o contrato.</p>}
            </div>) :
            <TextField label={act?.kind === "cancelar" ? "Motivo" : "Observação"} value={val} onChange={setVal} testid="reserva-motivo-input" />}
          {act?.kind === "aprovar" && act.r.tipo === "renovacao" && (
            <div data-testid="reserva-prazo-aprovacao">
              <TextField label={`Prazo da renovação em minutos (${act.r.prazo_min ? `máximo ${act.r.prazo_min}` : "sem máximo"})`} type="number" value={prazo} onChange={setPrazo} testid="reserva-prazo-input" />
              <p className="mt-1 text-xs text-muted-foreground">Escolha um prazo menor, se quiser. Em branco = prazo cheio.</p>
            </div>
          )}
          <DialogFooter><Button onClick={confirm} data-testid="reserva-action-confirm">Confirmar</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
