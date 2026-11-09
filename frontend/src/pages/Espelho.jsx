import { LimparFiltros } from "@/components/LimparFiltros";
import { useEffect, useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { Timer, FileSignature, Hourglass, Calculator, Lock, FileText } from "lucide-react";
import { api, brl, num, errMsg, hoursLeft, natCmp } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { PageHead, NativeSelect, Field, STATUS_LABEL, Empty, Card } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Sheet, SheetContent, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { SolicitarOrcamentoBtn } from "@/components/SolicitarOrcamento";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { useLeaves } from "@/pages/Tabelas";
import { AvisoTabela, PrecoBadge } from "@/components/AvisoTabela";

export const ResBadge = ({ r }) => {
  if (!r) return null;
  if (r.status === "pendente") return <span className="flex items-center gap-1 text-[10px] font-semibold"><Hourglass className="h-3 w-3" />aguardando gerente</span>;
  if (r.tipo === "contrato") return <span className="flex items-center gap-1 text-[10px] font-semibold"><FileSignature className="h-3 w-3" />contrato emitido</span>;
  return <span className="flex items-center gap-1 text-[10px] font-semibold"><Timer className="h-3 w-3" />vence em {Math.max(hoursLeft(r.expires_at), 0)}h</span>;
};

const STS = ["disponivel", "reservado", "vendido", "indisponivel", "bloqueado"];

export function ReservarDialog({ lot, open, onClose }) {
  const [clientes, setClientes] = useState([]);
  const [cid, setCid] = useState("");
  const [obs, setObs] = useState("");
  useEffect(() => { open && api.get("/people", { params: { tipo: "cliente" } }).then((r) => setClientes(r.data)); }, [open]);
  const go = async () => {
    try {
      const { data } = await api.post("/reservas", { lote_id: lot.id, cliente_id: cid, observacao: obs });
      toast.success(data.tipo === "extra" ? "Limite atingido: reserva extra enviada para aprovação do gerente" : "Lote reservado");
      onClose(true);
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Dialog open={open} onOpenChange={() => onClose(false)}>
      <DialogContent data-testid="reservar-dialog">
        <DialogHeader><DialogTitle>Reservar {lot?.quadra} / Lote {lot?.lote}</DialogTitle></DialogHeader>
        <NativeSelect label="Cliente" value={cid} onChange={setCid} options={clientes.map((c) => ({ value: c.id, label: c.nome }))} testid="reservar-cliente-select" />
        <Field label="Observação"><Input value={obs} onChange={(e) => setObs(e.target.value)} data-testid="reservar-obs-input" /></Field>
        <DialogFooter><Button onClick={go} disabled={!cid} data-testid="reservar-confirm-btn">Confirmar reserva</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export default function Espelho() {
  const [sp, setSp] = useSearchParams();
  const nav = useNavigate();
  const { user, can } = useAuth();
  const { options, leaves } = useLeaves();
  const lid = sp.get("l") || "";
  const para = sp.get("para");
  const cliId = sp.get("cli") || "";
  const cliQ = cliId ? `&cli=${cliId}` : "";
  const [cliNome, setCliNome] = useState("");
  useEffect(() => { cliId && api.get(`/people/${cliId}`).then((r) => setCliNome(r.data.nome)).catch(() => {}); }, [cliId]);
  const [lots, setLots] = useState([]);
  const [f, setF] = useState({ quadra: "", status: "", min: "", max: "", amin: "", amax: "" });
  const [sel, setSel] = useState(null);
  const [resv, setResv] = useState(false);
  const lot = leaves.find((l) => l.id === lid);
  useEffect(() => { if (!lid && leaves.length) setSp({ l: (leaves.find((l) => l.tabela_vigente) || leaves[0]).id }); }, [leaves]); // eslint-disable-line
  const load = (alive = { v: true }) => lid && api.get("/lots", { params: { loteamento_id: lid } }).then((r) => alive.v && setLots(r.data));
  useEffect(() => {
    const alive = { v: true };
    setLots([]);
    load(alive);
    return () => { alive.v = false; };
  }, [lid]); // eslint-disable-line
  const quadras = [...new Set(lots.map((l) => l.quadra))].sort(natCmp);
  const filtered = lots.filter((l) => (!f.quadra || l.quadra === f.quadra) && (!f.status || l.status === f.status) && (!f.min || l.valor_final >= +f.min) && (!f.max || l.valor_final <= +f.max) && (!f.amin || l.area >= +f.amin) && (!f.amax || l.area <= +f.amax));
  const groups = useMemo(() => filtered.reduce((a, l) => ({ ...a, [l.quadra]: [...(a[l.quadra] || []), l] }), {}), [filtered]);
  const count = (s) => lots.filter((l) => l.status === s).length;
  const org = lot?.organizacao || "Quadra";
  const mine = sel?.reserva && sel.reserva.corretor_id === user.id;
  const bloquear = async (st) => { try { await api.put(`/lots/${sel.id}/status`, { status: st }); setSel(null); load(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <div data-testid="espelho-page">
      <PageHead title="Espelho de lotes" sub="Disponibilidade em tempo real por quadra/conjunto.">
        <NativeSelect className="w-72" label="" value={lid} onChange={(v) => setSp({ l: v, ...(para ? { para } : {}), ...(cliId ? { cli: cliId } : {}) })} options={options} testid="espelho-loteamento-select" placeholder="Loteamento" />
      </PageHead>
      <AvisoTabela lid={lid} org={org} autoOpen={sp.get("aviso") === "1"} />
      {para && (
        <Card className="mb-4 flex flex-wrap items-center justify-between gap-2 border-primary bg-primary/5 p-3" data-testid="espelho-escolha-banner">
          <p className="text-sm font-semibold">Escolha o lote para {para === "proposta" ? "a proposta" : "o orçamento"}{cliNome ? ` de ${cliNome}` : ""}</p>
          <Button variant="outline" size="sm" onClick={() => nav(para === "proposta" ? "/propostas/nova?restaurar=1" : "/orcamento/novo?restaurar=1")} data-testid="espelho-voltar-orcamento">Voltar {para === "proposta" ? "à proposta" : "ao orçamento"}</Button>
        </Card>
      )}
      <div className="mb-4 flex flex-wrap gap-2">
        {STS.map((s) => (
          <button key={s} onClick={() => setF({ ...f, status: f.status === s ? "" : s })} data-testid={`filter-status-${s}`}
            className={`st-${s} rounded-full border px-3 py-1.5 text-xs font-semibold transition-transform ${f.status === s ? "scale-105 ring-2 ring-offset-1" : ""}`}>
            {STATUS_LABEL[s]} · <span className="tabular" data-testid={`count-${s}`}>{count(s)}</span>
          </button>
        ))}
      </div>
      <Card className="mb-6 grid grid-cols-2 gap-3 p-4 md:grid-cols-5">
        <NativeSelect label={org} value={f.quadra} onChange={(v) => setF({ ...f, quadra: v })} options={quadras} placeholder="Todas" testid="filter-quadra" />
        {[["min", "Valor mín."], ["max", "Valor máx."], ["amin", "Área mín. (m²)"], ["amax", "Área máx. (m²)"]].map(([k, l]) => (
          <Field key={k} label={l}><Input type="number" value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })} data-testid={`filter-${k}`} /></Field>
        ))}
        <LimparFiltros testid="espelho-limpar-filtros" ativo={Object.values(f).some(Boolean)} onClick={() => setF({ quadra: "", status: "", min: "", max: "", amin: "", amax: "" })} />
      </Card>
      {lot && !lot.tabela_vigente && lots.filter((l) => l.status === "disponivel").length === 0 ? (
        <Empty><span data-testid="espelho-sem-lotes">Sem lotes disponíveis no momento.</span></Empty>
      ) : Object.keys(groups).length === 0 ? <Empty>Nenhum lote para os filtros.</Empty> : (
        Object.entries(groups).sort(([a], [b]) => natCmp(a, b)).map(([q, ls]) => [q, [...ls].sort((x, y) => natCmp(x.lote, y.lote))]).map(([q, ls]) => (
          <section key={q} className="mb-8">
            <h3 className="mb-3 flex items-baseline gap-3 font-display text-lg font-semibold">{org} {q}<span className="text-xs font-normal text-muted-foreground">{ls.length} lotes</span></h3>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 md:grid-cols-6 xl:grid-cols-8">
              {ls.map((l) => (
                <button key={l.id} onClick={() => setSel(l)} data-testid={`espelho-lot-card-${l.quadra}-${l.lote}`} className={`st-${l.status} tile rounded-xl border p-3 text-left`}>
                  <div className="flex items-start justify-between"><span className="text-[10px] font-bold uppercase opacity-70">{org.slice(0, 1)}{l.quadra}</span>{l.status === "bloqueado" && <Lock className="h-3 w-3" />}</div>
                  <p className="font-display text-xl font-bold leading-tight">Lote {l.lote}</p>
                  <p className="text-[11px] opacity-80">{num(l.area)} m²</p>
                  <p className="tabular mt-1 text-xs font-semibold">{brl(l.valor_final)}</p>
                  <PrecoBadge l={l} />
                  {l.status === "reservado" && <div className="mt-1"><ResBadge r={l.reserva} /></div>}
                </button>
              ))}
            </div>
          </section>
        ))
      )}
      <Sheet open={!!sel} onOpenChange={() => setSel(null)}>
        <SheetContent data-testid="lot-detail-sheet" className="overflow-y-auto">
          {sel && (
            <>
              <SheetHeader><SheetTitle className="font-display text-2xl">{org} {sel.quadra} · Lote {sel.lote}</SheetTitle></SheetHeader>
              <div className={`st-${sel.status} mt-4 inline-block rounded-full border px-3 py-1 text-xs font-bold`} data-testid="lot-detail-status">{STATUS_LABEL[sel.status]}</div>
              {sel.reserva && <div className="mt-2 text-sm text-amber-800"><ResBadge r={sel.reserva} /><p className="mt-1">Corretor: {sel.reserva.corretor_name} · Cliente: {sel.reserva.cliente_nome}</p></div>}
              <dl className="mt-6 space-y-3 text-sm">
                {[["Área", `${num(sel.area)} m²`], ["Valor de tabela", brl(sel.valor_tabela)], ["Desconto da tabela", brl(sel.desconto_tabela)], ["Valor final", brl(sel.valor_final)]].map(([k, v]) => (
                  <div key={k} className="flex justify-between border-b pb-2"><dt className="text-muted-foreground">{k}</dt><dd className="tabular font-semibold">{v}</dd></div>
                ))}
              </dl>
              <div className="mt-8 grid gap-2">
                {can("orcamento.criar") && (sel.status === "disponivel" || mine) && <Button onClick={() => nav(para === "proposta" ? `/propostas/nova?l=${lid}&lote=${sel.id}${cliQ}` : `/orcamento/novo?l=${lid}&lote=${sel.id}${cliQ}`)} data-testid="lot-action-orcar"><Calculator className="mr-1 h-4 w-4" /> {para === "proposta" ? "Usar na proposta" : "Orçar"}</Button>}
                {can("reserva.criar") && sel.status === "disponivel" && <Button variant="outline" className="border-amber-400" onClick={() => setResv(true)} data-testid="lot-action-reservar">Reservar</Button>}
                {!para && (sel.status === "disponivel" || mine) && <SolicitarOrcamentoBtn loteamentoId={lid} loteId={sel.id} />}
                {!para && can("propostas.emitir") && (sel.status === "disponivel" || (mine && sel.reserva.status === "ativa" && sel.reserva.tipo !== "contrato")) && <Button variant="outline" onClick={() => nav(`/propostas/nova?l=${lid}&lote=${sel.id}`)} data-testid="lot-action-proposta"><FileText className="mr-1 h-4 w-4" /> Emitir proposta</Button>}
                {can("tabelas.gerenciar") && ["disponivel", "bloqueado"].includes(sel.status) && (
                  <Button variant="ghost" onClick={() => bloquear(sel.status === "bloqueado" ? "disponivel" : "bloqueado")} data-testid="lot-action-bloquear">{sel.status === "bloqueado" ? "Desbloquear" : "Bloquear lote"}</Button>
                )}
              </div>
            </>
          )}
        </SheetContent>
      </Sheet>
      <ReservarDialog lot={sel} open={resv} onClose={(ok) => { setResv(false); if (ok) { setSel(null); load(); } }} />
    </div>
  );
}
