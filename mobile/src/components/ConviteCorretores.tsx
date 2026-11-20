import { useEffect, useState } from "react";
import { Alert, Share, Text, View } from "react-native";
import * as Clipboard from "expo-clipboard";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { toast } from "@/src/toast";
import { Btn, Card, H, P, s } from "@/src/ui";

/** Link próprio da imobiliária para novos corretores/SDRs entrarem na equipe certa. */
export function ConviteCorretores() {
  const { user } = useAuth() as any;
  const [c, setC] = useState<any>(null);
  useEffect(() => { api.get("/imobiliaria/convite").then(setC).catch(() => {}); }, []);
  if (!c) return null;
  const msg = `Olá! Crie a sua conta na equipe da ${c.nome} pelo Imobi360: ${c.link}`;
  const novo = () => Alert.alert("Gerar novo link?", "O link atual deixa de funcionar.", [{ text: "Cancelar", style: "cancel" }, {
    text: "Gerar", onPress: async () => { try { setC(await api.post("/imobiliaria/convite/novo")); toast.success("Novo link gerado"); } catch (e) { toast.error(errMsg(e)); } },
  }]);
  return (
    <Card testID="convite-corretores">
      <H>Convite de corretores</H>
      <P muted>Envie este link para novos corretores e SDRs: o cadastro entra direto na {c.nome} e aparece aqui para aprovação.</P>
      <Text selectable style={[s.p, { fontSize: 12, marginVertical: 8 }]} testID="convite-link">{c.link}</Text>
      <View style={{ gap: 8 }}>
        <Btn label="Compartilhar link" onPress={() => Share.share({ message: msg })} testID="convite-compartilhar" />
        <Btn variant="ghost" label="Copiar link" onPress={async () => { await Clipboard.setStringAsync(c.link); toast.success("Link copiado"); }} testID="convite-copiar" />
        {user?.permissions?.includes("usuarios.gerenciar") && <Btn variant="ghost" label="Gerar novo link" onPress={novo} testID="convite-novo" />}
      </View>
    </Card>
  );
}
