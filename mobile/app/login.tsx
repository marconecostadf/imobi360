import { useState } from "react";
import { Pressable, Text } from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import { AuthShell } from "@/src/components/AuthShell";
import { Btn, Input, s } from "@/src/ui";
import { useAuth } from "@/src/auth";
import { errMsg } from "@/src/api";
import { C, F } from "@/src/theme";

export default function Login() {
  const { login } = useAuth();
  const router = useRouter();
  const params = useLocalSearchParams<{ email?: string }>();
  const [email, setEmail] = useState(params.email || "");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const submit = async () => {
    setLoading(true); setError("");
    try { await login(email, password); } catch (e) { setError(errMsg(e)); } finally { setLoading(false); }
  };
  return (
    <AuthShell title="Acesso ao sistema" sub="Entre com seu e-mail e senha." testID="login-screen">
      <Input label="E-mail" value={email} onChange={setEmail} testID="login-email-input" keyboardType="email-address" autoCapitalize="none" autoComplete="email" />
      <Input label="Senha" value={password} onChange={setPassword} testID="login-password-input" secureTextEntry autoComplete="password" onSubmitEditing={submit} />
      {!!error && <Text style={[s.p, { color: C.error }]} testID="login-error">{error}</Text>}
      <Btn label={loading ? "Entrando…" : "Entrar"} onPress={submit} loading={loading} disabled={!email || !password} testID="login-submit-button" />
      <Pressable onPress={() => router.push("/esqueci-senha")} testID="login-forgot-link" style={{ minHeight: 44, justifyContent: "center" }}>
        <Text style={{ textAlign: "center", color: C.brandPrimary, fontFamily: F.bodyBold }}>Esqueci a senha</Text>
      </Pressable>
      <Pressable onPress={() => router.push("/criar-conta")} testID="login-signup-link" style={{ minHeight: 44, justifyContent: "center" }}>
        <Text style={{ textAlign: "center", color: C.muted, fontFamily: F.body }}>Novo por aqui? <Text style={{ color: C.brandPrimary, fontFamily: F.bodyBold }}>Criar sua conta</Text></Text>
      </Pressable>
    </AuthShell>
  );
}
