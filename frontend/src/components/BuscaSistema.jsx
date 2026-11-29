import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Search } from "lucide-react";
import { buscar, opcoes } from "@/lib/buscaSistema";

const CHAVE = (uid) => `busca_recentes_${uid}`;

// "BUSCAR NO SISTEMA" no cabeçalho (Ctrl+K): opções do sistema que o perfil pode acessar
export function BuscaSistema({ nav, pode, uid }) {
  const [q, setQ] = useState("");
  const [open, setOpen] = useState(false);
  const [i, setI] = useState(0);
  const ref = useRef(null);
  const go = useNavigate();
  const lista = opcoes(nav, pode);
  const recentes = (JSON.parse(localStorage.getItem(CHAVE(uid)) || "[]")).map((to) => lista.find((o) => o.to + o.label === to)).filter(Boolean);
  const res = q.trim().length >= 2 ? buscar(lista, q) : recentes;
  useEffect(() => {
    const k = (e) => { if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); ref.current?.focus(); setOpen(true); } };
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, []);
  const abrir = (o) => {
    localStorage.setItem(CHAVE(uid), JSON.stringify([o.to + o.label, ...recentes.map((x) => x.to + x.label).filter((x) => x !== o.to + o.label)].slice(0, 6)));
    setQ(""); setOpen(false); ref.current?.blur(); go(o.to);
  };
  return (
    <div className="relative" data-testid="busca-sistema">
      <div className="flex h-9 items-center gap-2 rounded-full border bg-card px-3">
        <Search className="h-4 w-4 text-muted-foreground" />
        <input ref={ref} value={q} placeholder="Buscar no sistema (Ctrl+K)" className="w-16 bg-transparent text-sm outline-none sm:w-56" data-testid="busca-sistema-input"
          onFocus={() => setOpen(true)} onBlur={() => setTimeout(() => setOpen(false), 150)} onChange={(e) => { setQ(e.target.value); setI(0); setOpen(true); }}
          onKeyDown={(e) => { if (e.key === "ArrowDown") setI((x) => Math.min(x + 1, res.length - 1)); if (e.key === "ArrowUp") setI((x) => Math.max(x - 1, 0)); if (e.key === "Enter" && res[i]) abrir(res[i]); if (e.key === "Escape") ref.current?.blur(); }} />
      </div>
      {open && (res.length > 0 || q.trim().length >= 2) && (
        <div className="absolute right-0 z-50 mt-1 w-80 rounded-xl border bg-card p-1 shadow-lg" data-testid="busca-sistema-resultados">
          {q.trim().length < 2 && <p className="px-3 py-1 text-[11px] font-semibold uppercase text-muted-foreground">Últimas acessadas</p>}
          {res.map((o, k) => (
            <button key={o.to + o.label} type="button" onMouseDown={(e) => e.preventDefault()} onClick={() => abrir(o)} className={`block w-full rounded-lg px-3 py-2 text-left text-sm ${k === i ? "bg-secondary" : ""}`} data-testid={`busca-opcao-${k}`}>
              <span className="font-medium">{o.label}</span>{o.caminho !== o.label && <span className="block text-xs text-muted-foreground">{o.caminho}</span>}
            </button>))}
          {!res.length && <p className="px-3 py-2 text-sm text-muted-foreground" data-testid="busca-sem-resultado">Nenhuma opção encontrada</p>}
        </div>)}
    </div>);
}
