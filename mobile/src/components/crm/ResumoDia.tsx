import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { api } from "@/src/api";
import { C, F } from "@/src/theme";
import { Btn } from "@/src/ui";
import { Resumo8h } from "@/src/components/crm/Resumo8h";

const DIAS = ["domingo", "segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado"];
const pad = (n: number) => String(n).padStart(2, "0");
/** Horário de Brasília (UTC−3, sem horário de verão). */
const hora = (iso: string) => { const d = new Date(new Date(iso).getTime() - 3 * 36e5); return `${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())}`; };
const titulo = (data: string) => { const d = new Date(`${data}T12:00:00Z`); return `${DIAS[d.getUTCDay()]}, ${data.slice(8, 10)}/${data.slice(5, 7)}`; };

function Col({ tit, cor, dot, itens, render, testID, abrir }: any) {
  return (
    <View style={st.col} testID={testID}>
      <Text style={[st.colTit, { color: cor }]}>{tit} ({itens.length})</Text>
      {itens.length === 0 ? <Text style={st.vazio}>Nada por aqui.</Text> : itens.map((x: any) => {
        const [id, txt, tid] = render(x);
        return (
          <Pressable key={x.id} onPress={() => abrir(id)} style={({ pressed }) => [st.item, pressed && { backgroundColor: C.surfaceTertiary }]} testID={tid}>
            <View style={[st.dot, { backgroundColor: dot }]} />
            <Text style={st.itemTxt} numberOfLines={1}>{txt}</Text>
          </Pressable>
        );
      })}
    </View>
  );
}

export function ResumoDia({ corr, ver, abrir }: { corr: string; ver: number; abrir: (leadId: string) => void }) {
  const [r, setR] = useState<any>(null);
  const [aberto, setAberto] = useState(true);
  useEffect(() => { api.get("/crm/resumo-dia", corr ? { corretor_id: corr } : {}).then(setR).catch(() => {}); }, [corr, ver]);
  useEffect(() => { if (r?.data) AsyncStorage.getItem(`crm-resumo-${r.data}`).then((v) => setAberto(v !== "fechado")).catch(() => {}); }, [r?.data]);
  if (!r) return null;
  const tot = r.followups_hoje.length + r.atrasados.length + r.visitas_hoje.length;
  const toggle = () => { AsyncStorage.setItem(`crm-resumo-${r.data}`, aberto ? "fechado" : "aberto").catch(() => {}); setAberto(!aberto); };
  return (
    <View style={st.card} testID="crm-resumo-dia">
      <View style={st.head}>
        <View style={{ flex: 1 }}>
          <Text style={st.tit}>Resumo do dia</Text>
          <Text style={st.sub} testID="crm-resumo-total">{titulo(r.data)} · {tot === 0 ? "tudo em dia" : `${tot} item(ns)`}</Text>
        </View>
        <Btn small variant="ghost" label={aberto ? "Ocultar" : "Mostrar"} onPress={toggle} testID="crm-resumo-toggle" />
      </View>
      {aberto && (
        <View style={{ gap: 14 }}>
          <Col tit="Atrasados" cor="#B91C1C" dot="#EF4444" itens={r.atrasados} abrir={abrir} testID="crm-resumo-atrasados"
            render={(x: any) => [x.id, `${x.nome} · ${x.dias_atraso} dia(s)${x.corretor_nome && !corr ? ` · ${x.corretor_nome}` : ""}`, `resumo-atrasado-${x.id}`]} />
          <Col tit="Follow-ups de hoje" cor="#B45309" dot="#FBBF24" itens={r.followups_hoje} abrir={abrir} testID="crm-resumo-hoje"
            render={(x: any) => [x.id, `${hora(x.proximo_followup)} · ${x.nome}${x.produto?.nome ? ` · ${x.produto.nome}` : ""}${x.corretor_nome && !corr ? ` · ${x.corretor_nome}` : ""}`, `resumo-hoje-${x.id}`]} />
          <Col tit="Visitas de hoje" cor="#047857" dot="#10B981" itens={r.visitas_hoje} abrir={abrir} testID="crm-resumo-visitas"
            render={(x: any) => [x.lead_id, `${hora(x.inicio)} · ${x.lead_nome}${x.local || x.produto_nome ? ` · ${x.local || x.produto_nome}` : ""}`, `resumo-visita-${x.id}`]} />
        </View>
      )}
      {!corr && <Resumo8h ver={ver} />}
    </View>
  );
}

const st = StyleSheet.create({
  card: { backgroundColor: C.surfaceSecondary, borderRadius: 18, borderWidth: 1, borderColor: C.border, padding: 16, gap: 12 },
  head: { flexDirection: "row", alignItems: "center", gap: 8 },
  tit: { fontFamily: F.display, fontSize: 17, color: C.onSurface },
  sub: { fontFamily: F.body, fontSize: 13, color: C.muted, marginTop: 2 },
  col: { gap: 4 },
  colTit: { fontFamily: F.bodyBold, fontSize: 12, letterSpacing: 0.5, textTransform: "uppercase", marginBottom: 2 },
  vazio: { fontFamily: F.body, fontSize: 12, color: C.muted },
  item: { flexDirection: "row", alignItems: "center", gap: 8, minHeight: 44, paddingHorizontal: 8, borderRadius: 10 },
  dot: { width: 8, height: 8, borderRadius: 4 },
  itemTxt: { flex: 1, fontFamily: F.body, fontSize: 14, color: C.onSurface },
});
