import { useEffect, useState } from "react";
import { Camera, MapPin } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ehCelular } from "@/lib/whats";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";

// Explica o motivo ANTES do pedido de permissão do aparelho (câmera e localização). Uma vez por aparelho; se bloqueado, ensina a liberar.
const TXT = {
  camera: { t: "Permitir a câmera", d: "O Imobi360 usa a câmera só quando você pede uma foto: documentos do cliente, fotos do imóvel na avaliação e selfies de confirmação. Na próxima tela, toque em PERMITIR.", I: Camera },
  plantao: { t: "Permitir a localização", d: "A localização é usada só quando você toca em \"Estou no plantão\", para conferir que você está no local do plantão. Na próxima tela, toque em PERMITIR.", I: MapPin },
  local: { t: "Permitir a localização", d: "A localização é usada só quando você toca em \"Usar minha localização\", para gravar o endereço exato do imóvel na avaliação. Na próxima tela, toque em PERMITIR.", I: MapPin },
};
const BLOQ = "Está bloqueada neste aparelho. Para liberar: toque no cadeado ao lado do endereço (ou Configurações do aparelho → Apps → Imobi360/Chrome → Permissões) e permita.";
const chave = (t) => `perm_explicada_${t}`;
let abrir = null;

async function estado(tipo) {
  try { return (await navigator.permissions.query({ name: tipo === "local" || tipo === "plantao" ? "geolocation" : "camera" })).state; } catch { return "prompt"; }
}
export async function explicar(tipo) {
  const st = await estado(tipo);
  if (st === "granted" || (st === "prompt" && localStorage.getItem(chave(tipo)))) return true;
  if (!abrir) return true;
  return new Promise((ok) => abrir({ tipo, bloqueado: st === "denied", ok }));
}

export function PermissaoExplica() {
  const [p, setP] = useState(null);
  useEffect(() => {
    abrir = setP;
    // inputs de câmera (capture) de qualquer tela: explica antes de abrir
    const clique = (e) => {
      const inp = e.target?.closest?.("label")?.querySelector?.("input[type=file][capture]") || (e.target?.matches?.("input[type=file][capture]") ? e.target : null);
      if (!inp || inp.dataset.permOk === "1" || !ehCelular()) return; // no computador o "capture" é ignorado (abre a seleção de arquivo, sem permissão)
      if (localStorage.getItem(chave("camera")) && !bloqueada) return;
      e.preventDefault(); e.stopPropagation();
      explicar("camera").then((ok) => { if (ok) { inp.dataset.permOk = "1"; inp.click(); setTimeout(() => { delete inp.dataset.permOk; }, 0); } });
    };
    let bloqueada = false; // estado da câmera acompanhado ao vivo: se bloquearem depois, o clique mostra como liberar
    navigator.permissions?.query({ name: "camera" }).then((st) => { bloqueada = st.state === "denied"; st.onchange = () => { bloqueada = st.state === "denied"; }; }).catch(() => {});
    document.addEventListener("click", clique, true);
    return () => { abrir = null; document.removeEventListener("click", clique, true); };
  }, []);
  if (!p) return null;
  const { t, d, I } = TXT[p.tipo];
  const fim = (ok) => { if (ok && !p.bloqueado) localStorage.setItem(chave(p.tipo), "1"); p.ok(ok && !p.bloqueado); setP(null); };
  return (
    <Dialog open onOpenChange={() => fim(false)}>
      <DialogContent className="max-w-sm" data-testid="permissao-explica">
        <DialogHeader><DialogTitle className="flex items-center gap-2"><I className="h-5 w-5 text-primary" />{t}</DialogTitle></DialogHeader>
        <p className="text-sm" data-testid="permissao-texto">{p.bloqueado ? BLOQ : d}</p>
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={() => fim(false)} data-testid="permissao-agora-nao">{p.bloqueado ? "Fechar" : "Agora não"}</Button>
          {!p.bloqueado && <Button onClick={() => fim(true)} data-testid="permissao-continuar">Continuar</Button>}
        </div>
      </DialogContent>
    </Dialog>);
}
