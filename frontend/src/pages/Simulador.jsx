import { useEffect, useState } from "react";
import axios from "axios";
import { toast } from "sonner";
import { Download, LogOut, MoreVertical, Share, PlusSquare } from "lucide-react";
import { useAuth } from "@/context/Auth";
import { errMsg } from "@/lib/api";
import { getToken, simChave, salvarSim, limparSim, tokenSistema } from "@/lib/session";
import { Logo, MarcaTxt } from "@/components/Marca";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { PasswordInput } from "@/components/Inputs";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { ambiente, instalado, usePedidoInstalacao } from "@/components/InstalarApp";
import Orcamento from "@/pages/Orcamento";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

const PASSOS_SIM = {
  android: [["No Chrome do celular, toque em Instalar simulador (ou no menu ⋮ → \"Instalar app\").", MoreVertical], ["Confirme em \"Instalar\". O ícone Simulador aparece na tela inicial.", null]],
  iphone: [["Abra esta página no Safari.", null], ["Toque em Compartilhar (quadrado com a seta para cima).", Share], ["Toque em \"Adicionar à Tela de Início\" e depois em \"Adicionar\".", PlusSquare], ["Abra o Simulador pelo ícone e entre uma vez com seu usuário.", null]],
  chrome: [["Nesta página, no Chrome, abra o menu ⋮ (canto superior direito).", MoreVertical], ["Vá em \"Transmitir, salvar e compartilhar\" e clique em \"Instalar página como app…\".", null], ["Deixe o nome \"Simulador\" e clique em \"Instalar\". Ele abre em janela própria e ganha um atalho.", null]],
  edge: [["Nesta página, no Edge, abra o menu ··· (canto superior direito).", null], ["Vá em \"Aplicativos\" e clique em \"Instalar este site como um aplicativo\".", null], ["Deixe o nome \"Simulador\" e clique em \"Instalar\".", null]],
};

const endereco = `${window.location.origin}/simulador`;
// Aberto pelo ícone do Simulador (start_url com ?origem=app): só aí ele está instalado; uma janela do app Imobi360 não conta.
if (typeof window !== "undefined" && window.location.pathname.startsWith("/simulador") && new URLSearchParams(window.location.search).get("origem") === "app") sessionStorage.setItem("sim_app", "1");
export const simInstalado = () => instalado() && sessionStorage.getItem("sim_app") === "1";

/** Botão de instalar o simulador: instala direto onde o navegador deixa; senão mostra o passo a passo do aparelho. */
export function InstalarSimuladorBtn({ grande = false }) {
  const ev = usePedidoInstalacao();
  const [ajuda, setAjuda] = useState(false);
  if (simInstalado()) return null;
  const so = ambiente();
  const noAppSistema = instalado(); // aberto dentro do app Imobi360 instalado: sem barra de endereço, não dá para instalar daqui
  const passos = PASSOS_SIM[so === "android" || so === "iphone" || so === "edge" ? so : "chrome"];
  const clicar = async () => {
    if (ev) { ev.prompt(); await ev.userChoice.catch(() => null); return; }
    setAjuda(true);
  };
  return (
    <>
      {grande
        ? <Button className="min-h-[46px] w-full rounded-xl text-base" onClick={clicar} data-testid="simulador-instalar-grande"><Download className="mr-2 h-5 w-5" />Instalar simulador</Button>
        : <Button size="sm" variant="outline" className="rounded-full" onClick={clicar} data-testid="simulador-instalar-btn"><Download className="mr-1 h-4 w-4" />Instalar simulador</Button>}
      <Dialog open={ajuda} onOpenChange={setAjuda}>
        <DialogContent className="max-h-[90vh] max-w-md overflow-y-auto" data-testid="simulador-instalar-passos">
          <DialogHeader><DialogTitle>Instalar o simulador</DialogTitle></DialogHeader>
          {noAppSistema && <div className="space-y-2 rounded-lg bg-amber-50 p-3 text-sm text-amber-900" data-testid="simulador-instalar-no-app">
            <p>Esta janela é do aplicativo Imobi360. Para instalar o Simulador, abra este endereço no {so === "iphone" ? "Safari" : so === "edge" ? "Edge" : "Chrome"} e siga os passos abaixo:</p>
            <p className="break-all font-mono text-xs font-semibold">{endereco}</p>
            <Button size="sm" variant="outline" onClick={() => { navigator.clipboard?.writeText(endereco).catch(() => {}); toast.success("Endereço copiado"); }} data-testid="simulador-copiar-endereco">Copiar endereço</Button>
          </div>}
          <ol className="space-y-3">
            {passos.map(([t, I], i) => (
              <li key={t} className="flex items-start gap-3"><span className="grid h-7 w-7 shrink-0 place-items-center rounded-full bg-primary text-xs font-bold text-white">{i + 1}</span>
                <span className="flex-1 text-sm">{t}{I && <I className="ml-1 inline h-4 w-4 align-text-bottom text-primary" />}</span></li>
            ))}
          </ol>
          <p className="text-xs text-muted-foreground">Para usar, basta entrar uma vez com seu usuário do sistema. Se o seu acesso for desativado, o simulador para de funcionar.</p>
        </DialogContent>
      </Dialog>
    </>
  );
}

