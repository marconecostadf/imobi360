import { useEffect, useRef, useState } from "react";
import { Pressable, Text, View } from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import { CheckCircle2, AlertTriangle, Check } from "lucide-react-native";
import { AuthShell } from "@/src/components/AuthShell";
import { PhoneInput } from "@/src/components/PhoneInput";
import { Banner, Btn, Chips, Chip, DateInput, Input, s } from "@/src/ui";
import { api, errMsg } from "@/src/api";
import { digits, maskCPF, validCPF } from "@/src/format";
import { C, F } from "@/src/theme";

const ORDEM = ["name", "cpf", "email", "phone", "birth_date", "creci", "password", "confirm", "aceite_termos"];
const ROTULO: Record<string, string> = { name: "Nome completo", cpf: "CPF", email: "E-mail", phone: "WhatsApp", birth_date: "Data de nascimento", creci: "CRECI", password: "Senha", confirm: "Confirmar senha", aceite_termos: "Termos/LGPD" };

function validaCampo(k: string, f: any): string {
  const v = f[k];
  if (k === "name") return String(v).trim().split(/\s+/).filter(Boolean).length < 2 ? "Informe nome e sobrenome" : "";
  if (k === "cpf") return !validCPF(v) ? "CPF inválido" : "";
  if (k === "email") return !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(String(v).trim()) ? "E-mail inválido" : "";
  if (k === "phone") {
    const d = String(digits(v)), br = !String(v).startsWith("+") || d.startsWith("55"), n = br && d.length > 11 ? d.slice(2) : d;
    return br ? (n.length < 10 || n.length > 11 ? "WhatsApp inválido (DDD + número)" : "") : (d.length < 8 || d.length > 15 ? "Telefone inválido para o país escolhido" : "");
  }
  if (k === "birth_date") {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(v || "")) return "Data de nascimento inválida";
    const b = new Date(`${v}T12:00:00`), h = new Date(), lim = new Date(h.getFullYear() - 18, h.getMonth(), h.getDate(), 12);
    return Number.isNaN(b.getTime()) || b.getFullYear() < 1900 ? "Data de nascimento inválida" : b > lim ? "É preciso ter 18 anos ou mais" : "";
  }
  if (k === "creci") return "";
  if (k === "password") return String(v).length < 8 || !/\d/.test(v) || !/[A-Za-z]/.test(v) ? "A senha deve ter ao menos 8 caracteres, com letras e números" : "";
  if (k === "confirm") return v !== f.password ? "As senhas não conferem" : "";
  if (k === "aceite_termos") return !v ? "Aceite os Termos de Uso e a Política de Privacidade (LGPD)" : "";
  return "";
}

function Campo({ k, children, er, ys }: { k: string; children: any; er: Record<string, string>; ys: any }) {
  return (
    <View onLayout={(e) => { ys.current[k] = e.nativeEvent.layout.y; }} style={er[k] ? { borderLeftWidth: 3, borderLeftColor: C.error, paddingLeft: 8 } : undefined}>
      {children}
      {!!er[k] && <Text style={[s.p, s.bold, { color: C.error }]} testID={`signup-erro-${k}`}>{er[k]}</Text>}
    </View>
  );
}

