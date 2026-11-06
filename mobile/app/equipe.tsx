import { useState } from "react";
import { StyleSheet, Text, View } from "react-native";
import { Copy, KeyRound, MessageCircle } from "lucide-react-native";
import { api, BASE, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { copy, openWhatsApp, useLoad } from "@/src/hooks";
import { maskPhone } from "@/src/format";
import { C, F } from "@/src/theme";
import { Btn, Empty, Loading, P, Screen, Sheet, confirm, s } from "@/src/ui";
import { toast } from "@/src/toast";

export default function Equipe() {
  const { user, meta } = useAuth();
  const [users, load] = useLoad(async () => ((await api.get("/users")) || []).filter((u: any) => u.id !== user?.id && u.role !== "ADMIN"), [user?.id]);
  const [res, setRes] = useState<any>(null);
  const reset = async (u: any) => {
    if (!(await confirm("Resetar senha", `Gerar senha provisória para ${u.name}? A senha atual deixará de funcionar.`))) return;
    try { setRes(await api.post(`/users/${u.id}/reset-senha`)); } catch (e) { toast.error(errMsg(e)); }
  };
  const msg = res && `Olá, ${res.name.split(" ")[0]}! Sua senha da Central de Vendas LUH IMÓVEIS foi redefinida.\nLogin: ${res.email}\nSenha provisória: ${res.temp_password}\nAo entrar, crie sua nova senha. Acesse: ${BASE}/login`;
  return (
    <Screen back title="Minha equipe" sub="Gere uma senha provisória e envie pelo WhatsApp do corretor." onRefresh={load} testID="equipe-page">
      {!users ? <Loading /> : users.length === 0 ? <Empty>Nenhum usuário na sua equipe.</Empty> : users.map((u: any) => (
        <View key={u.id} style={st.row} testID={`equipe-row-${u.email}`}>
          <View style={s.flex}><Text style={st.n}>{u.name}</Text><Text style={st.m}>{meta?.role_label?.[u.role]} · {u.email} · {maskPhone(u.phone)}</Text></View>
          <Btn small variant="outline" label="Resetar" icon={<KeyRound size={14} color={C.onSurface} />} onPress={() => reset(u)} disabled={!u.active} testID={`equipe-reset-${u.email}`} />
        </View>
      ))}
      <Sheet visible={!!res} onClose={() => setRes(null)} title={`Senha provisória de ${res?.name || ""}`} testID="equipe-reset-dialog">
        <View style={st.pwBox}>
          <Text style={st.pw} testID="equipe-temp-password" selectable>{res?.temp_password}</Text>
          <Btn small variant="outline" label="Copiar" icon={<Copy size={14} color={C.onSurface} />} onPress={() => copy(res.temp_password, "Copiada")} testID="equipe-copy-btn" />
        </View>
        <Btn variant="whatsapp" label="Enviar pelo WhatsApp" icon={<MessageCircle size={18} color="#FFFFFF" />} onPress={() => openWhatsApp(res?.phone, msg)} testID="equipe-whatsapp-btn" />
        <P muted>No primeiro login com esta senha, a troca é obrigatória.</P>
      </Sheet>
    </Screen>
  );
}

const st = StyleSheet.create({
  row: { flexDirection: "row", alignItems: "center", gap: 10, backgroundColor: C.surfaceSecondary, borderRadius: 16, borderWidth: 1, borderColor: C.border, padding: 14 },
  n: { fontFamily: F.bodyBold, fontSize: 15, color: C.onSurface },
  m: { fontFamily: F.body, fontSize: 12, color: C.muted },
  pwBox: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", backgroundColor: C.surfaceTertiary, borderRadius: 14, padding: 14, gap: 10 },
  pw: { fontFamily: "monospace", fontSize: 20, fontWeight: "700", color: C.onSurface, flexShrink: 1 },
});
