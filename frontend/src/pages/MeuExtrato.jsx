import { useEffect, useState } from "react";
import { api, brl } from "@/lib/api";
import { PageHead, Card, Empty } from "@/components/Kit";
import { FUNC, ST_COM } from "@/pages/ContasPagar";
import { ST_PARC, dBR } from "@/pages/BoletosAGerar";

export default function MeuExtrato() {
  const [d, setD] = useState(null);
  useEffect(() => { api.get("/meu-extrato").then((r) => setD(r.data)); }, []);
  if (!d) return null;
  return (
    <div data-testid="meu-extrato-page">
      <PageHead title="Meus Boletos e Comissões" sub={`Extrato de comissões. Próximo dia de pagamento: ${dBR(d.proximo_pagamento)}.`} />
      <div className="mb-4 grid gap-3 sm:grid-cols-5" data-testid="extrato-totais">
        {Object.keys(ST_COM).map((k) => <Card key={k} className="p-4"><p className="text-xs uppercase text-muted-foreground">{ST_COM[k]}</p><p className="text-lg font-semibold tabular" data-testid={`extrato-total-${k}`}>{brl(d.por_status[k] || 0)}</p></Card>)}
      </div>
      {!d.items.length ? <Empty>Nenhuma comissão ainda.</Empty> : (
        <Card className="overflow-x-auto p-0"><table className="w-full text-sm" data-testid="extrato-tabela">
          <thead className="bg-secondary/60 text-left text-xs uppercase"><tr>{["Venda", "Produto", "Cliente", "Função", "Boleto de origem", "Status", "Valor", "Pagamento previsto"].map((h) => <th key={h} className="px-3 py-2">{h}</th>)}</tr></thead>
          <tbody>{d.items.map((c) => <tr key={c.id} className="border-t"><td className="px-3 py-2">#{c.venda_numero}</td><td className="px-3 py-2">{c.produto}</td><td className="px-3 py-2">{c.cliente_nome}</td>
            <td className="px-3 py-2">{FUNC[c.funcao]}{c.tipo === "debito" ? " (débito)" : ""}</td>
            <td className="px-3 py-2">Parcela {c.parcela_n}/{c.parcela_qtd || ""} · {ST_PARC[c.boleto?.status] || "—"} {c.boleto?.invoice_url && <a href={c.boleto.invoice_url} target="_blank" rel="noreferrer" className="text-primary underline">ver</a>}</td>
            <td className="px-3 py-2">{ST_COM[c.status]}</td><td className="px-3 py-2 tabular">{brl(c.valor)}</td><td className="px-3 py-2">{c.status === "paga" ? `pago ${dBR(c.pago_em)}` : dBR(c.data_prevista)}</td></tr>)}</tbody>
        </table></Card>
      )}
    </div>
  );
}
