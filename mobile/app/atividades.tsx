import { useState } from "react";
import { StyleSheet, Text, View } from "react-native";
import { api } from "@/src/api";
import { useAuth } from "@/src/auth";
import { useLoad } from "@/src/hooks";
import { fmtDateTime } from "@/src/format";
import { C, F } from "@/src/theme";
import { Chip, Chips, Empty, Loading, Screen } from "@/src/ui";
import { LimparFiltros } from "@/src/components/LimparFiltros";

const FILTROS = [["", "Todos"], ["lote", "Lotes"], ["reserva", "Reservas"], ["aprovacao", "Aprovações"], ["cliente", "Clientes"], ["tabela", "Tabelas"], ["contrato", "Contratos"]];

export default function Atividades() {
  const { can } = useAuth();
  const [tab, setTab] = useState("feed");
  const [ev, setEv] = useState("");
  const [items, load] = useLoad(() => api.get("/activities", { event: ev || undefined }), [ev]);
  const [aud, loadAud] = useLoad(() => (can("auditoria.ver") && tab === "audit" ? api.get("/audit") : Promise.resolve([])), [tab]);
  return (
    <Screen back title="Atividades" sub="Feed de eventos da imobiliária e log de auditoria." onRefresh={tab === "feed" ? load : loadAud} testID="atividades-page">
      {can("auditoria.ver") && <Chips><Chip label="Feed" active={tab === "feed"} onPress={() => setTab("feed")} testID="tab-feed" /><Chip label="Auditoria" active={tab === "audit"} onPress={() => setTab("audit")} testID="tab-auditoria" /></Chips>}
      {tab === "feed" ? (
        <>
          <Chips>{FILTROS.map(([k, l]) => <Chip key={k} label={l} active={ev === k} onPress={() => setEv(k)} testID={`feed-filter-${k || "todos"}`} />)}</Chips>
          <LimparFiltros testID="feed-limpar-filtros" ativo={!!ev} onPress={() => setEv("")} />
          {!items ? <Loading /> : items.length === 0 ? <Empty>Sem atividades.</Empty> : items.map((a: any) => (
            <View key={a.id} style={st.item}>
              <View style={st.dot} />
              <View style={{ flex: 1 }}><Text style={st.t}>{a.title}</Text><Text style={st.m}>{a.message}</Text><Text style={st.d}>{fmtDateTime(a.created_at)}</Text></View>
            </View>
          ))}
        </>
      ) : !aud ? <Loading /> : aud.map((a: any) => (
        <View key={a.id} style={st.aud}>
          <Text style={st.d}>{fmtDateTime(a.created_at)} · {a.actor_name}</Text>
          <Text style={st.mono}>{a.action}</Text>
          <Text style={st.monoS} numberOfLines={3}>{JSON.stringify(a.details)}</Text>
        </View>
      ))}
    </Screen>
  );
}

const st = StyleSheet.create({
  item: { flexDirection: "row", gap: 12, backgroundColor: C.surfaceSecondary, borderRadius: 16, borderWidth: 1, borderColor: C.border, padding: 14 },
  dot: { width: 8, height: 8, borderRadius: 4, backgroundColor: C.accent, marginTop: 6 },
  t: { fontFamily: F.bodyBold, fontSize: 14, color: C.onSurface },
  m: { fontFamily: F.body, fontSize: 13, color: C.onSurfaceSecondary },
  d: { fontFamily: F.body, fontSize: 11, color: C.muted, marginTop: 2 },
  aud: { borderBottomWidth: 1, borderBottomColor: C.divider, paddingVertical: 8, gap: 2 },
  mono: { fontFamily: "monospace", fontSize: 12, color: C.onSurface },
  monoS: { fontFamily: "monospace", fontSize: 10.5, color: C.muted },
});
