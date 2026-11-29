import { EsteAparelho } from "@/components/EsteAparelho";
import { useEffect, useState } from "react";
import { Search } from "lucide-react";
import { api } from "@/lib/api";
import { PageHead, NativeSelect } from "@/components/Kit";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { NotifItem, useAbrirNotif } from "@/components/NotifItem";
import { DateField } from "@/components/Inputs";

export default function Notificacoes() {
  const [f, setF] = useState({ tipo: "", de: "", ate: "", q: "", lidas: "", prioridade: "" });
  const [page, setPage] = useState(1);
  const [d, setD] = useState({ items: [], total: 0, tipos: {} });
  const load = () => api.get("/notifications", { params: { ...f, page, limit: 20 } }).then((r) => setD(r.data)).catch(() => {});
  useEffect(() => { load(); }, [f.tipo, f.de, f.ate, f.lidas, f.prioridade, page]); // eslint-disable-line
  const abrir = useAbrirNotif(load);
  const set = (k) => (v) => { setPage(1); setF({ ...f, [k]: v }); };
  const pags = Math.max(1, Math.ceil(d.total / 20));
  return (
    <div data-testid="notificacoes-page">
      <PageHead title="Notificações" sub="Histórico completo dos seus avisos.">
        <Button variant="outline" className="rounded-full" onClick={() => api.post("/notifications/read-all").then(() => { load(); window.dispatchEvent(new Event("notif-changed")); })} data-testid="notificacoes-ler-todas">Marcar todas como lidas</Button>
      </PageHead>
      <EsteAparelho />
      <Card className="mb-4 flex flex-wrap items-end gap-3 p-4">
        <NativeSelect className="w-52" label="Tipo" value={f.tipo} onChange={set("tipo")} placeholder="Todos os tipos" options={Object.entries(d.tipos).map(([value, label]) => ({ value, label }))} testid="notificacoes-tipo" />
        <NativeSelect className="w-40" label="Prioridade" value={f.prioridade} onChange={set("prioridade")} placeholder="Todas" options={Object.entries(d.prioridades || {}).map(([value, label]) => ({ value, label }))} testid="notificacoes-prioridade" />
        <NativeSelect className="w-36" label="Situação" value={f.lidas} onChange={set("lidas")} placeholder="Todas" options={[{ value: "nao", label: "Não lidas" }, { value: "sim", label: "Lidas" }]} testid="notificacoes-lidas" />
        <DateField className="w-40" label="De" value={f.de} onChange={set("de")} testid="notificacoes-de" />
        <DateField className="w-40" label="Até" value={f.ate} onChange={set("ate")} testid="notificacoes-ate" />
        <form className="flex w-full gap-2 sm:w-auto sm:flex-1" onSubmit={(e) => { e.preventDefault(); setPage(1); load(); }}>
          <Input placeholder="Buscar no título ou texto" value={f.q} onChange={(e) => setF({ ...f, q: e.target.value })} data-testid="notificacoes-busca" />
          <Button type="submit" variant="outline" data-testid="notificacoes-buscar"><Search className="h-4 w-4" /></Button>
        </form>
      </Card>
      <Card className="p-0">
        {d.items.map((n) => <NotifItem key={n.id} n={n} onOpen={abrir} testid={`notificacoes-item-${n.id}`} />)}
        {!d.items.length && <p className="p-8 text-center text-sm text-muted-foreground" data-testid="notificacoes-vazio">Nenhuma notificação encontrada.</p>}
      </Card>
      <div className="mt-3 flex items-center justify-between text-sm">
        <span data-testid="notificacoes-total">{d.total} notificação(ões)</span>
        <div className="flex items-center gap-2">
          <Button size="sm" variant="outline" disabled={page <= 1} onClick={() => setPage(page - 1)} data-testid="notificacoes-anterior">Anterior</Button>
          <span>{page}/{pags}</span>
          <Button size="sm" variant="outline" disabled={page >= pags} onClick={() => setPage(page + 1)} data-testid="notificacoes-proxima">Próxima</Button>
        </div>
      </div>
    </div>
  );
}
