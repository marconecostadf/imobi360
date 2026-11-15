import { useEffect, useState } from "react";
import { Download, Smartphone } from "lucide-react";
import { api } from "@/lib/api";
import { isIOS, plataforma } from "@/version";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";

const KEY = "luh_install_oferta_em";
export const celularNoNavegador = () => plataforma() === "web" && /android|iphone|ipad|ipod/i.test(navigator.userAgent);
const evento = (e, extra = {}) => api.post("/app/instalacao-evento", { evento: e, plataforma: isIOS() ? "ios" : "android", ...extra }).catch(() => {});

let abrirExterno = null;
export const abrirOfertaInstalacao = () => abrirExterno?.();

export default function OfertaInstalacao() {
  const [open, setOpen] = useState(false);
  const [apk, setApk] = useState(null);
  const [pwa, setPwa] = useState(null);
  useEffect(() => {
    if (!celularNoNavegador()) { if (plataforma() !== "web") evento("acesso_app"); return; }
    const h = (e) => { e.preventDefault(); setPwa(e); };
    window.addEventListener("beforeinstallprompt", h);
    abrirExterno = () => { setOpen(true); evento("oferta_exibida"); };
    api.get("/app/apk-atual").then((r) => setApk(r.data)).catch(() => {});
    const dias = 3;
    if (Date.now() - Number(localStorage.getItem(KEY) || 0) > dias * 86400000) { setOpen(true); evento("oferta_exibida"); }
    return () => window.removeEventListener("beforeinstallprompt", h);
  }, []);
  const depois = () => { localStorage.setItem(KEY, String(Date.now())); setOpen(false); evento("agora_nao"); };
  const instalar = () => {
    evento("clicou_instalar", { tipo: apk?.link_download ? "apk" : "pwa" });
    if (apk?.link_download && !isIOS()) window.location.href = apk.link_download;
    else pwa?.prompt();
  };
  return (
    <Dialog open={open} onOpenChange={(o) => !o && depois()}>
      <DialogContent className="max-w-md" data-testid="oferta-instalacao">
        <DialogHeader><DialogTitle className="flex items-center gap-2"><Smartphone className="h-5 w-5 text-primary" />Instale o app da Central de Vendas</DialogTitle></DialogHeader>
        <p className="text-sm text-muted-foreground">Instale o app da Central de Vendas no seu celular: receba leads, visitas e avisos na hora.</p>
        {isIOS() ? (
          <p className="rounded-lg bg-secondary p-3 text-sm" data-testid="oferta-ios-passos">No Safari, toque em Compartilhar → "Adicionar à Tela de Início" e abra o app pelo ícone.</p>
        ) : (
          <ol className="list-decimal space-y-1 rounded-lg bg-secondary p-3 pl-8 text-sm" data-testid="oferta-android-passos">
            {apk?.link_download ? <><li>Toque em Baixar{apk.numero ? ` (versão ${apk.numero})` : ""}.</li><li>Abra o arquivo baixado.</li><li>Se o Android pedir, permita instalar apps desta fonte.</li><li>Toque em Instalar e entre com o seu login.</li></>
              : <li>Toque em Instalar app e confirme "Adicionar à tela inicial".</li>}
          </ol>
        )}
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={depois} data-testid="oferta-agora-nao">Agora não</Button>
          {!isIOS() && (apk?.link_download || pwa) && <Button onClick={instalar} data-testid="oferta-instalar"><Download className="mr-1 h-4 w-4" />{apk?.link_download ? "Baixar" : "Instalar app"}</Button>}
        </div>
      </DialogContent>
    </Dialog>
  );
}

export function InstalarAppMenu({ className = "" }) {
  if (!celularNoNavegador()) return null;
  return <Button size="sm" variant="outline" className={className} onClick={abrirOfertaInstalacao} data-testid="menu-instalar-app"><Smartphone className="mr-1 h-4 w-4" />Instalar app</Button>;
}
