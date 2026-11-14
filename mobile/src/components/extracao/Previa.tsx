import { ScrollView, StyleSheet, Text, View } from "react-native";
import { C, F } from "@/src/theme";
import { Card, Empty } from "@/src/ui";

/** Pré-visualização: total de registros + tabela com rolagem lateral (até 50 linhas, como no web). */
export function Previa({ prev }: { prev: any }) {
  if (!prev) return null;
  if (prev.total === 0) return <Empty testID="ext-preview-vazio">Nenhum registro com estes filtros.</Empty>;
  return (
    <Card testID="ext-preview-tabela">
      <Text style={st.total} testID="ext-total">{prev.total} registro(s){prev.total > 50 ? " — mostrando os 50 primeiros" : ""}</Text>
      <ScrollView horizontal showsHorizontalScrollIndicator>
        <View>
          <View style={[st.tr, st.head]}>{prev.colunas.map((c: any) => <Text key={c.id} style={[st.td, st.th]} numberOfLines={2}>{c.label}</Text>)}</View>
          {prev.linhas.map((r: any, i: number) => (
            <View key={i} style={st.tr} testID={`ext-linha-${i}`}>{prev.colunas.map((c: any) => <Text key={c.id} style={st.td} numberOfLines={3} testID={i === 0 ? `ext-cel-0-${c.id}` : undefined}>{String(r[c.id] ?? "")}</Text>)}</View>
          ))}
        </View>
      </ScrollView>
    </Card>
  );
}

const st = StyleSheet.create({
  total: { fontFamily: F.bodyBold, fontSize: 15, color: C.onSurface },
  tr: { flexDirection: "row", borderBottomWidth: StyleSheet.hairlineWidth, borderBottomColor: C.borderStrong },
  head: { backgroundColor: C.surfaceTertiary },
  td: { width: 140, paddingHorizontal: 8, paddingVertical: 6, fontFamily: F.body, fontSize: 12, color: C.onSurface },
  th: { fontFamily: F.bodyBold },
});
