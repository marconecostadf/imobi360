import { ImportarPlanilha, TermoFiltro, TermoSelo, termoDe } from "@/src/components/Termometro";
import { useEffect, useRef, useState } from "react";
import { useLocalSearchParams } from "expo-router";
import { Pressable, ScrollView, StyleSheet, Text, View, useWindowDimensions } from "react-native";
import { Archive, Gauge, Settings2 } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { fmtDateTime, maskPhone } from "@/src/format";
import { C, F } from "@/src/theme";
import { Btn, Chip, Chips, Loading, Screen, Select, s } from "@/src/ui";
import { LeadTimer } from "@/src/components/LeadTimer";
import { DetalheCRM } from "@/src/components/crm/Detalhe";
import { ConfigCRM, Encerrados } from "@/src/components/crm/Extras";
import { ResumoDia } from "@/src/components/crm/ResumoDia";
import { MetaDia, PainelGestor } from "@/src/components/crm/Meta";
import { LimparFiltros } from "@/src/components/LimparFiltros";
import { ReentradaBadge, cardReentrada } from "@/src/components/Reentrada";
import { FixarBtns, tituloFixo, useFixoKanban } from "@/src/components/KanbanFixo";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { CORES_KANBAN, momentoLead } from "@/src/kanbanCores";
import { toast } from "@/src/toast";
import { OrcarOuVer } from "@/src/components/OrcamentosLead";
import { ColunaTodos, FollowupsPainel } from "@/src/components/RodadaCrm";
import { Efetividade } from "@/src/components/FuCanal";
import { ApagarColuna, MenuColuna, mover as moverCol, ordenar, useOrdemPessoal } from "@/src/components/KanbanColunas";
import { BuscaCliente, ZoomKanban, realce, useBuscaCliente, useZoomKanban } from "@/src/components/KanbanBusca";
import { Gesture, GestureDetector } from "react-native-gesture-handler";
import { FiltroProduto, ModoCard, passaProduto, statusCard, useFiltroProduto, useModoCard, whatsDoLead } from "@/src/components/KanbanModo";

const COR: any = { verde: "#10B981", amarelo: "#FBBF24", vermelho: "#EF4444" };
const COR_TXT: any = { verde: "No prazo", amarelo: "Vence hoje", vermelho: "Atrasado" };

// Nome do corretor responsável no card (só quando a tela mostra a equipe).
function CorretorCard({ ld, mostrar }: { ld: any; mostrar?: boolean }) {
  if (!mostrar || !ld.corretor_nome) return null;
  return <Text style={st.small} numberOfLines={1} testID={`crm-card-corretor-${ld.id}`}>Corretor: <Text style={st.corr}>{ld.corretor_nome}</Text></Text>;
}

