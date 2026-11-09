import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { ChevronLeft } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { C, F } from "@/src/theme";
import { Btn, Loading } from "@/src/ui";
import { toast } from "@/src/toast";

const corPct = (p: number) => (p >= 100 ? "#10B981" : p >= 50 ? "#FBBF24" : "#EF4444");

function Barra({ pct, testID }: { pct: number; testID?: string }) {
  return <View style={st.barra} testID={testID}><View style={[st.fill, { width: `${Math.min(pct, 100)}%`, backgroundColor: corPct(pct) }]} /></View>;
}

/** Meta do dia do corretor (ou do corretor escolhido no filtro pelo gestor). */
export function MetaDia({ corr, ver }: { corr: string; ver: number }) {
  const [m, setM] = useState<any>(null);
  useEffect(() => { api.get("/crm/meta-dia", corr ? { corretor_id: corr } : {}).then(setM).catch(() => {}); }, [corr, ver]);
  if (!m) return null;
  return (
    <View style={st.card} testID="crm-meta-dia">
      <Text style={st.tit}>Meta do dia</Text>
      <Text style={st.valor} testID="crm-meta-valor">{m.concluidos}<Text style={st.de}> de {m.previstos} follow-ups</Text></Text>
      <Barra pct={m.pct} testID="crm-meta-barra" />
      <Text style={st.sub} testID="crm-meta-detalhe">{m.pct}% · faltam {m.pendentes_hoje} de hoje e {m.atrasados} atrasado(s)</Text>
    </View>
  );
}

function Corretor({ r, abrir }: { r: any; abrir: (x: any) => void }) {
  return (
    <View style={st.card} testID={`painel-corretor-${r.corretor_id}`}>
      <View style={st.head}>
        <Text style={st.nome} numberOfLines={1}>{r.corretor_nome}</Text>
        <Text style={[st.badge, { color: r.atrasados ? "#B91C1C" : "#047857", backgroundColor: r.atrasados ? C.errorSoft : "rgba(16,185,129,0.12)" }]}>{r.atrasados} atrasado(s)</Text>
      </View>
      <Text style={st.sub}>Meta do dia: <Text style={st.bold}>{r.concluidos} de {r.previstos}</Text> ({r.pct}%) · hoje pendentes {r.pendentes_hoje}</Text>
      <Barra pct={r.pct} />
      {r.atrasados_lista.map((x: any) => (
        <Pressable key={x.id} onPress={() => abrir(x)} style={({ pressed }) => [st.item, pressed && { backgroundColor: C.surfaceTertiary }]} testID={`painel-atrasado-${x.id}`}>
          <View style={st.dot} />
          <View style={{ flex: 1 }}>
            <Text style={st.itemNome} numberOfLines={1}>{x.nome} · {x.dias_atraso} dia(s)</Text>
            {!!x.produto?.nome && <Text style={st.itemSub} numberOfLines={1}>{x.produto.nome}</Text>}
          </View>
        </Pressable>
      ))}
    </View>
  );
}

/** Ranking semanal (segunda a domingo) de follow-ups concluídos; volta até 12 semanas. */
function Ranking({ ver }: { ver: number }) {
  const [sem, setSem] = useState(0);
  const [r, setR] = useState<any>(null);
  useEffect(() => { api.get("/crm/ranking-semanal", { semana: sem }).then(setR).catch(() => {}); }, [sem, ver]);
  if (!r) return null;
  const br = (d: string) => `${d.slice(8, 10)}/${d.slice(5, 7)}`;
  const max = Math.max(1, ...r.ranking.map((x: any) => x.concluidos));
  return (
    <View style={st.card} testID="crm-ranking-semanal">
      <Text style={st.tit}>Ranking semanal</Text>
      <Text style={st.sub} testID="ranking-periodo">Follow-ups concluídos · {br(r.inicio)} a {br(r.fim)}{sem === 0 ? " (esta semana)" : ""}</Text>
      <View style={st.nav}>
        <Btn small variant="outline" label="Semana anterior" icon={<ChevronLeft size={16} color={C.onSurface} />} onPress={() => setSem(sem + 1)} disabled={sem >= 12} testID="ranking-anterior" />
        <Btn small variant="outline" label="Próxima" onPress={() => setSem(Math.max(0, sem - 1))} disabled={sem === 0} testID="ranking-proxima" />
      </View>
      {r.ranking.length === 0 ? <Text style={st.sub}>Nenhum corretor na sua equipe.</Text> : r.ranking.map((x: any) => (
        <View key={x.corretor_id} style={st.rk} testID={`ranking-${x.corretor_id}`}>
          <Text style={st.pos}>{x.posicao}º</Text>
          <Text style={st.rkNome} numberOfLines={1}>{x.corretor_nome}</Text>
          <View style={[st.barra, { flex: 1 }]}><View style={[st.fill, { width: `${(x.concluidos / max) * 100}%`, backgroundColor: C.brandPrimary }]} /></View>
          <Text style={st.qtd} testID={`ranking-qtd-${x.corretor_id}`}>{x.concluidos}</Text>
        </View>
      ))}
    </View>
  );
}