function Entrar({ aviso, onOk }) {
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const [busy, setBusy] = useState(false);
  const enviar = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const { data } = await axios.post(`${API}/simulador/entrar`, { email, senha });
      salvarSim(data);
      await onOk();
    } catch (er) { toast.error(errMsg(er)); } finally { setBusy(false); }
  };
  return (
    <div className="grid min-h-screen place-items-center bg-primary px-4 py-10" data-testid="simulador-entrar">
      <form onSubmit={enviar} className="w-full max-w-sm space-y-4 rounded-2xl bg-card p-6 shadow-xl">
        <div className="text-center">
          <Logo className="mx-auto h-12" fallback={<p className="font-display text-xl font-bold"><MarcaTxt /></p>} />
          <h1 className="mt-3 font-display text-2xl font-bold">Simulador</h1>
          <p className="text-sm text-muted-foreground">Entre uma vez com seu usuário do sistema. Depois é só abrir e simular.</p>
        </div>
        {aviso && <p className="rounded-lg bg-amber-50 p-2 text-xs text-amber-900" data-testid="simulador-aviso">{aviso}</p>}
        <div className="space-y-1"><label className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">E-mail</label>
          <Input type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} required data-testid="simulador-email" /></div>
        <div className="space-y-1"><label className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Senha</label>
          <PasswordInput testid="simulador-senha" value={senha} onChange={(e) => setSenha(e.target.value)} required autoComplete="current-password" /></div>
        <Button type="submit" className="min-h-[46px] w-full rounded-xl" disabled={busy} data-testid="simulador-entrar-btn">{busy ? "Entrando…" : "Entrar"}</Button>
        <div className="flex justify-center"><InstalarSimuladorBtn /></div>
      </form>
    </div>
  );
}

/** Simulador independente: a tela nova da simulação, sem o menu do sistema, com acesso próprio do aparelho. */
export default function Simulador() {
  const { user, refresh } = useAuth();
  const [aviso, setAviso] = useState("");
  const pedirInstalar = new URLSearchParams(window.location.search).get("instalar") === "1";
  const [preparando, setPreparando] = useState(!getToken() && !simChave() && !!tokenSistema());

  useEffect(() => {
    // aberto pelo botão do sistema (mesmo navegador): gera a chave do aparelho sem pedir a senha de novo
    if (!preparando) return;
    axios.post(`${API}/simulador/chave`, {}, { headers: { Authorization: `Bearer ${tokenSistema()}` } })
      .then(({ data }) => { salvarSim(data); return refresh(); })
      .catch(() => {})
      .finally(() => setPreparando(false));
  }, []); // eslint-disable-line
  useEffect(() => {
    const f = (e) => { setAviso(e.detail || "Simulador desconectado. Entre de novo com seu usuário."); refresh(); };
    window.addEventListener("sim-sair", f);
    return () => window.removeEventListener("sim-sair", f);
  }, [refresh]);

  const sair = async () => {
    if (!window.confirm("Sair do simulador neste aparelho? Para usar de novo, será preciso entrar com seu usuário.")) return;
    await axios.post(`${API}/simulador/sair`, { chave: simChave() }).catch(() => {});
    limparSim();
    setAviso("");
    refresh();
  };

  if (preparando || user === null) return <div className="grid h-screen place-items-center text-muted-foreground" data-testid="simulador-carregando">Carregando…</div>;
  if (!user || !user.simulador) return <Entrar aviso={aviso} onOk={async () => { setAviso(""); await refresh(); }} />;
  return (
    <div className="min-h-screen bg-background" data-testid="simulador-app">
      <header className="sticky top-0 z-30 flex items-center gap-3 border-b bg-card/95 px-4 py-2 backdrop-blur sm:px-8" style={{ paddingTop: "calc(0.5rem + env(safe-area-inset-top))" }}>
        <Logo className="h-8" fallback={<span className="font-display text-sm font-bold"><MarcaTxt /></span>} />
        <div className="min-w-0 flex-1"><p className="truncate text-sm font-semibold">Simulador</p></div>
        <InstalarSimuladorBtn />
        <Button size="sm" variant="ghost" onClick={sair} title="Sair do simulador" data-testid="simulador-sair"><LogOut className="h-4 w-4" /></Button>
      </header>
      <main className="mx-auto max-w-[1400px] px-4 py-6 sm:px-8 sm:py-8">
        {pedirInstalar && !simInstalado() && (
          <div className="mb-6 space-y-2 rounded-2xl border-2 border-primary/30 bg-primary/5 p-4" data-testid="simulador-instalar-aviso">
            <p className="font-semibold">Falta só instalar</p>
            <p className="text-xs text-muted-foreground">Toque no botão abaixo e confirme. O Simulador ganha um ícone próprio e abre direto aqui, já com o seu acesso.</p>
            <InstalarSimuladorBtn grande />
          </div>
        )}
        <Orcamento simulador />
      </main>
    </div>
  );
}