function CardLead({ ld, onOpen, colorido, reload, reduzido, mostrarCorretor }: { ld: any; onOpen: (x: any) => void; colorido?: boolean; reload?: () => void; reduzido?: boolean; mostrarCorretor?: boolean }) {
  const cor = colorido && !cardReentrada(ld) ? { backgroundColor: CORES_KANBAN[momentoLead(ld)].rn[0], borderColor: CORES_KANBAN[momentoLead(ld)].rn[1] } : null;
  const [aberto, setAberto] = useState(false);
  const seta = reduzido ? <Pressable onPress={() => setAberto(!aberto)} hitSlop={8} testID={`crm-card-seta-${ld.id}`}><Text style={{ color: C.muted }}>{aberto ? "▲" : "▼"}</Text></Pressable> : null;
  if (reduzido && !aberto) {
    const stt = statusCard(ld);
    return (
      <Pressable onPress={() => onOpen(ld)} style={[st.card, { paddingVertical: 6, gap: 2 }, cor, cardReentrada(ld)]} testID={`crm-card-${ld.id}`}>
        <View style={st.top}><Text style={st.nome} numberOfLines={1}>{realce(ld.nome, ld.busca, "nome")}</Text>{seta}</View>
        <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}><Text style={st.small}>{realce(maskPhone(ld.telefone), ld.busca, "telefone")}</Text>
          <Pressable onPress={() => whatsDoLead(ld, reload)} hitSlop={8} testID={`crm-card-whats-${ld.id}`}><Text style={{ color: "#047857", fontWeight: "700", fontSize: 12 }}>WhatsApp</Text></Pressable></View>
        <View style={{ flexDirection: "row", alignItems: "center", gap: 6, flexWrap: "wrap" }}><TermoSelo ld={ld} onChange={reload} testID={`crm-termo-${ld.id}`} /><Text style={st.small} numberOfLines={1}>{ld.produto?.nome}</Text></View>
        {!!stt && <Text style={[st.small, { color: C.accent, fontWeight: "700" }]} testID={`crm-card-status-${ld.id}`}>{stt}</Text>}
      </Pressable>);
  }
  return (
    <Pressable onPress={() => onOpen(ld)} style={({ pressed }) => [st.card, cor, cardReentrada(ld), cardReentrada(ld) && { borderWidth: 3 }, pressed && { opacity: 0.85 }]} testID={`crm-card-${ld.id}`}>
      <View style={st.top}>
        <Text style={st.nome} numberOfLines={2}>{realce(ld.nome, ld.busca, "nome")}</Text>
        {!!ld.cliente_id && <Text style={st.cli} testID={`crm-card-cliente-${ld.id}`}>CLIENTE</Text>}
        {!!ld.followup_cor && <View style={[st.dot, { backgroundColor: COR[ld.followup_cor] }]} accessibilityLabel={COR_TXT[ld.followup_cor]} testID={`crm-fu-cor-${ld.id}`} />}
        {seta}
      </View>
      <Text style={st.small}>{realce(maskPhone(ld.telefone), ld.busca, "telefone")}</Text>
      <CorretorCard ld={ld} mostrar={mostrarCorretor} />
      <TermoSelo ld={ld} onChange={reload} testID={`crm-termo-${ld.id}`} />
      <Text style={st.txt}>{ld.produto?.nome}{ld.tipo_imovel ? ` · ${ld.tipo_imovel}` : ""}</Text>
      <Text style={st.small}>Último contato: {ld.ultimo_contato ? fmtDateTime(ld.ultimo_contato) : "—"}</Text>
      <Text style={st.small}>Próximo follow-up: {ld.proximo_followup ? fmtDateTime(ld.proximo_followup) : "—"}</Text>
      {!mostrarCorretor && !!ld.corretor_nome && <Text style={st.small}>{ld.corretor_nome}</Text>}
      {ld.timer_restante_s != null && <LeadTimer l={ld} testID={`crm-timer-${ld.id}`} />}
      <ReentradaBadge ld={ld} />
      <OrcarOuVer ld={ld} testID={`crm-card-orcar-${ld.id}`} />
    </Pressable>
  );
}

