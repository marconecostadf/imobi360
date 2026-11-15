import { useCallback, useEffect, useState } from "react";
import { Download, RefreshCw } from "lucide-react";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { APP_VERSION, plataforma, ehCelular } from "@/version";

const platVersao = () => (ehCelular() ? plataforma() : "desktop");

export const APP_VERSAO = { numero: APP_VERSION, publicada_em: "" };
const ADIADO = "luh_versao_adiada";
const dBR = (s) => (s ? new Date(s).toLocaleDateString("pt-BR") : "");

// PWA/navegador: ativa o novo service worker, limpa o cache antigo e recarrega já na versão nova.
export async function atualizarWeb() {
  try {
    const reg = await navigator.serviceWorker?.getRegistration();
    if (reg) {
      await reg.update();
      reg.waiting?.postMessage("SKIP_WAITING");
      reg.active?.postMessage("LIMPAR_CACHE");
    }
    if (window.caches) await Promise.all((await caches.keys()).map((k) => caches.delete(k)));
  } catch { /* segue para o reload */ }
  sessionStorage.removeItem(ADIADO);
  const u = new URL(window.location.href);
  u.searchParams.set("v", Date.now().toString(36));
  window.location.replace(u.toString());
}

export function useVersao() {
  const [v, setV] = useState(null);
  const checar = useCallback(() => api.get("/app/versao", { params: { versao: APP_VERSION, plataforma: platVersao() } }).then((r) => {
    APP_VERSAO.publicada_em = r.data.atual?.publicada_em || "";
    setV(r.data);
    return r.data;
  }).catch(() => null), []);
  useEffect(() => {
    let t;
    checar().then((d) => { t = setInterval(checar, (d?.intervalo_min || 30) * 60000); });
    const vis = () => document.visibilityState === "visible" && checar();
    document.addEventListener("visibilitychange", vis);
    return () => { clearInterval(t); document.removeEventListener("visibilitychange", vis); };
  }, [checar]);
  return v;
}

const evento = (tipo, numero) => api.post("/app/versao-evento", { tipo, numero, plataforma: platVersao(), versao_instalada: APP_VERSION }).catch(() => {});

// Computador: sem aviso/cobrança; o service worker novo é ativado em silêncio e a página recarrega já na versão mais recente.
function useAtualizacaoSilenciosa() {
  useEffect(() => {
    const sw = navigator.serviceWorker;
    if (!sw) return undefined;
    let recarregou = false;
    const onChange = () => { if (!recarregou && sw.controller) { recarregou = true; window.location.reload(); } };
    sw.addEventListener("controllerchange", onChange);
    const verificar = () => sw.getRegistration().then((reg) => {
      if (!reg) return;
      const ativar = (w) => w && w.postMessage("SKIP_WAITING");
      ativar(reg.waiting);
      reg.addEventListener("updatefound", () => { const n = reg.installing; n?.addEventListener("statechange", () => n.state === "installed" && ativar(n)); });
      reg.update().catch(() => {});
    }).catch(() => {});
    verificar();
    const t = setInterval(verificar, 30 * 60 * 1000);
    return () => { clearInterval(t); sw.removeEventListener("controllerchange", onChange); };
  }, []);
}

function AvisoDesktop() {
  useAtualizacaoSilenciosa();
  return null;
}

export default function AvisoVersao() {
  return ehCelular() ? <AvisoCelular /> : <AvisoDesktop />;
}

function AvisoCelular() {
  const v = useVersao();
  const [adiada, setAdiada] = useState(sessionStorage.getItem(ADIADO));
  const vis = v?.nova && (v.bloqueado || adiada !== v.nova.numero) ? `${v.nova.numero}|${v.bloqueado}` : "";
  useEffect(() => { if (vis) { const [n, b] = vis.split("|"); evento(b === "true" ? "bloqueio_exibido" : "exibido", n); } }, [vis]);
  if (!v?.nova) return null;
  const n = v.nova;
  const botao = <Button onClick={() => { evento("atualizar", n.numero); atualizarWeb(); }} data-testid="aviso-versao-atualizar"><RefreshCw className="mr-1 h-4 w-4" />Atualizar agora</Button>;
  if (v.bloqueado) return (
    <div className="fixed inset-0 z-[100] grid place-items-center bg-background p-6" data-testid="versao-bloqueio">
      <div className="max-w-md space-y-4 text-center">
        <Download className="mx-auto h-10 w-10 text-primary" />
        <h2 className="font-display text-2xl font-bold">Atualize o app para continuar</h2>
        {v.motivo_bloqueio && <p className="text-sm text-amber-700" data-testid="versao-bloqueio-motivo">{v.motivo_bloqueio}</p>}
        <p className="text-sm text-muted-foreground">Versão instalada {APP_VERSION} · nova versão {n.numero} (publicada em {dBR(n.publicada_em)}).</p>
        {n.notas && <p className="whitespace-pre-line rounded-lg bg-secondary p-3 text-left text-sm">{n.notas}</p>}
        {botao}
      </div>
    </div>
  );
  if (adiada === n.numero) return null;
  const depois = () => { evento("adiado", n.numero); sessionStorage.setItem(ADIADO, n.numero); setAdiada(n.numero); };
  return (
    <Dialog open onOpenChange={(o) => !o && depois()}>
      <DialogContent className="max-w-md" data-testid="aviso-versao">
        <DialogHeader><DialogTitle>Nova versão {n.numero} disponível – publicada em {dBR(n.publicada_em)}</DialogTitle></DialogHeader>
        <p className="text-xs text-muted-foreground">Você está na versão {APP_VERSION}.{v.adiamentos_max ? ` "Lembrar depois" usado ${v.adiamentos || 0} de ${v.adiamentos_max} vezes.` : ""}</p>
        {n.notas && <p className="whitespace-pre-line text-sm">{n.notas}</p>}
        <div className="flex justify-end gap-2"><Button variant="ghost" onClick={depois} data-testid="aviso-versao-depois">Lembrar depois</Button>{botao}</div>
      </DialogContent>
    </Dialog>
  );
}
