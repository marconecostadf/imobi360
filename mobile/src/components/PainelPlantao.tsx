import { useEffect, useState } from "react";
import { StyleSheet, Text, View } from "react-native";
import { api } from "@/src/api";
import { fmtDate } from "@/src/format";
import { C, F } from "@/src/theme";
import { DateInput, Empty, Loading, s } from "@/src/ui";

/** "Por plantão": leads e visitas por local, data e corretor (GET /leads-plantao-painel). */
export function PainelPlantao({ tick }: { tick: number }) {
  const [rows, setRows] = useState<any[] | null>(null);
  const [f, setF] = useState({ de: "", ate: "" });
  useEffect(() => { api.get("/leads-plantao-painel", { de: f.de || undefined, ate: f.ate || undefined }).then(setRows).catch(() => setRows([])); }, [f, tick]);
  return (
    <View style={{ gap: 12 }} testID="painel-plantao">
      <View style={s.grid2}>
        <DateInput style={s.half} label="De" value={f.de} onChange={(v) => setF({ ...f, de: v })} testID="painel-plantao-de" />
        <DateInput style={s.half} label="Até" value={f.ate} onChange={(v) => setF({ ...f, ate: v })} testID="painel-plantao-ate" />
      </View>
      {!rows ? <Loading /> : !rows.length ? <Empty>Nenhum lead de plantão no período.</Empty> : rows.map((r, i) => (
        <View key={i} style={st.card} testID={`painel-plantao-row-${i}`}>
          <View style={s.between}><Text style={st.local} numberOfLines={2}>{r.local}</Text><Text style={st.small}>{fmtDate(r.data)}</Text></View>
          <Text style={st.small}>{r.corretor || "—"}</Text>
          <View style={st.nums}>
            {[["Leads", r.leads, "leads"], ["Visitaram", r.visitou, "visitou"], ["Visitas agendadas", r.agendadas, "agendadas"]].map(([l, v, k]) => (
              <View key={k} style={st.cell}><Text style={st.v} testID={`painel-plantao-${k}-${i}`}>{v}</Text><Text style={st.l}>{l}</Text></View>
            ))}
          </View>
        </View>
      ))}
    </View>
  );
}

const st = StyleSheet.create({
  card: { gap: 6, backgroundColor: C.surfaceSecondary, borderWidth: 1, borderColor: C.border, borderRadius: 16, padding: 14 },
  local: { flex: 1, fontFamily: F.bodyBold, fontSize: 15, color: C.brandPrimary },
  small: { fontFamily: F.body, fontSize: 12, color: C.muted },
  nums: { flexDirection: "row", gap: 8 },
  cell: { flex: 1, backgroundColor: C.surfaceTertiary, borderRadius: 12, padding: 10 },
  v: { fontFamily: F.display, fontSize: 20, color: C.onSurface },
  l: { fontFamily: F.body, fontSize: 10.5, color: C.muted },
});