export default function MeuCRM() {
  const { can, user } = useAuth();
  const { width } = useWindowDimensions();
  const [zoom, setZoom] = useZoomKanban(user?.id);
  const colW = Math.round(Math.min(width - 56, 340) * zoom / 100);
  const pinca = Gesture.Pinch().runOnJS(true).onEnd((e) => setZoom(zoom * e.scale));
  const [d, setD] = useState<any>(null);
  const [colorido, setColoridoS] = useState(false);
  useEffect(() => {
    AsyncStorage.getItem("crm_kanban_colorido").then((v) => setColoridoS(v === "1")).catch(() => {});
    api.get("/me/prefs/kanban").then((r: any) => { if (r?.modo) { setColoridoS(r.modo === "colorido"); AsyncStorage.setItem("crm_kanban_colorido", r.modo === "colorido" ? "1" : "0").catch(() => {}); } }).catch(() => {});
  }, []);
  // Preferência de cores gravada no servidor (vale em qualquer aparelho).
  const setColorido = (v: boolean) => {
    setColoridoS(v); AsyncStorage.setItem("crm_kanban_colorido", v ? "1" : "0").catch(() => {});
    api.put("/me/prefs/kanban", { modo: v ? "colorido" : "normal" }).then(() => toast.success("Preferência de cores salva")).catch((e) => toast.error(errMsg(e)));
  };
  const params = useLocalSearchParams<{ aba?: string; lead?: string }>();
  const [aba, setAba] = useState<"kanban" | "encerrados" | "gestor" | "followups" | "efetividade">(params.aba === "gestor" || params.aba === "encerrados" ? params.aba : "kanban");
  // Aviso "Resumo da equipe" abre /meu-crm?aba=gestor (também quando a tela já está aberta).
  const [abaParam, setAbaParam] = useState(params.aba);
  if (params.aba !== abaParam) {
    setAbaParam(params.aba);
    if (params.aba === "gestor" || params.aba === "encerrados") setAba(params.aba);
  }
  const [sel, setSel] = useState<any>(null);
  // Aviso de lead abre /meu-crm?lead=... já com a ficha dele (como na web).
  useEffect(() => { if (params.lead) api.get(`/leads/${params.lead}`).then(setSel).catch(() => {}); }, [params.lead]);
  const [corr, setCorr] = useState("");
  const [corretores, setCorretores] = useState<any[]>([]);
  const [tipos, setTipos] = useState<any[]>([]);
  const [cfgOpen, setCfgOpen] = useState(false);
  const [enc, setEnc] = useState<any>({ leads: [], painel: [] });
  const [fEnc, setFEnc] = useState<any>({ motivo: "", corretor_id: "", de: "", ate: "" });
  const [colIdx, setColIdx] = useState(0);
  const [termo, setTermo] = useState("");
  const sc = useRef<any>(null);
  const equipe = can("leads.gerenciar") && user?.role !== "SDR";
  const gestor = ["ADMIN", "GERENTE", "SUPERVISOR"].includes(user?.role) && can("leads.gerenciar");
  const todos = can("crm.todos") && user?.role !== "CORRETOR";
  const [ver, setVer] = useState(0);
  const load = () => api.get("/crm", corr ? { corretor_id: corr } : {}).then((x) => { setD(x); setVer((v) => v + 1); }).catch((e) => toast.error(errMsg(e)));
  const abrirLead = (lid: string) => { const ld = d?.leads.find((x: any) => x.id === lid); if (ld) setSel(ld); else toast.info("Lead fora do quadro atual"); };
  const loadEnc = () => api.get("/crm/encerrados", Object.fromEntries(Object.entries(fEnc).filter(([, v]) => v))).then(setEnc).catch(() => {});
  useEffect(() => { load(); }, [corr, aba]); // eslint-disable-line
  useEffect(() => { if (aba === "encerrados") loadEnc(); }, [aba, JSON.stringify(fEnc)]); // eslint-disable-line
  useEffect(() => {
    if (!user) return;
    api.get("/crm/config").then((r: any) => setTipos(r.tipos_imovel || [])).catch(() => {});
    if (can("leads.gerenciar")) api.get("/leads-corretores").then(setCorretores).catch(() => {});
  }, [user?.id]); // eslint-disable-line
  const [ordem, salvarOrdem] = useOrdemPessoal();
  const busca = useBuscaCliente(corr);
  const [modo, setModo] = useModoCard(user?.id);
  const fProd = useFiltroProduto(user?.id);
  const [apagar, setApagar] = useState<string | null>(null);
  const [fixo, setFixo] = useFixoKanban(user?.id);
  const [resumo, setResumo] = useState(false);
  const fx = fixo && aba === "kanban";
  const topo = !fx || resumo;
  const fecharResumo = () => resumo && setResumo(false);
  if (!d) return <Screen back title="Meu CRM"><Loading /></Screen>;
  const cfg = { ...d.config, tipos_imovel: tipos };
  const cols = ordenar(cfg.colunas, ordem);
  const irCol = (i: number) => { setColIdx(i); sc.current?.scrollTo({ x: i * (colW + 12), animated: true }); };
  return (
    <Screen back title={fx ? tituloFixo() : "Meu CRM"} onScroll={fecharResumo} sub={fx ? undefined : "Deslize entre as situações; toque no lead para mudar a situação. Verde: no prazo · Amarelo: vence hoje · Vermelho: atrasado. Use Kanban Colorido para pintar as caixinhas pelo momento do lead."} onRefresh={aba === "encerrados" ? loadEnc : load} testID="meu-crm-page">
      {topo && <View style={[s.row, { flexWrap: "wrap" }, fx && st.resumo]} testID={fx ? "crm-resumo-painel" : undefined}>
        {gestor && <Btn small variant={aba === "gestor" ? "primary" : "outline"} label="Painel do gestor" icon={<Gauge size={16} color={aba === "gestor" ? C.onBrandPrimary : C.onSurface} />} onPress={() => setAba(aba === "gestor" ? "kanban" : "gestor")} testID="crm-aba-gestor" />}
        {can("leads.gerenciar") && <Btn small variant={aba === "encerrados" ? "primary" : "outline"} label="Encerrados" icon={<Archive size={16} color={aba === "encerrados" ? C.onBrandPrimary : C.onSurface} />} onPress={() => setAba(aba === "encerrados" ? "kanban" : "encerrados")} testID="crm-aba-encerrados" />}
        <Btn small variant={aba === "efetividade" ? "primary" : "outline"} label="Efetividade do follow-up" onPress={() => setAba(aba === "efetividade" ? "kanban" : "efetividade")} testID="crm-aba-efetividade" />
        {can("followup.equipe") && <Btn small variant={aba === "followups" ? "primary" : "outline"} label="Follow-ups" onPress={() => setAba(aba === "followups" ? "kanban" : "followups")} testID="crm-aba-followups" />}
        {can("leads.importar") && <ImportarPlanilha onDone={() => load()} />}
        {can("config.gerenciar") && <Btn small variant="outline" label="Configurar" icon={<Settings2 size={16} color={C.onSurface} />} onPress={() => setCfgOpen(true)} testID="crm-config-btn" />}
      </View>}
      {aba === "efetividade" ? <Efetividade /> : aba === "followups" ? <FollowupsPainel abrir={(x) => api.get(`/leads/${x.id}`).then(setSel).catch(() => {})} /> : aba === "gestor" && gestor ? <PainelGestor ver={ver} abrir={(x) => setSel({ ...x, crm_etapa: x.crm_etapa || "novo" })} /> : aba === "encerrados" ? <Encerrados d={enc} cfg={cfg} corretores={corretores} reload={loadEnc} filtro={fEnc} setFiltro={setFEnc} /> : (
        <>
          {topo && (!equipe || !!corr) && <MetaDia corr={corr} ver={ver} />}
          {topo && <ResumoDia corr={corr} ver={ver} abrir={(lid: string) => { setResumo(false); abrirLead(lid); }} />}
          <View style={[s.row, { flexWrap: "wrap" }]} testID="crm-kanban-modo">
            <Text style={[s.p, s.bold]}>Kanban:</Text>
            <Chip label="Normal" active={!colorido} onPress={() => setColorido(false)} testID="crm-kanban-normal" />
            <Chip label="Colorido" active={colorido} onPress={() => setColorido(true)} testID="crm-kanban-colorido" />
          </View>
          {colorido && <View style={[s.row, { flexWrap: "wrap", gap: 6 }]}>{Object.entries(CORES_KANBAN).map(([k, c]) => <Text key={k} style={{ fontSize: 11, paddingHorizontal: 8, paddingVertical: 2, borderRadius: 999, borderWidth: 1, backgroundColor: c.rn[0], borderColor: c.rn[1], color: C.onSurface }} testID={`crm-legenda-${k}`}>{c.rot}</Text>)}
            <Text style={{ fontSize: 11, paddingHorizontal: 8, paddingVertical: 2, borderRadius: 999, borderWidth: 2, borderColor: C.error, color: C.error, fontWeight: "700" }}>Entrou novamente / Transferência pendente</Text></View>}
          {equipe && <View testID="crm-linha-corretor">
            <Select label="Corretor" value={corr} onChange={setCorr} options={corretores.map((c) => ({ value: c.id, label: c.name }))} placeholder="Todos os corretores" testID="crm-filtro-corretor" />
            <Text style={st.small} testID="crm-filtro-corretor-info">{corr ? `Mostrando só os leads de ${corretores.find((c) => c.id === corr)?.name || "corretor"} (${d.leads.length})` : `Mostrando os leads de todos os corretores (${d.leads.length})`}</Text>
            <LimparFiltros testID="crm-limpar-filtros" ativo={!!corr} onPress={() => setCorr("")} />
          </View>}
          <TermoFiltro valor={termo} onChange={setTermo} />
          <FiltroProduto f={fProd} user={user} leads={(busca.ativa ? (busca.res?.leads || []) : d.leads).filter((l: any) => !termo || termoDe(l) === termo)} />
          <BuscaCliente b={busca} />
          <View style={{ flexDirection: "row", alignItems: "center", gap: 8, flexWrap: "wrap" }}><FixarBtns fixo={fx} setFixo={setFixo} resumo={resumo} setResumo={setResumo} /><ModoCard modo={modo} setModo={setModo} /><ZoomKanban z={zoom} setZ={setZoom} /></View>
          {ordem.length > 0 && <Btn small variant="outline" label="Restaurar ordem padrão" onPress={() => salvarOrdem([])} testID="crm-ordem-restaurar" />}
          <Chips>{todos && <Chip label="TODOS" active={colIdx === 0} onPress={() => irCol(0)} testID="crm-chip-todos" />}{cols.map((col: any, i: number) => <Chip key={col.id} label={`${col.nome} (${d.leads.filter((l: any) => l.crm_etapa === col.id).length})`} active={colIdx === i + (todos ? 1 : 0)} onPress={() => irCol(i + (todos ? 1 : 0))} testID={`crm-chip-${col.id}`} />)}</Chips>
          <GestureDetector gesture={pinca}>
          <ScrollView ref={sc} horizontal showsHorizontalScrollIndicator={false} snapToInterval={colW + 12} decelerationRate="fast" onTouchStart={fecharResumo} contentContainerStyle={{ gap: 12, paddingRight: 24 }}
            onMomentumScrollEnd={(e) => setColIdx(Math.round(e.nativeEvent.contentOffset.x / (colW + 12)))} testID="crm-kanban">
            {todos && !busca.ativa && <ColunaTodos rev={d} termo={termo} passa={(l: any) => passaProduto(fProd, l)} cfg={cfg} corretores={corretores} width={colW} onOpen={setSel} reload={load} />}
            {cols.map((col: any, idx: number) => {
              const items = (busca.ativa ? (busca.res?.leads || []) : d.leads).filter((l: any) => l.crm_etapa === col.id && (!termo || termoDe(l) === termo) && passaProduto(fProd, l));
              return (
                <View key={col.id} style={[st.col, { width: colW }]} testID={`crm-coluna-${col.id}`}>
                  <Text style={st.colTit}>{col.nome} ({items.length})</Text>
                  <MenuColuna col={col} idx={idx} total={cols.length} onMover={(p: number) => salvarOrdem(moverCol(cols, col.id, p))} podeApagar={can("crm.colunas_apagar")} onApagar={() => setApagar(col.id)} />
                  {items.length === 0 ? <Text style={st.small}>Nenhum lead nesta situação.</Text> : items.map((ld: any) => <CardLead key={ld.id} ld={ld} onOpen={setSel} colorido={colorido} reload={load} reduzido={modo === "reduzido"} mostrarCorretor={equipe} />)}
                </View>
              );
            })}
          </ScrollView>
          </GestureDetector>
        </>
      )}
      {!!sel && <DetalheCRM ld={sel} cfg={cfg} onClose={() => { setSel(null); load(); if (busca.ativa) busca.refresh(); }} reload={load} />}
      {!!apagar && <ApagarColuna cid={apagar} onClose={() => setApagar(null)} onDone={() => { setApagar(null); load(); }} />}
      {cfgOpen && <ConfigCRM cfg={cfg} onClose={(ok) => { setCfgOpen(false); if (ok) load(); }} />}
    </Screen>
  );
}

