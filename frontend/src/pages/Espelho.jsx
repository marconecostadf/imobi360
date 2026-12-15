import { LimparFiltros } from "@/components/LimparFiltros";
import { ClienteSelect } from "@/components/ClienteSelect";
import { useEffect, useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { Timer, FileSignature, Hourglass, Calculator, Lock, FileText } from "lucide-react";
import { api, brl, num, errMsg, natCmp, tempoRestante, useTick, fmtDateTime } from "@/lib/api";
import { MotivoDialog } from "@/components/PropostaAcoes";
import { useAuth } from "@/context/Auth";
import { PageHead, NativeSelect, Field, STATUS_LABEL, Empty, Card } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Sheet, SheetContent, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { SolicitarOrcamentoBtn } from "@/components/SolicitarOrcamento";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { useLeaves } from "@/pages/Tabelas";
import { AvisoTabela } from "@/components/AvisoTabela";
import { CorretorResp, useCorretorResp } from "@/components/CorretorResp";
import { ImprimirBtn } from "@/components/Impressao";
import { EstrelaPref, ordenarPref, usePreferencial } from "@/components/ProdutoPreferencial";

export const ResBadge = ({ r }) => {
  if (!r) return null;
  if (r.status === "pendente") return <span className="flex items-center gap-1 text-[10px] font-semibold" data-testid="res-badge"><Hourglass className="h-3 w-3" />{r.tipo === "renovacao" ? "renovação: " : ""}aguardando gerente{r.cliente_nome ? "" : " · sem cliente"}</span>;
  if (r.tipo === "contrato") return <span className="flex items-center gap-1 text-[10px] font-semibold" data-testid="res-badge"><FileSignature className="h-3 w-3" />Reservado – contrato emitido</span>;
  return <span className="flex items-start gap-1 text-[10px] font-semibold leading-tight" data-testid="res-badge"><Timer className="h-3 w-3 shrink-0" />{r.cliente_nome ? `Reservado – ${r.cliente_nome}` : "Reservado sem cliente"} – {r.expires_at ? `vence em ${tempoRestante(r.expires_at)}` : "sem vencimento"}</span>;
};

const STS = ["disponivel", "reservado", "vendido", "indisponivel", "bloqueado"];

const useClientes = (open) => {
  const [clientes, setClientes] = useState([]);
  useEffect(() => { open && api.get("/people", { params: { tipo: "cliente" } }).then((r) => setClientes(r.data)); }, [open]);
  return clientes;
};

export function ReservarDialog({ lot, open, onClose }) {
  const clientes = useClientes(open);
  const [com, setCom] = useState(false);
  const [cid, setCid] = useState("");
  const [obs, setObs] = useState("");
  const [renov, setRenov] = useState("");
  const [just, setJust] = useState("");
  const resp = useCorretorResp(open);
  const [corr, setCorr] = useState("");
  const go = async () => {
    try {
      const { data } = await api.post("/reservas", { lote_id: lot.id, cliente_id: com ? cid : null, observacao: obs, justificativa: just, corretor_id: corr || null });
      toast.success(data.tipo === "renovacao" ? "Renovação enviada ao gerente para aprovação" : data.tipo === "extra" ? "Limite atingido: reserva extra enviada para aprovação do gerente" : `Lote reservado ${com ? "com cliente" : "sem cliente"} – ${data.expires_at ? `vence em ${tempoRestante(data.expires_at)}` : "prazo ilimitado"}`);
      setCid(""); setObs(""); setCom(false); setRenov(""); setJust(""); setCorr("");
      onClose(true);
    } catch (e) {
      const m = errMsg(e);
      if (e.response?.status === 409 && m.startsWith("RENOVACAO:")) setRenov(m.replace("RENOVACAO:", "").trim());
      else toast.error(m);
    }
  };
  return (
    <Dialog open={open} onOpenChange={() => onClose(false)}>
      <DialogContent data-testid="reservar-dialog">
        <DialogHeader><DialogTitle>Reservar {lot?.quadra} / Lote {lot?.lote}</DialogTitle></DialogHeader>
        <div className="grid grid-cols-2 gap-2">
          {[[false, "Sem cliente"], [true, "Com cliente cadastrado"]].map(([v, l]) => (
            <button key={l} type="button" onClick={() => setCom(v)} data-testid={`reservar-modo-${v ? "com" : "sem"}-cliente`}
              className={`rounded-lg border px-3 py-2 text-sm font-semibold transition-colors ${com === v ? "border-primary bg-primary text-white" : "bg-card"}`}>{l}</button>
          ))}
        </div>
        <CorretorResp dados={resp} value={corr} onChange={(v) => { setCorr(v); setRenov(""); }} testid="reservar-corretor-select" />
        {com && <ClienteSelect value={cid} onChange={setCid} clientes={clientes} novo={false} testid="reservar-cliente-select" />}
        <Field label="Observação"><Input value={obs} onChange={(e) => setObs(e.target.value)} data-testid="reservar-obs-input" /></Field>
        {renov && (
          <div className="space-y-2 rounded-lg border border-amber-400 bg-amber-50 p-3" data-testid="reservar-renovacao-box">
            <p className="text-sm text-amber-900">{renov}</p>
            <Field label="Justificativa para o gerente"><Input value={just} onChange={(e) => setJust(e.target.value)} data-testid="reservar-justificativa-input" /></Field>
          </div>
        )}
        <DialogFooter><Button onClick={go} disabled={(com && !cid) || (!!renov && !just.trim()) || (resp.obrigatorio && !corr)} data-testid="reservar-confirm-btn">{renov ? "Enviar ao gerente" : "Confirmar reserva"}</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export function VincularClienteDialog({ reserva, open, onClose }) {
  const clientes = useClientes(open);
  const [cid, setCid] = useState("");
  const go = async () => {
    try {
      const { data } = await api.post(`/reservas/${reserva.id}/vincular-cliente`, { cliente_id: cid });
      toast.success(data.expires_at ? `Cliente vinculado – reserva vence em ${tempoRestante(data.expires_at)}` : "Cliente vinculado");
      setCid("");
      onClose(true);
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Dialog open={open} onOpenChange={() => onClose(false)}>
      <DialogContent data-testid="vincular-cliente-dialog">
        <DialogHeader><DialogTitle>Vincular cliente à reserva</DialogTitle></DialogHeader>
        <p className="text-sm text-muted-foreground">O prazo passa a ser o da reserva com cliente, contado a partir de agora.</p>
        <ClienteSelect value={cid} onChange={setCid} clientes={clientes} novo={false} testid="vincular-cliente-select" />
        <DialogFooter><Button onClick={go} disabled={!cid} data-testid="vincular-cliente-confirm">Vincular cliente</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export const podeVincular = (r, user, can) => r && ["ativa", "pendente"].includes(r.status) && r.tipo !== "contrato" && !r.cliente_id && (r.corretor_id === user.id || can("lote.status"));

export default function Espelho() {
  const [sp, setSp] = useSearchParams();
  const nav = useNavigate();
  const { user, can } = useAuth();
  const tudo = useLeaves();
  const para = sp.get("para");
  // Na tela do Espelho só entram os produtos com "Usa espelho de vendas" ligado no cadastro.
  // Escolhendo lote para simulação/proposta (para=...), continuam todos os produtos com lotes, para não travar a simulação.
  const leaves = para ? tudo.leaves : tudo.leaves.filter((l) => l.espelho_ligado);
  const options = para ? tudo.options : tudo.options.filter((o) => leaves.some((l) => l.id === o.value));
  const lid = sp.get("l") || "";
  const cliId = sp.get("cli") || "";
  const cliQ = cliId ? `&cli=${cliId}` : "";
  const [cliNome, setCliNome] = useState("");
  useEffect(() => { cliId && api.get(`/people/${cliId}`).then((r) => setCliNome(r.data.nome)).catch(() => {}); }, [cliId]);
  const [lots, setLots] = useState([]);
  const F0 = { quadra: "", status: para ? "disponivel" : "", min: "", max: "", amin: "", amax: "" };  // espelho mostra todos (inclusive vendidos); escolhendo lote p/ proposta/simulação, só disponíveis
  const [f, setF] = useState(F0);
  const [sel, setSel] = useState(null);
  const [resv, setResv] = useState(false);
  const [cancLote, setCancLote] = useState(false);
  const [vinc, setVinc] = useState(false);
  useTick();
  const lot = leaves.find((l) => l.id === lid);
  const pf = usePreferencial();
  useEffect(() => { if (!lid && leaves.length && pf.loaded) setSp({ l: (leaves.find((l) => l.id === pf.pref) || leaves.find((l) => l.tabela_vigente) || leaves[0]).id }); }, [leaves, pf.loaded]); // eslint-disable-line
  const semEspelho = !para && tudo.all.length > 0 && leaves.length === 0;
  useEffect(() => { if (!para && lid && tudo.all.length && !leaves.some((l) => l.id === lid)) setSp(cliId ? { cli: cliId } : {}); }, [lid, tudo.all.length]); // eslint-disable-line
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
  const [fmt, setFmt] = useState("grade");
  const qsImp = () => `loteamento_id=${lid}&status=${f.status}${f.quadra ? `&quadra=${encodeURIComponent(f.quadra)}` : ""}${["min", "max", "amin", "amax"].map((k) => (f[k] ? `&${k}=${f[k]}` : "")).join("")}`;
  const bloquear = async (st) => { try { await api.put(`/lots/${sel.id}/status`, { status: st }); setSel(null); load(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <div data-testid="espelho-page">
      <PageHead title="Espelho de lotes" sub="Disponibilidade em tempo real por quadra/conjunto.">
        <NativeSelect className="w-80" label="" value={lid} onChange={(v) => setSp({ l: v, ...(para ? { para } : {}), ...(cliId ? { cli: cliId } : {}) })} options={ordenarPref(options, pf.pref)} testid="espelho-loteamento-select" placeholder="Loteamento" />
        {lid && <EstrelaPref lid={lid} {...pf} />}
        {lid && <>
          <select className="h-9 rounded-full border bg-background px-2 text-sm" value={fmt} onChange={(e) => setFmt(e.target.value)} data-testid="espelho-imprimir-formato" aria-label="Formato da impressão"><option value="grade">Mapa/grade</option><option value="lista">Lista</option></select>
          <ImprimirBtn path={() => `/imprimir/espelho?${qsImp()}&formato=${fmt}`} testid="espelho-imprimir-btn" nomePdf="Espelho.pdf" />
          <ImprimirBtn path={() => `/imprimir/tabela?${qsImp()}`} label="IMPRIMIR TABELA" testid="tabela-imprimir-btn" nomePdf="Tabela.pdf" />
        </>}
      </PageHead>
      {semEspelho && <Card className="mb-4 p-4 text-sm" data-testid="espelho-nenhum-produto">Nenhum produto está usando o espelho de vendas. Para ligar, abra o produto em <b>Produtos</b> e marque <b>Usa espelho de vendas</b>.</Card>}
      <AvisoTabela lid={lid} org={org} autoOpen={sp.get("aviso") === "1"} />
      {para && (
        <Card className="mb-4 flex flex-wrap items-center justify-between gap-2 border-primary bg-primary/5 p-3" data-testid="espelho-escolha-banner">
          <p className="text-sm font-semibold">Escolha o lote para {para === "proposta" ? "a proposta" : "a simulação"}{cliNome ? ` de ${cliNome}` : ""}</p>
          <Button variant="outline" size="sm" onClick={() => nav(para === "proposta" ? "/propostas/nova?restaurar=1" : "/orcamento/novo?restaurar=1")} data-testid="espelho-voltar-orcamento">Voltar {para === "proposta" ? "à proposta" : "à simulação"}</Button>
        </Card>
      )}
      <div className="mb-4 flex flex-wrap gap-2">
        <button onClick={() => setF({ ...f, status: "" })} data-testid="filter-status-todos" className={`rounded-full border bg-card px-3 py-1.5 text-xs font-semibold ${!f.status ? "scale-105 ring-2 ring-offset-1" : ""}`}>Todos · <span className="tabular">{lots.length}</span></button>
        {STS.map((s) => (
          <button key={s} onClick={() => setF({ ...f, status: s })} data-testid={`filter-status-${s}`}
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
        <LimparFiltros testid="espelho-limpar-filtros" ativo={JSON.stringify(f) !== JSON.stringify(F0)} onClick={() => setF(F0)} />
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
                  {l.status === "reservado" && <div className="mt-1"><ResBadge r={l.reserva} /></div>}
                  {l.status === "vendido" && <p className="mt-1 truncate text-[10px] font-bold uppercase" data-testid={`espelho-vendido-${l.quadra}-${l.lote}`}>Vendido{l.reserva?.cliente_nome ? ` · ${l.reserva.cliente_nome}` : ""}</p>}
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
              {sel.reserva && sel.status !== "vendido" && <div className="mt-2 text-sm text-amber-800"><ResBadge r={sel.reserva} /><p className="mt-1" data-testid="lot-detail-reserva-info">Corretor: {sel.reserva.corretor_name} · Cliente: {sel.reserva.cliente_nome || "sem cliente"}</p></div>}
              {sel.status === "vendido" && <div className="mt-2 space-y-0.5 text-sm text-red-900" data-testid="lot-detail-venda">
                <p>Cliente: <b>{sel.reserva?.cliente_nome || "—"}</b></p>
                <p>Corretor: {sel.reserva?.corretor_name || "—"}</p>
                {sel.reserva?.sold_at && <p>Vendido em {fmtDateTime(sel.reserva.sold_at)}{sel.reserva.sold_by ? ` por ${sel.reserva.sold_by}` : ""}</p>}
                {sel.reserva?.proposta_id && can("propostas.emitir") && <Button size="sm" variant="outline" className="mt-1" onClick={() => nav(`/propostas/${sel.reserva.proposta_id}`)} data-testid="lot-detail-ver-proposta"><FileText className="mr-1 h-4 w-4" />Ver proposta</Button>}
              </div>}
              <dl className="mt-6 space-y-3 text-sm">
                {[["Área", `${num(sel.area)} m²`], ["Valor de tabela", brl(sel.valor_tabela)], ["Desconto da tabela", brl(sel.desconto_tabela)], ["Valor final", brl(sel.valor_final)]].map(([k, v]) => (
                  <div key={k} className="flex justify-between border-b pb-2"><dt className="text-muted-foreground">{k}</dt><dd className="tabular font-semibold">{v}</dd></div>
                ))}
              </dl>
              <div className="mt-8 grid gap-2">
                {can("orcamento.criar") && (sel.status === "disponivel" || mine) && <Button onClick={() => nav(para === "proposta" ? `/propostas/nova?l=${lid}&lote=${sel.id}${cliQ}` : `/orcamento/novo?l=${lid}&lote=${sel.id}${cliQ}`)} data-testid="lot-action-orcar"><Calculator className="mr-1 h-4 w-4" /> {para === "proposta" ? "Usar na proposta" : "Simular"}</Button>}
                {can("reserva.criar") && sel.status === "disponivel" && <Button variant="outline" className="border-amber-400" onClick={() => setResv(true)} data-testid="lot-action-reservar">Reservar</Button>}
                {can("reserva.criar") && podeVincular(sel.reserva, user, can) && <Button variant="outline" className="border-amber-400" onClick={() => setVinc(true)} data-testid="lot-action-vincular-cliente">Vincular cliente</Button>}
                {!para && (sel.status === "disponivel" || mine) && <SolicitarOrcamentoBtn loteamentoId={lid} loteId={sel.id} />}
                {!para && can("propostas.emitir") && (sel.status === "disponivel" || (mine && sel.reserva.status === "ativa" && sel.reserva.tipo !== "contrato")) && <Button variant="outline" onClick={() => nav(`/propostas/nova?l=${lid}&lote=${sel.id}`)} data-testid="lot-action-proposta"><FileText className="mr-1 h-4 w-4" /> Emitir proposta</Button>}
                {!para && ["reservado", "vendido"].includes(sel.status) && (["GERENTE", "GERENTE_ADM", "DIRETOR", "ADMIN"].includes(user.role) || can("propostas.cancelar")) && (
                  <Button variant="outline" className="border-red-400 text-red-700" onClick={() => setCancLote(true)} data-testid="lot-action-cancelar">{sel.status === "vendido" ? "Cancelar venda" : "Cancelar reserva"}</Button>)}
                {can("tabelas.gerenciar") && ["disponivel", "bloqueado"].includes(sel.status) && (
                  <Button variant="ghost" onClick={() => bloquear(sel.status === "bloqueado" ? "disponivel" : "bloqueado")} data-testid="lot-action-bloquear">{sel.status === "bloqueado" ? "Desbloquear" : "Bloquear lote"}</Button>
                )}
              </div>
            </>
          )}
        </SheetContent>
      </Sheet>
      <ReservarDialog lot={sel} open={resv} onClose={(ok) => { setResv(false); if (ok) { setSel(null); load(); } }} />
      {sel && <MotivoDialog open={cancLote} onClose={(ok) => { setCancLote(false); if (ok) { setSel(null); load(); } }} testid="lot-cancelar-dialog" rotulo={sel.status === "vendido" ? "Cancelar venda" : "Cancelar reserva"}
        titulo={`${sel.status === "vendido" ? "Cancelar a venda" : "Cancelar a reserva"} – ${sel.quadra ? `Q${sel.quadra} ` : ""}L${sel.lote}`}
        texto={'A proposta da reserva (se houver) fica CANCELADA, boletos não pagos só são cancelados se você confirmar, as comissões ficam "venda cancelada – revisar" para o financeiro e o lote volta para Disponível. Proposta Aprovada pela loteadora: somente o Administrador.'}
        onConfirm={async (motivo, confirmar_boletos) => { await api.post(`/lots/${sel.id}/cancelar`, { motivo, confirmar_boletos }); toast.success("Cancelado — lote disponível"); }} />}
      {sel?.reserva && <VincularClienteDialog reserva={sel.reserva} open={vinc} onClose={(ok) => { setVinc(false); if (ok) { setSel(null); load(); } }} />}
    </div>
  );
}
