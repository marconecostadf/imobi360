import { Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import { api } from "@/src/api";
import { useLoad } from "@/src/hooks";
import { fmtDateTime } from "@/src/format";
import { C, F } from "@/src/theme";
import { Btn, Empty, Loading, Screen, StatusPill, s } from "@/src/ui";
import { useState } from "react";
import { FiltrosLista, VAZIO, filtrar } from "@/src/components/FiltrosLista";

export const PROP_ST: Record<string, string> = { emitida: "Emitida", assinada: "Assinada", aprovada: "Aprovada pela loteadora", cancelada: "Cancelada" };
export const PROP_TONE: Record<string, string> = { emitida: "reservado", assinada: "reservado", aprovada: "vendido", cancelada: "indisponivel" };

export default function Propostas() {
  const router = useRouter();
  const [all, load] = useLoad(() => api.get("/propostas"), []);
  const [f, setF] = useState(VAZIO);
  const items = all && filtrar(all, f, (p) => p.status, (p) => p.created_at);
  return (
    <Screen title="Propostas" sub="Propostas e contratos emitidos." onRefresh={load} testID="propostas-page">
      <Btn label="Emitir proposta" onPress={() => router.push("/proposta/nova")} testID="proposta-new-btn" />
      <FiltrosLista f={f} setF={setF} prefix="propostas" opcoes={Object.entries(PROP_ST).map(([value, label]) => ({ value, label }))} />
      {!items ? <Loading /> : items.length === 0 ? <Empty>{all.length ? "Nenhuma proposta com estes filtros." : "Nenhuma proposta emitida."}</Empty> : items.map((p: any) => (
        <Pressable key={p.id} onPress={() => router.push(`/proposta/${p.id}`)} testID={`prop-row-link-${p.numero}`} style={({ pressed }) => [st.card, pressed && { opacity: 0.8 }]}>
          <View style={st.top}><Text style={st.num}>Nº {p.numero}</Text><StatusPill status={PROP_TONE[p.status]} label={PROP_ST[p.status]} /></View>
          <Text style={st.cli}>{p.cliente.nome}</Text>
          <Text style={st.small}>{p.loteamento.nome} · {p.lote.quadra}/{p.lote.lote} · {p.corretor.name}</Text>
          <View style={s.row}><Text style={st.small}>Assinaturas {p.assinaturas.filter((a: any) => a.signed_at).length}/{p.assinaturas.length}</Text><Text style={st.small}>· {fmtDateTime(p.created_at)}</Text></View>
        </Pressable>
      ))}
    </Screen>
  );
}

const st = StyleSheet.create({
  card: { backgroundColor: C.surfaceSecondary, borderRadius: 18, borderWidth: 1, borderColor: C.border, padding: 14, gap: 4 },
  top: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  num: { fontFamily: F.display, fontSize: 18, color: C.brandPrimary },
  cli: { fontFamily: F.bodyMed, fontSize: 15, color: C.onSurface },
  small: { fontFamily: F.body, fontSize: 12, color: C.muted },
});
