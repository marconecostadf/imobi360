import { Pressable, StyleSheet, Text, View } from "react-native";
import { ArrowLeftRight, CalendarCheck, CalendarDays, CalendarOff, Gauge, Hammer, ListPlus, MapPin, MessageSquareText, Shuffle, Sun, TriangleAlert } from "lucide-react-native";
import { C, F } from "@/src/theme";
import { s } from "@/src/ui";

// Botões de navegação da tela Escala — espelha frontend/src/components/escala/Aba.jsx
const ICONES: Record<string, any> = { minha: CalendarCheck, geral: CalendarDays, trocas: ArrowLeftRight, solicitacoes: MessageSquareText, montar: Hammer, locais: MapPin, painel: Gauge,
  conflitos: TriangleAlert, restricoes: CalendarOff, preferencias: Sun, roleta: Shuffle, quantidades: ListPlus };

export function Abas({ abas, atual, onIr, avisos = {} }: { abas: [string, string, boolean][]; atual: string; onIr: (k: string) => void; avisos?: Record<string, number> }) {
  return (
    <View style={st.grade}>
      {abas.map(([k, l]) => {
        const Icone = ICONES[k] || CalendarDays;
        const on = k === atual;
        return (
          <Pressable key={k} onPress={() => onIr(k)} testID={`escala-aba-${k}`} accessibilityRole="button" accessibilityState={{ selected: on }} style={({ pressed }) => [st.b, on && st.on, pressed && s.pressed]}>
            <View style={[st.ic, on && { backgroundColor: "rgba(255,255,255,0.2)" }]}><Icone size={20} color={on ? C.onBrandPrimary : C.brandPrimary} /></View>
            <Text style={[st.t, on && { color: C.onBrandPrimary }]}>{l.replace("disponibil", "disponi\u00adbil")}</Text>
            {avisos[k] > 0 && <View style={st.av}><Text style={st.avT}>{avisos[k]}</Text></View>}
          </Pressable>
        );
      })}
    </View>
  );
}

const st = StyleSheet.create({
  grade: { flexDirection: "row", flexWrap: "wrap", gap: 10 },
  b: { flexBasis: "46%", flexGrow: 1, minHeight: 56, flexDirection: "row", alignItems: "center", gap: 10, borderWidth: 2, borderColor: C.border, borderRadius: 14, paddingHorizontal: 10, paddingVertical: 8, backgroundColor: C.surfaceSecondary },
  on: { backgroundColor: C.brandPrimary, borderColor: C.brandPrimary },
  ic: { width: 36, height: 36, borderRadius: 10, alignItems: "center", justifyContent: "center", backgroundColor: C.brandTertiary },
  t: { flex: 1, fontFamily: F.bodyBold, fontSize: 13.5, lineHeight: 17, color: C.onSurface },
  av: { position: "absolute", top: -8, right: -4, minWidth: 24, height: 24, borderRadius: 12, paddingHorizontal: 6, alignItems: "center", justifyContent: "center", backgroundColor: C.error },
  avT: { fontFamily: F.bodyBold, fontSize: 12, color: C.onError },
});
