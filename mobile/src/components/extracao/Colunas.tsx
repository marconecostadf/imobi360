import { Pressable, StyleSheet, Text, View } from "react-native";
import { ChevronDown, ChevronUp } from "lucide-react-native";
import { C, F } from "@/src/theme";
import { Card, Chip, s } from "@/src/ui";

/** Colunas: marcar/desmarcar (chips) e ordenar (subir/descer). */
export function Colunas({ cols, sel, setSel }: { cols: { id: string; label: string }[]; sel: string[]; setSel: (v: string[]) => void }) {
  const label = (id: string) => cols.find((c) => c.id === id)?.label || id;
  const mover = (i: number, d: number) => { const j = i + d; if (j < 0 || j >= sel.length) return; const n = [...sel]; [n[i], n[j]] = [n[j], n[i]]; setSel(n); };
  return (
    <Card testID="ext-colunas-card">
      <Text style={st.sec}>Colunas — toque para marcar ({sel.length}/{cols.length})</Text>
      <View style={st.wrap} testID="ext-colunas">{cols.map((c) => <Chip key={c.id} label={c.label} active={sel.includes(c.id)} onPress={() => setSel(sel.includes(c.id) ? sel.filter((x) => x !== c.id) : [...sel, c.id])} testID={`ext-col-${c.id}`} />)}</View>
      <Text style={st.sec}>Ordem na extração</Text>
      <View testID="ext-ordem">
        {sel.map((id, i) => (
          <View key={id} style={st.row} testID={`ext-ordem-${i}`}>
            <Text style={[s.p, s.flex]}>{i + 1}. {label(id)}</Text>
            <Pressable onPress={() => mover(i, -1)} disabled={i === 0} style={[st.btn, i === 0 && st.off]} testID={`ext-ordem-subir-${id}`} accessibilityLabel="Subir"><ChevronUp size={20} color={C.onSurface} /></Pressable>
            <Pressable onPress={() => mover(i, 1)} disabled={i === sel.length - 1} style={[st.btn, i === sel.length - 1 && st.off]} testID={`ext-ordem-descer-${id}`} accessibilityLabel="Descer"><ChevronDown size={20} color={C.onSurface} /></Pressable>
          </View>
        ))}
      </View>
    </Card>
  );
}

const st = StyleSheet.create({
  sec: { fontFamily: F.bodyBold, fontSize: 12, letterSpacing: 1, color: C.muted, textTransform: "uppercase" },
  wrap: { flexDirection: "row", flexWrap: "wrap", gap: 6 },
  row: { flexDirection: "row", alignItems: "center", gap: 4, borderBottomWidth: StyleSheet.hairlineWidth, borderBottomColor: C.borderStrong },
  btn: { width: 44, height: 44, alignItems: "center", justifyContent: "center" },
  off: { opacity: 0.3 },
});
