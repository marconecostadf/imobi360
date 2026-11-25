import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { NativeSelect } from "@/components/Kit";

const doProduto = (locais, pid) => locais.filter((l) => l.empreendimento_id === pid).sort((a, b) => (Number(a.prioridade) || 99) - (Number(b.prioridade) || 99) || a.nome.localeCompare(b.nome));

// Montagem: PRODUTO → local(is) do plantão recorrente já selecionado(s); trocar o local recarrega os parâmetros (bloco "Parâmetros usados")
export function ProdutoLocal({ locais, produto, setProduto, localIds, setLocalIds }) {
  const [produtos, setProdutos] = useState([]);
  useEffect(() => { api.get("/produtos").then((r) => setProdutos(r.data)).catch(() => {}); }, []);
  const escolher = (pid) => { setProduto(pid); const ls = doProduto(locais, pid); setLocalIds(pid ? (ls.length ? [ls[0].id] : []) : localIds); };
  const lista = produto ? doProduto(locais, produto) : locais;
  return (
    <div className="space-y-2" data-testid="montar-produto-local">
      <NativeSelect label="Produto" value={produto} onChange={escolher} options={produtos.map((p) => ({ value: p.id, label: p.nome }))} placeholder="Todos os locais" testid="montar-produto" className="w-64" />
      {produto && !lista.length && (
        <div className="flex flex-wrap items-center gap-2 rounded-lg bg-amber-50 p-2 text-sm text-amber-900" data-testid="montar-produto-sem-local">
          Este produto não tem local de plantão cadastrado – cadastre em Locais de Plantão
          <Button size="sm" variant="outline" onClick={() => { window.location.href = "/escala?aba=locais"; }} data-testid="montar-produto-ir-locais">Ir para Locais de Plantão</Button>
        </div>)}
      <p className="text-xs font-semibold uppercase text-muted-foreground">Locais{produto ? " do produto" : ""}</p>
      <div className="flex flex-wrap gap-2">{lista.map((l) => (
        <label key={l.id} className="flex items-center gap-2 rounded-lg border px-3 py-1.5 text-sm" data-testid={`montar-local-${l.id}`}>
          <Checkbox checked={localIds.includes(l.id)} onCheckedChange={(v) => setLocalIds(v ? [...localIds, l.id] : localIds.filter((x) => x !== l.id))} data-testid={`montar-local-check-${l.id}`} />{l.nome}</label>))}
        {!locais.length && <p className="text-sm text-muted-foreground">Cadastre locais na aba "Locais e parâmetros".</p>}</div>
    </div>);
}
