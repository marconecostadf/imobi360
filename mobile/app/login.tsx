import { useEffect, useState } from "react";
import { Linking, Pressable, StyleSheet, Text, View } from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import { Check, Fingerprint } from "lucide-react-native";
import { AuthShell } from "@/src/components/AuthShell";
import { Btn, Input, P, Sheet, s } from "@/src/ui";
import { BioError, useAuth } from "@/src/auth";
import { BASE, errMsg, takeSessaoMsg } from "@/src/api";
import { fmtDateTime } from "@/src/format";
import { bioInfo, bioSupported, BioInfo } from "@/src/bio";
import { C, F } from "@/src/theme";

// Falhas da biometria nesta abertura do app; depois de 3, só e-mail e senha.
let bioFails = 0;

export default function Login() {
  const { login, loginBio } = useAuth();
  const router = useRouter();
  const params = useLocalSearchParams<{ email?: string }>();
  const [email, setEmail] = useState(params.email || "");
  const [password, setPassword] = useState("");
  const [manter, setManter] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(() => takeSessaoMsg());
  const [outra, setOutra] = useState<any>(null);
  const ativa = (e: any, via: string) => { if (e?.status === 409 && e.detail?.code === "sessao_ativa") { setOutra({ ...e.detail, via }); return true; } return false; };
  const [bio, setBio] = useState<BioInfo | null>(null);
  const [fails, setFails] = useState(bioFails);
  const [bioBusy, setBioBusy] = useState(false);
  useEffect(() => { (async () => { if (await bioSupported()) setBio(await bioInfo()); })(); }, []);
  const submit = async (forcar = false) => {
    setLoading(true); setError("");
    try { await login(email, password, manter, forcar); bioFails = 0; setOutra(null); } catch (e) { if (!ativa(e, "senha")) setError(errMsg(e)); } finally { setLoading(false); }
  };
  const entrarBio = async (forcar = false) => {
    setError(""); setBioBusy(true);
    try { await loginBio(forcar); bioFails = 0; setOutra(null); } catch (e: any) {
      if (ativa(e, "bio")) return;
      const n = ++bioFails;
      setFails(n);
      if (e instanceof BioError && e.kind === "server") setBio(await bioInfo());
      setError(n >= 3 ? "Biometria não confirmada 3 vezes. Entre com e-mail e senha." : e?.message || "Biometria não confirmada. Tente de novo.");
    } finally { setBioBusy(false); }
  };
  const bioOk = !!bio && fails < 3;
  return (
    <AuthShell title="Acesso ao sistema" sub="Entre com seu e-mail e senha." testID="login-screen">
      {bioOk && (
        <View style={{ gap: 10 }}>
          <Btn label={`Entrar com biometria${bio?.name ? ` · ${bio.name.split(" ")[0]}` : ""}`} onPress={() => entrarBio()} loading={bioBusy}
            icon={<Fingerprint size={20} color={C.onBrandPrimary} />} testID="login-bio-btn" />
          <Text style={st.or}>ou use e-mail e senha</Text>
        </View>
      )}
      <Input label="E-mail" value={email} onChange={setEmail} onFocus={() => setEmail("")} testID="login-email-input" keyboardType="email-address" autoCapitalize="none" autoComplete="email" />
      <Input label="Senha" value={password} onChange={setPassword} onFocus={() => setPassword("")} testID="login-password-input" password autoComplete="password" onSubmitEditing={() => submit()} />
      <Pressable onPress={() => setManter((v) => !v)} style={st.check} testID="login-manter-checkbox" accessibilityRole="checkbox" accessibilityState={{ checked: manter }}>
        <View style={[st.box, manter && st.boxOn]}>{manter && <Check size={16} color={C.onBrandPrimary} strokeWidth={3} />}</View>
        <Text style={st.checkTxt}>Manter conectado neste aparelho</Text>
      </Pressable>
      {!!error && <Text style={[s.p, { color: C.error }]} testID="login-error">{error}</Text>}
      <Sheet visible={!!outra} onClose={() => setOutra(null)} title="Você já está conectado em outro aparelho" testID="sessao-ativa-sheet">
        <P testID="sessao-ativa-texto">Você já está conectado em outro aparelho ({outra?.aparelho}, último acesso {fmtDateTime(outra?.ultimo_acesso)}). Deseja entrar aqui e desconectar o outro?</P>
        <Btn label="Entrar aqui" onPress={() => (outra?.via === "bio" ? entrarBio(true) : submit(true))} testID="sessao-ativa-entrar" />
        <Btn variant="ghost" label="Cancelar" onPress={() => setOutra(null)} testID="sessao-ativa-cancelar" />
      </Sheet>
      <Btn label={loading ? "Entrando…" : "Entrar"} onPress={() => submit()} loading={loading} disabled={!email || !password} testID="login-submit-button" />
      <Pressable onPress={() => router.push("/esqueci-senha")} testID="login-forgot-link" style={{ minHeight: 44, justifyContent: "center" }}>
        <Text style={{ textAlign: "center", color: C.brandPrimary, fontFamily: F.bodyBold }}>Esqueci a senha</Text>
      </Pressable>
      <Pressable onPress={() => router.push("/criar-conta")} testID="login-signup-link" style={{ minHeight: 44, justifyContent: "center" }}>
        <Text style={{ textAlign: "center", color: C.muted, fontFamily: F.body }}>Novo por aqui? <Text style={{ color: C.brandPrimary, fontFamily: F.bodyBold }}>Criar sua conta</Text></Text>
      </Pressable>
      <Pressable onPress={() => router.push("/cadastro-imobiliaria")} testID="login-cad-imob-link" style={{ minHeight: 44, justifyContent: "center" }}>
        <Text style={{ textAlign: "center", color: C.brandPrimary, fontFamily: F.bodyBold }}>Cadastrar minha imobiliária</Text>
      </Pressable>
      <Pressable onPress={() => Linking.openURL(`${BASE}/imobi360`)} testID="login-conheca-link" style={{ minHeight: 44, justifyContent: "center" }}>
        <Text style={{ textAlign: "center", color: C.muted, fontFamily: F.body, fontSize: 13 }}>Conheça o Imobi360</Text>
      </Pressable>
    </AuthShell>
  );
}

const st = StyleSheet.create({
  or: { textAlign: "center", fontFamily: F.body, fontSize: 12, color: C.muted },
  check: { flexDirection: "row", alignItems: "center", gap: 10, minHeight: 44 },
  box: { width: 24, height: 24, borderRadius: 7, borderWidth: 1.5, borderColor: C.borderStrong, alignItems: "center", justifyContent: "center", backgroundColor: C.surfaceSecondary },
  boxOn: { backgroundColor: C.brandPrimary, borderColor: C.brandPrimary },
  checkTxt: { fontFamily: F.bodyMed, fontSize: 14, color: C.onSurface },
});
