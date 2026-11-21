import { useEffect, useState } from "react";
import { api, BASE, getImob } from "@/lib/api";
import { Logo, useIdentidade } from "@/components/Marca";

let contato = null;
function useContato() {
  const [c, setC] = useState(contato);
  useEffect(() => {
    const ler = () => api.get("/public/contato").then((r) => { contato = r.data; setC(r.data); }).catch(() => {});
    if (!contato) ler();
    window.addEventListener("cv-imob", ler);
    return () => window.removeEventListener("cv-imob", ler);
  }, []);
  return c || {};
}
function Nome() {
  const c = useContato();
  return <span className="font-display text-lg font-bold text-emerald-900" data-testid="public-marca-nome">{c.nome || c.razao_social || ""}</span>;
}
const fallback = <Nome />;

const setLink = (rel, href, extra = {}) => {
  let l = document.querySelector(`link[rel='${rel}']`);
  const antes = l ? l.getAttribute("href") : null;
  if (!l) { l = document.createElement("link"); l.rel = rel; document.head.appendChild(l); }
  Object.entries(extra).forEach(([k, v]) => l.setAttribute(k, v));
  l.setAttribute("href", href);
  return () => (antes ? l.setAttribute("href", antes) : l.remove());
};

// Páginas abertas pelo CLIENTE: favicon, ícone de atalho, manifesto e título da aba da imobiliária (telas internas seguem Imobi360)
export function usePublicMarca(assunto) {
  const nome = useIdentidade().nome || "";
  useEffect(() => {
    const im = getImob();
    const q = `?${im ? `imob=${encodeURIComponent(im)}&` : ""}inicio=${encodeURIComponent(window.location.pathname)}`;
    // ícones do Imobi360 do index.html saem enquanto o cliente está na página pública (voltam ao sair)
    const extras = [...document.querySelectorAll("link[rel='icon']")].slice(1);
    extras.forEach((l) => l.parentNode.removeChild(l));
    const fs = [setLink("icon", `${BASE}/api/public/icone/32.png${q}`, { type: "image/png", sizes: "32x32" }),
      setLink("apple-touch-icon", `${BASE}/api/public/icone/180.png${q}`), setLink("manifest", `${BASE}/api/public/manifest.webmanifest${q}`)];
    return () => { fs.forEach((f) => f()); extras.forEach((l) => document.head.appendChild(l)); };
  }, [window.location.pathname]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!nome) return undefined;
    const antes = document.title;
    document.title = assunto ? `${nome} – ${assunto}` : nome;
    return () => { document.title = antes; };
  }, [nome, assunto]);
}

export function PublicHeader({ className = "" }) {
  return (
    <header className={`flex items-center justify-center border-b bg-white/95 px-4 py-3 ${className}`} data-testid="public-header">
      <Logo className="h-9" fallback={fallback} testid="public-header-logo" />
    </header>
  );
}

export function PublicFooter() {
  const c = useContato();
  const end = typeof c.endereco === "object" && c.endereco ? Object.values(c.endereco).filter(Boolean).join(", ") : c.endereco;
  return (
    <footer className="mt-10 border-t bg-white px-4 py-6 text-center text-xs text-muted-foreground" data-testid="public-footer">
      <div className="mb-2 flex justify-center"><Logo className="h-8" fallback={fallback} testid="public-footer-logo" /></div>
      {(c.nome || c.razao_social) && (c.nome || c.razao_social).toLowerCase() !== "luh imóveis" && <p className="font-semibold text-foreground">{c.nome || c.razao_social}</p>}
      <p>{[c.telefone && `Tel. ${c.telefone}`, c.whatsapp && `WhatsApp ${c.whatsapp}`, end, c.creci && `CRECI ${c.creci}`].filter(Boolean).join(" · ")}</p>
    </footer>
  );
}
