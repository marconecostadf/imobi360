import { useEffect, useState } from "react";
import { Hourglass } from "lucide-react";
import { Link } from "react-router-dom";
import { api, fmtDateTime, maskPhone } from "@/lib/api";
import { Card } from "@/components/Kit";
import { casaLead } from "@/lib/leads";
import { DistribuirBtn } from "@/components/Distribuir";

/** Todos os leads aguardando distribuição, com botão rápido de distribuir em cada um. */
export function LeadsAguardando({ onOpen, onCount }) {
  const [rows, setRows] = useState(null);
  const [busca, setBusca] = useState("");
  const load = () => api.get("/leads-aguardando").then((r) => { setRows(r.data); onCount?.(r.data.length); }).catch(() => setRows([]));
  useEffect(() => { load(); }, []);
  if (!rows) return null;
  const vis = rows.filter((l) => casaLead(l, busca));
  return (
    <Card className="p-0" data-testid="leads-aguardando">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b px-4 py-3">
        <p className="text-sm font-semibold">{rows.length} lead(s) aguardando distribuição</p>
        {rows.length > 0 && <input className="h-9 w-full rounded-md border px-3 text-sm sm:w-72" placeholder="Parte do nome ou do telefone" value={busca} onChange={(e) => setBusca(e.target.value)} data-testid="aguardando-busca" />}
      </div>
      {vis.map((l) => (
        <div key={l.id} className="flex flex-wrap items-center justify-between gap-2 border-b px-4 py-2.5 last:border-0" data-testid={`aguardando-${l.id}`}>
          <button className="text-left" onClick={() => onOpen?.(l.id)} data-testid={`aguardando-abrir-${l.id}`}>
            <p className="text-sm font-semibold">{l.nome}</p>
            <p className="text-xs text-muted-foreground">{maskPhone(l.telefone)} · {l.produto?.nome || "sem empreendimento"} · {l.origem || "-"} · desde {fmtDateTime(l.created_at)}</p>
            <p className="text-xs text-amber-700">{l.motivo}{l.espera_min != null && <b className={`ml-2 ${l.espera_min >= 15 ? "text-red-600" : ""}`} data-testid={`aguardando-espera-${l.id}`}>esperando há {l.espera_min >= 60 ? `${Math.floor(l.espera_min / 60)}h${String(l.espera_min % 60).padStart(2, "0")}` : `${l.espera_min} min`}{l.alarme_espera_em ? " · gerente avisado" : ""}</b>}</p>
          </button>
          <DistribuirBtn ids={[l.id]} onDone={load} size="sm" testid={`aguardando-distribuir-${l.id}`} />
        </div>
      ))}
      {rows.length > 0 && !vis.length && <p className="p-6 text-center text-sm text-muted-foreground">Nenhum lead encontrado para "{busca.trim()}".</p>}
      {!rows.length && <p className="p-6 text-center text-sm text-muted-foreground">Nenhum lead aguardando distribuição.</p>}
    </Card>
  );
}

/** Aviso no painel para quem distribui. */
export function AvisoAguardando() {
  const [n, setN] = useState(0);
  useEffect(() => { api.get("/leads-aguardando").then((r) => setN(r.data.length)).catch(() => {}); }, []);
  if (!n) return null;
  return (
    <Link to="/leads?tab=aguardando" className="mb-6 flex items-center gap-3 rounded-xl border-2 border-amber-300 bg-amber-50 p-4 text-sm" data-testid="aviso-leads-aguardando">
      <Hourglass className="h-5 w-5 text-amber-700" /><span><b data-testid="aviso-leads-aguardando-n">{n}</b> lead(s) aguardando distribuição — toque para distribuir</span>
    </Link>
  );
}