const st = StyleSheet.create({
  resumo: { backgroundColor: C.surfaceSecondary, borderRadius: 14, borderWidth: 1, borderColor: C.accent, padding: 8 },
  cli: { fontFamily: F.bodyBold, fontSize: 9.5, color: "#065F46", backgroundColor: "#D1FAE5", borderRadius: 6, paddingHorizontal: 5, paddingVertical: 1, overflow: "hidden", alignSelf: "flex-start" },
  col: { backgroundColor: C.surfaceTertiary, borderRadius: 18, padding: 10, gap: 8, alignSelf: "flex-start" },
  colTit: { fontFamily: F.bodyBold, fontSize: 12, letterSpacing: 0.5, textTransform: "uppercase", color: C.muted, paddingHorizontal: 4 },
  card: { backgroundColor: C.surface, borderRadius: 14, borderWidth: 1, borderColor: C.border, padding: 12, gap: 2 },
  top: { flexDirection: "row", justifyContent: "space-between", gap: 8 },
  nome: { flex: 1, fontFamily: F.bodyBold, fontSize: 14, color: C.onSurface },
  dot: { width: 12, height: 12, borderRadius: 6, marginTop: 3 },
  txt: { fontFamily: F.body, fontSize: 13, color: C.onSurface },
  small: { fontFamily: F.body, fontSize: 11.5, color: C.muted },
  corr: { fontFamily: F.bodyBold, color: C.accent },
});
