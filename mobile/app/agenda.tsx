import { useCallback, useEffect, useMemo, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import { ChevronLeft, ChevronRight, Plus, Settings2 } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { fmtDateTime } from "@/src/format";
import { AG_STATUS, AG_TIPOS, addD, corDe, dayKey, pad, sod, toIso, validTime } from "@/src/leads";
import { AgBadge, AgItem, AgStatusActions, DataHora } from "@/src/components/AgendaKit";
import { C, F } from "@/src/theme";
import { Btn, Card, Chip, Chips, DateInput, Empty, H, Input, KV, Loading, P, Screen, Select, Sheet, s } from "@/src/ui";
import { LimparFiltros } from "@/src/components/LimparFiltros";
import { toast } from "@/src/toast";
import { agendar } from "@/src/agendaVencida";

const DIAS = ["Dom", "Seg", "Ter", "Qua", "Qui", "Sex", "Sáb"];
const HORAS = Array.from({ length: 15 }, (_, i) => i + 7);
const VIEWS = [["dia", "Dia"], ["semana", "Semana"], ["mes", "Mês"], ["lista", "Lista"]];
const TIPO_OPTS = Object.entries(AG_TIPOS).map(([value, label]) => ({ value, label }));

function range(view: string, ref: Date): [Date, Date] {
  if (view === "dia") return [sod(ref), addD(sod(ref), 1)];
  if (view === "semana") { const x = addD(sod(ref), -ref.getDay()); return [x, addD(x, 7)]; }
  const first = new Date(ref.getFullYear(), ref.getMonth(), 1);
  const x = addD(first, -first.getDay());
  return [x, addD(x, 42)];
}

function NovoAg({ open, onClose }: { open: boolean; onClose: (ok: boolean) => void }) {
  const [leads, setLeads] = useState<any[]>([]);
  const [f, setF] = useState({ lead_id: "", d: "", t: "09:00", tipo: "visita", descricao: "" });
  const [busy, setBusy] = useState(false);
  useEffect(() => { if (open) api.get("/leads").then((r: any[]) => setLeads(r.filter((l) => l.corretor_id && !["convertido", "perdido"].includes(l.status)))).catch(() => {}); }, [open]);
  const save = async () => {
    setBusy(true);
    try { await agendar({ lead_id: f.lead_id, inicio: toIso(f.d, f.t), tipo: f.tipo, descricao: f.descricao }); toast.success("Agendamento criado"); setF({ ...f, lead_id: "", d: "", descricao: "" }); onClose(true); }
    catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <Sheet visible={open} onClose={() => onClose(false)} title="Novo agendamento" testID="agenda-novo-dialog">
      <Select label="Lead" value={f.lead_id} onChange={(v) => setF({ ...f, lead_id: v })} options={leads.map((l) => ({ value: l.id, label: `${l.nome} — ${l.corretor_nome}` }))} testID="agenda-novo-lead" />
      <DataHora d={f.d} t={f.t} setD={(v) => setF((x) => ({ ...x, d: v }))} setT={(v) => setF((x) => ({ ...x, t: v }))} testid="agenda-novo" />
      <Select label="Tipo" value={f.tipo} onChange={(v) => setF({ ...f, tipo: v })} options={TIPO_OPTS} allowEmpty={false} testID="agenda-novo-tipo" />
      <Input label="Descrição" value={f.descricao} onChange={(v) => setF({ ...f, descricao: v })} testID="agenda-novo-descricao" />
      <Btn label="Agendar" onPress={save} loading={busy} disabled={!f.lead_id || !f.d || !validTime(f.t)} testID="agenda-novo-salvar" />
    </Sheet>
  );
}

function EventoSheet({ a, onClose, reload }: { a: any; onClose: () => void; reload: () => void }) {
  const router = useRouter();
  return (
    <Sheet visible={!!a} onClose={onClose} title={a?.lead_nome} testID="agenda-evento-dialog">
      {a && <>
        <KV k={AG_TIPOS[a.tipo]} v={fmtDateTime(a.inicio)} bold />
        <P muted>{a.produto_nome} · Corretor: {a.corretor_nome}</P>
        {!!a.descricao && <P>{a.descricao}</P>}
        <View style={s.row}><AgBadge status={a.status} testID="agenda-evento-status" /></View>
        {!!a.observacao && <P style={{ fontStyle: "italic" }}>“{a.observacao}”</P>}
        <AgStatusActions ag={a} onDone={() => { onClose(); reload(); }} />
        <Btn variant="outline" label="Abrir lead" onPress={() => { onClose(); router.push(`/lead/${a.lead_id}`); }} testID="agenda-abrir-lead" />
      </>}
    </Sheet>
  );
}

function MonthGrid({ de, ref, porDia, equipe, onDay }: { de: Date; ref: Date; porDia: Record<string, any[]>; equipe: boolean; onDay: (d: Date) => void }) {
  const hoje = dayKey(new Date());
  return (
    <View style={st.month}>
      {DIAS.map((d) => <Text key={d} style={st.wk}>{d}</Text>)}
      {Array.from({ length: 42 }, (_, i) => addD(de, i)).map((d) => {
        const k = dayKey(d);
        const evs = porDia[k] || [];
        return (
          <Pressable key={k} onPress={() => onDay(d)} style={[st.cell, d.getMonth() !== ref.getMonth() && st.cellOut]} testID={`agenda-dia-${k}`}>
            <Text style={[st.cellN, k === hoje && st.cellHoje]}>{d.getDate()}</Text>
            <View style={st.dots}>{evs.slice(0, 6).map((a) => <View key={a.id} style={[st.dotEv, { backgroundColor: equipe ? corDe(a.corretor_id) : AG_STATUS[a.status]?.dot }]} />)}</View>
            {evs.length > 0 && <Text style={st.cellC}>{evs.length}</Text>}
          </Pressable>
        );
      })}
    </View>
  );
}

function Calendario({ equipe }: { equipe: boolean }) {
  const [view, setView] = useState("semana");
  const [ref, setRef] = useState(new Date());
  const [items, setItems] = useState<any[] | null>(null);
  const [cors, setCors] = useState<any[]>([]);
  const [f, setF] = useState({ corretor_id: "", status: "" });
  const [ev, setEv] = useState<any>(null);
  const [novo, setNovo] = useState(false);
  const [de, ate] = range(view, ref);
  const load = useCallback(() => api.get("/agenda", { de: de.toISOString(), ate: ate.toISOString(), ...Object.fromEntries(Object.entries(f).filter(([, v]) => v)) })
    .then(setItems).catch(() => setItems([])), [view, ref, f]); // eslint-disable-line
  useEffect(() => { load(); }, [load]);
  useFocusEffect(useCallback(() => { load(); }, [load]));
  useEffect(() => { if (equipe) api.get("/users/options").then((r: any[]) => setCors(r.filter((u) => u.active && u.role !== "ADMIN" && u.role !== "SDR"))).catch(() => {}); }, [equipe]);
  const porDia = useMemo(() => (items || []).reduce((m: Record<string, any[]>, a) => { const k = dayKey(new Date(a.inicio)); (m[k] = m[k] || []).push(a); return m; }, {}), [items]);
  const step = (n: number) => setRef(view === "mes" ? new Date(ref.getFullYear(), ref.getMonth() + n, 1) : addD(ref, n * (view === "semana" ? 7 : 1)));
  const titulo = view === "mes" ? ref.toLocaleDateString("pt-BR", { month: "long", year: "numeric" }) : view === "dia" ? ref.toLocaleDateString("pt-BR", { weekday: "long", day: "2-digit", month: "long" }) : `${de.toLocaleDateString("pt-BR")} – ${addD(ate, -1).toLocaleDateString("pt-BR")}`;
  const dias = view === "dia" ? [sod(ref)] : Array.from({ length: 7 }, (_, i) => addD(de, i));
  const hoje = dayKey(new Date());
  return (
    <View style={{ gap: 12 }} testID="agenda-calendario">
      <Chips>{VIEWS.map(([k, l]) => <Chip key={k} label={l} active={view === k} onPress={() => setView(k)} testID={`agenda-view-${k}`} />)}</Chips>
      <View style={s.row}>
        <Pressable onPress={() => step(-1)} style={st.nav} testID="agenda-prev"><ChevronLeft size={22} color={C.onSurface} /></Pressable>
        <Btn small variant="outline" label="Hoje" onPress={() => setRef(new Date())} testID="agenda-hoje-btn" />
        <Pressable onPress={() => step(1)} style={st.nav} testID="agenda-next"><ChevronRight size={22} color={C.onSurface} /></Pressable>
        <Text style={st.titulo} numberOfLines={1} testID="agenda-titulo">{titulo}</Text>
      </View>
      <View style={s.grid2}>
        {equipe && <Select style={s.half} value={f.corretor_id} onChange={(v) => setF({ ...f, corretor_id: v })} options={cors.map((c) => ({ value: c.id, label: c.name }))} placeholder="Todos os corretores" testID="agenda-filtro-corretor" />}
        <Select style={s.half} value={f.status} onChange={(v) => setF({ ...f, status: v })} options={Object.entries(AG_STATUS).map(([value, x]) => ({ value, label: x.label }))} placeholder="Todos os status" testID="agenda-filtro-status" />
      </View>
      <LimparFiltros testID="agenda-limpar-filtros" ativo={!!(f.corretor_id || f.status)} onPress={() => setF({ corretor_id: "", status: "" })} />
      <Btn label="Agendar" icon={<Plus size={18} color={C.onBrandPrimary} />} onPress={() => setNovo(true)} testID="agenda-novo-btn" />
      <View style={st.legend}>
        {Object.values(AG_STATUS).map((x) => <View key={x.label} style={s.row}><View style={[st.dotEv, { backgroundColor: x.dot }]} /><Text style={st.legTxt}>{x.label}</Text></View>)}
        {equipe && <Text style={st.legTxt}>· barra lateral = cor do corretor</Text>}
      </View>
      {items === null ? <Loading /> : view === "mes" ? (
        <MonthGrid de={de} ref={ref} porDia={porDia} equipe={equipe} onDay={(d) => { setRef(d); setView("dia"); }} />
      ) : view === "lista" ? (
        !items.length ? <Empty>Sem agendamentos no período.</Empty> : (
          <View style={{ gap: 10 }} testID="agenda-lista">
            {items.map((a) => (
              <Card key={a.id} style={{ gap: 8 }}>
                <AgItem a={a} equipe={equipe} full onPress={() => setEv(a)} />
                <AgStatusActions ag={a} onDone={load} />
              </Card>
            ))}
          </View>
        )
      ) : view === "semana" ? (
        <View style={{ gap: 12 }}>
          {dias.map((d) => (
            <View key={dayKey(d)} style={{ gap: 6 }} testID={`agenda-semana-${dayKey(d)}`}>
              <Text style={[st.dayH, dayKey(d) === hoje && st.dayHoje]}>{DIAS[d.getDay()]} {pad(d.getDate())}/{pad(d.getMonth() + 1)}</Text>
              {(porDia[dayKey(d)] || []).length ? porDia[dayKey(d)].map((a) => <AgItem key={a.id} a={a} equipe={equipe} onPress={() => setEv(a)} />) : <Text style={st.vazio}>Sem agendamentos</Text>}
            </View>
          ))}
        </View>
      ) : (
        <View style={st.dayGrid}>
          {HORAS.map((h) => {
            const evs = (porDia[dayKey(ref)] || []).filter((a) => { const x = new Date(a.inicio).getHours(); return x === h || (h === HORAS[0] && x < h) || (h === HORAS[HORAS.length - 1] && x > h); });
            return (
              <View key={h} style={st.slot} testID={`agenda-slot-${dayKey(ref)}-${h}`}>
                <Text style={st.hora}>{pad(h)}:00</Text>
                <View style={[s.flex, { gap: 6 }]}>{evs.map((a) => <AgItem key={a.id} a={a} equipe={equipe} onPress={() => setEv(a)} />)}</View>
              </View>
            );
          })}
        </View>
      )}
      <EventoSheet a={ev} onClose={() => setEv(null)} reload={load} />
      <NovoAg open={novo} onClose={(ok) => { setNovo(false); if (ok) load(); }} />
    </View>
  );
}

const COLS = [["agendados", "Agendados"], ["confirmados", "Confirmados"], ["visitou", "Visitas realizadas"], ["no_show", "Não compareceu"], ["remarcados", "Remarcações"]];
const taxa = (r: any) => (r.taxa_comparecimento == null ? "-" : `${r.taxa_comparecimento.toLocaleString("pt-BR")}%`);

/** Indicadores da imobiliária por corretor e período. `compact` = só os totais (painel). */
export function Indicadores({ compact }: { compact?: boolean }) {
  const ini = new Date(new Date().getFullYear(), new Date().getMonth(), 1);
  const [p, setP] = useState({ de: dayKey(ini), ate: dayKey(new Date()) });
  const [d, setD] = useState<any>(null);
  useEffect(() => {
    const [y, m, dd] = p.ate.split("-").map(Number);
    api.get("/agenda-indicadores", { de: `${p.de}T00:00:00`, ate: `${dayKey(new Date(y, m - 1, dd + 1))}T00:00:00` }).then(setD).catch(() => setD(null));
  }, [p]);
  return (
    <View style={{ gap: 12 }} testID={compact ? "dash-indicadores" : "agenda-indicadores"}>
      {!compact && (
        <View style={s.grid2}>
          <DateInput style={s.half} label="De" value={p.de} onChange={(v) => v && setP({ ...p, de: v })} testID="ind-de" />
          <DateInput style={s.half} label="Até" value={p.ate} onChange={(v) => v && setP({ ...p, ate: v })} testID="ind-ate" />
        </View>
      )}
      {!d ? <Loading /> : <>
        <View style={st.kpis}>
          {[...COLS, ["taxa", "Comparecimento"]].map(([k, l]) => (
            <View key={k} style={st.kpi} testID={`ind-total-${k}`}><Text style={st.kpiL}>{l}</Text><Text style={st.kpiV}>{k === "taxa" ? taxa(d.total) : d.total[k]}</Text></View>
          ))}
        </View>
        {!compact && (d.linhas.length ? d.linhas.map((r: any) => (
          <Card key={r.corretor_id} testID={`ind-row-${r.corretor_id}`} style={{ gap: 6 }}>
            <View style={s.row}><View style={[st.dotEv, { backgroundColor: corDe(r.corretor_id) }]} /><Text style={[s.p, s.bold, s.flex]}>{r.corretor_nome}</Text><Text style={[s.p, s.bold]}>{taxa(r)}</Text></View>
            <Text style={st.legTxt}>{COLS.map(([k, l]) => `${l}: ${r[k]}`).join(" · ")}</Text>
          </Card>
        )) : <Empty>Sem agendamentos no período.</Empty>)}
        {!compact && <P muted>Taxa de comparecimento = visitas realizadas ÷ agendamentos com data vencida (sem contar os remarcados).</P>}
      </>}
    </View>
  );
}

function ConfigAlertas({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [c, setC] = useState<any>(null);
  useEffect(() => { if (open) api.get("/agenda-config").then((r: any) => setC({ ant: r.antecedencias_min.join(", "), atraso: String(r.atraso_min) })).catch(() => {}); }, [open]);
  const save = async () => {
    try { await api.put("/agenda-config", { antecedencias_min: c.ant.split(/[,; ]+/).filter(Boolean).map(Number), atraso_min: Number(c.atraso) }); toast.success("Alertas atualizados"); onClose(); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Sheet visible={open} onClose={onClose} title="Alertas de agendamento" testID="agenda-config-dialog">
      {!c ? <Loading /> : <>
        <Input label="Antecedências (minutos, separados por vírgula — 1440 = 1 dia)" value={c.ant} onChange={(v) => setC({ ...c, ant: v })} keyboardType="numbers-and-punctuation" testID="agenda-config-antecedencias" />
        <Input label="Alerta de agendamento sem status após (minutos)" value={c.atraso} onChange={(v) => setC({ ...c, atraso: v })} keyboardType="number-pad" testID="agenda-config-atraso" />
        <Btn label="Salvar" onPress={save} testID="agenda-config-save" />
      </>}
    </Sheet>
  );
}

export default function Agenda() {
  const { can } = useAuth();
  const equipe = can("agenda.equipe");
  const [tab, setTab] = useState("cal");
  const [cfg, setCfg] = useState(false);
  return (
    <Screen back title="Agenda" sub={equipe ? "Agendamentos da equipe, com status e indicadores de comparecimento." : "Seus agendamentos com leads."} testID="agenda-page"
      right={can("config.gerenciar") ? <Pressable onPress={() => setCfg(true)} style={s.iconBtn} testID="agenda-config-btn" accessibilityLabel="Alertas"><Settings2 size={22} color={C.onSurface} /></Pressable> : undefined}>
      {equipe && (
        <View style={s.row}>
          <Chip label="Calendário" active={tab === "cal"} onPress={() => setTab("cal")} testID="tab-agenda-calendario" />
          <Chip label="Indicadores" active={tab === "ind"} onPress={() => setTab("ind")} testID="tab-agenda-indicadores" />
        </View>
      )}
      {equipe && tab === "ind" ? <><H>Indicadores por corretor</H><Indicadores /></> : <Calendario equipe={equipe} />}
      <ConfigAlertas open={cfg} onClose={() => setCfg(false)} />
    </Screen>
  );
}

const st = StyleSheet.create({
  nav: { width: 44, height: 44, alignItems: "center", justifyContent: "center" },
  titulo: { flex: 1, fontFamily: F.displaySemi, fontSize: 15, color: C.onSurface, textTransform: "capitalize" },
  legend: { flexDirection: "row", flexWrap: "wrap", gap: 10, alignItems: "center" },
  legTxt: { fontFamily: F.body, fontSize: 11.5, color: C.muted },
  dotEv: { width: 9, height: 9, borderRadius: 5 },
  month: { flexDirection: "row", flexWrap: "wrap", backgroundColor: C.surfaceSecondary, borderRadius: 16, borderWidth: 1, borderColor: C.border, overflow: "hidden" },
  wk: { width: `${100 / 7}%`, textAlign: "center", fontFamily: F.bodyBold, fontSize: 11, color: C.muted, paddingVertical: 6, backgroundColor: C.surfaceTertiary },
  cell: { width: `${100 / 7}%`, minHeight: 62, borderTopWidth: 1, borderLeftWidth: 1, borderColor: C.divider, padding: 4, alignItems: "center", gap: 3 },
  cellOut: { opacity: 0.4 },
  cellN: { fontFamily: F.bodyBold, fontSize: 13, color: C.onSurface, minWidth: 22, textAlign: "center", borderRadius: 11, overflow: "hidden" },
  cellHoje: { backgroundColor: C.brandPrimary, color: C.onBrandPrimary },
  dots: { flexDirection: "row", flexWrap: "wrap", justifyContent: "center", gap: 2 },
  cellC: { fontFamily: F.bodyBold, fontSize: 10, color: C.muted },
  dayH: { fontFamily: F.bodyBold, fontSize: 13, color: C.onSurface },
  dayHoje: { color: C.success },
  vazio: { fontFamily: F.body, fontSize: 12, color: C.muted },
  dayGrid: { backgroundColor: C.surfaceSecondary, borderRadius: 16, borderWidth: 1, borderColor: C.border, overflow: "hidden" },
  slot: { flexDirection: "row", gap: 8, minHeight: 48, borderBottomWidth: 1, borderBottomColor: C.divider, padding: 6 },
  hora: { width: 44, fontFamily: F.body, fontSize: 11, color: C.muted, textAlign: "right", paddingTop: 4 },
  kpis: { flexDirection: "row", flexWrap: "wrap", gap: 10 },
  kpi: { flexBasis: "30%", flexGrow: 1, backgroundColor: C.surfaceSecondary, borderRadius: 14, borderWidth: 1, borderColor: C.border, padding: 10 },
  kpiL: { fontFamily: F.bodyBold, fontSize: 10, color: C.muted, textTransform: "uppercase" },
  kpiV: { fontFamily: F.display, fontSize: 22, color: C.onSurface, marginTop: 2 },
});
