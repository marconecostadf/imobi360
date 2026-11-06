import { useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import { Copy } from "lucide-react-native";
import { AuthShell } from "@/src/components/AuthShell";
import { Btn, DateInput, Input, s, todayISO } from "@/src/ui";
import { api, errMsg } from "@/src/api";
import { copy } from "@/src/hooks";
import { C, F } from "@/src/theme";

export default function EsqueciSenha() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [birth, setBirth] = useState("");
  const [res, setRes] = useState<any>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const submit = async () => {
    setError(""); setLoading(true);
    try { setRes(await api.post("/auth/forgot", { email: email.trim(), birth_date: birth })); } catch (e) { setError(errMsg(e)); }
    setLoading(false);
  };
  if (res) return (
    <AuthShell title="Senha provisória" sub="Use esta senha para entrar. Você criará uma nova senha em seguida." testID="forgot-result">
      <View style={st.box}>
        <Text style={st.pw} testID="forgot-temp-password" selectable>{res.temp_password}</Text>
        <Btn small variant="outline" label="Copiar" icon={<Copy size={16} color={C.onSurface} />} onPress={() => copy(res.temp_password, "Senha copiada")} testID="forgot-copy-btn" />
      </View>
      <Text style={[s.p, s.muted]} testID="forgot-email-status">{res.email_sent ? "Também enviamos a senha provisória para o seu e-mail." : "Não foi possível enviar o e-mail agora; use a senha acima."}</Text>
      <Btn label="Ir para o login" onPress={() => router.replace({ pathname: "/login", params: { email } })} testID="forgot-go-login" />
    </AuthShell>
  );
  return (
    <AuthShell title="Esqueci a senha" sub="Confirme seu e-mail e data de nascimento para gerar uma senha provisória.">
      <Input label="E-mail" value={email} onChange={setEmail} testID="forgot-email-input" keyboardType="email-address" autoCapitalize="none" />
      <DateInput label="Data de nascimento" value={birth} onChange={setBirth} max={todayISO()} testID="forgot-birth-input" />
      {!!error && <Text style={[s.p, { color: C.error }]} testID="forgot-error">{error}</Text>}
      <Btn label={loading ? "Verificando…" : "Gerar senha provisória"} onPress={submit} loading={loading} disabled={!email || !birth} testID="forgot-submit-btn" />
      <Pressable onPress={() => router.back()} testID="forgot-back-link" style={st.link}><Text style={st.linkTxt}>Voltar ao login</Text></Pressable>
    </AuthShell>
  );
}

const st = StyleSheet.create({
  box: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", backgroundColor: C.surfaceTertiary, borderRadius: 16, padding: 16, gap: 12 },
  pw: { fontFamily: "monospace", fontSize: 24, fontWeight: "700", letterSpacing: 2, color: C.onSurface, flexShrink: 1 },
  link: { minHeight: 44, justifyContent: "center" },
  linkTxt: { textAlign: "center", color: C.brandPrimary, fontFamily: F.bodyBold },
});
