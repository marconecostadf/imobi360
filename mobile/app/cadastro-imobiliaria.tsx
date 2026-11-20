import { useState } from "react";
import { Pressable, Text, View } from "react-native";
import { useRouter } from "expo-router";
import { CheckCircle2 } from "lucide-react-native";
import { AuthShell } from "@/src/components/AuthShell";
import { PhoneInput } from "@/src/components/PhoneInput";
import { Banner, Btn, Input, s } from "@/src/ui";
import { api, errMsg } from "@/src/api";
import { C, F } from "@/src/theme";

const CAMPOS: [string, string][] = [["nome", "Nome da imobiliária *"], ["cnpj", "CNPJ"], ["email", "E-mail da imobiliária *"], ["cidade", "Cidade"], ["uf", "UF"], ["resp_nome", "Seu nome (responsável) *"], ["resp_email", "Seu e-mail (será o seu login) *"]];

// Cadastro público da imobiliária (espelho de frontend/src/pages/CadastroImobiliaria.jsx)
export default function CadastroImobiliaria() {
  const router = useRouter();
  const [f, setF] = useState<any>({ nome: "", cnpj: "", email: "", telefone: "", cidade: "", uf: "", resp_nome: "", resp_email: "", resp_whatsapp: "", senha: "" });
  const [ok, setOk] = useState("");
  const [erro, setErro] = useState("");
  const [busy, setBusy] = useState(false);
  const enviar = async () => {
    setErro(""); setBusy(true);
    try { const r: any = await api.post("/public/imobiliarias/cadastro", f); setOk(r.message); } catch (e) { setErro(errMsg(e)); }
    setBusy(false);
  };
  if (ok) return (
    <AuthShell title="Cadastro recebido">
      <View style={{ alignItems: "center", gap: 12 }} testID="cad-imob-ok"><CheckCircle2 size={48} color={C.success} /><Text style={[s.p, { textAlign: "center" }]}>{ok}</Text>
        <Btn label="Voltar ao login" onPress={() => router.replace("/login")} testID="cad-imob-voltar" /></View>
    </AuthShell>
  );
  return (
    <AuthShell title="Cadastrar minha imobiliária" sub="Após a aprovação, você configura logo, produtos e usuários.">
      <View style={{ gap: 10 }} testID="cad-imob-form">
        {CAMPOS.map(([k, l]) => <Input key={k} label={l} value={f[k]} onChange={(v) => setF({ ...f, [k]: v })} testID={`cad-imob-${k}`} />)}
        <Text style={[s.p, s.bold]}>Seu WhatsApp *</Text>
        <PhoneInput value={f.resp_whatsapp} onChange={(v: string) => setF({ ...f, resp_whatsapp: v })} testID="cad-imob-resp_whatsapp" />
        <Input label="Senha (8+ caracteres, letras e números) *" password value={f.senha} onChange={(v) => setF({ ...f, senha: v })} testID="cad-imob-senha" />
        {!!erro && <Banner tone="error" testID="cad-imob-erro"><Text style={s.p}>{erro}</Text></Banner>}
        <Btn label={busy ? "Enviando..." : "Enviar cadastro"} disabled={busy} onPress={enviar} testID="cad-imob-enviar" />
        <Pressable onPress={() => router.back()} testID="cad-imob-voltar-login" style={{ minHeight: 44, justifyContent: "center" }}>
          <Text style={{ textAlign: "center", color: C.brandPrimary, fontFamily: F.bodyBold }}>Voltar ao login</Text>
        </Pressable>
      </View>
    </AuthShell>
  );
}
