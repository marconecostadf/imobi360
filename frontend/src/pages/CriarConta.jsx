import { useState } from "react";
import { Link } from "react-router-dom";
import { CheckCircle2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { AuthShell } from "@/pages/Login";
import { api, errMsg, maskCPF, maskPhone } from "@/lib/api";
import { PasswordInput, DateInput } from "@/components/Inputs";

const F = ({ label, children }) => <div className="space-y-1.5"><Label>{label}</Label>{children}</div>;

export default function CriarConta() {
  const [f, setF] = useState({ name: "", cpf: "", phone: "", email: "", birth_date: "", creci: "", password: "", confirm: "" });
  const [done, setDone] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const s = (k, mask) => (e) => setF({ ...f, [k]: mask ? mask(e.target.value) : e.target.value });
  const submit = async (e) => {
    e.preventDefault();
    setError("");
    if (f.password !== f.confirm) return setError("As senhas não conferem.");
    setLoading(true);
    try { const { data } = await api.post("/auth/signup", f); setDone(data.message); } catch (err) { setError(errMsg(err)); }
    setLoading(false);
  };
  if (done) return (
    <AuthShell title="Pedido enviado" sub="Seu cadastro foi enviado para aprovação do gerente master.">
      <div className="space-y-4" data-testid="signup-done">
        <div className="flex gap-3 rounded-xl bg-secondary p-4 text-sm"><CheckCircle2 className="h-5 w-5 shrink-0 text-primary" /><p data-testid="signup-done-message">{done}</p></div>
        <Button asChild className="h-11 w-full rounded-full" data-testid="signup-go-login"><Link to="/login">Voltar ao login</Link></Button>
      </div>
    </AuthShell>
  );
  return (
    <AuthShell title="Criar sua conta" sub="Preencha seus dados. O acesso é liberado após aprovação do gerente master.">
      <form onSubmit={submit} className="space-y-3">
        <F label="Nome completo"><Input data-testid="signup-name-input" value={f.name} onChange={s("name")} required /></F>
        <div className="grid grid-cols-2 gap-3">
          <F label="CPF"><Input data-testid="signup-cpf-input" value={f.cpf} onChange={s("cpf", maskCPF)} required /></F>
          <F label="Nascimento"><DateInput testid="signup-birth-input" value={f.birth_date} onChange={(v) => setF({ ...f, birth_date: v })} max={new Date().toISOString().slice(0, 10)} required /></F>
        </div>
        <div className="grid grid-cols-2 gap-3">
          <F label="WhatsApp"><Input data-testid="signup-phone-input" value={f.phone} onChange={s("phone", maskPhone)} required /></F>
          <F label="CRECI (opcional)"><Input data-testid="signup-creci-input" value={f.creci} onChange={s("creci")} /></F>
        </div>
        <F label="E-mail"><Input data-testid="signup-email-input" type="email" value={f.email} onChange={s("email")} required /></F>
        <div className="grid grid-cols-2 gap-3">
          <F label="Senha"><PasswordInput testid="signup-password-input" value={f.password} onChange={s("password")} required /></F>
          <F label="Confirmar senha"><PasswordInput testid="signup-confirm-input" value={f.confirm} onChange={s("confirm")} required /></F>
        </div>
        <p className="text-xs text-muted-foreground">Mínimo de 8 caracteres, com letras e números.</p>
        {error && <p className="text-sm text-red-600" data-testid="signup-error">{error}</p>}
        <Button data-testid="signup-submit-btn" className="h-11 w-full rounded-full" disabled={loading}>{loading ? "Enviando…" : "Enviar pedido de acesso"}</Button>
        <Link to="/login" className="block text-center text-sm text-primary hover:underline" data-testid="signup-back-link">Já tenho conta</Link>
      </form>
    </AuthShell>
  );
}
