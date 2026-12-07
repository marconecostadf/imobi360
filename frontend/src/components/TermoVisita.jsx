import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { FileSignature, FileDown } from "lucide-react";
import { api, errMsg, BASE, fmtDateTime } from "@/lib/api";
import { Button } from "@/components/ui/button";

/** Abre o termo de visita já preenchido (cliente, corretor, imóvel, data e hora) para o cliente assinar na tela. */
export function TermoVisitaBtn({ leadId, agendaId, size = "sm", className = "", label = "Termo de visita" }) {
  const nav = useNavigate();
  const [busy, setBusy] = useState(false);
  const abrir = async (e) => {
    e?.stopPropagation();
    setBusy(true);
    try {
      const { data } = await api.post("/termos-visita", { lead_id: leadId || null, agenda_id: agendaId || null });
      nav(data.url);
    } catch (err) { toast.error(errMsg(err)); setBusy(false); }
  };
  return (
    <Button size={size} variant="outline" className={`border-emerald-700 text-emerald-800 ${className}`} onClick={abrir} disabled={busy} data-testid={`termo-visita-btn-${agendaId || leadId}`}>
      <FileSignature className="mr-1 h-4 w-4" />{busy ? "Abrindo…" : label}
    </Button>
  );
}

/** Termos de visita do lead (assinados e pendentes). */
export function TermosVisitaLead({ leadId, reload }) {
  const [rows, setRows] = useState([]);
  useEffect(() => { api.get("/termos-visita", { params: { lead_id: leadId } }).then((r) => setRows(r.data)).catch(() => setRows([])); }, [leadId, reload]);
  if (!rows.length) return null;
  return (
    <div className="space-y-1" data-testid="lead-termos-visita">
      <p className="text-xs font-semibold uppercase text-muted-foreground">Termos de visita</p>
      {rows.map((t) => (
        <div key={t.id} className="flex items-center justify-between gap-2 rounded-lg border p-2 text-xs">
          <span>{t.imovel?.nome}{t.imovel?.unidade ? ` · ${t.imovel.unidade}` : ""} · {t.status === "assinado" ? `assinado em ${fmtDateTime(t.assinado_em)}` : "aguardando assinatura"}</span>
          {t.pdf ? <a href={`${BASE}/api/public/termo-visita/${t.token}/pdf`} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 font-semibold text-primary hover:underline" data-testid={`lead-termo-pdf-${t.id}`}><FileDown className="h-3 w-3" />PDF</a>
            : <a href={`/visita/${t.token}`} className="font-semibold text-primary hover:underline" data-testid={`lead-termo-abrir-${t.id}`}>Assinar</a>}
        </div>
      ))}
    </div>
  );
}
