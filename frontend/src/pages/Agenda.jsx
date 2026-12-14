import { LimparFiltros } from "@/components/LimparFiltros";
import { useEffect, useMemo, useState } from "react";
import { toast } from "sonner";
import { ChevronLeft, ChevronRight, Plus, Settings2 } from "lucide-react";
import { api, errMsg, fmtDateTime, fmtAgenda, montarDataHora } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { AG_STATUS, agStatus, AG_TIPOS, corDe, hhmm, pad } from "@/lib/leads";
import { PageHead, Card, Empty, NativeSelect, Field } from "@/components/Kit";
import { DateInput } from "@/components/Inputs";
import LeadDetail, { AgStatusActions, DataHora } from "@/components/LeadDetail";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { agendar } from "@/lib/agendaVencida";

const DIAS = ["Dom", "Seg", "Ter", "Qua", "Qui", "Sex", "Sáb"];
const HORAS = Array.from({ length: 15 }, (_, i) => i + 7);
const sod = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate());
const addD = (d, n) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
const key = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const MOVEL = ["agendado", "confirmado"];

function range(view, ref) {
  if (view === "dia") return [sod(ref), addD(sod(ref), 1)];
  if (view === "semana") { const s = addD(sod(ref), -ref.getDay()); return [s, addD(s, 7)]; }
  const first = new Date(ref.getFullYear(), ref.getMonth(), 1);
  const s = addD(first, -first.getDay());
  return [s, addD(s, 42)];
}

function Evento({ a, equipe, onOpen, compact }) {
  return (
    <div draggable={MOVEL.includes(a.status)} onDragStart={(e) => e.dataTransfer.setData("text/plain", a.id)} onClick={(e) => { e.stopPropagation(); onOpen(a); }}
      data-testid={`agenda-evento-${a.id}`} title={`${a.lead_nome} · ${AG_TIPOS[a.tipo]} · ${a.corretor_nome}`}
      className={`mb-1 cursor-pointer truncate rounded border-l-4 px-1.5 py-0.5 text-[11px] font-medium transition-transform hover:scale-[1.02] ${agStatus(a.status).cls}`}
      style={equipe ? { borderLeftColor: corDe(a.corretor_id) } : undefined}>
      {hhmm(a.inicio)} {a.lead_nome}{!compact && <span className="opacity-70"> · {AG_TIPOS[a.tipo]}</span>}
    </div>
  );
}

