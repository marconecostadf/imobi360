import { TesteTag } from "@/pages/DadosTeste";
import { NotaField } from "@/components/NotaField";
import { LimparFiltros } from "@/components/LimparFiltros";
import { PhoneField } from "@/components/PhoneField";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Plus, Sparkles } from "lucide-react";
import { api, errMsg, maskPhone, fmtDate, fmtDateTime, localParaIso } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { LEAD_STATUS, leadStatus } from "@/lib/leads";
import { useOrigens } from "@/components/OrigensCfg";
import { PageHead, Card, Empty, NativeSelect, TextField, Field } from "@/components/Kit";
import { DateInput } from "@/components/Inputs";
import { useProdutos } from "@/components/CadastroCorretor";
import LeadDetail from "@/components/LeadDetail";
import { useInteresses } from "@/components/FlyersMsgs";
import { ExcluirLeadBtn } from "@/components/ExcluirLead";
import LeadTimer from "@/components/LeadTimer";
import LeadWhatsApp from "@/components/LeadWhatsApp";
import { DistribuirBtn, EscolhaDistribuicao, distribuicaoOk } from "@/components/Distribuir";
import { AvisarCorretorBtn } from "@/components/AvisarCorretor";
import { ReentradaBadge } from "@/components/Reentrada";
import { TransferirBtn } from "@/components/RodadaCrm";
import { MinhaRoletaPlantao } from "@/components/RoletaPlantao";
import { MinhaPosicao } from "@/components/RoletaOrdem";
import { LeadsAguardando } from "@/components/LeadsAguardando";

function IAButton({ onDone }) {
  const { can } = useAuth();
  const [open, setOpen] = useState(false);
  if (!can("leads.whatsapp")) return null;
  return (
    <>
      <Button variant="outline" className="rounded-full border-amber-400" onClick={() => setOpen(true)} data-testid="lead-whatsapp-btn-open"><Sparkles className="mr-1 h-4 w-4 text-amber-500" />Criar lead a partir do WhatsApp</Button>
      <LeadWhatsApp open={open} onClose={(ok) => { setOpen(false); ok && onDone(); }} />
    </>
  );
}

function PainelTimer() {
  const [rows, setRows] = useState([]);
  useEffect(() => { api.get("/leads-timer-painel").then((r) => setRows(r.data)).catch(() => {}); }, []);
  const cols = [["em_andamento", "Timer em andamento"], ["no_prazo", "Atendidos no prazo"], ["atrasados", "Atendidos após vencer"], ["vencidos", "Vencidos"], ["reatribuidos", "Reatribuídos"]];
  return (
    <Card className="overflow-x-auto p-0" data-testid="painel-timer">
      <table className="w-full text-sm">
        <thead className="bg-secondary/60 text-left text-xs uppercase text-muted-foreground"><tr><th className="px-3 py-2">Corretor</th>{cols.map(([, l]) => <th key={l} className="px-3 py-2">{l}</th>)}<th className="px-3 py-2">Tempo médio 1º atendimento</th></tr></thead>
        <tbody>
          {rows.map((r) => <tr key={r.corretor_id} className="border-t" data-testid={`painel-timer-${r.corretor_id}`}><td className="px-3 py-2 font-medium">{r.corretor_nome}</td>{cols.map(([k]) => <td key={k} className="px-3 py-2 tabular">{r[k]}</td>)}<td className="px-3 py-2 tabular">{r.tempo_medio_min == null ? "-" : `${r.tempo_medio_min} min`}</td></tr>)}
          {!rows.length && <tr><td colSpan={7} className="p-6 text-center text-muted-foreground">Sem dados ainda.</td></tr>}
        </tbody>
      </table>
    </Card>
  );
}
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";

const statusOpts = [...Object.entries(LEAD_STATUS).map(([value, s]) => ({ value, label: s.label })), { value: "timer", label: "Com timer em andamento" }];
const statusOptsAdmin = [...statusOpts, { value: "para_exclusao", label: "Para exclusão (descartados)" }];

const VAZIO = { nome: "", email: "", telefone: "", produto_id: "", imovel_id: "", origem: "", observacao: "", interesse_id: "" };

