import { useEffect, useState } from "react";
import { Text, View } from "react-native";
import { Hourglass, MessageCircle } from "lucide-react-native";
import { AuthShell } from "@/src/components/AuthShell";
import { api } from "@/src/api";
import { useAuth } from "@/src/auth";
import { openWhatsApp } from "@/src/hooks";
import { Banner, Btn, s } from "@/src/ui";
import { C } from "@/src/theme";

// Cadastro em análise: só esta tela (Verificar novamente, contato do gerente e Sair).
export default function EmAnalise() {
  const { user, refresh, logout } = useAuth();
  const [busy, setBusy] = useState(false);
  const [g, setG] = useState<any>(null);
  useEffect(() => { api.get("/me/cadastro-opcoes").then((r: any) => setG(r.gerente)).catch(() => {}); }, []);
  if (!user) return null;
  return (
    <AuthShell title="Cadastro em análise" sub={`Olá, ${String(user.name || "").split(" ")[0]}! Recebemos seus dados.`} testID="cadastro-em-analise">
      <Banner>
        <View style={s.row}>
          <Hourglass size={22} color={C.warning} />
          <Text style={[s.p, s.flex]}>Seu cadastro está com o seu gerente (e o gerente master). Você será avisado no app, por push e por e-mail assim que ele for aprovado, devolvido ou recusado.</Text>
        </View>
      </Banner>
      {g && <Text style={s.p} testID="analise-gerente">Seu gerente: <Text style={s.bold}>{g.name}</Text>{g.email ? ` · ${g.email}` : ""}</Text>}
      {!!g?.phone && <Btn variant="outline" label={`WhatsApp do gerente ${g.phone}`} icon={<MessageCircle size={16} color={C.onSurface} />} onPress={() => openWhatsApp(g.phone, "Olá! Enviei meu cadastro no app Central de Vendas.")} testID="analise-gerente-whatsapp" />}
      <Btn variant="outline" label="Verificar novamente" loading={busy} onPress={async () => { setBusy(true); await refresh(); setBusy(false); }} testID="analise-refresh-btn" />
      <Btn variant="ghost" label="Sair" onPress={logout} testID="analise-logout-btn" />
    </AuthShell>
  );
}
