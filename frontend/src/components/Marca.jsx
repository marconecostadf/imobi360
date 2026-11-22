import { useEffect, useState } from "react";
import { api, getImob, publicFileUrl as fileUrl } from "@/lib/api";

let cache = null;
let lidoEm = 0;
const subs = new Set();
// Uma leitura por imobiliária; respostas antigas (de outra imobiliária) são ignoradas
let emCurso = null;
let emCursoImob = null;
export const recarregarIdentidade = () => {
  const im = getImob();
  if (emCurso && emCursoImob === im) return emCurso;
  emCursoImob = im;
  emCurso = api.get("/public/identidade", { params: { t: Date.now() } }).then((r) => {
    if (im !== getImob()) return cache;
    cache = r.data; lidoEm = Date.now(); subs.forEach((f) => f(cache)); aplicarIcone(cache); return cache;
  }).finally(() => { if (emCursoImob === im) emCurso = null; });
  return emCurso;
};
// Celular/PWA fica aberto em segundo plano: renova ao voltar para a tela
window.addEventListener("cv-imob", () => recarregarIdentidade().catch(() => {}));
if (typeof document !== "undefined") document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible" && Date.now() - lidoEm > 30000) recarregarIdentidade().catch(() => {}); });

const aplicarIcone = (d) => {
  if (!d?.icone_id) return;
  let l = document.querySelector("link[rel='icon']");
  if (!l) { l = document.createElement("link"); l.rel = "icon"; document.head.appendChild(l); }
  l.href = fileUrl(d.icone_id);
};

export function useIdentidade() {
  const [d, setD] = useState(cache);
  useEffect(() => { subs.add(setD); if (!cache || Date.now() - lidoEm > 30000) recarregarIdentidade().catch(() => {}); return () => subs.delete(setD); }, []);
  return d || {};
}

export const nomeMarca = () => cache?.nome || "LUH Imóveis";
// Texto da marca: mantém o texto original da LUH; nas outras imobiliárias usa o nome delas
// Troca "LUH IMÓVEIS"/"LUH Imóveis"/"LUH" fixos pelo nome da empresa ligada (igual ao de hoje enquanto for a LUH Imóveis)
export const comMarca = (txt, nome) => {
  const n = nome || "LUH Imóveis";
  return String(txt).replace(/LUH IM[ÓO]VEIS/g, n.toUpperCase()).replace(/LUH Im[óo]veis/g, n).replace(/\bLUH\b/g, n.split(" ")[0].toUpperCase());
};
export function MarcaTxt({ luh = "LUH IMÓVEIS", up = true }) {
  const d = useIdentidade();
  const t = comMarca(luh, d.nome);
  return up || luh !== "LUH IMÓVEIS" ? t : t;
}

export function Logo({ escuro, className = "h-10", fallback = null, testid = "marca-logo" }) {
  const d = useIdentidade();
  const id = escuro ? d.logo_escuro_id : d.logo_id;
  return id ? <img src={fileUrl(id)} alt={d.nome || "Logo"} className={`object-contain ${className}`} data-testid={testid} /> : fallback;
}
