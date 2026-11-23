import { useState } from "react";
import { Text, View } from "react-native";
import { C } from "@/src/theme";
import { Btn, P, s } from "@/src/ui";

/** Espelha frontend/src/components/escala/Conformidade.jsx */
const COR: any = { CUMPRIDA: C.success, QUEBRADA: C.error, "NÃO SE APLICA": C.muted };

export function Conformidade({ itens }: { itens?: any[] }) {
  const q = (itens || []).filter((i) => i.status === "QUEBRADA").length;
  const [ab, setAb] = useState(q > 0);
  if (!itens?.length) return null;
  return (
    <View style={{ borderWidth: 1, borderColor: C.border, borderRadius: 10, padding: 8, gap: 4 }} testID="conformidade">
      <Btn small variant="ghost" label={`${ab ? "▾" : "▸"} Relatório de conformidade (${q} quebrada(s))`} onPress={() => setAb(!ab)} testID="conformidade-toggle" />
      {ab && itens.map((i, k) => (
        <View key={i.regra} testID={`conformidade-${k}`}>
          <Text style={s.p}><Text style={[s.bold, { color: COR[i.status] }]} testID={`conformidade-status-${k}`}>{i.status}</Text> · {i.regra} ({i.tipo})</Text>
          {i.ocorrencias.slice(0, 6).map((o: any, j: number) => <P key={j} muted>• {o.onde} – {o.quem}. Motivo: {o.motivo}</P>)}
        </View>
      ))}
    </View>
  );
}
