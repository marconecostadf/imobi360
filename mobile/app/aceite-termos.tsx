import { useState } from "react";
import { Linking, Platform, Text, View } from "react-native";
import { AuthShell } from "@/src/components/AuthShell";
import { api, BASE } from "@/src/api";
import { useAuth } from "@/src/auth";
import { Btn, s } from "@/src/ui";
import { toast } from "@/src/toast";

const abrir = (u: string) => (Platform.OS === "web" ? window.open(u, "_blank") : Linking.openURL(u));

// Aceite obrigatório dos Termos de Uso e da Política de Privacidade (versão vigente).
export default function AceiteTermos() {
  const { user, refresh, logout } = useAuth();
  const [busy, setBusy] = useState(false);
  if (!user) return null;
  const novo = !!user.termos_aceitos_em;
  const aceitar = async () => {
    setBusy(true);
    try { await api.post("/termos/aceitar", {}); toast.success("Aceite registrado"); await refresh(); } catch { toast.error("Não foi possível registrar o aceite"); } finally { setBusy(false); }
  };
  return (
    <AuthShell title={novo ? "Termos atualizados" : "Termos de Uso e Privacidade"} sub={`Olá, ${String(user.name || "").split(" ")[0]}! ${novo ? "Os documentos foram atualizados." : "Antes de continuar, leia os documentos."}`} testID="aceite-termos">
      <Text style={s.p}>Para usar o sistema, leia e aceite os Termos de Uso e a Política de Privacidade (LGPD).</Text>
      <View style={[s.row, { flexWrap: "wrap" }]}>
        <Btn small variant="outline" label="Termos de Uso" onPress={() => abrir(`${BASE}/termos`)} testID="aceite-link-termos" />
        <Btn small variant="outline" label="Política de Privacidade" onPress={() => abrir(`${BASE}/privacidade`)} testID="aceite-link-privacidade" />
      </View>
      <Btn label="Li e aceito" loading={busy} onPress={aceitar} testID="aceite-termos-btn" />
      <Btn variant="ghost" label="Sair" onPress={logout} testID="aceite-logout-btn" />
    </AuthShell>
  );
}
