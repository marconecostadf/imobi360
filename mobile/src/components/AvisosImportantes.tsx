import { useCallback, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import { AlertTriangle, ChevronRight, Info } from "lucide-react-native";
import { api } from "@/src/api";
import { mapLink } from "@/src/format";
import { APP_VERSAO, PLATAFORMA } from "@/src/versao";
import { C, F } from "@/src/theme";

/** Card "Avisos importantes" da dashboard: pendências que exigem ação; somem quando resolvidas (GET /avisos-importantes). */
export function AvisosImportantes() {
  const router = useRouter();
  const [items, setItems] = useState<any[]>([]);
  useFocusEffect(useCallback(() => { api.get("/avisos-importantes", { versao: APP_VERSAO, plataforma: PLATAFORMA === "web" ? "web" : "android" }).then(setItems).catch(() => {}); }, []));
  if (!items.length) return null;
  return (
    <View style={st.card} testID="avisos-importantes">
      <Text style={st.h}>Avisos importantes</Text>
      {items.map((a) => {
        const crit = a.nivel === "critico";
        const to = a.link === "/perfil#notificacoes" ? "/perfil" : mapLink(a.link);
        return (
          <Pressable key={a.id} onPress={() => to && router.push(to as any)} style={({ pressed }) => [st.row, crit && st.crit, pressed && { opacity: 0.8 }]} testID={`aviso-imp-${a.id}`}>
            {crit ? <AlertTriangle size={18} color="#B91C1C" /> : <Info size={18} color={C.brandPrimary} />}
            <View style={{ flex: 1 }}>
              <Text style={st.t}>{a.titulo}</Text>
              {!!a.texto && <Text style={st.m}>{a.texto}</Text>}
            </View>
            <ChevronRight size={18} color={C.muted} />
          </Pressable>
        );
      })}
    </View>
  );
}

const st = StyleSheet.create({
  card: { gap: 8, backgroundColor: C.surfaceSecondary, borderRadius: 20, borderWidth: 1, borderColor: C.border, padding: 14 },
  h: { fontFamily: F.displaySemi, fontSize: 17, color: C.onSurface },
  row: { flexDirection: "row", alignItems: "center", gap: 10, minHeight: 52, borderRadius: 14, padding: 10, backgroundColor: C.surface },
  crit: { backgroundColor: "#FEF2F2" },
  t: { fontFamily: F.bodyBold, fontSize: 14, color: C.onSurface },
  m: { fontFamily: F.body, fontSize: 12, color: C.muted },
});
