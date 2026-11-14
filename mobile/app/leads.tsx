import { useCallback, useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import { Check, Plus, SlidersHorizontal, Sparkles } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { fmtDate, maskPhone } from "@/src/format";
import { LEAD_STATUS, ORIGENS, useProdutos } from "@/src/leads";
import { C, F } from "@/src/theme";
import { Banner, Btn, Chip, Chips, DateInput, Empty, Input, Loading, P, Screen, Select, Sheet, s } from "@/src/ui";
import { LimparFiltros } from "@/src/components/LimparFiltros";
import { toast } from "@/src/toast";
import { LeadTimer } from "@/src/components/LeadTimer";
import { LeadWhatsAppBtn } from "@/src/components/LeadWhatsApp";

const statusBase = Object.entries(LEAD_STATUS).map(([value, x]) => ({ value, label: x.label }));
const statusOpts = [...statusBase, { value: "timer", label: "Com timer em andamento" }];
const ATIVO = (l: any) => !["perdido", "convertido"].includes(l.status);
const prodNome = (l: any) => l.produto?.imovel_nome || l.produto?.nome;

function LeadCard({ l, onOpen }: { l: any; onOpen: () => void }) {
  const t = LEAD_STATUS[l.status] || LEAD_STATUS.novo;
  const novo = l.status === "novo" || l.visto === false;
  return (
    <Pressable onPress={onOpen} testID={`lead-card-${l.id}`} style={({ pressed }) => [st.card, { backgroundColor: t.bg, borderColor: t.border }, novo && st.novo, pressed && { opacity: 0.85 }]}>
      {novo && <View style={st.novoTag}><Sparkles size={10} color="#FFFFFF" /><Text style={st.novoTxt}>NOVO</Text></View>}
      <Text style={[st.nome, { color: t.text }]} numberOfLines={2}>{l.nome}</Text>
      <Text style={[st.small, { color: t.text }]}>{maskPhone(l.telefone)}</Text>
      <Text style={[st.prod, { color: t.text }]} numberOfLines={1}>{prodNome(l)}</Text>
      <View style={s.between}><Text style={[st.st, { color: t.text }]} numberOfLines={1}>{t.label.toUpperCase()}</Text><Text style={[st.small, { color: t.text }]}>{fmtDate(l.created_at)}</Text></View>
      <LeadTimer l={l} testID={`lead-timer-${l.id}`} />
      {l.ultimo_orc && <Text style={[st.orc, { color: t.text }]} testID={`lead-orc-status-${l.id}`}>Orçamento #{l.ultimo_orc.numero}: {l.ultimo_orc.status === "aberto" ? `aberto ${l.ultimo_orc.qtd}×` : "enviado, não aberto"}</Text>}
      {l.alerta_contato && <Text style={st.alerta}>Novo contato necessário</Text>}
    </Pressable>
  );
}

function MeusLeads({ tick }: { tick: number }) {
  const { user, can } = useAuth();
  const produtos = useProdutos();
  const [novo, setNovo] = useState(false);
  const router = useRouter();
  const [items, setItems] = useState<any[] | null>(null);
  const [f, setF] = useState("");
  const [of, setOf] = useState<any[]>([]);
  const [now, setNow] = useState(Date.now());
  const loadOf = () => api.get("/leads-ofertas").then(setOf).catch(() => {});
  useEffect(() => { loadOf(); const t = setInterval(() => setNow(Date.now()), 1000); const t2 = setInterval(loadOf, 30000); return () => { clearInterval(t); clearInterval(t2); }; }, [tick]); // eslint-disable-line
  const act = async (id: string, a: string) => {
    try { await api.post(`/leads/${id}/${a}`); toast.success(a === "aceitar" ? "Lead aceito" : "Lead recusado"); } catch (e) { toast.error(errMsg(e)); }
    loadOf(); api.get("/leads", { corretor_id: user.id }).then(setItems).catch(() => {});
  };
  const resta = (iso: string) => { const sec = Math.max(0, Math.floor((new Date(iso).getTime() - now) / 1000)); return `${Math.floor(sec / 60)}:${String(sec % 60).padStart(2, "0")}`; };
  useEffect(() => { api.get("/leads", { corretor_id: user.id }).then(setItems).catch(() => setItems([])); }, [tick, user.id]);
  if (!items) return <Loading />;
  const shown = items.filter((l) => (f ? l.status === f : ATIVO(l)));
  return (
    <View style={{ gap: 12 }} testID="meus-leads">
      {of.length > 0 && (
        <View style={st.of} testID="ofertas-roleta">
          <Text style={st.ofT}>Leads da roleta aguardando seu aceite</Text>
          {of.map((l) => (
            <View key={l.id} style={st.ofRow} testID={`oferta-${l.id}`}>
              <View style={s.flex}><Text style={st.rowN}>{l.nome}</Text><Text style={st.small}>{l.produto?.nome} · resta <Text style={st.ofCount} testID={`oferta-countdown-${l.id}`}>{resta(l.oferta.expira_em)}</Text></Text></View>
              <Btn small label="Aceitar" onPress={() => act(l.id, "aceitar")} testID={`oferta-aceitar-${l.id}`} />
              <Btn small variant="ghost" label="Recusar" onPress={() => act(l.id, "recusar")} testID={`oferta-recusar-${l.id}`} />
            </View>
          ))}
        </View>
      )}
      {can("leads.cadastrar") && !can("leads.gerenciar") && <Btn label="Novo lead" icon={<Plus size={18} color={C.onBrandPrimary} />} onPress={() => setNovo(true)} testID="meus-novo-lead-btn" />}
      <NovoLead open={novo} produtos={produtos} onClose={(ok) => { setNovo(false); if (ok) api.get("/leads", { corretor_id: user.id }).then(setItems).catch(() => {}); }} />
      <LeadWhatsAppBtn onDone={() => api.get("/leads", { corretor_id: user.id }).then(setItems).catch(() => {})} />
      <Chips>
        {[["", "Ativos"], ...statusBase.map((o) => [o.value, o.label])].map(([k, l]) => (
          <Chip key={k || "ativos"} label={`${l} · ${k ? items.filter((x) => x.status === k).length : items.filter(ATIVO).length}`} active={f === k} onPress={() => setF(k)} testID={`meus-leads-filtro-${k || "ativos"}`} />
        ))}
      </Chips>
      <LimparFiltros testID="meus-leads-limpar-filtros" ativo={!!f} onPress={() => setF("")} />
      {!shown.length ? <Empty>Nenhum lead aqui.</Empty> : <View style={st.grid}>{shown.map((l) => <LeadCard key={l.id} l={l} onOpen={() => router.push(`/lead/${l.id}`)} />)}</View>}
    </View>
  );
}

const EMPTY_LEAD = { nome: "", email: "", telefone: "", produto_id: "", imovel_id: "", origem: "", tipo_imovel: "" };
function NovoLead({ open, onClose, produtos }: { open: boolean; onClose: (ok: boolean) => void; produtos: any[] }) {
  const [f, setF] = useState<any>(EMPTY_LEAD);
  const [imoveis, setImoveis] = useState<any[]>([]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  useEffect(() => { if (open) { setF(EMPTY_LEAD); setErr(""); } }, [open]);
  useEffect(() => { if (f.produto_id === "imoveis" && !imoveis.length) api.get("/imoveis").then(setImoveis).catch(() => {}); }, [f.produto_id]); // eslint-disable-line
  const sv = (k: string) => (v: any) => { setErr(""); setF((x: any) => ({ ...x, [k]: v })); };
  const save = async () => {
    setBusy(true); setErr("");
    try { const d = await api.post("/leads", { ...f, imovel_id: f.imovel_id || null }); toast.success(d.corretor_id && !d.roleta ? "Lead cadastrado e atribuído a você — timer iniciado" : d.ofertado_a ? `Lead cadastrado e ofertado a ${d.ofertado_a} (roleta ${d.roleta})` : d.roleta ? `Lead cadastrado na fila da roleta ${d.roleta}` : "Lead cadastrado"); onClose(true); } catch (e) { setErr(errMsg(e)); toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <Sheet visible={open} onClose={() => onClose(false)} title="Novo lead" testID="novo-lead-dialog">
      <Input label="Nome" value={f.nome} onChange={sv("nome")} testID="lead-nome-input" />
      <Input label="Telefone / WhatsApp" value={f.telefone} onChange={(v) => sv("telefone")(maskPhone(v))} keyboardType="phone-pad" testID="lead-telefone-input" />
      <Input label="E-mail" value={f.email} onChange={sv("email")} keyboardType="email-address" autoCapitalize="none" testID="lead-email-input" />
      <Select label="Produto de interesse" value={f.produto_id} onChange={(v) => setF((x: any) => ({ ...x, produto_id: v, imovel_id: "" }))}
        options={produtos.map((p) => ({ value: p.id, label: p.id === "imoveis" ? "Imóvel" : p.nome }))} testID="lead-produto-select" />
      <Select label="Origem" value={f.origem} onChange={sv("origem")} options={ORIGENS} testID="lead-origem-select" />
      <Select label="Tipo de imóvel de interesse" value={f.tipo_imovel || ""} onChange={sv("tipo_imovel")} options={["Loteamento", "Apartamento", "Casa", "Usados", "Chácara", "Fazenda"]} placeholder="Não informado" testID="lead-tipo-imovel-select" />
      {f.produto_id === "imoveis" && <Select label="Imóvel da carteira" placeholder="Genérico (sem imóvel definido)" value={f.imovel_id} onChange={sv("imovel_id")}
        options={imoveis.map((i) => ({ value: i.id, label: `${i.codigo || ""} ${i.titulo || i.tipo || ""}`.trim() }))} testID="lead-imovel-select" />}
      <P muted>A data de entrada é registrada automaticamente.</P>
      {!!err && <Banner tone="error" testID="lead-save-error">{err}</Banner>}
      <Btn label="Cadastrar lead" onPress={save} loading={busy} disabled={!f.nome || !f.telefone || !f.produto_id} testID="lead-save-btn" />
    </Sheet>
  );
}

const EMPTY_F = { status: "", produto: "", origem: "", de: "", ate: "", corretor_id: "" };
function Consulta({ tick, refresh }: { tick: number; refresh: () => void }) {
  const router = useRouter();
  const produtos = useProdutos();
  const [items, setItems] = useState<any[] | null>(null);
  const [cors, setCors] = useState<any[]>([]);
  const [f, setF] = useState(EMPTY_F);
  const [showF, setShowF] = useState(false);
  const [sel, setSel] = useState<string[]>([]);
  const [alvo, setAlvo] = useState("");
  const [crit, setCrit] = useState<string | null>(null);
  const [novo, setNovo] = useState(false);
  const [busy, setBusy] = useState(false);
  const [motivo, setMotivo] = useState("");
  const roleta = async () => {
    setBusy(true);
    try { const d = await api.post("/leads/reatribuir-roleta", { lead_ids: sel, motivo }); toast.success(`${d.reatribuidos.length} lead(s) devolvido(s) à roleta`); setMotivo(""); refresh(); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  useEffect(() => { api.get("/leads-corretores").then(setCors).catch(() => {}); }, []);
  useEffect(() => { api.get("/leads", Object.fromEntries(Object.entries(f).filter(([, v]) => v))).then((r: any[]) => { setItems(r); setSel([]); }).catch(() => setItems([])); }, [f, tick]);
  const atribuir = async (confirmar = false) => {
    setBusy(true);
    try {
      const d = await api.post("/leads/atribuir", { lead_ids: sel, corretor_id: alvo, confirmar_excecao: confirmar, motivo });
      toast.success(`${d.atribuidos} lead(s) atribuído(s)${d.excecoes ? ` · ${d.excecoes} com exceção de produto` : ""}`);
      setCrit(null); setMotivo(""); refresh();
    } catch (e: any) {
      if (e?.status === 409 && e?.detail?.code === "produto_nao_atendido") setCrit(e.detail.message); else toast.error(errMsg(e));
    } finally { setBusy(false); }
  };
  const nFil = Object.values(f).filter(Boolean).length;
  const all = !!items?.length && sel.length === items.length;
  const tog = (id: string) => setSel((x) => (x.includes(id) ? x.filter((y) => y !== id) : [...x, id]));
  return (
    <View style={{ gap: 12 }} testID="consulta-leads">
      <View style={s.row}>
        <Btn style={s.flex} label="Novo lead" icon={<Plus size={18} color={C.onBrandPrimary} />} onPress={() => setNovo(true)} testID="novo-lead-btn" />
        <Pressable onPress={() => setShowF(true)} style={st.filterBtn} testID="leads-filtros-btn"><SlidersHorizontal size={20} color={C.onSurface} />{nFil > 0 && <View style={st.dot}><Text style={st.dotTxt}>{nFil}</Text></View>}</Pressable>
      </View>
      <LimparFiltros testID="leads-limpar-filtros" ativo={nFil > 0} onPress={() => setF(EMPTY_F)} />
      <LeadWhatsAppBtn onDone={refresh} />
      <View style={st.bar} testID="atribuir-bar">
        <View style={s.between}>
          <Pressable onPress={() => setSel(all ? [] : (items || []).map((l) => l.id))} style={st.chkRow} testID="leads-select-all"><Box on={all} /><Text style={s.p}>Todos</Text></Pressable>
          <Text style={[s.p, s.muted]} testID="leads-selecionados">{sel.length} selecionado(s)</Text>
        </View>
        <Select value={alvo} onChange={setAlvo} placeholder="Atribuir a…" options={cors.map((c) => ({ value: c.id, label: `${c.name}${c.produto?.modo === "focado" ? " (focado)" : ""}` }))} testID="atribuir-corretor-select" />
        <Input value={motivo} onChange={setMotivo} placeholder="Motivo da reatribuição (opcional)" testID="reatribuir-motivo" />
        <View style={s.row}>
          <Btn style={s.flex} variant="outline" label="Devolver à roleta" onPress={roleta} loading={busy} disabled={!sel.length} testID="reatribuir-roleta-btn" />
          <Btn style={s.flex} label="Atribuir" onPress={() => atribuir(false)} loading={busy} disabled={!sel.length || !alvo} testID="atribuir-btn" />
        </View>
      </View>
      {!items ? <Loading /> : !items.length ? <Empty>Nenhum lead para os filtros.</Empty> : items.map((l) => {
        const t = LEAD_STATUS[l.status] || LEAD_STATUS.novo;
        return (
          <View key={l.id} style={st.row} testID={`lead-row-${l.id}`}>
            <Pressable onPress={() => tog(l.id)} style={st.chkHit} testID={`lead-check-${l.id}`} accessibilityRole="checkbox" accessibilityState={{ checked: sel.includes(l.id) }}><Box on={sel.includes(l.id)} /></Pressable>
            <Pressable style={s.flex} onPress={() => router.push(`/lead/${l.id}`)} testID={`lead-open-${l.id}`}>
              <Text style={st.rowN}>{l.nome}</Text>
              <Text style={st.small}>{maskPhone(l.telefone)} · {prodNome(l)} · {l.origem || "-"} · {fmtDate(l.created_at)}</Text>
              <View style={[s.row, { marginTop: 4, flexWrap: "wrap" }]}>
                <Text style={[st.pill, { backgroundColor: t.bg, borderColor: t.border, color: t.text }]}>{t.label}</Text>
                <LeadTimer l={l} testID={`lead-row-timer-${l.id}`} />
                <Text style={st.small}>{l.corretor_nome || (l.oferta ? `aguardando ${l.oferta.nome}` : l.roleta_fila ? "fila da roleta" : "—")}</Text>
                {l.excecao_produto && <Text style={[st.small, { color: "#C2410C" }]}>exceção ({l.excecao_produto.por_nome})</Text>}
              </View>
            </Pressable>
          </View>
        );
      })}
      <Sheet visible={showF} onClose={() => setShowF(false)} title="Filtros" testID="leads-filtros-sheet">
        <Select label="Status" value={f.status} onChange={(v) => setF({ ...f, status: v })} options={statusOpts} placeholder="Todos" testID="filtro-lead-status" />
        <Select label="Produto" value={f.produto} onChange={(v) => setF({ ...f, produto: v })} options={produtos.map((p) => ({ value: p.id, label: p.nome }))} placeholder="Todos" testID="filtro-lead-produto" />
        <Select label="Origem" value={f.origem} onChange={(v) => setF({ ...f, origem: v })} options={ORIGENS} placeholder="Todas" testID="filtro-lead-origem" />
        <Select label="Corretor" value={f.corretor_id} onChange={(v) => setF({ ...f, corretor_id: v })} options={[{ value: "sem", label: "Sem corretor" }, ...cors.map((c) => ({ value: c.id, label: c.name }))]} placeholder="Todos" testID="filtro-lead-corretor" />
        <View style={s.grid2}>
          <DateInput style={s.half} label="De" value={f.de} onChange={(v) => setF({ ...f, de: v })} testID="filtro-lead-de" />
          <DateInput style={s.half} label="Até" value={f.ate} onChange={(v) => setF({ ...f, ate: v })} testID="filtro-lead-ate" />
        </View>
        <View style={s.row}>
          <Btn style={s.flex} variant="outline" label="Limpar filtros" onPress={() => setF(EMPTY_F)} disabled={!nFil} testID="filtro-lead-clear" />
          <Btn style={s.flex} label={`Ver ${items?.length ?? 0} leads`} onPress={() => setShowF(false)} testID="filtro-lead-apply" />
        </View>
      </Sheet>
      <Sheet visible={!!crit} onClose={() => setCrit(null)} title="Atenção" testID="critica-produto-dialog">
        <P testID="critica-produto-msg">{crit}.</P>
        <P muted>Deseja atribuir mesmo assim? A exceção ficará registrada com o seu nome.</P>
        <View style={s.row}>
          <Btn style={s.flex} variant="ghost" label="Cancelar" onPress={() => setCrit(null)} testID="critica-cancelar" />
          <Btn style={s.flex} label="Confirmar exceção" onPress={() => atribuir(true)} loading={busy} testID="critica-confirmar" />
        </View>
      </Sheet>
      <NovoLead open={novo} produtos={produtos} onClose={(ok) => { setNovo(false); if (ok) refresh(); }} />
    </View>
  );
}

const PCOLS = [["em_andamento", "Timer em andamento"], ["no_prazo", "Atendidos no prazo"], ["atrasados", "Atendidos após vencer"], ["vencidos", "Vencidos"], ["reatribuidos", "Reatribuídos"]];
function PainelTimer({ tick }: { tick: number }) {
  const [rows, setRows] = useState<any[] | null>(null);
  useEffect(() => { api.get("/leads-timer-painel").then(setRows).catch(() => setRows([])); }, [tick]);
  if (!rows) return <Loading />;
  if (!rows.length) return <Empty testID="painel-timer">Sem dados ainda.</Empty>;
  return (
    <View style={{ gap: 12 }} testID="painel-timer">
      {rows.map((r) => (
        <View key={r.corretor_id} style={st.pt} testID={`painel-timer-${r.corretor_id}`}>
          <Text style={st.rowN}>{r.corretor_nome}</Text>
          <View style={st.ptGrid}>
            {PCOLS.map(([k, l]) => <View key={k} style={st.ptCell}><Text style={[st.ptV, k === "vencidos" && r[k] > 0 && { color: C.error }]}>{r[k]}</Text><Text style={st.ptL}>{l}</Text></View>)}
            <View style={st.ptCell}><Text style={st.ptV}>{r.tempo_medio_min == null ? "-" : `${r.tempo_medio_min} min`}</Text><Text style={st.ptL}>Tempo médio 1º atendimento</Text></View>
          </View>
        </View>
      ))}
    </View>
  );
}

const Box = ({ on }: { on: boolean }) => <View style={[st.box, on && st.boxOn]}>{on && <Check size={14} color={C.onBrandPrimary} strokeWidth={3} />}</View>;

export default function Leads() {
  const { can } = useAuth();
  const gestor = can("leads.gerenciar");
  const meus = can("leads.ver");
  // Aba escolhida pelo usuário; até lá, o padrão segue as permissões (que podem chegar depois do 1º render).
  const [picked, setTab] = useState<string | null>(null);
  const tab = picked || (gestor ? "consulta" : "meus");
  const [tick, setTick] = useState(0);
  const refresh = () => setTick((t) => t + 1);
  const first = useState({ v: true })[0];
  useFocusEffect(useCallback(() => { if (first.v) first.v = false; else setTick((t) => t + 1); }, [first]));
  return (
    <Screen back title={gestor ? "Consulta de leads" : "Meus leads"} sub={gestor ? "Cadastre, filtre e atribua leads aos corretores." : "Leads atribuídos a você. Toque no card para atender."} onRefresh={async () => refresh()} testID="leads-page">
      {gestor && meus && (
        <View style={s.row}>
          <Chip label="Consulta" active={tab === "consulta"} onPress={() => setTab("consulta")} testID="tab-consulta" />
          <Chip label="Meus leads" active={tab === "meus"} onPress={() => setTab("meus")} testID="tab-meus-leads" />
          <Chip label="Indicadores" active={tab === "indicadores"} onPress={() => setTab("indicadores")} testID="tab-leads-indicadores" />
        </View>
      )}
      {gestor && meus && tab === "indicadores" ? <PainelTimer tick={tick} /> : gestor && tab === "consulta" ? <Consulta tick={tick} refresh={refresh} /> : meus ? <MeusLeads tick={tick} /> : <Empty>Sem permissão.</Empty>}
    </Screen>
  );
}

const st = StyleSheet.create({
  grid: { flexDirection: "row", flexWrap: "wrap", gap: 12 },
  card: { flexBasis: "47%", flexGrow: 1, borderWidth: 2, borderRadius: 16, padding: 12, gap: 3, minHeight: 130 },
  novo: { borderColor: "#F59E0B", shadowColor: "#F59E0B", shadowOpacity: 0.35, shadowRadius: 6, shadowOffset: { width: 0, height: 0 }, elevation: 3 },
  novoTag: { position: "absolute", top: -9, right: 10, flexDirection: "row", alignItems: "center", gap: 3, backgroundColor: "#F59E0B", borderRadius: 999, paddingHorizontal: 7, paddingVertical: 2 },
  novoTxt: { fontFamily: F.bodyBold, fontSize: 9.5, color: "#FFFFFF" },
  nome: { fontFamily: F.displaySemi, fontSize: 16, lineHeight: 20 },
  prod: { fontFamily: F.bodyBold, fontSize: 12, marginTop: 4 },
  st: { fontFamily: F.bodyBold, fontSize: 10, flex: 1 },
  small: { fontFamily: F.body, fontSize: 12, color: C.muted },
  alerta: { fontFamily: F.bodyBold, fontSize: 11, color: "#B91C1C" },
  filterBtn: { width: 52, height: 52, borderRadius: 14, borderWidth: 1, borderColor: C.border, backgroundColor: C.surfaceSecondary, alignItems: "center", justifyContent: "center" },
  dot: { position: "absolute", top: 6, right: 6, minWidth: 18, height: 18, borderRadius: 9, backgroundColor: C.accent, alignItems: "center", justifyContent: "center" },
  dotTxt: { fontFamily: F.bodyBold, fontSize: 10, color: C.onSurface },
  bar: { gap: 10, backgroundColor: C.surfaceSecondary, borderWidth: 1, borderColor: C.border, borderRadius: 16, padding: 12 },
  chkRow: { flexDirection: "row", alignItems: "center", gap: 8, minHeight: 44 },
  chkHit: { width: 44, minHeight: 44, alignItems: "center", justifyContent: "center" },
  box: { width: 24, height: 24, borderRadius: 7, borderWidth: 1.5, borderColor: C.borderStrong, alignItems: "center", justifyContent: "center", backgroundColor: C.surfaceSecondary },
  boxOn: { backgroundColor: C.brandPrimary, borderColor: C.brandPrimary },
  row: { flexDirection: "row", alignItems: "center", gap: 4, backgroundColor: C.surfaceSecondary, borderWidth: 1, borderColor: C.border, borderRadius: 16, paddingVertical: 10, paddingRight: 12 },
  rowN: { fontFamily: F.bodyBold, fontSize: 15, color: C.brandPrimary },
  pill: { fontFamily: F.bodyBold, fontSize: 10.5, borderWidth: 1, borderRadius: 999, paddingHorizontal: 8, paddingVertical: 2, overflow: "hidden" },
  of: { gap: 8, borderWidth: 2, borderColor: "#F59E0B", backgroundColor: "#FFFBEB", borderRadius: 16, padding: 12 },
  ofT: { fontFamily: F.bodyBold, fontSize: 11, color: "#B45309", textTransform: "uppercase" },
  ofRow: { flexDirection: "row", alignItems: "center", gap: 6 },
  ofCount: { fontFamily: F.bodyBold, color: "#B45309" },
  orc: { fontFamily: F.bodyBold, fontSize: 11 },
  pt: { gap: 10, backgroundColor: C.surfaceSecondary, borderWidth: 1, borderColor: C.border, borderRadius: 16, padding: 14 },
  ptGrid: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  ptCell: { flexBasis: "30%", flexGrow: 1, backgroundColor: C.surfaceTertiary, borderRadius: 12, padding: 10 },
  ptV: { fontFamily: F.display, fontSize: 20, color: C.onSurface },
  ptL: { fontFamily: F.body, fontSize: 10.5, color: C.muted },
});
