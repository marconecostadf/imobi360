import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { api } from "@/src/api";
import { br, fimMes, hoje, inicioMes, SOL_STATUS, SOL_TIPOS, TROCA_TIPO } from "@/src/escala";
import { C, F } from "@/src/theme";
import { DateInput, Empty, Label, Loading, P, Sheet, s } from "@/src/ui";

const COLS = [["escalados", "Escalados"], ["realizados", "Realizados"], ["trocados", "Trocados"], ["cedidos", "Cedidos"], ["ausencias", "Ausências"],
  ["sol_atendidas", "Solic. atendidas"], ["sol_nao_atendidas", "Solic. não atendidas"], ["sol_pendentes", "Solic. pendentes"]];

function Historico({ c, onClose }: { c: any; onClose: () => void }) {
  const [h, setH] = useState<any>(null);
  useEffect(() => { api.get(`/escala/historico/${c.corretor_id}`).then(setH).catch(() => setH({ trocas: [], ausencias: [], solicitacoes: [] })); }, [c.corretor_id]);
  const Sec = ({ t, rows }: { t: string; rows: string[] }) => <View style={{ gap: 2 }}><Label>{t}</Label>{rows.length ? rows.map((r, i) => <P key={i}>{r}</P>) : <P muted>—</P>}</View>;
  return (
    <Sheet visible onClose={onClose} title={`Histórico — ${c.nome}`} testID="historico-dialog">
      {!h ? <Loading /> : <>
        <Sec t="Trocas e cessões" rows={h.trocas.map((t: any) => `${TROCA_TIPO[t.tipo]} · ${t.plantao_desc} · ${t.status}`)} />
        <Sec t="Ausências" rows={h.ausencias.map((a: any) => `${a.plantao_desc} · ${a.motivo} · ${a.antecipado ? "com aviso antecipado" : `aviso com ${a.horas_antes}h`}`)} />
        <Sec t="Solicitações" rows={h.solicitacoes.map((x: any) => `${SOL_TIPOS[x.tipo]} · ${SOL_STATUS[x.status]} · ${x.motivo}`)} />
      </>}
    </Sheet>
  );
}

export function PainelEscala() {
  const [ini, setIni] = useState(inicioMes(hoje()));
  const [fim, setFim] = useState(fimMes(hoje()));
  const [d, setD] = useState<any>(null);
  const [hist, setHist] = useState<any>(null);
  useEffect(() => { if (ini && fim) api.get("/escala/painel", { inicio: ini, fim }).then(setD).catch(() => {}); }, [ini, fim]);
  return (
    <View style={{ gap: 12 }} testID="escala-painel">
      <View style={s.grid2}>
        <DateInput style={s.half} label="De" value={ini} onChange={setIni} testID="painel-inicio" />
        <DateInput style={s.half} label="Até" value={fim} onChange={setFim} testID="painel-fim" />
      </View>
      {d && <View style={s.row}>
        <Text style={[st.pill, { backgroundColor: "#FEF2F2", color: "#991B1B" }]} testID="painel-vagas">{d.vagas_nao_preenchidas} vaga(s) não preenchida(s)</Text>
        <Text style={[st.pill, { backgroundColor: "#FFFBEB", color: "#92400E" }]} testID="painel-pendentes">{d.solicitacoes_pendentes} solicitação(ões) pendente(s)</Text>
      </View>}
      {d?.corretores.map((c: any) => (
        <Pressable key={c.corretor_id} onPress={() => setHist(c)} style={({ pressed }) => [st.card, pressed && { opacity: 0.7 }]} testID={`painel-linha-${c.corretor_id}`}>
          <Text style={[s.p, s.bold]}>{c.nome}</Text>
          <View style={st.grid}>{COLS.map(([k, l]) => <View key={k} style={st.cell}><Text style={st.v}>{c[k]}</Text><Text style={st.l}>{l}</Text></View>)}</View>
        </Pressable>
      ))}
      {d && !d.corretores.length && <Empty>Nenhum corretor.</Empty>}
      <P muted>Período {br(ini)} a {br(fim)}. Toque em um corretor para ver o histórico.</P>
      {hist && <Historico c={hist} onClose={() => setHist(null)} />}
    </View>
  );
}

const st = StyleSheet.create({
  pill: { flex: 1, fontFamily: F.bodyBold, fontSize: 12, borderRadius: 10, padding: 10, overflow: "hidden" },
  card: { gap: 8, backgroundColor: C.surfaceSecondary, borderWidth: 1, borderColor: C.border, borderRadius: 16, padding: 14 },
  grid: { flexDirection: "row", flexWrap: "wrap", gap: 6 },
  cell: { flexBasis: "23%", flexGrow: 1, backgroundColor: C.surfaceTertiary, borderRadius: 10, padding: 8 },
  v: { fontFamily: F.display, fontSize: 18, color: C.onSurface },
  l: { fontFamily: F.body, fontSize: 10, color: C.muted },
});