function NovoAg({ open, onClose }) {
  const [leads, setLeads] = useState([]);
  const [f, setF] = useState({ lead_id: "", d: "", t: "09:00", tipo: "visita", descricao: "" });
  useEffect(() => { open && api.get("/leads").then((r) => setLeads(r.data.filter((l) => l.corretor_id && !["convertido", "perdido"].includes(l.status)))); }, [open]);
  const save = async () => {
    try { await agendar({ lead_id: f.lead_id, inicio: montarDataHora(f.d, f.t), tipo: f.tipo, descricao: f.descricao }); toast.success("Agendamento criado"); onClose(true); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Dialog open={open} onOpenChange={() => onClose(false)}>
      <DialogContent data-testid="agenda-novo-dialog">
        <DialogHeader><DialogTitle>Novo agendamento</DialogTitle></DialogHeader>
        <NativeSelect label="Lead" value={f.lead_id} onChange={(v) => setF({ ...f, lead_id: v })} options={leads.map((l) => ({ value: l.id, label: `${l.nome} — ${l.corretor_nome}` }))} testid="agenda-novo-lead" />
        <Field label="Data e horário"><DataHora d={f.d} t={f.t} setD={(v) => setF((x) => ({ ...x, d: v }))} setT={(v) => setF((x) => ({ ...x, t: v }))} testid="agenda-novo" /></Field>
        <NativeSelect label="Tipo" value={f.tipo} onChange={(v) => setF({ ...f, tipo: v })} options={Object.entries(AG_TIPOS).map(([value, label]) => ({ value, label }))} testid="agenda-novo-tipo" />
        <Field label="Descrição"><Input value={f.descricao} onChange={(e) => setF({ ...f, descricao: e.target.value })} data-testid="agenda-novo-descricao" /></Field>
        <DialogFooter><Button onClick={save} disabled={!f.lead_id || !f.d} data-testid="agenda-novo-salvar">Agendar</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function EventoDialog({ a, onClose, onLead, reload }) {
  return (
    <Dialog open={!!a} onOpenChange={onClose}>
      <DialogContent data-testid="agenda-evento-dialog">
        {a && <>
          <DialogHeader><DialogTitle>{a.lead_nome}</DialogTitle></DialogHeader>
          <div className="space-y-1 text-sm">
            <p><b>{AG_TIPOS[a.tipo]}</b> · {fmtAgenda(a.inicio)}</p>
            <p className="text-muted-foreground">{a.produto_nome} · Corretor: {a.corretor_nome}</p>
            {a.descricao && <p>{a.descricao}</p>}
            <p><span className={`rounded-full border px-2 py-0.5 text-xs font-bold ${agStatus(a.status).cls}`} data-testid="agenda-evento-status">{agStatus(a.status).label}</span></p>
            {a.observacao && <p className="italic">“{a.observacao}”</p>}
          </div>
          <AgStatusActions ag={a} onDone={() => { onClose(); reload(); }} />
          <DialogFooter><Button variant="outline" onClick={() => onLead(a.lead_id)} data-testid="agenda-abrir-lead">Abrir lead</Button></DialogFooter>
        </>}
      </DialogContent>
    </Dialog>
  );
}

function Calendario({ equipe }) {
  const [view, setView] = useState("semana");
  const [ref, setRef] = useState(new Date());
  const [items, setItems] = useState([]);
  const [cors, setCors] = useState([]);
  const [f, setF] = useState({ corretor_id: "", status: "" });
  const [ev, setEv] = useState(null);
  const [lead, setLead] = useState(null);
  const [novo, setNovo] = useState(false);
  const [de, ate] = range(view, ref);
  const load = () => api.get("/agenda", { params: { de: de.toISOString(), ate: ate.toISOString(), ...Object.fromEntries(Object.entries(f).filter(([, v]) => v)) } }).then((r) => setItems(r.data));
  useEffect(() => { load(); }, [view, ref, f]); // eslint-disable-line
  useEffect(() => { equipe && api.get("/users/options").then((r) => setCors(r.data.filter((u) => u.active && u.role !== "ADMIN" && u.role !== "SDR"))); }, [equipe]);
  const porDia = useMemo(() => items.reduce((m, a) => { const k = key(new Date(a.inicio)); (m[k] = m[k] || []).push(a); return m; }, {}), [items]);
  const mover = async (id, dia, hora) => {
    const a = items.find((x) => x.id === id);
    if (!a || !MOVEL.includes(a.status)) return;
    const o = new Date(a.inicio);
    const n = new Date(dia.getFullYear(), dia.getMonth(), dia.getDate(), hora ?? o.getHours(), hora == null ? o.getMinutes() : 0);
    if (+n === +o) return;
    if (!window.confirm(`Remarcar ${a.lead_nome} para ${n.toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })}?`)) return;
    try { await api.post(`/agenda/${id}/status`, { status: "remarcado", nova_data: n.toISOString(), observacao: "Remarcado pela agenda" }); toast.success("Agendamento remarcado"); load(); } catch (e) { toast.error(errMsg(e)); }
  };
  const drop = (dia, hora) => ({ onDragOver: (e) => e.preventDefault(), onDrop: (e) => { e.preventDefault(); mover(e.dataTransfer.getData("text/plain"), dia, hora); } });
  const step = (n) => setRef(view === "mes" ? new Date(ref.getFullYear(), ref.getMonth() + n, 1) : addD(ref, n * (view === "semana" ? 7 : 1)));
  const titulo = view === "mes" ? ref.toLocaleDateString("pt-BR", { month: "long", year: "numeric" }) : view === "dia" ? ref.toLocaleDateString("pt-BR", { weekday: "long", day: "2-digit", month: "long" }) : `${de.toLocaleDateString("pt-BR")} – ${addD(ate, -1).toLocaleDateString("pt-BR")}`;
  const hoje = key(new Date());
  const dias = view === "dia" ? [sod(ref)] : Array.from({ length: 7 }, (_, i) => addD(de, i));
  return (
    <div data-testid="agenda-calendario">
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <div className="flex rounded-full border bg-card p-0.5">
          {[["dia", "Dia"], ["semana", "Semana"], ["mes", "Mês"], ["lista", "Lista"]].map(([k, l]) => (
            <button key={k} onClick={() => setView(k)} data-testid={`agenda-view-${k}`} className={`rounded-full px-3 py-1 text-sm font-semibold transition-colors ${view === k ? "bg-primary text-white" : "hover:bg-secondary"}`}>{l}</button>
          ))}
        </div>
        <Button size="icon" variant="ghost" onClick={() => step(-1)} data-testid="agenda-prev"><ChevronLeft className="h-4 w-4" /></Button>
        <Button size="sm" variant="outline" onClick={() => setRef(new Date())} data-testid="agenda-hoje-btn">Hoje</Button>
        <Button size="icon" variant="ghost" onClick={() => step(1)} data-testid="agenda-next"><ChevronRight className="h-4 w-4" /></Button>
        <p className="font-display text-lg font-semibold capitalize" data-testid="agenda-titulo">{titulo}</p>
        <div className="ml-auto flex flex-wrap items-end gap-2">
          {equipe && <NativeSelect className="w-48" label="" value={f.corretor_id} onChange={(v) => setF({ ...f, corretor_id: v })} options={cors.map((c) => ({ value: c.id, label: c.name }))} placeholder="Todos os corretores" testid="agenda-filtro-corretor" />}
          <NativeSelect className="w-40" label="" value={f.status} onChange={(v) => setF({ ...f, status: v })} options={Object.entries(AG_STATUS).map(([value, s]) => ({ value, label: s.label }))} placeholder="Todos os status" testid="agenda-filtro-status" />
          <LimparFiltros testid="agenda-limpar-filtros" ativo={!!(f.corretor_id || f.status)} onClick={() => setF({ corretor_id: "", status: "" })} />
          <Button className="rounded-full" onClick={() => setNovo(true)} data-testid="agenda-novo-btn"><Plus className="mr-1 h-4 w-4" />Agendar</Button>
        </div>
      </div>
      <div className="mb-3 flex flex-wrap gap-3 text-[11px]">
        {Object.values(AG_STATUS).map((s) => <span key={s.label} className="flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-full" style={{ background: s.dot }} />{s.label}</span>)}
        {equipe && <span className="text-muted-foreground">· barra lateral = cor do corretor · arraste para remarcar</span>}
      </div>
      {view === "mes" && (
        <Card className="grid grid-cols-7 overflow-hidden p-0">
          {DIAS.map((d) => <div key={d} className="border-b bg-secondary/50 px-2 py-1 text-xs font-semibold uppercase text-muted-foreground">{d}</div>)}
          {Array.from({ length: 42 }, (_, i) => addD(de, i)).map((d) => (
            <div key={key(d)} {...drop(d)} data-testid={`agenda-dia-${key(d)}`} className={`min-h-[104px] border-b border-r p-1 ${d.getMonth() !== ref.getMonth() ? "bg-secondary/20 opacity-60" : ""}`}>
              <p className={`mb-1 text-xs font-bold ${key(d) === hoje ? "inline-block rounded-full bg-primary px-1.5 text-white" : ""}`}>{d.getDate()}</p>
              {(porDia[key(d)] || []).slice(0, 4).map((a) => <Evento key={a.id} a={a} equipe={equipe} onOpen={setEv} compact />)}
              {(porDia[key(d)] || []).length > 4 && <button className="text-[10px] text-primary" onClick={() => { setRef(d); setView("dia"); }}>+{porDia[key(d)].length - 4} mais</button>}
            </div>
          ))}
        </Card>
      )}
      {(view === "semana" || view === "dia") && (
        <Card className="overflow-x-auto p-0">
          <div className="grid min-w-[720px]" style={{ gridTemplateColumns: `56px repeat(${dias.length}, 1fr)` }}>
            <div className="border-b" />
            {dias.map((d) => <div key={key(d)} className={`border-b border-l px-2 py-1.5 text-xs font-semibold ${key(d) === hoje ? "bg-emerald-50 text-emerald-900" : ""}`}>{DIAS[d.getDay()]} {d.getDate()}/{d.getMonth() + 1}</div>)}
            {HORAS.map((h) => [
              <div key={`h${h}`} className="border-b px-1 py-1 text-right text-[10px] text-muted-foreground">{pad(h)}:00</div>,
              ...dias.map((d) => (
                <div key={`${key(d)}-${h}`} {...drop(d, h)} data-testid={`agenda-slot-${key(d)}-${h}`} className="min-h-[44px] border-b border-l p-0.5">
                  {(porDia[key(d)] || []).filter((a) => { const x = new Date(a.inicio).getHours(); return x === h || (h === HORAS[0] && x < h) || (h === HORAS[HORAS.length - 1] && x > h); }).map((a) => <Evento key={a.id} a={a} equipe={equipe} onOpen={setEv} compact={view === "semana"} />)}
                </div>
              )),
            ])}
          </div>
        </Card>
      )}
      {view === "lista" && (
        !items.length ? <Empty>Sem agendamentos no período.</Empty> : (
          <Card className="divide-y p-0" data-testid="agenda-lista">
            {items.map((a) => (
              <div key={a.id} className="flex flex-wrap items-center gap-3 px-4 py-3" style={equipe ? { borderLeft: `4px solid ${corDe(a.corretor_id)}` } : undefined}>
                <div className="w-36 text-sm tabular">{fmtAgenda(a.inicio)}</div>
                <button className="flex-1 text-left" onClick={() => setEv(a)} data-testid={`agenda-lista-${a.id}`}>
                  <p className="font-medium">{a.lead_nome} <span className="text-xs text-muted-foreground">· {AG_TIPOS[a.tipo]} · {a.produto_nome}</span></p>
                  <p className="text-xs text-muted-foreground">{a.corretor_nome}{a.descricao ? ` · ${a.descricao}` : ""}</p>
                </button>
                <span className={`rounded-full border px-2 py-0.5 text-xs font-bold ${agStatus(a.status).cls}`}>{agStatus(a.status).label}</span>
                <AgStatusActions ag={a} onDone={load} />
              </div>
            ))}
          </Card>
        )
      )}
      {view === "lista" && <p className="mt-2 text-xs text-muted-foreground">Período: {titulo}. Use as setas para navegar ou mude para mês.</p>}
      <EventoDialog a={ev} onClose={() => setEv(null)} onLead={(id) => { setEv(null); setLead(id); }} reload={load} />
      <LeadDetail id={lead} onClose={() => setLead(null)} onChange={load} />
      <NovoAg open={novo} onClose={(ok) => { setNovo(false); ok && load(); }} />
    </div>
  );
}

function Indicadores() {
  const ini = new Date(new Date().getFullYear(), new Date().getMonth(), 1);
  const [p, setP] = useState({ de: key(ini), ate: key(new Date()) });
  const [d, setD] = useState(null);
  useEffect(() => { api.get("/agenda-indicadores", { params: { de: `${p.de}T00:00:00`, ate: `${key(addD(new Date(`${p.ate}T00:00:00`), 1))}T00:00:00` } }).then((r) => setD(r.data)); }, [p]);
  const cols = [["agendados", "Agendados"], ["confirmados", "Confirmados"], ["visitou", "Visitas realizadas"], ["no_show", "Não compareceu"], ["remarcados", "Remarcações"]];
  const taxa = (r) => (r.taxa_comparecimento == null ? "-" : `${r.taxa_comparecimento.toLocaleString("pt-BR")}%`);
  return (
    <div data-testid="agenda-indicadores">
      <div className="mb-4 flex flex-wrap gap-3">
        <Field label="De"><DateInput value={p.de} onChange={(v) => v && setP({ ...p, de: v })} testid="ind-de" /></Field>
        <Field label="Até"><DateInput value={p.ate} onChange={(v) => v && setP({ ...p, ate: v })} testid="ind-ate" /></Field>
      </div>
      {d && (
        <>
          <div className="mb-4 grid grid-cols-2 gap-3 md:grid-cols-6">
            {[...cols, ["taxa", "Taxa de comparecimento"]].map(([k, l]) => (
              <Card key={k} className="p-4" data-testid={`ind-total-${k}`}><p className="text-[11px] font-semibold uppercase text-muted-foreground">{l}</p><p className="mt-1 font-display text-2xl font-bold tabular">{k === "taxa" ? taxa(d.total) : d.total[k]}</p></Card>
            ))}
          </div>
          <Card className="overflow-x-auto p-0">
            <table className="w-full text-sm">
              <thead className="bg-secondary/60 text-left text-xs uppercase text-muted-foreground"><tr><th className="px-3 py-2">Corretor</th>{cols.map(([, l]) => <th key={l} className="px-3 py-2">{l}</th>)}<th className="px-3 py-2">Comparecimento</th></tr></thead>
              <tbody>
                {d.linhas.map((r) => (
                  <tr key={r.corretor_id} className="border-t" data-testid={`ind-row-${r.corretor_id}`}>
                    <td className="px-3 py-2 font-medium"><span className="mr-2 inline-block h-2.5 w-2.5 rounded-full" style={{ background: corDe(r.corretor_id) }} />{r.corretor_nome}</td>
                    {cols.map(([k]) => <td key={k} className="px-3 py-2 tabular">{r[k]}</td>)}
                    <td className="px-3 py-2 tabular font-semibold">{taxa(r)}</td>
                  </tr>
                ))}
                {!d.linhas.length && <tr><td colSpan={7} className="p-6 text-center text-muted-foreground">Sem agendamentos no período.</td></tr>}
              </tbody>
            </table>
          </Card>
          <p className="mt-2 text-xs text-muted-foreground">Taxa de comparecimento = visitas realizadas ÷ agendamentos com data vencida (sem contar os remarcados).</p>
        </>
      )}
    </div>
  );
}

function ConfigAlertas() {
  const [c, setC] = useState(null);
  const [open, setOpen] = useState(false);
  useEffect(() => { open && api.get("/agenda-config").then((r) => setC({ ant: r.data.antecedencias_min.join(", "), atraso: r.data.atraso_min })); }, [open]);
  const save = async () => {
    try { await api.put("/agenda-config", { antecedencias_min: c.ant.split(/[,; ]+/).filter(Boolean).map(Number), atraso_min: Number(c.atraso) }); toast.success("Alertas atualizados"); setOpen(false); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <>
      <Button variant="outline" size="sm" onClick={() => setOpen(true)} data-testid="agenda-config-btn"><Settings2 className="mr-1 h-4 w-4" />Alertas</Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent data-testid="agenda-config-dialog">
          <DialogHeader><DialogTitle>Alertas de agendamento</DialogTitle></DialogHeader>
          {c && <>
            <Field label="Antecedências (minutos, separados por vírgula — 1440 = 1 dia)"><Input value={c.ant} onChange={(e) => setC({ ...c, ant: e.target.value })} data-testid="agenda-config-antecedencias" /></Field>
            <Field label="Alerta de agendamento sem status após (minutos)"><Input type="number" value={c.atraso} onChange={(e) => setC({ ...c, atraso: e.target.value })} data-testid="agenda-config-atraso" /></Field>
          </>}
          <DialogFooter><Button onClick={save} data-testid="agenda-config-save">Salvar</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}

export default function Agenda() {
  const { can } = useAuth();
  const equipe = can("agenda.equipe");
  return (
    <div data-testid="agenda-page">
      <PageHead title="Agenda" sub={equipe ? "Agendamentos da equipe, com status e indicadores de comparecimento." : "Seus agendamentos com leads."}>
        {can("config.gerenciar") && <ConfigAlertas />}
      </PageHead>
      {equipe ? (
        <Tabs defaultValue="cal">
          <TabsList className="mb-4"><TabsTrigger value="cal" data-testid="tab-agenda-calendario">Calendário</TabsTrigger><TabsTrigger value="ind" data-testid="tab-agenda-indicadores">Indicadores</TabsTrigger></TabsList>
          <TabsContent value="cal"><Calendario equipe /></TabsContent>
          <TabsContent value="ind"><Indicadores /></TabsContent>
        </Tabs>
      ) : <Calendario equipe={false} />}
    </div>
  );
}

export function AgendaHoje() {
  const [items, setItems] = useState(null);
  const { user } = useAuth();
  useEffect(() => {
    const d = sod(new Date());
    api.get("/agenda", { params: { de: d.toISOString(), ate: addD(d, 1).toISOString(), corretor_id: user.id } }).then((r) => setItems(r.data.filter((a) => a.corretor_id === user.id))).catch(() => setItems([]));
  }, [user.id]);
  if (!items) return null;
  return (
    <Card data-testid="agenda-hoje">
      <h3 className="mb-3 font-display text-lg font-semibold">Seus agendamentos de hoje</h3>
      {!items.length ? <p className="text-sm text-muted-foreground">Nenhum agendamento hoje.</p> : items.map((a) => (
        <div key={a.id} className="flex items-center justify-between border-b py-2 text-sm last:border-0" data-testid={`agenda-hoje-${a.id}`}>
          <span><b className="tabular">{hhmm(a.inicio)}</b> · {a.lead_nome} <span className="text-xs text-muted-foreground">({AG_TIPOS[a.tipo]})</span></span>
          <span className={`rounded-full border px-2 py-0.5 text-[11px] font-bold ${agStatus(a.status).cls}`}>{agStatus(a.status).label}</span>
        </div>
      ))}
    </Card>
  );
}
