import { useEffect, useState } from "react";
import { Search, X } from "lucide-react";
import { api } from "@/lib/api";
import { norm } from "@/lib/buscaSistema";

// "BUSCAR CLIENTE (nome ou telefone)": busca no servidor, respeitando a visibilidade do kanban
export function useBuscaCliente(corr) {
  const [q, setQ] = useState("");
  const [res, setRes] = useState(null);
  const [rev, setRev] = useState(0);
  useEffect(() => {
    if (q.trim().length < 2) { setRes(null); return undefined; }
    let vivo = true;
    const t = setTimeout(() => api.get("/crm/buscar", { params: { q, ...(corr ? { corretor_id: corr } : {}) } }).then((r) => { if (vivo) setRes({ q, ...r.data }); }).catch(() => { if (vivo) setRes({ q, leads: [], total: 0 }); }), 250);
    return () => { vivo = false; clearTimeout(t); };
  }, [q, corr, rev]);
  const mover = (lid, etapa) => setRes((r) => r && { ...r, leads: r.leads.map((l) => (l.id === lid ? { ...l, crm_etapa: etapa } : l)) });
  return { q, setQ, res, ativa: q.trim().length >= 2, mover, refresh: () => setRev((x) => x + 1) };
}

export function BuscaCliente({ b, filtro = () => true }) {
  const n = b.res ? b.res.leads.filter(filtro).length : 0;
  return (
    <div className="flex flex-wrap items-center gap-2">
      <div className="flex h-9 w-72 items-center gap-2 rounded-full border bg-card px-3" data-testid="crm-busca-cliente">
        <Search className="h-4 w-4 text-muted-foreground" />
        <input value={b.q} onChange={(e) => b.setQ(e.target.value)} placeholder="BUSCAR CLIENTE (nome ou telefone)" className="flex-1 bg-transparent text-sm outline-none" data-testid="crm-busca-cliente-input" />
        {b.q && <button type="button" onClick={() => b.setQ("")} data-testid="crm-busca-cliente-limpar" aria-label="Limpar"><X className="h-4 w-4" /></button>}
      </div>
      {b.ativa && b.res && <span className="text-sm font-semibold" data-testid="crm-busca-total">{n ? `${n} cliente${n > 1 ? "s" : ""} encontrado${n > 1 ? "s" : ""}` : b.res.total ? "Nenhum cliente encontrado com os filtros aplicados" : `Nenhum cliente encontrado para '${b.res.q}'`}</span>}
    </div>);
}

// Destaca o trecho encontrado (tokens do nome ou final do telefone)
export function Realce({ texto, busca, campo }) {
  if (!busca || busca.campo !== campo || !texto) return texto || null;
  if (campo === "telefone") {
    const i = texto.replace(/\D/g, "").lastIndexOf(busca.trecho);
    if (i < 0) return texto;
    let n = -1, ini = -1, fim = -1;
    [...texto].forEach((c, k) => { if (/\d/.test(c)) { n += 1; if (n === i) ini = k; if (n === i + busca.trecho.length - 1) fim = k; } });
    return <>{texto.slice(0, ini)}<mark className="rounded bg-yellow-200 px-0.5">{texto.slice(ini, fim + 1)}</mark>{texto.slice(fim + 1)}</>;
  }
  const n = norm(texto);
  const marc = new Array(texto.length).fill(false);
  busca.trecho.forEach((t) => { let i = n.indexOf(t); while (i >= 0) { for (let k = i; k < i + t.length; k += 1) marc[k] = true; i = n.indexOf(t, i + t.length); } });
  const partes = [];
  [...texto].forEach((c, k) => { const ult = partes[partes.length - 1]; if (ult && ult.m === marc[k]) ult.t += c; else partes.push({ t: c, m: marc[k] }); });
  return partes.map((p, k) => (p.m ? <mark key={k} className="rounded bg-yellow-200 px-0.5">{p.t}</mark> : <span key={k}>{p.t}</span>));
}

// Zoom SOMENTE da área do kanban: 50%–100% (100% é o máximo), salvo por usuário neste dispositivo
export function useZoomKanban(uid) {
  const k = `kanban_zoom_${uid}`;
  const [z, setZ] = useState(() => Number(localStorage.getItem(k)) || 100);
  const set = (v) => { const x = Math.max(50, Math.min(100, v)); setZ(x); localStorage.setItem(k, String(x)); };
  return [z, set];
}

export function ZoomKanban({ z, setZ }) {
  const b = "h-8 rounded-full border px-3 text-sm font-semibold disabled:opacity-40";
  return (
    <div className="flex items-center gap-1" data-testid="crm-zoom">
      <button type="button" className={b} disabled={z <= 50} onClick={() => setZ(z - 10)} data-testid="crm-zoom-menos" aria-label="Diminuir zoom">–</button>
      <span className="w-12 text-center text-sm tabular-nums" data-testid="crm-zoom-valor">{z}%</span>
      <button type="button" className={b} disabled={z >= 100} onClick={() => setZ(z + 10)} data-testid="crm-zoom-mais" aria-label="Aumentar zoom">+</button>
      <button type="button" className={b} disabled={z === 100} onClick={() => setZ(100)} data-testid="crm-zoom-restaurar">RESTAURAR</button>
    </div>);
}
