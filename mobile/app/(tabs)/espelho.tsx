import { useEffect, useMemo, useRef, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import { Calculator, FileText, Lock, SlidersHorizontal } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { useClientes, useLeaves } from "@/src/hooks";
import { brl, lotCmp, num, STATUS_LABEL } from "@/src/format";
import { C, F, STATUS_COLORS } from "@/src/theme";
import { Banner, Btn, Chip, Chips, Empty, Input, KV, Loading, Screen, Select, Sheet, StatusPill, s } from "@/src/ui";
import { LimparFiltros } from "@/src/components/LimparFiltros";
import { AvisoTabela, ResBadge, ReservarSheet, VincularClienteSheet, podeVincular } from "@/src/components/Lots";
import { SolicitarOrcamentoBtn } from "@/src/components/SolicitarOrcamento";
import { ImprimirBtn } from "@/src/components/Impressao";
import { EstrelaPref, ordenarPref, usePreferencial } from "@/src/components/ProdutoPreferencial";
import { toast } from "@/src/toast";

const STS = ["disponivel", "reservado", "vendido", "indisponivel", "bloqueado"];
const EMPTY_F = { quadra: "", status: "disponivel", min: "", max: "", amin: "", amax: "" };

function Tile({ l, org, onPress }: { l: any; org: string; onPress: () => void }) {
  const c = STATUS_COLORS[l.status] || STATUS_COLORS.indisponivel;
  return (
    <Pressable onPress={onPress} testID={`espelho-lot-card-${l.quadra}-${l.lote}`} style={({ pressed }) => [st.tile, { backgroundColor: c.bg, borderColor: c.border }, pressed && st.pressed]}>
      <View style={st.tileTop}><Text style={[st.tileQ, { color: c.text }]}>{org.slice(0, 1)}{l.quadra}</Text>{l.status === "bloqueado" && <Lock size={11} color={c.text} />}</View>
      <Text style={[st.tileL, { color: c.text }]}>Lote {l.lote}</Text>
      <Text style={[st.tileA, { color: c.text }]}>{num(l.area)} m²</Text>
      <Text style={[st.tileV, { color: c.text }]} numberOfLines={1}>{brl(l.valor_final)}</Text>
      {l.status === "reservado" && <ResBadge r={l.reserva} color={c.text} />}
    </Pressable>
  );
}

export default function Espelho() {
  const p = useLocalSearchParams<{ l?: string; lote?: string; aviso?: string; para?: string; cli?: string; t?: string }>();
  const router = useRouter();
  const { user, can } = useAuth();
  const tudo = useLeaves();
  const { loaded } = tudo;
  const clientes = useClientes();
  const [lid, setLid] = useState(p.l || "");
  // Modo "escolher lote" (veio da troca de loteamento na simulação/proposta): mantido ao mudar o filtro.
  const para = p.para === "orcamento" || p.para === "proposta" ? p.para : "";
  // Só os produtos com "Usa espelho de vendas" ligado; escolhendo lote para simulação/proposta, todos.
  const leaves = para ? tudo.leaves : tudo.leaves.filter((l) => l.espelho_ligado);
  const options = para ? tudo.options : tudo.options.filter((o) => leaves.some((l) => l.id === o.value));
  const [cliNome, setCliNome] = useState("");
  useEffect(() => { setCliNome(""); if (para && p.cli) api.get(`/people/${p.cli}`).then((r: any) => setCliNome(r.nome)).catch(() => {}); }, [para, p.cli]);
  const [lots, setLots] = useState<any[] | null>(null);
  const [f, setF] = useState(EMPTY_F);
  const [showF, setShowF] = useState(false);
  const [sel, setSel] = useState<any>(null);
  const [resv, setResv] = useState(false);
  const [vinc, setVinc] = useState(false);
  const [fmt, setFmt] = useState("grade");
  const lot = leaves.find((l) => l.id === lid);
  const pf = usePreferencial();
  useEffect(() => { if (p.l && p.l !== lid) setLid(p.l); }, [p.l, p.t]); // eslint-disable-line
  useEffect(() => { if (!lid && leaves.length && pf.loaded) setLid((leaves.find((l) => l.id === pf.pref) || leaves.find((l) => l.tabela_vigente) || leaves[0]).id); }, [leaves, pf.loaded]); // eslint-disable-line
  const load = async () => { if (lid) setLots(await api.get("/lots", { loteamento_id: lid }).catch(() => [])); };
  useEffect(() => { setLots(null); setF(EMPTY_F); load(); }, [lid]); // eslint-disable-line
  // ?lote= (ex.: Painel de Reservas): abre o detalhe do lote assim que o espelho carregar.
  const abrirLote = useRef<string | undefined>(undefined);
  useEffect(() => { if (p.lote) abrirLote.current = p.lote; }, [p.lote, p.t]);
  useEffect(() => {
    const alvo = abrirLote.current && lots?.find((x) => x.id === abrirLote.current);
    if (alvo) { abrirLote.current = undefined; setSel(alvo); }
  }, [lots, p.t]);
  const all = useMemo(() => [...(lots || [])].sort(lotCmp), [lots]);
  const quadras = [...new Set(all.map((l) => l.quadra))];
  const filtered = all.filter((l) => (!f.quadra || l.quadra === f.quadra) && (!f.status || l.status === f.status) && (!f.min || l.valor_final >= +f.min) && (!f.max || l.valor_final <= +f.max) && (!f.amin || l.area >= +f.amin) && (!f.amax || l.area <= +f.amax));
  // Lista de [quadra, lotes] (não objeto: chaves numéricas de objeto seriam reordenadas pelo JS).
  const groups: [string, any[]][] = [];
  filtered.forEach((l) => { const g = groups[groups.length - 1]; if (g && g[0] === l.quadra) g[1].push(l); else groups.push([l.quadra, [l]]); });
  const count = (x: string) => all.filter((l) => l.status === x).length;
  const org = lot?.organizacao || "Quadra";
  const mine = sel?.reserva && sel.reserva.corretor_id === user?.id;
  const nFil = [f.quadra, f.min, f.max, f.amin, f.amax].filter(Boolean).length;
  const bloquear = async (stt: string) => { try { await api.put(`/lots/${sel.id}/status`, { status: stt }); setSel(null); load(); } catch (e) { toast.error(errMsg(e)); } };
  // Sai do modo "escolher lote" antes de navegar (a aba guarda os parâmetros).
  const go = (path: string) => { setSel(null); if (para) router.setParams({ para: "", cli: "" }); router.push(path as any); };
  const cliQ = para && p.cli ? `&cli=${p.cli}` : "";
  const voltar = () => go(para === "proposta" ? "/proposta/nova?restaurar=1" : "/orcamento/novo?restaurar=1");
  return (
    <Screen title="Espelho de lotes" sub="Disponibilidade em tempo real por quadra/conjunto." onRefresh={load} testID="espelho-page">
      {!!para && (
        <Banner tone="success" testID="espelho-escolha-banner">
          <Text style={[s.p, s.bold, { color: C.success }]} testID="espelho-escolha-texto">Escolha o lote para {para === "proposta" ? "a proposta" : "a simulação"}{cliNome ? ` de ${cliNome}` : ""}</Text>
          <Btn small variant="outline" label={para === "proposta" ? "Voltar à proposta" : "Voltar à simulação"} onPress={voltar} testID="espelho-voltar-orcamento" />
        </Banner>
      )}
      <View style={s.row}>
        <Select style={s.flex} value={lid} onChange={setLid} options={ordenarPref(options, pf.pref)} allowEmpty={false} placeholder="Loteamento" testID="espelho-loteamento-select" />
        {!!lid && <EstrelaPref lid={lid} {...pf} />}
        <Pressable onPress={() => setShowF(true)} style={st.filterBtn} testID="espelho-filtros-btn"><SlidersHorizontal size={20} color={C.onSurface} />{nFil > 0 && <View style={st.dot}><Text style={st.dotTxt}>{nFil}</Text></View>}</Pressable>
      </View>
      {!!lid && <AvisoTabela lid={lid} org={org} autoOpen={p.aviso === "1"} />}
      {!!lid && <View style={s.row}>
        <Chip label={fmt === "grade" ? "Mapa/grade" : "Lista"} onPress={() => setFmt(fmt === "grade" ? "lista" : "grade")} testID="espelho-imprimir-formato" />
        <ImprimirBtn small style={s.flex} path={() => `/imprimir/espelho?loteamento_id=${lid}&status=${f.status}${f.quadra ? `&quadra=${encodeURIComponent(f.quadra)}` : ""}${(["min", "max", "amin", "amax"] as const).map((k) => ((f as any)[k] ? `&${k}=${(f as any)[k]}` : "")).join("")}&formato=${fmt}`} testID="espelho-imprimir-btn" nomePdf="Espelho.pdf" />
        <ImprimirBtn small style={s.flex} label="TABELA" path={() => `/imprimir/tabela?loteamento_id=${lid}&status=${f.status}${f.quadra ? `&quadra=${encodeURIComponent(f.quadra)}` : ""}${(["min", "max", "amin", "amax"] as const).map((k) => ((f as any)[k] ? `&${k}=${(f as any)[k]}` : "")).join("")}`} testID="tabela-imprimir-btn" nomePdf="Tabela.pdf" />
      </View>}
      <Chips><Chip active={!f.status} label={`Todos · ${all.length}`} onPress={() => setF({ ...f, status: "" })} testID="filter-status-todos" />{STS.map((x) => <Chip key={x} status={x} active={f.status === x} label={`${STATUS_LABEL[x]} · ${count(x)}`} onPress={() => setF({ ...f, status: x })} testID={`filter-status-${x}`} />)}</Chips>
      <LimparFiltros testID="espelho-limpar-filtros" ativo={JSON.stringify(f) !== JSON.stringify(EMPTY_F)} onPress={() => setF(EMPTY_F)} />
      {!loaded || (lid && lots === null) ? <Loading /> : lot && !lot.tabela_vigente && count("disponivel") === 0 ? (
        <Empty><Text testID="espelho-sem-lotes">Sem lotes disponíveis no momento.</Text></Empty>
      ) : groups.length === 0 ? <Empty>Nenhum lote para os filtros.</Empty> : (
        groups.map(([q, ls]) => (
          <View key={q} style={{ gap: 10 }} testID={`espelho-group-${q}`}>
            <View style={st.groupHead}><Text style={st.groupT}>{org} {q}</Text><Text style={st.groupN}>{ls.length} lotes</Text></View>
            <View style={st.grid}>{ls.map((l: any) => <Tile key={l.id} l={l} org={org} onPress={() => setSel(l)} />)}</View>
          </View>
        ))
      )}
      <Sheet visible={showF} onClose={() => setShowF(false)} title="Filtros" testID="espelho-filtros-sheet">
        <Select label={org} value={f.quadra} onChange={(v) => setF({ ...f, quadra: v })} options={quadras} placeholder="Todas" testID="filter-quadra" />
        <View style={s.grid2}>
          {[["min", "Valor mín."], ["max", "Valor máx."], ["amin", "Área mín. (m²)"], ["amax", "Área máx. (m²)"]].map(([k, l]) => (
            <Input key={k} style={s.half} label={l} keyboardType="numeric" value={(f as any)[k]} onChange={(v) => setF({ ...f, [k]: v.replace(",", ".") })} testID={`filter-${k}`} />
          ))}
        </View>
        <View style={s.row}>
          <Btn style={s.flex} variant="outline" label="Limpar filtros" onPress={() => setF(EMPTY_F)} disabled={!Object.values(f).some(Boolean)} testID="filter-clear" />
          <Btn style={s.flex} label={`Ver ${filtered.length} lotes`} onPress={() => setShowF(false)} testID="filter-apply" />
        </View>
      </Sheet>
      <Sheet visible={!!sel} onClose={() => setSel(null)} title={sel ? `${org} ${sel.quadra} · Lote ${sel.lote}` : ""} testID="lot-detail-sheet">
        {sel && (
          <>
            <StatusPill status={sel.status} testID="lot-detail-status" />
            {sel.reserva && <View><ResBadge r={sel.reserva} /><Text style={[s.p, { color: C.warning }]}>Corretor: {sel.reserva.corretor_name} · Cliente: {sel.reserva.cliente_nome || "sem cliente"}</Text></View>}
            <View>
              <KV k="Área" v={`${num(sel.area)} m²`} />
              <KV k="Valor de tabela" v={brl(sel.valor_tabela)} />
              <KV k="Desconto da tabela" v={brl(sel.desconto_tabela)} />
              <KV k="Valor final" v={brl(sel.valor_final)} bold testID="lot-detail-valor" />
            </View>
            {can("orcamento.criar") && (sel.status === "disponivel" || mine) && <Btn label={para === "proposta" ? "Usar na proposta" : "Simular"} icon={<Calculator size={18} color={C.onBrandPrimary} />} onPress={() => go(para === "proposta" ? `/proposta/nova?l=${lid}&lote=${sel.id}${cliQ}` : `/orcamento/novo?l=${lid}&lote=${sel.id}${cliQ}`)} testID="lot-action-orcar" />}
            {can("reserva.criar") && sel.status === "disponivel" && <Btn variant="amber" label="Reservar" onPress={() => setResv(true)} testID="lot-action-reservar" />}
            {can("reserva.criar") && podeVincular(sel.reserva, user, can) && <Btn variant="amber" label="Vincular cliente" onPress={() => setVinc(true)} testID="lot-action-vincular-cliente" />}
            {!para && (sel.status === "disponivel" || mine) && <SolicitarOrcamentoBtn loteamentoId={lid} loteId={sel.id} />}
            {!para && can("propostas.emitir") && (sel.status === "disponivel" || (mine && sel.reserva.status === "ativa" && sel.reserva.tipo !== "contrato")) && <Btn variant="outline" label="Emitir proposta" icon={<FileText size={18} color={C.onSurface} />} onPress={() => go(`/proposta/nova?l=${lid}&lote=${sel.id}`)} testID="lot-action-proposta" />}
            {can("tabelas.gerenciar") && ["disponivel", "bloqueado"].includes(sel.status) && <Btn variant="ghost" label={sel.status === "bloqueado" ? "Desbloquear" : "Bloquear lote"} onPress={() => bloquear(sel.status === "bloqueado" ? "disponivel" : "bloqueado")} testID="lot-action-bloquear" />}
          </>
        )}
        <ReservarSheet lot={sel} open={resv} clientes={clientes} onClose={(ok) => { setResv(false); if (ok) { setSel(null); load(); } }} />
        {sel?.reserva && <VincularClienteSheet reserva={sel.reserva} open={vinc} clientes={clientes} onClose={(ok) => { setVinc(false); if (ok) { setSel(null); load(); } }} />}
      </Sheet>
    </Screen>
  );
}

const st = StyleSheet.create({
  filterBtn: { width: 48, height: 48, borderRadius: 12, borderWidth: 1, borderColor: C.border, backgroundColor: C.surfaceSecondary, alignItems: "center", justifyContent: "center", marginTop: 0 },
  dot: { position: "absolute", top: 4, right: 4, minWidth: 16, height: 16, borderRadius: 8, backgroundColor: C.accent, alignItems: "center", justifyContent: "center" },
  dotTxt: { color: "#FFFFFF", fontFamily: F.bodyBold, fontSize: 10 },
  groupHead: { flexDirection: "row", alignItems: "baseline", gap: 10, marginTop: 6 },
  groupT: { fontFamily: F.displaySemi, fontSize: 18, color: C.onSurface },
  groupN: { fontFamily: F.body, fontSize: 12, color: C.muted },
  grid: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  tile: { width: "31.8%", borderRadius: 14, borderWidth: 1, padding: 10, minHeight: 104 },
  pressed: { opacity: 0.7, transform: [{ scale: 0.97 }] },
  tileTop: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  tileQ: { fontFamily: F.bodyBold, fontSize: 10, opacity: 0.75, textTransform: "uppercase" },
  tileL: { fontFamily: F.display, fontSize: 17, marginTop: 2 },
  tileA: { fontFamily: F.body, fontSize: 11, opacity: 0.85 },
  tileV: { fontFamily: F.bodyBold, fontSize: 11.5, marginTop: 3 },
});
