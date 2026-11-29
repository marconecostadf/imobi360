import { useEffect, useState } from "react";
import { Smartphone } from "lucide-react";
import { api } from "@/lib/api";
import { isIOS, plataforma } from "@/version";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { ComoInstalar, InstalarAppBtn, ambiente } from "@/components/InstalarApp";

// Oferta de instalação no CELULAR pelo navegador: agora instala o PWA (Android direto; iPhone com passo a passo). O APK não é mais oferecido.
const KEY = "luh_install_oferta_em";
export const celularNoNavegador = () => plataforma() === "web" && /android|iphone|ipad|ipod/i.test(navigator.userAgent);
const evento = (e, extra = {}) => api.post("/app/instalacao-evento", { evento: e, plataforma: isIOS() ? "ios" : "android", tipo: "pwa", ...extra }).catch(() => {});

let abrirExterno = null;
export const abrirOfertaInstalacao = () => abrirExterno?.();

export default function OfertaInstalacao() {
  const [open, setOpen] = useState(false);
  useEffect(() => {
    if (!celularNoNavegador()) { if (plataforma() !== "web") evento("acesso_app"); return; }
    abrirExterno = () => { setOpen(true); evento("oferta_exibida"); };
    if (Date.now() - Number(localStorage.getItem(KEY) || 0) > 3 * 86400000) { setOpen(true); evento("oferta_exibida"); }
  }, []);
  const depois = () => { localStorage.setItem(KEY, String(Date.now())); setOpen(false); evento("agora_nao"); };
  return (
    <Dialog open={open} onOpenChange={(o) => !o && depois()}>
      <DialogContent className="max-h-[90vh] max-w-md overflow-y-auto" data-testid="oferta-instalacao">
        <DialogHeader><DialogTitle className="flex items-center gap-2"><Smartphone className="h-5 w-5 text-primary" />Instale o aplicativo Imobi360</DialogTitle></DialogHeader>
        <p className="text-sm text-muted-foreground">Abre em tela cheia pelo ícone, recebe leads, plantões e avisos na hora e guarda a avaliação sem internet.</p>
        <ComoInstalar so={ambiente()} />
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={depois} data-testid="oferta-agora-nao">Agora não</Button>
          {!isIOS() && <InstalarAppBtn soComPedido onEvento={(e) => { evento(e); if (e === "instalou") setOpen(false); }} />}
        </div>
      </DialogContent>
    </Dialog>
  );
}

export function InstalarAppMenu() {
  return null;
}
