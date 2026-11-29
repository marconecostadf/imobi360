import { ehCelular } from "@/version";
import { Logo, MarcaTxt } from "@/components/Marca";
import { useState } from "react";
import { useNavigate, Navigate, Link, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuth } from "@/context/Auth";
import { PasswordInput, DateInput } from "@/components/Inputs";
import { Checkbox } from "@/components/ui/checkbox";
import { Fingerprint } from "lucide-react";
import { bioInfo, setBioInfo } from "@/lib/session";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { errMsg, fmtDateTime } from "@/lib/api";
import { ComoInstalarLink } from "@/components/ComoInstalarLink";

const BG = "https://static.prod-images.emergentagent.com/jobs/c0ed8e16-edb0-4c57-bc3e-069d385d79f3/images/3861a63aa9bc93630376edf50a599794cc5e6f4b647e926122e6e29cb66bf40e.jpeg";

export const AuthShell = ({ children, title, sub }) => (
  <div className="grid min-h-screen lg:grid-cols-[1.1fr_1fr]">
    <div className="relative hidden overflow-hidden lg:block">
      <img src={BG} alt="Loteamento aéreo" className="absolute inset-0 h-full w-full object-cover" />
      <div className="absolute inset-0 bg-gradient-to-t from-[#06301f]/90 via-[#06301f]/30 to-transparent" />
      <div className="absolute bottom-12 left-12 max-w-md text-white">
        <p className="text-xs font-bold tracking-[0.3em] text-amber-400"><MarcaTxt luh="LUH IMÓVEIS · VALPARAÍSO DE GOIÁS" /></p>
        <h2 className="mt-3 font-display text-5xl font-bold leading-[1.05]">Cada lote, cada cliente, num só lugar.</h2>
        <p className="mt-4 text-sm text-white/80">Espelho de disponibilidade, orçamentos com memória de cálculo e reservas com prazo — tudo para o corretor fechar mais rápido.</p>
      </div>
    </div>
    <div className="flex items-center justify-center p-6 sm:p-12">
      <div className="rise w-full max-w-sm">
        <div className="mb-10 flex items-center gap-3">
          <Logo className="h-11 max-w-[120px]" fallback={<img src="/icon-192.png" alt="Imobi360" className="h-11 w-11 rounded-lg" />} testid="login-logo" />
          <div>
            <p className="font-display text-xl font-bold">Imobi360</p>
            <p className="text-[11px] tracking-[0.25em] text-amber-600"><MarcaTxt /></p>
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
  const { login, loginBio, user } = useAuth();
  const nav = useNavigate();
  const [sp] = useSearchParams();
  const [email, setEmail] = useState(sp.get("email") || "");
  const [password, setPassword] = useState("");
  const [manter, setManter] = useState(() => window.matchMedia?.("(pointer: coarse)").matches || window.innerWidth < 768);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(() => sessionStorage.getItem("cv_sessao_msg") || "");
  const [outra, setOutra] = useState(null);
  const [bioFails, setBioFails] = useState(() => Number(sessionStorage.getItem("cv_bio_fails") || 0));
  const bio = bioInfo();
  const bioOk = ehCelular() && !!bio && !!window.PublicKeyCredential && bioFails < 3;
  if (user) return <Navigate to="/" replace />;
  const ativa = (err, via) => { const d = err?.response?.data?.detail; if (err?.response?.status === 409 && d?.code === "sessao_ativa") { setOutra({ ...d, via }); return true; } return false; };
  const submit = async (e, forcar = false) => {
    e?.preventDefault();
    setLoading(true);
    setError("");
    sessionStorage.removeItem("cv_sessao_msg");
    try {
      await login(email, password, manter, forcar);
      toast.dismiss();
      setOutra(null);
      nav("/");
    } catch (err) {
      if (ativa(err, "senha")) return;
      setError(errMsg(err));
      toast.error(errMsg(err));
    } finally {
      setLoading(false);
    }
  };
  const entrarBio = async (forcar = false) => {
    setError("");
    try {
      await loginBio(true, forcar);
      setOutra(null);
      sessionStorage.removeItem("cv_bio_fails");
      nav("/");
    } catch (err) {
      if (ativa(err, "bio")) return;
      const n = bioFails + 1;
      setBioFails(n);
      sessionStorage.setItem("cv_bio_fails", String(n));
      if (err?.response?.status === 401 && /não reconhecida/.test(errMsg(err))) setBioInfo(null);
      setError(n >= 3 ? "Biometria não confirmada 3 vezes. Entre com e-mail e senha." : err?.name === "NotAllowedError" ? "Biometria cancelada ou não confirmada. Tente de novo." : errMsg(err));
    }
  };
  return (
    <AuthShell title="Acesso ao sistema" sub="Entre com seu e-mail e senha.">
      {bioOk && (
        <div className="mb-5 space-y-3">
          <Button type="button" onClick={() => entrarBio()} className="h-12 w-full rounded-full" data-testid="login-bio-btn"><Fingerprint className="mr-2 h-5 w-5" />Entrar com biometria{bio.name ? ` · ${bio.name.split(" ")[0]}` : ""}</Button>
          <p className="text-center text-xs text-muted-foreground">ou use e-mail e senha</p>
        </div>
      )}
      <Dialog open={!!outra} onOpenChange={(o) => !o && setOutra(null)}>
        <DialogContent data-testid="sessao-ativa-dialog">
          <DialogHeader><DialogTitle>Você já está conectado em outro aparelho</DialogTitle></DialogHeader>
          <p className="text-sm" data-testid="sessao-ativa-texto">Você já está conectado em outro aparelho ({outra?.aparelho}, último acesso {fmtDateTime(outra?.ultimo_acesso)}). Deseja entrar aqui e desconectar o outro?</p>
          <DialogFooter><Button variant="ghost" onClick={() => setOutra(null)} data-testid="sessao-ativa-cancelar">Cancelar</Button>
            <Button onClick={() => (outra?.via === "bio" ? entrarBio(true) : submit(null, true))} data-testid="sessao-ativa-entrar">Entrar aqui</Button></DialogFooter>
        </DialogContent>
      </Dialog>
      <form onSubmit={submit} className="space-y-4">
        <div className="space-y-1.5">
          <Label>E-mail</Label>
          <Input data-testid="login-email-input" type="email" value={email} onChange={(e) => setEmail(e.target.value)} onFocus={() => setEmail("")} required autoComplete="username" />
        </div>
        <div className="space-y-1.5">
          <Label>Senha</Label>
          <PasswordInput testid="login-password-input" value={password} onChange={(e) => setPassword(e.target.value)} onFocus={() => setPassword("")} required autoComplete="current-password" />
        </div>
        <label className="flex cursor-pointer items-center gap-2 text-sm" data-testid="login-manter-label">
          <Checkbox checked={manter} onCheckedChange={(v) => setManter(!!v)} data-testid="login-manter-checkbox" />Manter conectado neste dispositivo
        </label>
        {error && <p className="text-sm text-red-600" data-testid="login-error">{error}</p>}
        <Button data-testid="login-submit-button" className="h-11 w-full rounded-full" disabled={loading}>{loading ? "Entrando…" : "Entrar"}</Button>
        <Link to="/esqueci-senha" className="block text-center text-sm text-primary hover:underline" data-testid="login-forgot-link">Esqueci a senha</Link>
        <p className="text-center text-sm text-muted-foreground">Novo por aqui? <Link to="/criar-conta" className="font-semibold text-primary hover:underline" data-testid="login-signup-link">Criar sua conta</Link> · <Link to="/cadastro-imobiliaria" className="font-semibold text-primary hover:underline" data-testid="login-cad-imob-link">Cadastrar minha imobiliária</Link></p>
        <Link to="/imobi360" className="block text-center text-xs text-muted-foreground hover:text-primary hover:underline" data-testid="login-conheca-link">Conheça o Imobi360</Link>
        <div className="text-center"><ComoInstalarLink testid="login-como-instalar" /></div>
      </form>
    </AuthShell>
  );
}
