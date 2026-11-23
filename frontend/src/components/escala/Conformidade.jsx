const COR = { CUMPRIDA: "bg-emerald-100 text-emerald-800", QUEBRADA: "bg-red-100 text-red-700", "NÃO SE APLICA": "bg-muted text-muted-foreground" };

export function Conformidade({ itens }) {
  if (!itens?.length) return null;
  return (
    <details className="rounded-lg border p-3 text-xs" open={itens.some((i) => i.status === "QUEBRADA")} data-testid="conformidade">
      <summary className="cursor-pointer font-semibold">Relatório de conformidade ({itens.filter((i) => i.status === "QUEBRADA").length} regra(s) quebrada(s))</summary>
      <ul className="mt-2 space-y-1.5">
        {itens.map((i, k) => (
          <li key={i.regra} data-testid={`conformidade-${k}`}>
            <span className={`mr-2 rounded px-1.5 py-0.5 font-bold ${COR[i.status]}`} data-testid={`conformidade-status-${k}`}>{i.status}</span>
            <b>{i.regra}</b> <span className="text-muted-foreground">({i.tipo})</span>
            {i.ocorrencias.slice(0, 8).map((o, j) => <p key={j} className="ml-4 text-muted-foreground">• {o.onde} – {o.quem}. Motivo: {o.motivo}</p>)}
            {i.ocorrencias.length > 8 && <p className="ml-4 text-muted-foreground">+{i.ocorrencias.length - 8} ocorrência(s)</p>}
          </li>
        ))}
      </ul>
    </details>
  );
}
