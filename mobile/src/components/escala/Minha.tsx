import { useEffect, useState } from "react";
import { StyleSheet, Text, View } from "react-native";
import { Gift, LayoutGrid, List, Megaphone, MessageSquarePlus, Repeat, UserX } from "lucide-react-native";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { api } from "@/src/api";
import { useAuth } from "@/src/auth";
import { br, diaSemana, DIAS_LONGO, parse } from "@/src/escala";
import { C, F } from "@/src/theme";
import { Btn, Empty, Loading, s } from "@/src/ui";
import { XCel } from "@/src/components/escala/Exclusoes";
import { AusenciaSheet, SolicitarSheet, TrocaSheet } from "@/src/components/escala/Dialogs";

function Acoes({ p, abrir }: { p: any; abrir: (t: string, p: any) => void }) {
  const b = (t: string, id: string, label: string, Icon: any) => <Btn variant="outline" style={st.acao} label={label} icon={<Icon size={18} color={C.brandPrimary} />} onPress={() => abrir(t, p)} testID={`pl-${id}-${p.id}`} />;
  return (
    <View style={st.acoes}>
      {b("troca", "trocar", "Trocar", Repeat)}{b("cessao", "ceder", "Ceder", Gift)}{b("oferta", "ofertar", "Oferecer", Megaphone)}{b("solicitar", "solicitar", "Alterar", MessageSquarePlus)}
      <Btn variant="outline" style={st.ausencia} label="Não poderei comparecer" icon={<UserX size={18} color={C.error} />} onPress={() => abrir("ausencia", p)} testID={`pl-ausencia-${p.id}`} />
    </View>
  );
}