function BlocoPlantao({ pl, setPl, info }) {
  const sv = (k) => (v) => setPl((x) => ({ ...x, visita: { ...x.visita, [k]: v } }));
  return (
    <div className="space-y-3 rounded-lg border border-emerald-200 bg-emerald-50/50 p-3 sm:col-span-2" data-testid="lead-plantao-bloco">
      {info?.plantao ? <p className="text-xs" data-testid="lead-plantao-escala">Escalado hoje: <b>{info.plantao.local_nome}</b>{info.plantao.periodo ? ` · ${info.plantao.periodo}` : ""} ({info.plantao.inicio}–{info.plantao.fim})</p>
        : <p className="text-xs text-amber-800">Você não está escalado hoje — escolha o local do plantão.</p>}
      <NativeSelect label="Local do plantão" value={pl.local_id} onChange={(v) => setPl((x) => ({ ...x, local_id: v }))} options={(info?.locais || []).map((l) => ({ value: l.id, label: l.nome }))} testid="lead-plantao-local" />
      <div className="flex flex-wrap gap-2">
        {[["agora", "Cliente visitou agora"], ["agendar", "Agendar visita"], ["", "Sem visita"]].map(([k, l]) => (
          <button key={k} type="button" onClick={() => sv("modo")(k)} data-testid={`lead-visita-${k || "nenhuma"}`} className={`rounded-full border px-3 py-1 text-xs font-semibold ${pl.visita.modo === k ? "bg-primary text-white" : "bg-card"}`}>{l}</button>
        ))}
      </div>
      {pl.visita.modo === "agendar" && <TextField label="Data e horário da visita" type="datetime-local" value={pl.visita.inicio} onChange={sv("inicio")} testid="lead-visita-inicio" />}
      {pl.visita.modo && <TextField label="Observação da visita (lotes de interesse, perfil)" value={pl.visita.observacao} onChange={sv("observacao")} testid="lead-visita-obs" />}
    </div>
  );
}

