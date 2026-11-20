import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Logo } from "@/components/Marca";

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