// "Crie a sua conta": crítica de todos os campos obrigatórios antes de enviar para aprovação.
export default function CriarConta() {
  const router = useRouter();
  const [f, setF] = useState<any>({ name: "", cpf: "", email: "", phone: "", birth_date: "", perfil: "CORRETOR", creci: "", password: "", confirm: "", aceite_termos: false });
  const [er, setEr] = useState<Record<string, string>>({});
  const [resumo, setResumo] = useState("");
  const [done, setDone] = useState("");
  const [loading, setLoading] = useState(false);
  const scroll = useRef<any>(null);
  const q = useLocalSearchParams<{ convite?: string }>();
  const [conv, setConv] = useState(String(q.convite || ""));
  const [imob, setImob] = useState<any>(null);
  const codigo = (conv.match(/convite=([\w-]+)/)?.[1] || conv).trim();
  useEffect(() => {
    if (!codigo) { setImob(null); return; }
    const t = setTimeout(() => api.get(`/public/convite/${codigo}`).then(setImob).catch((e: any) => setImob({ erro: errMsg(e) })), 400);
    return () => clearTimeout(t);
  }, [codigo]);
  const ys = useRef<Record<string, number>>({});
  const set = (k: string) => (v: any) => setF((x: any) => ({ ...x, [k]: v }));
  const blur = (k: string) => () => setEr((x) => ({ ...x, [k]: validaCampo(k, f) }));
  const mostrar = (e: Record<string, string>) => {
    setEr(e);
    const ks = ORDEM.filter((k) => e[k]);
    setResumo(ks.length ? `Corrija os campos destacados: ${ks.map((k) => ROTULO[k]).join(", ")}` : "");
    if (ks.length) scroll.current?.scrollTo({ y: Math.max(0, (ys.current[ks[0]] ?? 0) + 40), animated: true });
    return ks.length;
  };
  const submit = async () => {
    if (loading) return;
    const e = Object.fromEntries(ORDEM.map((k) => [k, validaCampo(k, f)]).filter(([, m]) => m));
    if (mostrar(e)) return;
    setLoading(true);
    try { const d: any = await api.post("/auth/signup", { ...f, email: f.email.trim(), cpf: digits(f.cpf), convite: codigo }); setDone(d.message + (d.aviso_vinculo ? `\n\n${d.aviso_vinculo}` : "")); }
    catch (err: any) { if (err?.detail?.erros) mostrar(err.detail.erros); else setResumo(errMsg(err)); }
    setLoading(false);
  };
  if (done) return (
    <AuthShell title="Pedido enviado" sub="Sua conta foi criada." testID="signup-done">
      <Banner tone="success"><View style={s.row}><CheckCircle2 size={18} color={C.success} /><Text style={[s.p, s.flex]} testID="signup-done-message">{done}</Text></View></Banner>
      <Text style={[s.p, s.muted]}>Enquanto isso, você pode entrar com seu e-mail e a senha que cadastrou para completar endereço e chave Pix.</Text>
      <Btn label="Entrar" onPress={() => router.replace({ pathname: "/login", params: { email: f.email.trim() } })} testID="signup-go-login" />
    </AuthShell>
  );
  return (
    <AuthShell title="Crie a sua conta" sub="Campos com * são obrigatórios. O acesso é liberado após aprovação do gerente." scrollRef={scroll}>
      <Input label="Link ou código de convite da imobiliária (opcional)" value={conv} onChange={setConv} autoCapitalize="none" testID="signup-convite-input" />
      {!!imob?.nome && <Banner tone="success" testID="signup-convite-imob"><Text style={s.p}>Você está entrando na equipe da <Text style={s.bold}>{imob.nome}</Text>.</Text></Banner>}
      {!!imob?.erro && <Banner tone="error" testID="signup-convite-erro"><Text style={[s.p, s.bold, { color: C.error }]}>{imob.erro}</Text></Banner>}
      {!!resumo && <Banner tone="error" testID="signup-resumo-erros"><View style={s.row}><AlertTriangle size={18} color={C.error} /><Text style={[s.p, s.flex, s.bold, { color: C.error }]}>{resumo}</Text></View></Banner>}
      <Campo k="name" er={er} ys={ys}><Input label="Nome completo *" value={f.name} onChange={set("name")} onBlur={blur("name")} testID="signup-name-input" /></Campo>
      <Campo k="cpf" er={er} ys={ys}><Input label="CPF *" value={f.cpf} onChange={(v) => set("cpf")(maskCPF(v))} onBlur={blur("cpf")} keyboardType="number-pad" testID="signup-cpf-input" /></Campo>
      <Campo k="email" er={er} ys={ys}><Input label="E-mail *" value={f.email} onChange={set("email")} onBlur={blur("email")} keyboardType="email-address" autoCapitalize="none" testID="signup-email-input" /></Campo>
      <Campo k="phone" er={er} ys={ys}><PhoneInput label="WhatsApp *" value={f.phone} onChange={(v) => { set("phone")(v); }} testID="signup-phone-input" /></Campo>
      <Campo k="birth_date" er={er} ys={ys}><DateInput label="Data de nascimento *" value={f.birth_date} onChange={(v) => { set("birth_date")(v); setEr((x) => ({ ...x, birth_date: validaCampo("birth_date", { ...f, birth_date: v }) })); }} testID="signup-birth-input" /></Campo>
      <Chips>{[["CORRETOR", "Corretor"], ["SDR", "SDR"]].map(([k, l]) => <Chip key={k} label={l} active={f.perfil === k} onPress={() => set("perfil")(k)} testID={`signup-perfil-${k}`} />)}</Chips>
      {f.perfil === "CORRETOR" && <Campo k="creci" er={er} ys={ys}><Input label="CRECI (opcional)" value={f.creci} onChange={(v) => set("creci")(v.toUpperCase())} onBlur={blur("creci")} autoCapitalize="characters" testID="signup-creci-input" /></Campo>}
      <Campo k="password" er={er} ys={ys}><Input label="Senha *" value={f.password} onChange={set("password")} onBlur={blur("password")} password testID="signup-password-input" /></Campo>
      <Campo k="confirm" er={er} ys={ys}><Input label="Confirmar senha *" value={f.confirm} onChange={set("confirm")} onBlur={blur("confirm")} password testID="signup-confirm-input" /></Campo>
      <Text style={[s.p, s.muted]}>Senha: mínimo de 8 caracteres, com letras e números. É com ela que você vai entrar depois da aprovação.</Text>
      <Campo k="aceite_termos" er={er} ys={ys}>
        <Pressable onPress={() => { set("aceite_termos")(!f.aceite_termos); setEr((x) => ({ ...x, aceite_termos: "" })); }} style={[s.row, { minHeight: 44 }]} testID="signup-termos-check" accessibilityRole="checkbox" accessibilityState={{ checked: f.aceite_termos }}>
          <View style={{ width: 22, height: 22, borderRadius: 6, borderWidth: 1.5, borderColor: f.aceite_termos ? C.brandPrimary : C.borderStrong, backgroundColor: f.aceite_termos ? C.brandPrimary : "transparent", alignItems: "center", justifyContent: "center" }}>
            {f.aceite_termos && <Check size={14} color={C.onBrandPrimary} strokeWidth={3} />}
          </View>
          <Text style={[s.p, s.flex]}>Li e aceito os Termos de Uso e a Política de Privacidade (LGPD) *</Text>
        </Pressable>
      </Campo>
      <Btn label={loading ? "Enviando…" : "Enviar para aprovação"} onPress={submit} loading={loading} disabled={!!imob?.erro} testID="signup-submit-btn" />
      <Pressable onPress={() => router.back()} testID="signup-back-link" style={{ minHeight: 44, justifyContent: "center" }}><Text style={{ textAlign: "center", color: C.brandPrimary, fontFamily: F.bodyBold }}>Já tenho conta</Text></Pressable>
    </AuthShell>
  );
}
