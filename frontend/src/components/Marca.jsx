import { useEffect, useState } from "react";
import { api, publicFileUrl as fileUrl } from "@/lib/api";

let cache = null;
const subs = new Set();
export const recarregarIdentidade = () => api.get("/public/identidade").then((r) => { cache = r.data; subs.forEach((f) => f(cache)); aplicarIcone(cache); return cache; });

const aplicarIcone = (d) => {
  if (!d?.icone_id) return;
  let l = document.querySelector("link[rel='icon']");
  if (!l) { l = document.createElement("link"); l.rel = "icon"; document.head.appendChild(l); }
  l.href = fileUrl(d.icone_id);
};

export function useIdentidade() {
  const [d, setD] = useState(cache);
  useEffect(() => { subs.add(setD); if (!cache) recarregarIdentidade().catch(() => {}); return () => subs.delete(setD); }, []);
  return d || {};
}

export function Logo({ escuro, className = "h-10", fallback = null, testid = "marca-logo" }) {
  const d = useIdentidade();
  const id = escuro ? d.logo_escuro_id : d.logo_id;
  return id ? <img src={fileUrl(id)} alt="LUH Imóveis" className={`object-contain ${className}`} data-testid={testid} /> : fallback;
}