function NovoLead({ open, onClose, produtos, proprio }) {
  const { can } = useAuth();
  const distribui = !proprio && can("leads.distribuir");
  const [dist, setDist] = useState({ modo: "auto" });
  const [f, setF] = useState(VAZIO);
  const origens = useOrigens();
  const [imoveis, setImoveis] = useState([]);
  const [plantao, setPlantao] = useState(false);
  const [pl, setPl] = useState({ local_id: "", visita: { modo: "agora", inicio: "", observacao: "" } });
  const [info, setInfo] = useState(null);
  const [busy, setBusy] = useState(false);
  const [ints] = useInteresses();
  useEffect(() => { if (open) { setF(VAZIO); setPlantao(false); setDist({ modo: "auto" }); } }, [open]);
  useEffect(() => { if (plantao && !info) api.get("/leads/plantao-hoje").then((r) => { setInfo(r.data); setPl((x) => ({ ...x, local_id: x.local_id || r.data.plantao?.local_id || "" })); }).catch(() => setInfo({ locais: [] })); }, [plantao]); // eslint-disable-line
  useEffect(() => { f.produto_id === "imoveis" && !imoveis.length && api.get("/imoveis").then((r) => setImoveis(r.data)).catch(() => {}); }, [f.produto_id]); // eslint-disable-line
  useEffect(() => { // lead do plantão: Interesse já marcado com o empreendimento do local
    const emp = plantao && (info?.locais || []).find((l) => l.id === pl.local_id)?.empreendimento_id;
    const it = emp && ints.find((i) => i.produto_id === emp && i.ativo);
    if (it && !f.interesse_id) setF((x) => ({ ...x, interesse_id: it.id, produto_id: emp, imovel_id: "" }));
  }, [plantao, pl.local_id, info, ints]); // eslint-disable-line
  const s = (k) => (v) => setF((x) => ({ ...x, [k]: v }));
  const save = async (outro) => {
    setBusy(true);
    try {
      const visita = pl.visita.modo === "agendar" && pl.visita.inicio ? { ...pl.visita, inicio: localParaIso(pl.visita.inicio) } : pl.visita;
      const { data } = await api.post("/leads", { ...f, imovel_id: f.imovel_id || null, plantao: plantao ? { local_id: pl.local_id, visita } : null,
        ...(distribui && dist.modo === "roleta" ? { roleta_id: dist.roleta_id } : {}), ...(distribui && dist.modo === "direto" ? { corretor_id: dist.corretor_id } : {}) });
      if (data.reentrada) toast.info(data.mensagem, { duration: 15000 }); else toast.success(data.atribuido_a ? `Lead cadastrado e atribuído direto a ${data.atribuido_a}` : data.corretor_id && !data.roleta ? `Lead cadastrado e atribuído a você${data.timer ? " — timer iniciado" : " (lead próprio, sem timer)"}${data.visita ? (data.visita.status === "visitou" ? " · visita registrada" : " · visita agendada") : ""}` : data.ofertado_a ? `Lead cadastrado e ofertado a ${data.ofertado_a} (roleta ${data.roleta})` : data.roleta ? `Lead aguardando distribuição na roleta ${data.roleta}` : "Lead cadastrado — aguardando distribuição pelo SDR");
      if (outro) { setF((x) => ({ ...VAZIO, ...(plantao ? { produto_id: x.produto_id, interesse_id: x.interesse_id } : {}) })); setPl((x) => ({ ...x, visita: { modo: "agora", inicio: "", observacao: "" } })); } else onClose(true);
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const ok = (!distribui || distribuicaoOk(dist)) && f.nome && f.telefone && f.interesse_id && (!plantao || pl.local_id) && !(plantao && pl.visita.modo === "agendar" && !pl.visita.inicio);
  return (
    <Dialog open={open} onOpenChange={() => onClose(false)}>
      <DialogContent className="max-h-[92vh] overflow-y-auto" data-testid="novo-lead-dialog">
        <DialogHeader><DialogTitle>Novo lead</DialogTitle></DialogHeader>
        {proprio && <label className="flex items-center gap-2 text-sm font-semibold" data-testid="lead-plantao-label"><Checkbox checked={plantao} onCheckedChange={(v) => setPlantao(!!v)} data-testid="lead-plantao-check" />Lead do plantão</label>}
        <div className="grid gap-3 sm:grid-cols-2">
          <TextField className="sm:col-span-2" label="Nome" value={f.nome} onChange={(v) => s("nome")(v.toUpperCase())} testid="lead-nome-input" />
          <PhoneField label="Telefone / WhatsApp" value={f.telefone} onChange={s("telefone")} testid="lead-telefone-input" />
          <TextField label="E-mail (opcional)" type="email" value={f.email} onChange={s("email")} testid="lead-email-input" />
          <NativeSelect label="Interesse *" value={f.interesse_id} onChange={(v) => setF((x) => ({ ...x, interesse_id: v, produto_id: ints.find((i) => i.id === v)?.produto_id || "", imovel_id: "" }))} options={ints.filter((i) => i.ativo).map((i) => ({ value: i.id, label: i.nome }))} placeholder="Selecione…" testid="lead-interesse-select" />
          {proprio ? <div className="text-xs text-muted-foreground sm:pt-6" data-testid="lead-origem-propria">Origem: <b>{plantao ? `Plantão – ${(info?.locais || []).find((l) => l.id === pl.local_id)?.nome || "…"}` : "Captação própria do corretor"}</b></div>
            : <NativeSelect label="Origem" value={f.origem} onChange={s("origem")} options={origens} testid="lead-origem-select" />}
          <NativeSelect label="Tipo de imóvel de interesse" value={f.tipo_imovel || ""} onChange={s("tipo_imovel")} options={["Loteamento", "Apartamento", "Casa", "Usados", "Chácara", "Fazenda"]} placeholder="Não informado" testid="lead-tipo-imovel-select" />
          {f.produto_id === "imoveis" && <NativeSelect className="sm:col-span-2" label="Imóvel da carteira" placeholder="Genérico (sem imóvel definido)" value={f.imovel_id} onChange={s("imovel_id")}
            options={imoveis.map((i) => ({ value: i.id, label: `${i.codigo || ""} ${i.titulo || i.tipo || ""}`.trim() }))} testid="lead-imovel-select" />}
          <div className="sm:col-span-2"><NotaField label="Observação (opcional)" placeholder="Ex.: pergunta específica do cliente" value={f.observacao} onChange={s("observacao")} testid="lead-obs-input" /></div>
          {plantao && <BlocoPlantao pl={pl} setPl={setPl} info={info} />}
          {distribui && <div className="rounded-lg border p-3 sm:col-span-2" data-testid="lead-distribuicao"><p className="mb-2 text-sm font-semibold">Distribuição</p><EscolhaDistribuicao value={dist} onChange={setDist} auto /></div>}
        </div>
        <p className="text-xs text-muted-foreground">{proprio ? "Lead próprio: fica com você, não entra na roleta." : "A data de entrada é registrada automaticamente."}</p>
        <DialogFooter className="gap-2">
          {plantao && <Button variant="outline" onClick={() => save(true)} disabled={!ok || busy} data-testid="lead-save-outro-btn">Salvar e cadastrar outro</Button>}
          <Button onClick={() => save(false)} disabled={!ok || busy} data-testid="lead-save-btn">Cadastrar lead</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function PainelPlantao() {
  const [rows, setRows] = useState(null);
  const [f, setF] = useState({ de: "", ate: "" });
  useEffect(() => { api.get("/leads-plantao-painel", { params: { de: f.de || undefined, ate: f.ate || undefined } }).then((r) => setRows(r.data)).catch(() => setRows([])); }, [f]);
  return (
    <div data-testid="painel-plantao">
      <Card className="mb-4 grid grid-cols-2 gap-3 p-4 md:w-1/2">
        <Field label="De"><DateInput value={f.de} onChange={(v) => setF({ ...f, de: v })} testid="painel-plantao-de" /></Field>
        <Field label="Até"><DateInput value={f.ate} onChange={(v) => setF({ ...f, ate: v })} testid="painel-plantao-ate" /></Field>
      </Card>
      {!rows ? null : !rows.length ? <Empty>Nenhum lead de plantão no período.</Empty> : (
        <Card className="overflow-x-auto p-0">
          <table className="w-full text-sm">
            <thead className="bg-secondary/60 text-left text-xs uppercase text-muted-foreground"><tr>{["Data", "Local", "Corretor", "Leads", "Visitaram", "Visitas agendadas"].map((h) => <th key={h} className="px-3 py-2">{h}</th>)}</tr></thead>
            <tbody>{rows.map((r, i) => (
              <tr key={i} className="border-t" data-testid={`painel-plantao-row-${i}`}>
                <td className="px-3 py-2 tabular">{fmtDate(r.data)}</td><td className="px-3 py-2">{r.local}</td><td className="px-3 py-2">{r.corretor}</td>
                <td className="px-3 py-2 tabular font-semibold">{r.leads}</td><td className="px-3 py-2 tabular">{r.visitou}</td><td className="px-3 py-2 tabular">{r.agendadas}</td>
              </tr>))}</tbody>
          </table>
        </Card>
      )}
    </div>
  );
}

export function LeadCard({ l, onOpen }) {
  const novo = l.status === "novo" || l.visto === false;
  return (
    <button onClick={() => onOpen(l.id)} data-testid={`lead-card-${l.id}`}
      className={`tile relative rounded-xl border-2 p-4 text-left ${leadStatus(l.status).cls} ${novo ? "ring-2 ring-amber-400 ring-offset-2" : ""}`}>
      {novo && <span className="absolute -top-2 right-3 flex items-center gap-1 rounded-full bg-amber-500 px-2 py-0.5 text-[10px] font-bold uppercase text-white"><Sparkles className="h-3 w-3" />novo</span>}
      <p className="font-display text-lg font-bold leading-tight">{l.nome}</p>
      <p className="tabular text-sm">{maskPhone(l.telefone)}</p>
      <p className="mt-2 text-xs font-semibold">{l.produto?.imovel_nome || l.produto?.nome}</p>
      <div className="mt-2 flex items-center justify-between text-[11px]"><span className="font-bold uppercase">{leadStatus(l.status).label}</span><LeadTimer l={l} testid={`lead-timer-${l.id}`} /><span>{fmtDate(l.created_at)}</span></div>
      {l.ultimo_orc && <p className="mt-1 text-[11px] font-semibold" data-testid={`lead-orc-status-${l.id}`}>Simulação #{l.ultimo_orc.numero}: {l.ultimo_orc.status === "aberto" ? `aberta ${l.ultimo_orc.qtd}×` : "enviada, não aberta"}</p>}
      {l.alerta_contato && <p className="mt-1 text-[11px] font-bold text-red-700">Novo contato necessário</p>}
      {l.reentrada?.contato && <ReentradaBadge ld={l} />}
    </button>
  );
}

function Ofertas({ onChange, tick }) {
  const [of, setOf] = useState([]);
  const load = () => api.get("/leads-ofertas").then((r) => setOf(r.data)).catch(() => {});
  useEffect(() => { load(); const t = setInterval(load, 30000); return () => clearInterval(t); }, [tick]); // eslint-disable-line
  const act = async (id, a) => { try { await api.post(`/leads/${id}/${a}`); toast.success(a === "aceitar" ? "Lead aceito" : "Lead recusado"); load(); onChange(); } catch (e) { toast.error(errMsg(e)); load(); } };
  if (!of.length) return null;
  return (
    <div className="mb-6 space-y-2" data-testid="ofertas-roleta">
      <p className="text-xs font-bold uppercase tracking-wide text-amber-700">Leads da roleta aguardando seu aceite</p>
      {of.map((l) => (
        <Card key={l.id} className="flex flex-wrap items-center gap-3 border-2 border-amber-400 bg-amber-50 p-3" data-testid={`oferta-${l.id}`}>
          <div className="flex-1"><p className="font-semibold">{l.nome}</p><p className="text-xs">{l.produto?.nome} · aceite até {new Date(l.oferta.expira_em).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}</p></div>
          <Button size="sm" onClick={() => act(l.id, "aceitar")} data-testid={`oferta-aceitar-${l.id}`}>Aceitar</Button>
          <Button size="sm" variant="ghost" onClick={() => act(l.id, "recusar")} data-testid={`oferta-recusar-${l.id}`}>Recusar</Button>
        </Card>
      ))}
    </div>
  );
}

function MeusLeads({ onOpen, tick }) {
  const { user, can } = useAuth();
  const produtos = useProdutos();
  const [novo, setNovo] = useState(false);
  const [items, setItems] = useState([]);
  const [st, setSt] = useState("");
  const [t2, setT2] = useState(0);
  useEffect(() => { api.get("/leads", { params: { corretor_id: user.id } }).then((r) => setItems(r.data)); }, [tick, t2, user.id]);
  const shown = items.filter((l) => (st ? l.status === st : l.status !== "perdido" && l.status !== "convertido"));
  return (
    <div data-testid="meus-leads">
      {!can("leads.distribuir") && <><MinhaRoletaPlantao /><MinhaPosicao /></>}
      <Ofertas tick={tick} onChange={() => setT2((x) => x + 1)} />
      <div className="mb-3 flex flex-wrap gap-2">
        {can("leads.cadastrar") && !can("leads.gerenciar") && <Button className="rounded-full" onClick={() => setNovo(true)} data-testid="meus-novo-lead-btn"><Plus className="mr-1 h-4 w-4" />Novo lead</Button>}
        <IAButton onDone={() => setT2((x) => x + 1)} />
      </div>
      <NovoLead open={novo} produtos={produtos} proprio onClose={(ok) => { setNovo(false); ok && setT2((x) => x + 1); }} />
      <div className="mb-4 flex flex-wrap gap-2">
        {[["", "Ativos"], ...statusOpts.filter((o) => o.value !== "timer").map((o) => [o.value, o.label])].map(([k, l]) => (
          <button key={k} onClick={() => setSt(k)} data-testid={`meus-leads-filtro-${k || "ativos"}`} className={`rounded-full border px-3 py-1 text-xs font-semibold ${st === k ? "bg-primary text-white" : "bg-card"}`}>
            {l} · {k ? items.filter((x) => x.status === k).length : items.filter((x) => !["perdido", "convertido"].includes(x.status)).length}
          </button>
        ))}
        <LimparFiltros testid="meus-leads-limpar-filtros" ativo={!!st} onClick={() => setSt("")} />
      </div>
      {!shown.length ? <Empty>Nenhum lead aqui.</Empty> : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">{shown.map((l) => <LeadCard key={l.id} l={l} onOpen={onOpen} />)}</div>
      )}
    </div>
  );
}

function Consulta({ onOpen, tick, refresh }) {
  const { user, can } = useAuth();
  const produtos = useProdutos();
  const [items, setItems] = useState([]);
  const [cors, setCors] = useState([]);
  const [f, setF] = useState({ status: "", produto: "", origem: "", de: "", ate: "", corretor_id: "", busca: "" });
  const [busca, setBusca] = useState("");
  useEffect(() => { const t = setTimeout(() => setF((x) => (x.busca === busca.trim() ? x : { ...x, busca: busca.trim() })), 250); return () => clearTimeout(t); }, [busca]);
  const [todasOrigens, setTodas] = useState([]);
  useEffect(() => { api.get("/origens").then((r) => setTodas(r.data.map((o) => o.descricao))).catch(() => {}); }, []);
  const [sel, setSel] = useState([]);
  const [novo, setNovo] = useState(false);
  const [motivo, setMotivo] = useState("");
  const roleta = async () => {
    try { const { data } = await api.post("/leads/reatribuir-roleta", { lead_ids: sel, motivo }); toast.success(`${data.reatribuidos.length} lead(s) devolvido(s) à roleta`); refresh(); } catch (e) { toast.error(errMsg(e)); }
  };
  useEffect(() => { api.get("/leads-corretores").then((r) => setCors(r.data)); }, []);
  useEffect(() => { // enquanto digita, só vale a resposta da última busca
    let vivo = true;
    api.get("/leads", { params: Object.fromEntries(Object.entries(f).filter(([, v]) => v)) }).then((r) => { if (vivo) { setItems(r.data); setSel([]); } }).catch((e) => { if (vivo) toast.error(errMsg(e)); });
    return () => { vivo = false; };
  }, [f, tick]);
  const all = items.length > 0 && sel.length === items.length;
  return (
    <div data-testid="consulta-leads">
      <Card className="mb-4 grid grid-cols-2 gap-3 p-4 md:grid-cols-6">
        <Field label="Buscar" className="col-span-2"><input className="h-10 w-full rounded-md border px-3 text-sm" placeholder="Parte do nome ou do telefone" value={busca} onChange={(e) => setBusca(e.target.value)} data-testid="filtro-lead-busca" /></Field>
        <NativeSelect label="Status" value={f.status} onChange={(v) => setF({ ...f, status: v })} options={user?.role === "ADMIN" ? statusOptsAdmin : statusOpts} placeholder="Todos" testid="filtro-lead-status" />
        <NativeSelect label="Produto" value={f.produto} onChange={(v) => setF({ ...f, produto: v })} options={produtos.map((p) => ({ value: p.id, label: p.nome }))} placeholder="Todos" testid="filtro-lead-produto" />
        <NativeSelect label="Origem" value={f.origem} onChange={(v) => setF({ ...f, origem: v })} options={todasOrigens} placeholder="Todas" testid="filtro-lead-origem" />
        <NativeSelect label="Origem original" value={f.origem_original || ""} onChange={(v) => setF({ ...f, origem_original: v })} options={todasOrigens} placeholder="Todas" testid="filtro-lead-origem-original" />
        <NativeSelect label="Corretor" value={f.corretor_id} onChange={(v) => setF({ ...f, corretor_id: v })} options={[{ value: "sem", label: "Sem corretor" }, ...cors.map((c) => ({ value: c.id, label: c.name }))]} placeholder="Todos" testid="filtro-lead-corretor" />
        <Field label="De"><DateInput value={f.de} onChange={(v) => setF({ ...f, de: v })} testid="filtro-lead-de" /></Field>
        <Field label="Até"><DateInput value={f.ate} onChange={(v) => setF({ ...f, ate: v })} testid="filtro-lead-ate" /></Field>
        <LimparFiltros testid="leads-limpar-filtros" ativo={Object.values(f).some(Boolean)} onClick={() => { setBusca(""); setF({ status: "", produto: "", origem: "", de: "", ate: "", corretor_id: "", busca: "" }); }} />
      </Card>
      <div className="mb-3 flex flex-wrap items-end gap-2">
        <Button className="rounded-full" onClick={() => setNovo(true)} data-testid="novo-lead-btn"><Plus className="mr-1 h-4 w-4" />Novo lead</Button>
        <IAButton onDone={refresh} />
        <div className="ml-auto flex flex-wrap items-end gap-2" data-testid="atribuir-bar">
          <span className="pb-2 text-sm text-muted-foreground" data-testid="leads-selecionados">{sel.length} selecionado(s)</span>
          {sel.length > 0 && ["GERENTE", "ADMIN"].includes(user?.role) && <LoteEdit ids={sel} onDone={refresh} />}
          {sel.length > 0 && <TransferirBtn ids={sel} leads={items.filter((l) => sel.includes(l.id))} onDone={refresh} />}
          {sel.length > 0 && <ExcluirLeadBtn ids={sel} onDone={refresh} label="Excluir selecionados" testid="leads-excluir-selecionados" />}
          {can("leads.distribuir") && <>
            <input className="h-9 w-40 rounded-md border px-2 text-sm" placeholder="Motivo (opcional)" value={motivo} onChange={(e) => setMotivo(e.target.value)} data-testid="reatribuir-motivo" />
            <Button variant="outline" onClick={roleta} disabled={!sel.length} data-testid="reatribuir-roleta-btn">Devolver à roleta do produto</Button>
            <DistribuirBtn ids={sel} onDone={refresh} />
          </>}
        </div>
      </div>
      {!items.length ? <Empty>Nenhum lead para os filtros.</Empty> : (
        <Card className="overflow-x-auto p-0">
          <table className="w-full text-sm">
            <thead className="bg-secondary/60 text-left text-xs uppercase text-muted-foreground">
              <tr><th className="px-3 py-2"><Checkbox checked={all} onCheckedChange={() => setSel(all ? [] : items.map((l) => l.id))} data-testid="leads-select-all" /></th>
                {["Nome", "Telefone", "Produto", "Origem", "Cadastro", "Status", "Timer", "Corretor", "Cliente chamou de novo"].map((h) => <th key={h} className="px-3 py-2">{h}</th>)}</tr>
            </thead>
            <tbody>
              {items.map((l) => (
                <tr key={l.id} className="border-t hover:bg-secondary/30" data-testid={`lead-row-${l.id}`}>
                  <td className="px-3 py-2"><Checkbox checked={sel.includes(l.id)} onCheckedChange={() => setSel(sel.includes(l.id) ? sel.filter((x) => x !== l.id) : [...sel, l.id])} data-testid={`lead-check-${l.id}`} /></td>
                  <td className="px-3 py-2"><button className="text-left font-medium text-primary hover:underline" onClick={() => onOpen(l.id)} data-testid={`lead-open-${l.id}`}>{l.nome}</button><TesteTag r={l} /></td>
                  <td className="whitespace-nowrap px-3 py-2 tabular">{maskPhone(l.telefone)}</td>
                  <td className="px-3 py-2">{l.produto?.imovel_nome || l.produto?.nome}</td>
                  <td className="px-3 py-2">{l.origem || "-"}</td>
                  <td className="px-3 py-2 tabular">{fmtDate(l.created_at)}</td>
                  <td className="px-3 py-2"><span className={`whitespace-nowrap rounded-full border px-2 py-0.5 text-[11px] font-semibold ${leadStatus(l.status).cls}`}>{leadStatus(l.status).label}</span></td>
                  <td className="px-3 py-2"><LeadTimer l={l} testid={`lead-row-timer-${l.id}`} /></td>
                  <td className="px-3 py-2">{l.corretor_nome || (l.oferta ? <span className="text-amber-700">aguardando {l.oferta.nome}</span> : l.roleta_fila ? <span className="text-amber-700">aguardando distribuição ({l.roleta?.nome || "roleta"})</span> : <span className="text-amber-700" data-testid={`lead-aguardando-${l.id}`}>aguardando distribuição</span>)}{l.excecao_produto && <span className="ml-1 text-[10px] text-orange-700" title={`Exceção confirmada por ${l.excecao_produto.por_nome}`}>exceção</span>}{l.proprio && <span className="ml-1 rounded bg-emerald-100 px-1 text-[10px] font-semibold text-emerald-800" data-testid={`lead-proprio-${l.id}`}>próprio</span>}</td>
                  <td className="px-3 py-2"><AvisarCorretorBtn ld={l} onDone={refresh} testid={`lead-avisar-${l.id}`} />{l.reentrada?.contato && <p className="mt-1 whitespace-nowrap text-[10px] text-muted-foreground" data-testid={`lead-avisado-${l.id}`}>Avisado em {fmtDateTime(l.reentrada.em)}</p>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
      <NovoLead open={novo} produtos={produtos} onClose={(ok) => { setNovo(false); ok && refresh(); }} />
    </div>
  );
}

export default function Leads() {
  const { can } = useAuth();
  const [open, setOpen] = useState(() => new URLSearchParams(window.location.search).get("lead"));
  const [tick, setTick] = useState(0);
  const refresh = () => setTick((t) => t + 1);
  const gestor = can("leads.gerenciar");
  const meus = can("leads.ver");
  const distribui = can("leads.distribuir");
  const [nAguardando, setNAguardando] = useState(0);
  useEffect(() => { // contador no botão "Aguardando distribuição"
    if (!distribui) return undefined;
    const load = () => api.get("/leads-aguardando").then((r) => setNAguardando(r.data.length)).catch(() => {});
    load(); const t = setInterval(load, 60000); return () => clearInterval(t);
  }, [tick, distribui]);
  return (
    <div data-testid="leads-page">
      <PageHead title={gestor ? "Consulta de leads" : "Meus leads"} sub={gestor ? "Cadastre, filtre e atribua leads aos corretores." : "Leads atribuídos a você. Toque no card para atender."} />
      {gestor && meus ? (
        <Tabs defaultValue={new URLSearchParams(window.location.search).get("tab") === "aguardando" && can("leads.distribuir") ? "aguardando" : "consulta"}>
          <TabsList className="mb-4"><TabsTrigger value="consulta" data-testid="tab-consulta">Consulta</TabsTrigger>{can("leads.distribuir") && <TabsTrigger value="aguardando" data-testid="tab-leads-aguardando" className="gap-1.5">Aguardando distribuição{nAguardando > 0 && <span className="inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-red-600 px-1.5 text-[11px] font-bold leading-none text-white" data-testid="tab-leads-aguardando-n">{nAguardando}</span>}</TabsTrigger>}<TabsTrigger value="meus" data-testid="tab-meus-leads">Meus leads</TabsTrigger><TabsTrigger value="indicadores" data-testid="tab-leads-indicadores">Indicadores de atendimento</TabsTrigger><TabsTrigger value="plantao" data-testid="tab-leads-plantao">Por plantão</TabsTrigger></TabsList>
          <TabsContent value="plantao"><PainelPlantao /></TabsContent>
          {can("leads.distribuir") && <TabsContent value="aguardando"><LeadsAguardando key={tick} onOpen={setOpen} onCount={setNAguardando} /></TabsContent>}
          <TabsContent value="indicadores"><PainelTimer /></TabsContent>
          <TabsContent value="consulta"><Consulta onOpen={setOpen} tick={tick} refresh={refresh} /></TabsContent>
          <TabsContent value="meus"><MeusLeads onOpen={setOpen} tick={tick} /></TabsContent>
        </Tabs>
      ) : gestor ? <Consulta onOpen={setOpen} tick={tick} refresh={refresh} /> : <MeusLeads onOpen={setOpen} tick={tick} />}
      <LeadDetail id={open} onClose={() => setOpen(null)} onChange={refresh} />
    </div>
  );
}

function LoteEdit({ ids, onDone }) {
  const [open, setOpen] = useState(false);
  const [f, setF] = useState({ origem: "", produto_id: "", status: "" });
  const [motivo, setMotivo] = useState("");
  const origens = useOrigens();
  const [prods, setProds] = useState([]);
  useEffect(() => { if (open && !prods.length) api.get("/produtos").then((r) => setProds(r.data)).catch(() => {}); }, [open]); // eslint-disable-line
  const salvar = async () => {
    try {
      let n = 0;
      if (f.origem) n = (await api.post("/leads-origem", { lead_ids: ids, origem: f.origem, motivo })).data.alterados;
      const body = { lead_ids: ids, ...Object.fromEntries(Object.entries({ ...f, origem: "" }).filter(([, v]) => v)) };
      if (body.produto_id || body.status) n = Math.max(n, (await api.post("/leads/editar-lote", body)).data.alterados);
      toast.success(`${n} lead(s) alterado(s)`); setOpen(false); onDone?.();
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <>
      <Button size="sm" variant="outline" onClick={() => setOpen(true)} data-testid="leads-editar-lote-btn">Alterar em lote</Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-w-md" data-testid="leads-editar-lote-dialog">
          <DialogHeader><DialogTitle>Alterar {ids.length} lead(s)</DialogTitle></DialogHeader>
          <NativeSelect label="Alterar origem" value={f.origem} onChange={(v) => setF({ ...f, origem: v })} placeholder="Não alterar" options={origens} testid="lote-origem" />
          {f.origem && <TextField label="Motivo (opcional)" value={motivo} onChange={setMotivo} testid="lote-origem-motivo" />}
          <NativeSelect label="Produto de interesse" value={f.produto_id} onChange={(v) => setF({ ...f, produto_id: v })} placeholder="Não alterar" options={prods.map((p) => ({ value: p.id, label: p.nome }))} testid="lote-produto" />
          <NativeSelect label="Status" value={f.status} onChange={(v) => setF({ ...f, status: v })} placeholder="Não alterar" options={Object.entries(LEAD_STATUS).map(([value, x]) => ({ value, label: x.label }))} testid="lote-status" />
          <DialogFooter><Button onClick={salvar} data-testid="lote-salvar">Aplicar</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}
