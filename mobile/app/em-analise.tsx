import { useState } from "react";
import { Text, View } from "react-native";
import { Hourglass } from "lucide-react-native";
import { AuthShell } from "@/src/components/AuthShell";
import { useAuth } from "@/src/auth";
import { Banner, Btn, s } from "@/src/ui";
import { C } from "@/src/theme";

// Enquanto a conta não é aprovada, só esta tela fica disponível.
export default function EmAnalise() {
  const { user, refresh, logout } = useAuth();
  const [busy, setBusy] = useState(false);
  if (!user) return null;
  return (
    <AuthShell title="Cadastro em análise" sub={`Olá, ${String(user.name || "").split(" ")[0]}! Recebemos seus dados.`} testID="cadastro-em-analise">
      <Banner>
        <View style={s.row}>
          <Hourglass size={22} color={C.warning} />
          <Text style={[s.p, s.flex]}>Seu pedido está com o gerente master. Você será avisado no app, por push e por e-mail assim que ele for aprovado ou recusado.</Text>
        </View>
      </Banner>
      <Btn variant="outline" label="Verificar novamente" loading={busy} onPress={async () => { setBusy(true); await refresh(); setBusy(false); }} testID="analise-refresh-btn" />
      <Btn variant="ghost" label="Sair" onPress={logout} testID="analise-logout-btn" />
    </AuthShell>
  );
}
