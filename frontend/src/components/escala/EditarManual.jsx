import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { br } from "@/lib/escala";
import { Card, NativeSelect } from "@/components/Kit";
import { DateField } from "@/components/Inputs";
import { Button } from "@/components/ui/button";

const SIT = { rascunho: "Rascunho", publicada: "Publicada" };

// Menu de Escalas → "Editar escala manualmente": escolher a escala (filtro produto/local/período) e abrir a grade
export default function EditarManual() {
  const [lista, setLista] = useState([]);
  const [locais, setLocais] = useState([]);
  const [produtos, setProdutos] = useState([]);
  const [f, setF] = useState({ produto: "", local: "", de: "", ate: "" });
  useEffect(() => { api.get("/escalas-salvas").then((r) => setLista(r.data)); api.get("/plantao-locais").then((r) => setLocais(r.data)); api.get("/produtos").then((r) => setProdutos(r.data)).catch(() => {}); }, []);
  const prods = produtos.filter((p) => locais.some((l) => l.empreendimento_id === p.id)).map((p) => [p.id, p.nome]);
  const lid = (e) => e.local_ids || [];
  const vis = lista.filter((e) => (!f.local || lid(e).includes(f.local)) && (!f.produto || locais.some((l) => lid(e).includes(l.id) && l.empreendimento_id === f.produto))
    && (!f.de || e.fim >= f.de) && (!f.ate || e.inicio <= f.ate));
  const abrir = (e) => { window.location.href = `/escala?aba=montar&editar=${e.id}&st=${e.status}&vista=manual`; };
  const s = (k) => (v) => setF((x) => ({ ...x, [k]: v }));
  return (
    <Card className="space-y-3 p-4" data-testid="editar-manual">
      <h3 className="font-display text-lg font-semibold">Editar escala manualmente</h3>
      <div className="flex flex-wrap items-end gap-3">
        <NativeSelect label="Produto" value={f.produto} onChange={s("produto")} options={prods.map(([id, n]) => ({ value: id, label: n }))} placeholder="Todos" testid="em-produto" className="w-52" />
        <NativeSelect label="Local" value={f.local} onChange={s("local")} options={locais.map((l) => ({ value: l.id, label: l.nome }))} placeholder="Todos" testid="em-local" className="w-52" />
        <DateField label="De" value={f.de} onChange={s("de")} testid="em-de" />
        <DateField label="Até" value={f.ate} onChange={s("ate")} testid="em-ate" />
      </div>
      <ul className="divide-y">{vis.map((e) => (
        <li key={e.id} className="flex items-center justify-between gap-2 py-2 text-sm" data-testid={`em-escala-${e.id}`}>
          <span><b>{e.nome}</b> · {br(e.inicio)} a {br(e.fim)} · {SIT[e.status] || e.status}{e.copia_id ? " · alterações pendentes" : ""}</span>
          <Button size="sm" onClick={() => abrir(e)} data-testid={`em-abrir-${e.id}`}>Abrir na grade</Button>
        </li>))}
        {!vis.length && <li className="py-2 text-sm text-muted-foreground">Nenhuma escala encontrada.</li>}</ul>
    </Card>);
}
