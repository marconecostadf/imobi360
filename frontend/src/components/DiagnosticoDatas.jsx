import { useEffect, useState } from "react";
import { api, errMsg, fmtDateTime } from "@/lib/api";
import { Card } from "@/components/Kit";

export function DiagnosticoDatas() {
  const [d, setD] = useState(null);
  const [erro, setErro] = useState("");
  useEffect(() => { api.get("/diagnostico/datas").then((r) => setD(r.data)).catch((e) => setErro(errMsg(e))); }, []);
  if (erro) return <p className="text-sm text-red-600" data-testid="diag-datas-erro">{erro}</p>;
  if (!d) return <p className="text-sm text-muted-foreground">Carregando…</p>;
  return (
    <div className="space-y-4" data-testid="diag-datas">
      <p className="text-sm text-muted-foreground">Somente leitura: agendamentos reais com data/hora vazia ou inválida. Nada é alterado aqui.</p>
      {Object.entries(d).map(([k, g]) => (
        <Card key={k} data-testid={`diag-datas-${k}`}>
          <p className="font-semibold">{g.nome}: <span className={g.invalidos ? "text-red-600" : "text-emerald-700"} data-testid={`diag-datas-${k}-qtd`}>{g.invalidos}</span> com data inválida, de {g.total}</p>
          {g.lista.length > 0 && <div className="mt-2 overflow-auto"><table className="w-full text-xs"><thead><tr className="text-left"><th>Cliente</th><th>Corretor</th><th>Valor gravado</th><th>Origem</th><th>Situação</th><th>Criado em</th></tr></thead>
            <tbody>{g.lista.map((x) => <tr key={x.id} className="border-t" data-testid={`diag-datas-linha-${x.id}`}><td>{x.cliente || "-"}</td><td>{x.corretor || "-"}</td><td className="font-mono">{JSON.stringify(x.valor_gravado ?? null)}</td><td>{x.origem}</td><td>{x.situacao || "-"}</td><td>{fmtDateTime(x.criado_em)}</td></tr>)}</tbody></table></div>}
        </Card>))}
    </div>
  );
}
