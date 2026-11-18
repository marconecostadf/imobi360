import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Calculator, MessageCircle } from "lucide-react";
import { brl, fmtDate } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { Button } from "@/components/ui/button";
import { EnvioBadge, enviarWhats } from "@/components/EnvioOrcamento";

const STATUS = { valido: "Válido", aguardando_desconto: "Aguardando desconto", desconto_recusado: "Desconto recusado" };

export const urlOrcar = (ld) => `/orcamento/novo?cli=${ld.cliente_id || `lead:${ld.id}`}`;
export const valoresOrc = (o) => [...new Set((o.valores || []).filter((v) => v != null))].map(brl).join(" / ") || "—";
export const podeEnviar = (o) => o.status === "valido" && !o.vencido;

export function OrcarBtn({ ld, testid = "lead-orcar-btn", className = "", onClick }) {
  const { can } = useAuth();
  const nav = useNavigate();
  if (!can("orcamento.criar")) return null;
  return <Button size="sm" variant="outline" className={className} onClick={(e) => { e.stopPropagation(); onClick?.(); nav(urlOrcar(ld)); }} data-testid={testid}><Calculator className="mr-1 h-4 w-4" />Orçar</Button>;
}

function ItemOrc({ o, tel, onSent }) {
  const nav = useNavigate();
  const { user } = useAuth();
  const [busy, setBusy] = useState(false);
  const reenviar = async () => { setBusy(true); if (await enviarWhats(o, tel, user)) onSent?.(); setBusy(false); };
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border p-2 text-sm" data-testid={`lead-orc-${o.id}`}>
      <button type="button" onClick={() => nav(`/orcamentos/${o.id}`)} className="min-w-0 flex-1 text-left hover:underline" data-testid={`lead-orc-${o.id}-abrir`}>
        <b>#{o.numero}</b> · {o.loteamento_nome} · {o.simulacao ? "Simulação por valor" : `Quadra ${o.quadra} Lote ${o.lote}`}
        <span className="tabular block font-semibold" data-testid={`lead-orc-${o.id}-valor`}>{valoresOrc(o)}</span>
        <span className="block text-[11px] text-muted-foreground">{fmtDate(o.created_at)} · {o.corretor_name} · {o.vencido ? "Vencido" : STATUS[o.status] || o.status}</span>
      </button>
      <div className="flex items-center gap-2">
        <EnvioBadge e={o.envio} testid={`lead-orc-${o.id}-envio`} />
        {podeEnviar(o) && <Button size="sm" className="h-7 bg-[#1fa855] px-2 text-xs hover:bg-[#168a45]" disabled={busy || !tel} onClick={reenviar} data-testid={`lead-orc-${o.id}-reenviar`}><MessageCircle className="mr-1 h-3.5 w-3.5" />Reenviar</Button>}
      </div>
    </div>
  );
}

export function OrcamentosLead({ lista, tel, onSent }) {
  return (
    <section data-testid="lead-orcamentos">
      <h4 className="mb-2 font-display font-semibold">Orçamentos ({lista?.length || 0})</h4>
      {!lista?.length ? <p className="text-xs text-muted-foreground" data-testid="lead-orcamentos-vazio">Nenhum orçamento feito para este lead.</p> : (
        <div className="space-y-1.5">{lista.map((o) => <ItemOrc key={o.id} o={o} tel={tel} onSent={onSent} />)}</div>
      )}
      {lista?.some((o) => !podeEnviar(o)) && <p className="mt-1 text-[11px] text-muted-foreground">Reenviar só aparece em orçamentos válidos e dentro da validade.</p>}
    </section>
  );
}