export function MinhaEscala() {
  const { user } = useAuth();
  const [d, setD] = useState<any>(null);
  const [modo, setModo] = useState("cards");
  const [dlg, setDlg] = useState<any>(null);
  const load = () => api.get("/escala/minha").then(setD).catch(() => setD({ plantoes: [] }));
  useEffect(() => { load(); AsyncStorage.getItem("escala_modo").then((m) => m && setModo(m)); }, []);
  const troca = (m: string) => { setModo(m); AsyncStorage.setItem("escala_modo", m); };
  const abrir = (tipo: string, p: any) => setDlg({ tipo, p });
  const feito = () => { setDlg(null); load(); };
  if (!d) return <Loading />;
  const meus = d.plantoes.filter((p: any) => p.corretor_id === user?.id);
  const vagos = d.plantoes.filter((p: any) => p.ausente_id === user?.id && !p.corretor_id);
  const xs = (d.exclusoes || []).map((c: any) => ({ ...c, x: true, id: `x-${c.local_id}-${c.periodo_id}-${c.data}` }));
  const todos = [...meus, ...xs].sort((a: any, b: any) => a.data.localeCompare(b.data) || a.inicio.localeCompare(b.inicio));
  return (
    <View style={{ gap: 12 }} testID="minha-escala">
      <View style={s.row}>
        <Btn small style={s.flex} variant={modo === "cards" ? "primary" : "outline"} label="Caixinhas" icon={<LayoutGrid size={14} color={modo === "cards" ? C.onBrandPrimary : C.onSurface} />} onPress={() => troca("cards")} testID="minha-modo-cards" />
        <Btn small style={s.flex} variant={modo === "lista" ? "primary" : "outline"} label="Lista" icon={<List size={14} color={modo === "lista" ? C.onBrandPrimary : C.onSurface} />} onPress={() => troca("lista")} testID="minha-modo-lista" />
      </View>
      <Btn label="Solicitar alteração" icon={<MessageSquarePlus size={18} color={C.onBrandPrimary} />} onPress={() => abrir("solicitar", null)} testID="minha-solicitar-geral" />
      {!meus.length && <Empty testID="minha-vazia">Nenhum plantão futuro. Quando a escala for publicada, seus plantões aparecem aqui.</Empty>}
      {todos.map((p: any) => {
        const prox = p.id === d.proximo;
        if (p.x) return (
          <View key={p.id} style={[modo === "cards" ? st.card : st.line, { backgroundColor: "#F3F4F6" }]} testID={`minha-x-${p.id}`}>
            <Text style={st.muted}><Text style={s.bold}>{diaSemana(p.data)} {br(p.data)}</Text> · {p.local_nome} · {p.periodo_nome} ({p.inicio}–{p.fim})</Text>
            <XCel c={p} />
          </View>
        );
        return modo === "cards" ? (
          <View key={p.id} style={[st.card, prox && st.prox]} testID={`minha-card-${p.id}`}>
            {prox && <Text style={st.badge} testID="minha-proximo">PRÓXIMO PLANTÃO</Text>}
            <Text style={st.dia}>{DIAS_LONGO[parse(p.data).getDay()].toUpperCase()}</Text>
            <Text style={st.data}>{br(p.data)}</Text>
            <Text style={[s.p, s.bold]}>{p.local_nome}</Text>
            <Text style={st.muted}>{p.periodo_nome} · {p.inicio}–{p.fim}</Text>
            <Acoes p={p} abrir={abrir} />
          </View>
        ) : (
          <View key={p.id} style={[st.line, prox && { backgroundColor: C.brandTertiary }]} testID={`minha-linha-${p.id}`}>
            <Text style={s.p}><Text style={s.bold}>{diaSemana(p.data)} {br(p.data)}</Text> · {p.local_nome} · {p.periodo_nome} ({p.inicio}–{p.fim}){prox ? "  · PRÓXIMO" : ""}</Text>
            <Acoes p={p} abrir={abrir} />
          </View>
        );
      })}
      {vagos.length > 0 && <View style={st.aus} testID="minha-ausencias"><Text style={[s.p, { color: "#991B1B" }]}>Ausências avisadas: {vagos.map((p: any) => `${br(p.data)} ${p.local_nome} (${p.periodo_nome})`).join(" · ")}</Text></View>}
      {dlg && ["troca", "cessao", "oferta"].includes(dlg.tipo) && <TrocaSheet p={dlg.p} tipo={dlg.tipo} onClose={() => setDlg(null)} onDone={feito} />}
      {dlg?.tipo === "ausencia" && <AusenciaSheet p={dlg.p} onClose={() => setDlg(null)} onDone={feito} />}
      {dlg?.tipo === "solicitar" && <SolicitarSheet p={dlg.p} onClose={() => setDlg(null)} onDone={feito} />}
    </View>
  );
}

const st = StyleSheet.create({
  card: { gap: 2, backgroundColor: C.surfaceSecondary, borderWidth: 1, borderColor: C.border, borderRadius: 16, padding: 16 },
  prox: { borderColor: C.brandPrimary, borderWidth: 2 },
  badge: { alignSelf: "flex-start", backgroundColor: C.brandPrimary, color: C.onBrandPrimary, fontFamily: F.bodyBold, fontSize: 10, borderRadius: 999, paddingHorizontal: 8, paddingVertical: 2, marginBottom: 4, overflow: "hidden" },
  dia: { fontFamily: F.bodyBold, fontSize: 11, color: C.muted, letterSpacing: 0.6 },
  data: { fontFamily: F.display, fontSize: 26, color: C.onSurface },
  muted: { fontFamily: F.body, fontSize: 13, color: C.muted },
  acoes: { flexDirection: "row", flexWrap: "wrap", gap: 8, marginTop: 12 },
  acao: { flexBasis: "46%", flexGrow: 1, borderRadius: 12, paddingHorizontal: 12 },
  ausencia: { flexBasis: "100%", borderRadius: 12, borderColor: "#FCA5A5", backgroundColor: "#FEF2F2" },
  line: { borderBottomWidth: 1, borderBottomColor: C.divider, paddingVertical: 10, paddingHorizontal: 6, borderRadius: 8 },
  aus: { backgroundColor: "#FEF2F2", borderRadius: 12, padding: 12 },
});
