import { Pressable, StyleSheet, Text } from "react-native";
import { FilterX } from "lucide-react-native";
import { C, F } from "@/src/theme";

/** "Limpar filtros": volta todos os filtros ao padrão (vazio/"Todos"); desabilitado quando nenhum filtro está ativo. */
export function LimparFiltros({ ativo, onPress, testID = "limpar-filtros-btn" }: { ativo: boolean; onPress: () => void; testID?: string }) {
  return (
    <Pressable onPress={onPress} disabled={!ativo} accessibilityRole="button" accessibilityState={{ disabled: !ativo }} testID={testID}
      style={({ pressed }) => [st.btn, !ativo && st.off, pressed && st.pressed]}>
      <FilterX size={16} color={C.muted} />
      <Text style={st.txt}>Limpar filtros</Text>
    </Pressable>
  );
}

const st = StyleSheet.create({
  btn: { flexDirection: "row", alignItems: "center", gap: 6, minHeight: 44, paddingHorizontal: 14, borderRadius: 999, alignSelf: "flex-start" },
  off: { opacity: 0.4 },
  pressed: { backgroundColor: C.surfaceTertiary },
  txt: { fontFamily: F.bodyBold, fontSize: 14, color: C.muted },
});
