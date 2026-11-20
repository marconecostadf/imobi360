import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { AlertTriangle, CheckCircle2, Building2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Checkbox } from "@/components/ui/checkbox";
import { AuthShell } from "@/pages/Login";
import { api, errMsg, maskCPF, validCPF, digits } from "@/lib/api";
import { PasswordInput, DateInput } from "@/components/Inputs";
import { PhoneInput } from "@/components/PhoneField";

const ORDEM = ["name", "cpf", "email", "phone", "birth_date", "perfil", "creci", "password", "confirm", "aceite_termos"];
const ROTULO = { name: "Nome completo", cpf: "CPF", email: "E-mail", phone: "WhatsApp", birth_date: "Data de nascimento", creci: "CRECI", password: "Senha", confirm: "Confirmar senha", aceite_termos: "Termos/LGPD" };

export function validaCampo(k, f) {
  const v = f[k];
  if (k === "name") return String(v).trim().split(/\s+/).filter(Boolean).length < 2 ? "Informe nome e sobrenome" : "";
  if (k === "cpf") return !validCPF(v) ? "CPF inválido" : "";
  if (k === "email") return !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(String(v).trim()) ? "E-mail inválido" : "";
  if (k === "phone") {
    const d = digits(v), br = !String(v).startsWith("+") || d.startsWith("55"), n = br && d.length > 11 ? d.slice(2) : d;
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

const Campo = ({ k, label, erro, children, refs, opcional }) => (
  <div className="space-y-1.5" ref={(el) => { refs.current[k] = el; }}>
    <Label className={erro ? "text-red-700" : ""}>{label} {opcional ? <span className="text-xs text-muted-foreground">(opcional)</span> : <span className="text-red-600">*</span>}</Label>
    <div className={erro ? "rounded-md ring-2 ring-red-500" : ""}>{children}</div>
    {erro && <p className="text-xs font-semibold text-red-700" data-testid={`signup-erro-${k}`}>{erro}</p>}
  </div>
);

export default function CriarConta() {
  const [f, setF] = useState({ name: "", cpf: "", email: "", phone: "", birth_date: "", perfil: "CORRETOR", creci: "", password: "", confirm: "", aceite_termos: false });
  const [er, setEr] = useState({});
  const [resumo, setResumo] = useState("");
  const [done, setDone] = useState("");
  const [loading, setLoading] = useState(false);
  const refs = useRef({});
  const [qs] = useSearchParams();
  const convite = qs.get("convite") || "";
  const [imob, setImobC] = useState(null);
  useEffect(() => { if (convite) api.get(`/public/convite/${convite}`).then((r) => setImobC(r.data)).catch((e) => setImobC({ erro: errMsg(e) })); }, [convite]);
  const set = (k, v) => setF((x) => ({ ...x, [k]: v }));
  const blur = (k) => () => setEr((x) => ({ ...x, [k]: validaCampo(k, f) }));
  const mostrar = (e) => {
    setEr(e);
    const ks = ORDEM.filter((k) => e[k]);
    setResumo(ks.length ? `Corrija os campos destacados: ${ks.map((k) => ROTULO[k]).join(", ")}` : "");
    if (ks.length) refs.current[ks[0]]?.scrollIntoView({ behavior: "smooth", block: "center" });
    return ks.length;
  };
  const submit = async (ev) => {
    ev.preventDefault();
    if (loading) return;
    const e = Object.fromEntries(ORDEM.map((k) => [k, validaCampo(k, f)]).filter(([, m]) => m));
    if (mostrar(e)) return;
    setLoading(true);
    try {
      const { data } = await api.post("/auth/signup", { ...f, email: f.email.trim(), cpf: digits(f.cpf), convite });
      setDone(data.message + (data.aviso_vinculo ? ` ${data.aviso_vinculo}` : ""));
    } catch (err) {
      const d = err?.response?.data?.detail;
      if (d?.erros) mostrar(d.erros); else setResumo(errMsg(err));
    }
    setLoading(false);
  };
  if (done) return (
    <AuthShell title="Pedido enviado" sub="Sua conta foi criada.">
      <div className="space-y-4" data-testid="signup-done">
        <div className="flex gap-3 rounded-xl bg-secondary p-4 text-sm"><CheckCircle2 className="h-5 w-5 shrink-0 text-primary" /><p data-testid="signup-done-message">{done}</p></div>
        <p className="text-sm text-muted-foreground">Enquanto isso, você pode entrar com seu e-mail e a senha que cadastrou para completar endereço e chave Pix.</p>
        <Button asChild className="h-11 w-full rounded-full" data-testid="signup-go-login"><Link to="/login">Entrar</Link></Button>
      </div>
    </AuthShell>
  );
  const c = (k) => ({ k, erro: er[k], refs });
  return (
    <AuthShell title="Crie a sua conta" sub="Campos com * são obrigatórios. O acesso é liberado após aprovação do gerente.">
      <form onSubmit={submit} className="space-y-3" noValidate data-testid="signup-form">
        {imob?.nome && <div className="flex items-center gap-2 rounded-lg border border-emerald-300 bg-emerald-50 p-3 text-sm text-emerald-900" data-testid="signup-convite-imob"><Building2 className="h-4 w-4 shrink-0" /><span>Você está entrando na equipe da <b>{imob.nome}</b>.</span></div>}
        {imob?.erro && <div className="flex gap-2 rounded-lg border border-red-300 bg-red-50 p-3 text-sm font-semibold text-red-800" data-testid="signup-convite-erro"><AlertTriangle className="h-4 w-4 shrink-0" />{imob.erro}</div>}
        {resumo && <div className="flex gap-2 rounded-lg border border-red-300 bg-red-50 p-3 text-sm font-semibold text-red-800" data-testid="signup-resumo-erros"><AlertTriangle className="h-4 w-4 shrink-0" />{resumo}</div>}
        <Campo {...c("name")} label="Nome completo"><Input data-testid="signup-name-input" value={f.name} onChange={(e) => set("name", e.target.value)} onBlur={blur("name")} /></Campo>
        <div className="grid gap-3 sm:grid-cols-2">
          <Campo {...c("cpf")} label="CPF"><Input data-testid="signup-cpf-input" inputMode="numeric" value={f.cpf} onChange={(e) => set("cpf", maskCPF(e.target.value))} onBlur={blur("cpf")} /></Campo>
          <Campo {...c("birth_date")} label="Data de nascimento"><div onBlur={blur("birth_date")}><DateInput value={f.birth_date} onChange={(v) => set("birth_date", v)} max={new Date().toISOString().slice(0, 10)} testid="signup-birth-input" /></div></Campo>
        </div>
        <Campo {...c("email")} label="E-mail"><Input data-testid="signup-email-input" type="email" value={f.email} onChange={(e) => set("email", e.target.value)} onBlur={blur("email")} /></Campo>
        <Campo {...c("phone")} label="WhatsApp"><div onBlur={blur("phone")}><PhoneInput value={f.phone} onChange={(v) => set("phone", v)} testid="signup-phone-input" /></div></Campo>
        <div className="grid gap-3 sm:grid-cols-2">
          <Campo {...c("perfil")} label="Perfil">
            <select className="h-9 w-full rounded-md border bg-background px-2 text-sm" value={f.perfil} onChange={(e) => set("perfil", e.target.value)} data-testid="signup-perfil-select">
              <option value="CORRETOR">Corretor</option><option value="SDR">SDR</option>
            </select>
          </Campo>
          {f.perfil === "CORRETOR" && <Campo {...c("creci")} label="CRECI" opcional><Input data-testid="signup-creci-input" value={f.creci} onChange={(e) => set("creci", e.target.value.toUpperCase())} onBlur={blur("creci")} /></Campo>}
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <Campo {...c("password")} label="Senha"><div onBlur={blur("password")}><PasswordInput testid="signup-password-input" value={f.password} onChange={(e) => set("password", e.target.value)} /></div></Campo>
          <Campo {...c("confirm")} label="Confirmar senha"><div onBlur={blur("confirm")}><PasswordInput testid="signup-confirm-input" value={f.confirm} onChange={(e) => set("confirm", e.target.value)} /></div></Campo>
        </div>
        <p className="text-xs text-muted-foreground">Senha: mínimo de 8 caracteres, com letras e números. É com ela que você vai entrar depois da aprovação.</p>
        <div ref={(el) => { refs.current.aceite_termos = el; }}>
          <label className={`flex items-start gap-2 text-sm ${er.aceite_termos ? "text-red-700" : ""}`} data-testid="signup-termos">
            <Checkbox checked={f.aceite_termos} onCheckedChange={(v) => { set("aceite_termos", !!v); setEr((x) => ({ ...x, aceite_termos: v ? "" : x.aceite_termos })); }} data-testid="signup-termos-check" />
            <span>Li e aceito os <a href="/termos" target="_blank" rel="noreferrer" className="text-primary underline">Termos de Uso</a> e a <a href="/privacidade" target="_blank" rel="noreferrer" className="text-primary underline">Política de Privacidade (LGPD)</a> <span className="text-red-600">*</span></span>
          </label>
          {er.aceite_termos && <p className="mt-1 text-xs font-semibold text-red-700" data-testid="signup-erro-aceite_termos">{er.aceite_termos}</p>}
        </div>
        <Button data-testid="signup-submit-btn" className="h-11 w-full rounded-full" disabled={loading || !!imob?.erro}>{loading ? "Enviando…" : "Enviar para aprovação"}</Button>
        <Link to="/login" className="block text-center text-sm text-primary hover:underline" data-testid="signup-back-link">Já tenho conta</Link>
      </form>
    </AuthShell>
  );
}
