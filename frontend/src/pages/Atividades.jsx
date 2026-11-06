import { useEffect, useState } from "react";
import { api, fmtDateTime } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { PageHead, Card, Empty } from "@/components/Kit";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";

const FILTROS = [["", "Todos"], ["lote", "Lotes"], ["reserva", "Reservas"], ["aprovacao", "Aprovações"], ["cliente", "Clientes"], ["tabela", "Tabelas"], ["contrato", "Contratos"]];

export default function Atividades() {
  const { can } = useAuth();
  const [ev, setEv] = useState("");
  const [items, setItems] = useState([]);
  const [aud, setAud] = useState([]);
  useEffect(() => { api.get("/activities", { params: { event: ev || undefined } }).then((r) => setItems(r.data)); }, [ev]);
  useEffect(() => { can("auditoria.ver") && api.get("/audit").then((r) => setAud(r.data)); }, []); // eslint-disable-line
  return (
    <div data-testid="atividades-page">
      <PageHead title="Atividades" sub="Feed de eventos da imobiliária e log de auditoria." />
      <Tabs defaultValue="feed">
        <TabsList className="mb-4">
          <TabsTrigger value="feed">Feed</TabsTrigger>
          {can("auditoria.ver") && <TabsTrigger value="audit" data-testid="tab-auditoria">Auditoria</TabsTrigger>}
        </TabsList>
        <TabsContent value="feed">
          <div className="mb-4 flex flex-wrap gap-2">
            {FILTROS.map(([k, l]) => (
              <button key={k} onClick={() => setEv(k)} data-testid={`feed-filter-${k || "todos"}`} className={`rounded-full border px-3 py-1 text-xs font-semibold ${ev === k ? "bg-primary text-white" : "bg-card"}`}>{l}</button>
            ))}
          </div>
          <Card className="p-0">
            {items.length === 0 && <div className="p-6"><Empty>Sem atividades.</Empty></div>}
            {items.map((a) => (
              <div key={a.id} className="flex items-start gap-3 border-b px-5 py-3 last:border-0">
                <span className="mt-1.5 h-2 w-2 rounded-full bg-amber-500" />
                <div className="flex-1"><p className="text-sm font-semibold">{a.title}</p><p className="text-sm text-muted-foreground">{a.message}</p></div>
                <span className="whitespace-nowrap text-xs text-muted-foreground">{fmtDateTime(a.created_at)}</span>
              </div>
            ))}
          </Card>
        </TabsContent>
        <TabsContent value="audit">
          <Card className="overflow-x-auto p-0">
            <table className="w-full text-sm">
              <thead className="bg-secondary/60 text-left text-xs uppercase text-muted-foreground"><tr><th className="px-4 py-2">Quando</th><th className="px-4 py-2">Quem</th><th className="px-4 py-2">Ação</th><th className="px-4 py-2">Detalhes</th></tr></thead>
              <tbody>
                {aud.map((a) => (
                  <tr key={a.id} className="border-t align-top">
                    <td className="whitespace-nowrap px-4 py-2 tabular">{fmtDateTime(a.created_at)}</td>
                    <td className="px-4 py-2">{a.actor_name}</td>
                    <td className="px-4 py-2 font-mono text-xs">{a.action}</td>
                    <td className="max-w-md truncate px-4 py-2 font-mono text-[11px] text-muted-foreground" title={JSON.stringify(a.details)}>{JSON.stringify(a.details)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
