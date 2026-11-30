import { useEffect } from "react";
import { createPortal } from "react-dom";
import { X } from "lucide-react";

// Foto em tela cheia: fecha no X, tocando fora da foto ou com ESC (computador)
export function FotoAmpliada({ src, alt = "Foto", onClose }) {
  useEffect(() => {
    const k = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [onClose]);
  return createPortal(
    <div className="fixed inset-0 z-[200] grid place-items-center bg-black/85 p-4" style={{ pointerEvents: "auto" }} onClick={onClose} data-testid="foto-ampliada">
      <button type="button" onClick={onClose} aria-label="Fechar foto" className="absolute right-3 top-3 grid h-11 w-11 place-items-center rounded-full bg-white/90 text-black shadow transition-colors hover:bg-white" data-testid="foto-ampliada-fechar"><X className="h-6 w-6" /></button>
      <img src={src} alt={alt} className="max-h-[90vh] max-w-full rounded-lg object-contain" onClick={(e) => e.stopPropagation()} data-testid="foto-ampliada-img" />
    </div>, document.body);
}

// Miniatura clicável (imagem) ou link do arquivo (PDF e outros)
export function Miniatura({ src, nome, imagem, onAbrir, testid }) {
  if (!imagem) return <a href={src} target="_blank" rel="noreferrer" className="grid h-20 w-20 place-items-center rounded-lg border bg-secondary p-1 text-center text-[10px] text-primary underline" data-testid={testid}>{nome}</a>;
  return (
    <button type="button" onClick={onAbrir} title={nome} className="h-20 w-20 overflow-hidden rounded-lg border bg-secondary transition-transform hover:scale-105" data-testid={testid}>
      <img src={src} alt={nome} className="h-full w-full object-cover" />
    </button>);
}