/** Painel do gestor: meta do dia e atrasados de cada corretor (mais atrasados primeiro). */
export function PainelGestor({ ver, abrir }: { ver: number; abrir: (x: any) => void }) {
  const [d, setD] = useState<any>(null);
  useEffect(() => { api.get("/crm/painel-gestor").then(setD).catch((e) => toast.error(errMsg(e))); }, [ver]);
  if (!d) return <Loading />;
  const t = d.totais;
  const pct = t.previstos ? Math.round((t.concluidos / t.previstos) * 100) : 100;
  return (
    <View style={{ gap: 12 }} testID="crm-painel-gestor">
      <Ranking ver={ver} />
      <View style={[st.card, st.total]} testID="painel-totais">
        <Text style={st.tit}>Equipe hoje</Text>
        <Text style={st.valor}>{t.concluidos}<Text style={st.de}> de {t.previstos} follow-ups concluídos</Text></Text>
        <Barra pct={pct} />
        <Text style={st.sub}>{t.atrasados} atrasado(s) · {t.pendentes_hoje} pendente(s) de hoje</Text>
      </View>
      {d.equipe.length === 0 ? <Text style={st.sub}>Nenhum corretor na sua equipe.</Text> : d.equipe.map((r: any) => <Corretor key={r.corretor_id} r={r} abrir={abrir} />)}
    </View>
  );
}

const st = StyleSheet.create({
  card: { backgroundColor: C.surfaceSecondary, borderRadius: 18, borderWidth: 1, borderColor: C.border, padding: 16, gap: 8 },
  total: { backgroundColor: C.surfaceTertiary },
  tit: { fontFamily: F.display, fontSize: 17, color: C.onSurface },
  valor: { fontFamily: F.bodyBold, fontSize: 26, color: C.onSurface },
  de: { fontFamily: F.body, fontSize: 15, color: C.muted },
  sub: { fontFamily: F.body, fontSize: 13, color: C.muted },
  bold: { fontFamily: F.bodyBold, color: C.onSurface },
  barra: { height: 8, borderRadius: 4, backgroundColor: C.surfaceTertiary, overflow: "hidden" },
  fill: { height: "100%", borderRadius: 4 },
  head: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: 8 },
  nome: { flex: 1, fontFamily: F.bodyBold, fontSize: 16, color: C.onSurface },
  badge: { fontFamily: F.bodyBold, fontSize: 12, paddingHorizontal: 10, paddingVertical: 4, borderRadius: 999, overflow: "hidden" },
  item: { flexDirection: "row", alignItems: "center", gap: 10, minHeight: 48, paddingHorizontal: 10, paddingVertical: 6, borderRadius: 12, borderWidth: 1, borderColor: C.border, backgroundColor: C.surface },
  dot: { width: 8, height: 8, borderRadius: 4, backgroundColor: "#EF4444" },
  itemNome: { fontFamily: F.bodyBold, fontSize: 14, color: C.onSurface },
  itemSub: { fontFamily: F.body, fontSize: 12, color: C.muted },
  nav: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  rk: { flexDirection: "row", alignItems: "center", gap: 8, minHeight: 32 },
  pos: { width: 28, textAlign: "right", fontFamily: F.bodyBold, fontSize: 14, color: C.onSurface },
  rkNome: { width: 96, fontFamily: F.body, fontSize: 14, color: C.onSurface },
  qtd: { width: 32, textAlign: "right", fontFamily: F.bodyBold, fontSize: 14, color: C.onSurface },
});
