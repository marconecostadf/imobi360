import { useState } from "react";
import { useNavigate, Navigate, Link, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/context/Auth";
import { errMsg } from "@/lib/api";

const BG = "https://static.prod-images.emergentagent.com/jobs/c0ed8e16-edb0-4c57-bc3e-069d385d79f3/images/3861a63aa9bc93630376edf50a599794cc5e6f4b647e926122e6e29cb66bf40e.jpeg";

export const AuthShell = ({ children, title, sub }) => (
  <div className="grid min-h-screen lg:grid-cols-[1.1fr_1fr]">
    <div className="relative hidden overflow-hidden lg:block">
      <img src={BG} alt="Loteamento aéreo" className="absolute inset-0 h-full w-full object-cover" />
      <div className="absolute inset-0 bg-gradient-to-t from-[#06301f]/90 via-[#06301f]/30 to-transparent" />
      <div className="absolute bottom-12 left-12 max-w-md text-white">
        <p className="text-xs font-bold tracking-[0.3em] text-amber-400">LUH IMÓVEIS · VALPARAÍSO DE GOIÁS</p>
        <h2 className="mt-3 font-display text-5xl font-bold leading-[1.05]">Cada lote, cada cliente, num só lugar.</h2>
        <p className="mt-4 text-sm text-white/80">Espelho de disponibilidade, orçamentos com memória de cálculo e reservas com prazo — tudo para o corretor fechar mais rápido.</p>
      </div>
    </div>
    <div className="flex items-center justify-center p-6 sm:p-12">
      <div className="rise w-full max-w-sm">
        <div className="mb-10 flex items-center gap-3">
          <img src="/icon.svg" alt="" className="h-11 w-11" />
          <div>
            <p className="font-display text-xl font-bold">Central de Vendas</p>
            <p className="text-[11px] tracking-[0.25em] text-amber-600">LUH IMÓVEIS</p>
          </div>
        </div>
        <h1 className="font-display text-3xl font-bold">{title}</h1>
        {sub && <p className="mt-1 text-sm text-muted-foreground">{sub}</p>}
        <div className="mt-8">{children}</div>
      </div>
    </div>
  </div>
);

export default function Login() {
  const { login, user } = useAuth();
  const nav = useNavigate();
  const [sp] = useSearchParams();
  const [email, setEmail] = useState(sp.get("email") || "");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  if (user) return <Navigate to="/" replace />;
  const submit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      await login(email, password);
      toast.dismiss();
      nav("/");
    } catch (err) {
      setError(errMsg(err));
      toast.error(errMsg(err));
    } finally {
      setLoading(false);
    }
  };
  return (
    <AuthShell title="Acesso ao sistema" sub="Entre com seu e-mail e senha.">
      <form onSubmit={submit} className="space-y-4">
        <div className="space-y-1.5">
          <Label>E-mail</Label>
          <Input data-testid="login-email-input" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="username" />
        </div>
        <div className="space-y-1.5">
          <Label>Senha</Label>
          <Input data-testid="login-password-input" type="password" value={password} onChange={(e) => setPassword(e.target.value)} required autoComplete="current-password" />
        </div>
        {error && <p className="text-sm text-red-600" data-testid="login-error">{error}</p>}
        <Button data-testid="login-submit-button" className="h-11 w-full rounded-full" disabled={loading}>{loading ? "Entrando…" : "Entrar"}</Button>
        <Link to="/esqueci-senha" className="block text-center text-sm text-primary hover:underline" data-testid="login-forgot-link">Esqueci a senha</Link>
        <p className="text-center text-sm text-muted-foreground">Novo por aqui? <Link to="/criar-conta" className="font-semibold text-primary hover:underline" data-testid="login-signup-link">Criar sua conta</Link></p>
      </form>
    </AuthShell>
  );
}
