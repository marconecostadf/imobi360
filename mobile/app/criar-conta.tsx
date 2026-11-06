import { useState } from "react";
import { Pressable, Text, View } from "react-native";
import { useRouter } from "expo-router";
import { CheckCircle2 } from "lucide-react-native";
import { AuthShell } from "@/src/components/AuthShell";
import { Banner, Btn, DateInput, Input, s, todayISO } from "@/src/ui";
import { api, errMsg } from "@/src/api";
import { maskCPF, maskPhone } from "@/src/format";
import { C, F } from "@/src/theme";

export default function CriarConta() {
  const router = useRouter();
  const [f, setF] = useState({ name: "", cpf: "", phone: "", email: "", birth_date: "", creci: "", password: "", confirm: "" });
  const [done, setDone] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const set = (k: string) => (v: string) => setF((x) => ({ ...x, [k]: v }));
  const submit = async () => {
    setError("");
    if (f.password !== f.confirm) return setError("As senhas não conferem.");
    setLoading(true);
    try { const d = await api.post("/auth/signup", { ...f, email: f.email.trim() }); setDone(d.message); } catch (e) { setError(errMsg(e)); }
    setLoading(false);
  };
  if (done) return (
    <AuthShell title="Pedido enviado" sub="Seu cadastro foi enviado para aprovação do gerente master." testID="signup-done">
      <Banner tone="success"><View style={s.row}><CheckCircle2 size={18} color={C.success} /><Text style={[s.p, s.flex]} testID="signup-done-message">{done}</Text></View></Banner>
      <Btn label="Voltar ao login" onPress={() => router.replace("/login")} testID="signup-go-login" />
    </AuthShell>
  );
  return (
    <AuthShell title="Criar sua conta" sub="Preencha seus dados. O acesso é liberado após aprovação do gerente master.">
      <Input label="Nome completo" value={f.name} onChange={set("name")} testID="signup-name-input" />
      <View style={s.grid2}>
        <Input style={s.half} label="CPF" value={f.cpf} onChange={set("cpf")} mask={maskCPF} keyboardType="number-pad" testID="signup-cpf-input" />
        <DateInput style={s.half} label="Nascimento" value={f.birth_date} onChange={set("birth_date")} max={todayISO()} testID="signup-birth-input" />
      </View>
      <View style={s.grid2}>
        <Input style={s.half} label="WhatsApp" value={f.phone} onChange={set("phone")} mask={maskPhone} keyboardType="phone-pad" testID="signup-phone-input" />
        <Input style={s.half} label="CRECI (opcional)" value={f.creci} onChange={set("creci")} testID="signup-creci-input" />
      </View>
      <Input label="E-mail" value={f.email} onChange={set("email")} keyboardType="email-address" autoCapitalize="none" testID="signup-email-input" />
      <Input label="Senha" value={f.password} onChange={set("password")} password testID="signup-password-input" />
      <Input label="Confirmar senha" value={f.confirm} onChange={set("confirm")} password testID="signup-confirm-input" />
      <Text style={[s.p, s.muted]}>Mínimo de 8 caracteres, com letras e números.</Text>
      {!!error && <Text style={[s.p, { color: C.error }]} testID="signup-error">{error}</Text>}
      <Btn label={loading ? "Enviando…" : "Enviar pedido de acesso"} onPress={submit} loading={loading} disabled={!f.name || !f.cpf || !f.email || !f.password || !f.birth_date || !f.phone} testID="signup-submit-btn" />
      <Pressable onPress={() => router.back()} testID="signup-back-link" style={{ minHeight: 44, justifyContent: "center" }}><Text style={{ textAlign: "center", color: C.brandPrimary, fontFamily: F.bodyBold }}>Já tenho conta</Text></Pressable>
    </AuthShell>
  );
}
