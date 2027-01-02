import { useEffect, useRef, useState } from "react";
import { StyleSheet, Text, View } from "react-native";
import { COR, timerCor } from "@/src/components/LeadTimer";
import { F } from "@/src/theme";

/** Segundos que faltam para aceitar o lead da roleta (restante_s vem do servidor). onFim: chamado uma vez, ao zerar. Igual ao web (components/OfertaTimer.jsx). */
export function useRestante(oferta: any, onFim?: () => void) {
  const [rest, setRest] = useState<number>(oferta.restante_s);
  const fim = useRef(onFim);
  fim.current = onFim;
  useEffect(() => {
    const t0 = Date.now();
    const calc = () => Math.max(oferta.restante_s - (Date.now() - t0) / 1000, 0);
    setRest(calc());
    if (oferta.restante_s <= 0) return undefined;
    const i = setInterval(() => { const r = calc(); setRest(r); if (r <= 0) { clearInterval(i); fim.current?.(); } }, 1000);
    return () => clearInterval(i);
  }, [oferta]);
  return rest;
}

export function OfertaTimer({ rest, total, testID }: { rest: number; total: number; testID?: string }) {
  const s = Math.ceil(rest);
  return (
    <View style={[st.b, { backgroundColor: COR[timerCor(rest, total || 1)] }]} testID={testID} accessibilityRole="timer">
      {rest <= 0 ? <Text style={st.fim}>TEMPO ESGOTADO</Text> : <>
        <Text style={st.t}>{String(Math.floor(s / 60)).padStart(2, "0")}:{String(s % 60).padStart(2, "0")}</Text>
        <Text style={st.l}>PARA ACEITAR</Text></>}
    </View>
  );
}

const st = StyleSheet.create({
  b: { width: 92, minHeight: 48, borderRadius: 12, alignItems: "center", justifyContent: "center", paddingHorizontal: 6, paddingVertical: 4 },
  t: { fontFamily: F.bodyBold, fontSize: 24, lineHeight: 28, color: "#FFFFFF", fontVariant: ["tabular-nums"] },
  l: { fontFamily: F.bodyBold, fontSize: 9, color: "#FFFFFF" },
  fim: { fontFamily: F.bodyBold, fontSize: 11, color: "#FFFFFF", textAlign: "center" },
});
