import { Fragment } from "react";
import { brl } from "@/lib/api";
import { Card } from "@/components/Kit";
import { AlertTriangle, XCircle } from "lucide-react";

export default function CalcResult({ r, plano, onPlano, compact }) {
  if (!r) return null;
  return (
    <div className="space-y-4" data-testid="calc-result">
      {r.erros?.length > 0 && <div className="space-y-1 rounded-lg bg-red-50 p-3 text-sm text-red-800" data-testid="calc-erros">{r.erros.map((e) => <p key={e} className="flex gap-2"><XCircle className="mt-0.5 h-4 w-4 shrink-0" />{e}</p>)}</div>}
      {r.alertas?.length > 0 && <div className="space-y-1 rounded-lg bg-amber-50 p-3 text-sm text-amber-900" data-testid="calc-alertas">{r.alertas.map((e) => <p key={e} className="flex gap-2"><AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />{e}</p>)}</div>}
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {[["Valor base", r.valor_base, "calc-valor-base"], ["Valor final", r.valor_final, "calc-valor-final"], ["Entrada / ato", r.entrada?.total, "calc-entrada-total"], ["Saldo / financiamento", r.saldo, "calc-saldo"]].map(([k, v, t]) => (
          <div key={k} className="rounded-lg bg-secondary p-3"><p className="text-[10px] uppercase tracking-wide text-muted-foreground">{k}</p><p className="tabular text-lg font-bold" data-testid={t}>{brl(v)}</p></div>
        ))}
      </div>
      <Card className="p-4">
        <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Entrada — composição e parcelas</h4>
        {r.entrada?.partes?.map((p) => (
          <div key={p.nome} className="border-b py-2 text-sm last:border-0" data-testid={`entrada-parte-${p.nome}`}>
            <div className="flex justify-between"><b>{p.nome}</b><span className="tabular font-semibold">{brl(p.valor)}</span></div>
            <p className="text-xs italic text-muted-foreground">{p.extenso}</p>
            <p className="tabular text-xs">{p.parcelas.map((x) => `${x.n}ª ${brl(x.valor)} em ${x.vencimento} (${x.tipo})`).join(" · ")}</p>
            {p.divisao && <p className="text-xs text-emerald-800">Divisão: {Object.entries(p.divisao).map(([k, v]) => `${k} ${brl(v)}`).join(" · ")}</p>}
          </div>
        ))}
      </Card>
      <Card className="overflow-x-auto p-0">
        <table className="w-full text-sm">
          <thead className="bg-secondary/60 text-left text-xs uppercase text-muted-foreground"><tr><th className="px-3 py-2"></th><th className="px-3 py-2">Plano</th><th className="px-3 py-2">Quadro de parcelas</th><th className="px-3 py-2 text-right">Total</th></tr></thead>
          <tbody>
            {r.planos?.map((p) => (
              <tr key={p.id} className={`cursor-pointer border-t ${plano === p.id ? "bg-emerald-50" : "hover:bg-secondary/40"}`} onClick={() => onPlano?.(p.id)} data-testid={`plano-row-${p.id}`}>
                <td className="px-3 py-2"><input type="radio" readOnly checked={plano === p.id} /></td>
                <td className="px-3 py-2 font-medium">{p.nome}</td>
                <td className="tabular px-3 py-2">{p.series.map((s, i) => <Fragment key={i}>{i > 0 && " + "}<span data-testid={`plano-${p.id}-serie-${i}`}>{s.qtd} × {brl(s.valor)}</span> <span className="text-xs text-muted-foreground">({s.descricao}{s.inicio && `, 1ª ${s.inicio}`})</span></Fragment>)}
                  {p.projecao && <p className="text-[11px] text-muted-foreground">Projeção {p.projecao.indice} {p.projecao.taxa_estimada_aa}% a.a.: última ≈ {brl(p.projecao.ultima_parcela_estimada)} (informativo)</p>}
                </td>
                <td className="tabular px-3 py-2 text-right">{brl(p.total)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
      {!compact && (
        <details className="rounded-lg border p-3 text-sm" open data-testid="calc-memoria">
          <summary className="cursor-pointer font-semibold">Memória de cálculo · Correção: {r.indice}</summary>
          <ol className="mt-2 list-decimal space-y-1 pl-5 font-mono text-xs">{r.memoria?.map((m, i) => <li key={i}>{m}</li>)}</ol>
          {r.cri?.length > 0 && <div className="mt-3 text-xs"><b>Operações CRI (informativo):</b>{r.cri.map((c, i) => <p key={i}>{c.descricao} — parcelamento máx. {c.parcelamento_max}, mín. {c.pct_min_escrituracao}% p/ escrituração</p>)}</div>}
        </details>
      )}
    </div>
  );
}
