import { useEffect, useState } from "react";
import { ActivityIndicator, Alert, Linking, Platform, Pressable, StyleSheet, Text, View } from "react-native";
import { BellRing, CheckCircle2, ChevronRight, AlertTriangle } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { hasPushToken, PushError, registerPush } from "@/src/push";
import { C, F } from "@/src/theme";

type St = { kind: "idle" | "busy" | "ok" | "erro"; msg?: string };

// Alert nativo no celular (sempre visível no iOS); no navegador o Alert do RN não faz nada, então usa window.alert.
function avisar(titulo: string, msg: string, ajustes = false) {
  if (Platform.OS === "web") { window.alert(`${titulo}\n\n${msg}`); return; }
  Alert.alert(titulo, msg, ajustes ? [{ text: "Agora não", style: "cancel" }, { text: "Abrir Ajustes", onPress: () => Linking.openSettings() }] : [{ text: "OK" }]);
}

/** Item "Ativar avisos no celular": mostra progresso, confirma na tela e explica qualquer falha (pt-BR). */
export function PushItem() {
  const [st, setSt] = useState<St>({ kind: "idle" });
  useEffect(() => { hasPushToken().then((t) => t && setSt({ kind: "ok", msg: "Avisos ativos neste aparelho." })).catch(() => {}); }, []);
  const ativar = async () => {
    if (st.kind === "busy") return;
    setSt({ kind: "busy", msg: "Iniciando…" });
    try {
      await registerPush(true, (m) => setSt({ kind: "busy", msg: m }));
    } catch (e: any) {
      const msg = e instanceof PushError ? e.message : `Não foi possível ativar os avisos: ${errMsg(e)}`;
      setSt({ kind: "erro", msg });
      avisar("Avisos não ativados", msg, !!e?.settings);
      return;
    }
    setSt({ kind: "busy", msg: "Enviando aviso de teste…" });
    try {
      await api.post("/push/test");
      const msg = "Avisos ativados neste aparelho. Enviamos um aviso de teste — ele deve chegar em alguns segundos.";
      setSt({ kind: "ok", msg });
      avisar("Avisos ativados", msg);
    } catch (e) {
      const msg = `Aparelho registrado, mas o aviso de teste falhou: ${errMsg(e)}`;
      setSt({ kind: "erro", msg });
      avisar("Aviso de teste falhou", msg);
    }
  };
  const busy = st.kind === "busy";
  return (
    <Pressable onPress={ativar} disabled={busy} testID="push-toggle-btn" accessibilityState={{ busy }} style={({ pressed }) => [s.item, pressed && s.pressed]}>
      <View style={s.ic}><BellRing size={19} color={C.brandPrimary} /></View>
      <View style={s.flex}>
        <Text style={s.lbl}>{st.kind === "ok" ? "Avisos no celular" : "Ativar avisos no celular"}</Text>
        {!!st.msg && (
          <View style={s.row}>
            {st.kind === "ok" && <CheckCircle2 size={13} color={C.success} />}
            {st.kind === "erro" && <AlertTriangle size={13} color={C.error} />}
            <Text style={[s.msg, st.kind === "ok" && { color: C.success }, st.kind === "erro" && { color: C.error }]} testID={`push-status-${st.kind}`}>{st.msg}</Text>
          </View>
        )}
      </View>
      {busy ? <ActivityIndicator color={C.brandPrimary} testID="push-busy" /> : <ChevronRight size={18} color={C.muted} />}
    </Pressable>
  );
}

const s = StyleSheet.create({
  item: { flexDirection: "row", alignItems: "center", gap: 12, minHeight: 56, paddingHorizontal: 14, paddingVertical: 10, borderBottomWidth: 1, borderBottomColor: C.divider },
  pressed: { backgroundColor: C.surfaceTertiary },
  ic: { width: 36, height: 36, borderRadius: 10, backgroundColor: C.brandTertiary, alignItems: "center", justifyContent: "center" },
  flex: { flex: 1, gap: 2 },
  lbl: { fontFamily: F.bodyMed, fontSize: 15, color: C.onSurface },
  row: { flexDirection: "row", alignItems: "flex-start", gap: 5 },
  msg: { flex: 1, fontFamily: F.body, fontSize: 12, lineHeight: 16, color: C.muted },
});
