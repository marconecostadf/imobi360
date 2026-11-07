import { useState } from "react";
import { Link } from "react-router-dom";
import { CheckCircle2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { AuthShell } from "@/pages/Login";
import { api, errMsg } from "@/lib/api";
import { PasswordInput } from "@/components/Inputs";

const F = ({ label, children }) => <div className="space-y-1.5"><Label>{label}</Label>{children}</div>;

export default function CriarConta() {
  const [f, setF] = useState({ name: "", email: "", password: "", confirm: "" });
  const [done, setDone] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const s = (k, mask) => (e) => setF({ ...f, [k]: mask ? mask(e.target.value) : e.target.value });
  const submit = async (e) => {
    e.preventDefault();
    setError("");
    if (f.password !== f.confirm) return setError("As senhas não conferem.");
    setLoading(true);
    try { const { data } = await api.post("/auth/signup", { name: f.name, email: f.email, password: f.password }); setDone(data.message); } catch (err) { setError(errMsg(err)); }
    setLoading(false);
  };
  if (done) return (
    <AuthShell title="Pedido enviado" sub="Sua conta foi criada.">
      <div className="space-y-4" data-testid="signup-done">
        <div className="flex gap-3 rounded-xl bg-secondary p-4 text-sm"><CheckCircle2 className="h-5 w-5 shrink-0 text-primary" /><p data-testid="signup-done-message">{done}</p></div>
        <Button asChild className="h-11 w-full rounded-full" data-testid="signup-go-login"><Link to="/login">Entrar e completar cadastro</Link></Button>
      </div>
    </AuthShell>
  );
  return (
    <AuthShell title="Criar sua conta" sub="Informe nome, e-mail e senha. No primeiro acesso você completa o cadastro.">
      <form onSubmit={submit} className="space-y-3">
        <F label="Nome completo"><Input data-testid="signup-name-input" value={f.name} onChange={s("name")} required /></F>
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
