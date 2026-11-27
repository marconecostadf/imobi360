import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, errMsg } from "@/lib/api";
import { PageHead, Card, Empty } from "@/components/Kit";

export default function ResumoDiario() {
  const { id } = useParams();
  const [r, setR] = useState(null);
  const [erro, setErro] = useState("");
  useEffect(() => { api.get(id ? `/resumo-diario/${id}` : "/resumo-diario").then((x) => setR(x.data)).catch((e) => setErro(errMsg(e))); }, [id]);
  if (erro) return <Empty>{erro}</Empty>;
  if (!r) return null;
  if (!r.itens) return <Empty>Nenhum resumo diário ainda.</Empty>;
  return (
    <div data-testid="resumo-diario-page">
      <PageHead title="Resumo diário da equipe" sub={`Dia ${r.data.split("-").reverse().join("/")}`} />
      <div className="grid gap-4 lg:grid-cols-2">
        {r.itens.map((it) => (
          <Card key={it.chave} data-testid={`resumo-item-${it.chave}`}>
            <Link to={it.link} className="font-display text-base font-semibold hover:underline" data-testid={`resumo-link-${it.chave}`}>{it.titulo}</Link>
            <ul className="mt-2 space-y-1 text-sm">
              {(it.linhas || []).map((l, i) => <li key={i}><Link to={l.link} className="text-muted-foreground hover:text-foreground hover:underline">{l.texto}</Link></li>)}
              {!(it.linhas || []).length && <li className="text-xs text-muted-foreground">Nada aqui hoje.</li>}
            </ul>
          </Card>
        ))}
      </div>
    </div>
  );
}
