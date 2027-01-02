import { useEffect, useRef, useState } from "react";
import { Animated, Platform, StyleSheet, Text } from "react-native";
import { Pause } from "lucide-react-native";
import { F } from "@/src/theme";

// Mesmo comportamento do web (components/LeadTimer.jsx): contagem regressiva local a partir de timer_restante_s.
const p2 = (n: number) => String(Math.floor(n)).padStart(2, "0");
export const fmtTimer = (sec: number) => `${p2(sec / 3600)}:${p2((sec % 3600) / 60)}:${p2(sec % 60)}`;
export const timerCor = (rest: number, total: number) => (rest <= 0 ? "vencido" : rest / total > 0.5 ? "verde" : rest / total > 0.2 ? "amarelo" : "vermelho");
export const COR: Record<string, string> = { verde: "#059669", amarelo: "#F59E0B", vermelho: "#DC2626", vencido: "#B91C1C" };
const ND = Platform.OS !== "web";

export function LeadTimer({ l, testID }: { l: any; testID?: string }) {
  const [rest, setRest] = useState<number | null>(l.timer_restante_s ?? null);
  const op = useRef(new Animated.Value(1)).current;
  useEffect(() => {
    setRest(l.timer_restante_s ?? null);
    if (l.timer_restante_s == null || l.timer_pausado) return undefined;
    const t0 = Date.now();
    const i = setInterval(() => setRest(Math.max(l.timer_restante_s - (Date.now() - t0) / 1000, 0)), 1000);
    return () => clearInterval(i);
  }, [l.timer_restante_s, l.timer_pausado]);
  const cor = rest == null ? null : timerCor(rest, l.timer_total_s || 1);
  useEffect(() => {
    if (cor !== "vermelho") { op.setValue(1); return undefined; }
    const a = Animated.loop(Animated.sequence([Animated.timing(op, { toValue: 0.35, duration: 550, useNativeDriver: ND }), Animated.timing(op, { toValue: 1, duration: 550, useNativeDriver: ND })]));
    a.start();
    return () => a.stop();
  }, [cor, op]);
  if (l.status === "vencido") return <Text style={[st.b, st.t, { backgroundColor: COR.vermelho }]} testID={testID}>VENCIDO</Text>;
  if (rest == null || !cor) return null;
  return (
    <Animated.View style={[st.b, { backgroundColor: COR[cor], opacity: op }]} testID={testID} accessibilityLabel={l.timer_pausado ? "Timer pausado fora do horário" : "Tempo para atender"}>
      <Text style={st.t} testID={testID ? `${testID}-value` : undefined}>{fmtTimer(rest)}{l.timer_inicia_em ? ` · inicia ${new Date(l.timer_inicia_em).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}` : ""}</Text>
      {!!l.timer_pausado && <Pause size={10} color="#FFFFFF" />}
    </Animated.View>
  );
}

const st = StyleSheet.create({
  b: { flexDirection: "row", alignItems: "center", gap: 3, alignSelf: "flex-start", borderRadius: 999, paddingHorizontal: 8, paddingVertical: 2, overflow: "hidden" },
  t: { fontFamily: F.bodyBold, fontSize: 11, color: "#FFFFFF", fontVariant: ["tabular-nums"], letterSpacing: 0.3 },
});
