import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Card, NativeSelect } from "@/components/Kit";

const DIAS = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"];

// Painel: leads no horário da escala x fora, mapa de calor dia/hora e represados (sem TESTE)
export function LeadsPeriodo() {
  const [dias, setDias] = useState("30");
  const [d, setD] = useState(null);
  const [tr, setTr] = useState(null);
  useEffect(() => { api.get("/relatorios/leads-periodo", { params: { dias } }).then((r) => setD(r.data)).catch(() => setD(null)); api.get("/relatorios/triagem", { params: { dias } }).then((r) => setTr(r.data)).catch(() => setTr(null)); }, [dias]);
  if (!d) return null;
  const max = Math.max(1, ...d.mapa.flat());
  const tot = d.total.escala + d.total.fora;
  return (
    <Card className="mt-6 space-y-3 p-4" data-testid="leads-periodo">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <h3 className="font-bold">Leads por horário da escala</h3>
        <NativeSelect className="w-40" label="Período" value={dias} onChange={setDias} options={[{ value: "7", label: "7 dias" }, { value: "30", label: "30 dias" }, { value: "90", label: "90 dias" }]} testid="leads-periodo-dias" />
      </div>
      <div className="flex flex-wrap gap-4 text-sm" data-testid="leads-periodo-totais">
        <span>No horário da escala: <b data-testid="lp-escala">{d.total.escala}</b></span>
        <span>Fora do horário: <b data-testid="lp-fora">{d.total.fora}</b>{tot ? ` (${Math.round((d.total.fora / tot) * 100)}%)` : ""}</span>
        <span>Represados: <b data-testid="lp-represados">{d.represados.quantidade}</b>{d.represados.tempo_medio_min != null ? ` · tempo médio ${d.represados.tempo_medio_min} min` : ""}</span>
        <span>Decisões: {d.represados.liberados} liberado(s) · {d.represados.mantidos} mantido(s)</span>
      </div>
      {tr && <p className="text-xs" data-testid="lp-triagem">Triagem SDR: <b>{tr.quantidade}</b> lead(s) · aguardando {tr.aguardando} · tempo médio até a ação {tr.tempo_medio_min != null ? `${tr.tempo_medio_min} min` : "—"} · destinos: {Object.entries(tr.destinos).map(([k, v]) => `${k} ${v}`).join(" · ") || "—"}</p>}
      {!!d.fora_destaque.length && <p className="text-xs" data-testid="lp-fora-destaque">Horários fora da escala com mais leads: {d.fora_destaque.map((x) => `${x.hora}h (${x.leads})`).join(" · ")}</p>}
      <div className="overflow-x-auto">
        <table className="text-[10px]" data-testid="lp-mapa">
          <thead><tr><th />{Array.from({ length: 24 }, (_, h) => <th key={h} className="w-6 font-normal">{h}</th>)}</tr></thead>
          <tbody>{d.mapa.map((linha, i) => (
            <tr key={i}><td className="pr-1 font-semibold">{DIAS[i]}</td>
              {linha.map((n, h) => <td key={h} title={`${DIAS[i]} ${h}h: ${n}`} className="h-5 w-6 border border-white text-center" style={{ background: n ? `rgba(220,38,38,${0.15 + 0.85 * (n / max)})` : "#f1f5f9" }}>{n || ""}</td>)}
            </tr>))}</tbody>
        </table>
      </div>
      {!!d.por_roleta.length && <ul className="text-xs" data-testid="lp-por-roleta">{d.por_roleta.map((r) => <li key={r.roleta}>{r.roleta}: {r.escala} na escala · {r.fora} fora</li>)}</ul>}
    </Card>);
}
