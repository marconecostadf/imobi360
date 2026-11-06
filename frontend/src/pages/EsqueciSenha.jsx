import { useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { Copy } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { AuthShell } from "@/pages/Login";
import { api, errMsg } from "@/lib/api";
import { PasswordInput, DateInput } from "@/components/Inputs";

export default function EsqueciSenha() {
  const [email, setEmail] = useState("");
  const [birth, setBirth] = useState("");
  const [res, setRes] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const submit = async (e) => {
    e.preventDefault();
    setError(""); setLoading(true);
    try { const { data } = await api.post("/auth/forgot", { email, birth_date: birth }); setRes(data); } catch (err) { setError(errMsg(err)); }
    setLoading(false);
  };
  const copy = () => { navigator.clipboard.writeText(res.temp_password); toast.success("Senha copiada"); };
  if (res) return (
    <AuthShell title="Senha provisória" sub="Use esta senha para entrar. Você criará uma nova senha em seguida.">
      <div className="space-y-4" data-testid="forgot-result">
        <div className="flex items-center justify-between rounded-xl bg-secondary p-4">
          <p className="font-mono text-2xl font-bold tracking-wider" data-testid="forgot-temp-password">{res.temp_password}</p>
          <Button size="sm" variant="outline" onClick={copy} data-testid="forgot-copy-btn"><Copy className="mr-1 h-4 w-4" />Copiar</Button>
        </div>
        <p className="text-sm text-muted-foreground" data-testid="forgot-email-status">{res.email_sent ? "Também enviamos a senha provisória para o seu e-mail." : "Não foi possível enviar o e-mail agora; use a senha acima."}</p>
        <Button asChild className="h-11 w-full rounded-full" data-testid="forgot-go-login"><Link to={`/login?email=${encodeURIComponent(email)}`}>Ir para o login</Link></Button>
      </div>
    </AuthShell>
  );
  return (
    <AuthShell title="Esqueci a senha" sub="Confirme seu e-mail e data de nascimento para gerar uma senha provisória.">
      <form onSubmit={submit} className="space-y-4">
        <div className="space-y-1.5"><Label>E-mail</Label><Input data-testid="forgot-email-input" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required /></div>
        <div className="space-y-1.5"><Label>Data de nascimento</Label><DateInput testid="forgot-birth-input" value={birth} onChange={setBirth} max={new Date().toISOString().slice(0, 10)} required /></div>
        {error && <p className="text-sm text-red-600" data-testid="forgot-error">{error}</p>}
        <Button data-testid="forgot-submit-btn" className="h-11 w-full rounded-full" disabled={loading}>{loading ? "Verificando…" : "Gerar senha provisória"}</Button>
        <Link to="/login" className="block text-center text-sm text-primary hover:underline" data-testid="forgot-back-link">Voltar ao login</Link>
      </form>
    </AuthShell>
  );
}
