import { useEffect } from "react";
import { createPortal } from "react-dom";
import { ChevronLeft, ChevronRight, Download, X } from "lucide-react";
import { fileUrl, fileDownloadUrl } from "@/lib/api";

export const ehImagem = (a) => !!a?.content_type?.startsWith("image/");
export const ehVideo = (a) => !!a?.content_type?.startsWith("video/");

/** Tela cheia para ver fotos/vídeos ampliados, com Baixar e navegação entre os itens. */
export default function VisualizadorArquivos({ itens, indice, onIndice, onFechar }) {
  const a = indice != null ? itens[indice] : null;
  const total = itens.length;
  const ir = (d) => onIndice((indice + d + total) % total);

  useEffect(() => {
    if (!a) return undefined;
    const tecla = (e) => {
      if (e.key === "Escape") onFechar();
      else if (e.key === "ArrowRight" && total > 1) ir(1);
      else if (e.key === "ArrowLeft" && total > 1) ir(-1);
    };
    window.addEventListener("keydown", tecla);
    const ov = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => { window.removeEventListener("keydown", tecla); document.body.style.overflow = ov; };
  });

  if (!a) return null;
  return createPortal(
    <div className="fixed inset-0 z-[100] flex flex-col bg-black/90" onClick={onFechar} data-testid="arq-visualizador">
      <div className="flex items-center gap-2 p-3 text-white" onClick={(e) => e.stopPropagation()}>
        <span className="min-w-0 flex-1 truncate text-sm">{a.filename}{total > 1 && <span className="ml-2 text-white/60">{indice + 1} de {total}</span>}</span>
        <a href={fileDownloadUrl(a.id)} download={a.filename} className="inline-flex h-9 items-center gap-2 rounded-md bg-white px-3 text-sm font-semibold text-black" data-testid="arq-visualizador-baixar"><Download className="h-4 w-4" /> Baixar</a>
        <button type="button" onClick={onFechar} className="rounded-md p-2 hover:bg-white/10" title="Fechar" data-testid="arq-visualizador-fechar"><X className="h-5 w-5" /></button>
      </div>
      <div className="relative flex min-h-0 flex-1 items-center justify-center p-2 sm:p-6">
        {ehVideo(a)
          ? <video key={a.id} src={fileUrl(a.id)} controls autoPlay className="max-h-full max-w-full" onClick={(e) => e.stopPropagation()} />
          : <img key={a.id} src={fileUrl(a.id)} alt={a.filename} className="max-h-full max-w-full object-contain" onClick={(e) => e.stopPropagation()} />}
        {total > 1 && <>
          <button type="button" onClick={(e) => { e.stopPropagation(); ir(-1); }} className="absolute left-2 top-1/2 -translate-y-1/2 rounded-full bg-white/15 p-2 text-white hover:bg-white/30" title="Anterior"><ChevronLeft className="h-6 w-6" /></button>
          <button type="button" onClick={(e) => { e.stopPropagation(); ir(1); }} className="absolute right-2 top-1/2 -translate-y-1/2 rounded-full bg-white/15 p-2 text-white hover:bg-white/30" title="Próxima"><ChevronRight className="h-6 w-6" /></button>
        </>}
      </div>
    </div>,
    document.body,
  );
}
