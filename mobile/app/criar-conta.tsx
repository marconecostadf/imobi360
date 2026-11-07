import { useState } from "react";
import { Pressable, Text, View } from "react-native";
import { useRouter } from "expo-router";
import { CheckCircle2 } from "lucide-react-native";
import { AuthShell } from "@/src/components/AuthShell";
import { Banner, Btn, Input, s } from "@/src/ui";
import { api, errMsg } from "@/src/api";
import { C, F } from "@/src/theme";

// Autocadastro: só nome, e-mail e senha. O restante é completado no primeiro acesso.
export default function CriarConta() {
  const router = useRouter();
  const [f, setF] = useState({ name: "", email: "", password: "", confirm: "" });
  const [done, setDone] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const set = (k: string) => (v: string) => setF((x) => ({ ...x, [k]: v }));
  const submit = async () => {
    setError("");
    if (f.password !== f.confirm) return setError("As senhas não conferem.");
    setLoading(true);
    try { const d = await api.post("/auth/signup", { name: f.name, email: f.email.trim(), password: f.password }); setDone(d.message); } catch (e) { setError(errMsg(e)); }
    setLoading(false);
  };
  if (done) return (
    <AuthShell title="Pedido enviado" sub="Sua conta foi criada." testID="signup-done">
      <Banner tone="success"><View style={s.row}><CheckCircle2 size={18} color={C.success} /><Text style={[s.p, s.flex]} testID="signup-done-message">{done}</Text></View></Banner>
      <Btn label="Entrar e completar cadastro" onPress={() => router.replace({ pathname: "/login", params: { email: f.email.trim() } })} testID="signup-go-login" />
    </AuthShell>
  );
  return (
    <AuthShell title="Criar sua conta" sub="Informe nome, e-mail e senha. No primeiro acesso você completa o cadastro.">
      <Input label="Nome completo" value={f.name} onChange={set("name")} testID="signup-name-input" />
      <Input label="E-mail" value={f.email} onChange={set("email")} keyboardType="email-address" autoCapitalize="none" testID="signup-email-input" />
      <Input label="Senha" value={f.password} onChange={set("password")} password testID="signup-password-input" />
      <Input label="Confirmar senha" value={f.confirm} onChange={set("confirm")} password testID="signup-confirm-input" />
      <Text style={[s.p, s.muted]}>Mínimo de 8 caracteres, com letras e números.</Text>
      {!!error && <Text style={[s.p, { color: C.error }]} testID="signup-error">{error}</Text>}
      <Btn label={loading ? "Enviando…" : "Criar conta"} onPress={submit} loading={loading} disabled={!f.name || !f.email || !f.password} testID="signup-submit-btn" />
      <Pressable onPress={() => router.back()} testID="signup-back-link" style={{ minHeight: 44, justifyContent: "center" }}><Text style={{ textAlign: "center", color: C.brandPrimary, fontFamily: F.bodyBold }}>Já tenho conta</Text></Pressable>
    </AuthShell>
  );
}
