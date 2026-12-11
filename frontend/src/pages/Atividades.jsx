import { useEffect, useState } from "react";
import { Search, X } from "lucide-react";
import { api, fmtDateTime } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { PageHead, Card, Empty } from "@/components/Kit";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import LeadDetail from "@/components/LeadDetail";

const FILTROS = [["", "Todos"], ["lote", "Lotes"], ["reserva", "Reservas"], ["aprovacao", "Aprovações"], ["cliente", "Clientes"], ["tabela", "Tabelas"], ["contrato", "Contratos"]];
const TIPOS_LEAD = [["", "Tudo"], ["atribuicao", "Atribuição / roleta"], ["recepcao", "Recebido / 1º atendimento"], ["transferencia", "Transferência / vencido"],
  ["status", "Status"], ["edicao", "Edição de dados"], ["agenda", "Agenda / follow-up"], ["contato", "Contatos e observações"]];
const COR = { atribuicao: "bg-blue-500", recepcao: "bg-emerald-500", transferencia: "bg-orange-500", status: "bg-violet-500", edicao: "bg-rose-500", agenda: "bg-cyan-500", contato: "bg-slate-400" };
const RX = { atribuicao: /atribu|roleta|aceitou|ofert|distribu/i, recepcao: /^recebido por|primeiro atendimento/i, transferencia: /transferi|reatribu|redistribu|voltou para a roleta|vencid/i,
  status: /status|convertido|reativad|encerrad|descart|perdido/i, edicao: /dados do lead|telefone|origem|interesse|produto/i, agenda: /agend|visita|follow-up|remarc/i, contato: /liga|whatsapp|contato|observação|simulação/i };
const corDe = (d) => COR[Object.keys(RX).find((k) => RX[k].test(d || "")) || "contato"];

function Busca({ valor, onChange }) {
  return (
    <div className="relative mb-4 w-full max-w-md">
      <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
      <input value={valor} onChange={(e) => onChange(e.target.value)} placeholder="Buscar por lead, telefone, corretor, quem fez ou o que foi feito…"
        data-testid="atividades-busca" className="h-10 w-full rounded-lg border bg-card pl-9 pr-9 text-sm outline-none focus:ring-2 focus:ring-primary/30" />
      {valor && (
        <button type="button" onClick={() => onChange("")} title="Limpar busca" data-testid="atividades-busca-limpar"
          className="absolute right-2 top-1/2 -translate-y-1/2 rounded-full p-1 text-muted-foreground hover:bg-secondary hover:text-foreground">
          <X className="h-4 w-4" />
        </button>
      )}
    </div>
  );
}

function useDebounce(v, ms = 350) {
  const [d, setD] = useState(v);
  useEffect(() => { const t = setTimeout(() => setD(v), ms); return () => clearTimeout(t); }, [v, ms]);
  return d;
}

export default function Atividades() {
  const { can } = useAuth();
  const verLeads = can("auditoria.ver") || can("leads.gerenciar");
  const [aba, setAba] = useState(verLeads ? "leads" : "feed");
  const [busca, setBusca] = useState("");
  const q = useDebounce(busca.trim());
  const [ev, setEv] = useState("");
  const [tipo, setTipo] = useState("");
  const [items, setItems] = useState([]);
  const [aud, setAud] = useState([]);
  const [leads, setLeads] = useState(null);
  const [lead, setLead] = useState(null);
  useEffect(() => { aba === "feed" && api.get("/activities", { params: { event: ev || undefined, q: q || undefined } }).then((r) => setItems(r.data)); }, [ev, q, aba]);
  useEffect(() => { aba === "audit" && can("auditoria.ver") && api.get("/audit", { params: { q: q || undefined } }).then((r) => setAud(r.data)); }, [q, aba]); // eslint-disable-line
  const carregarLeads = () => { setLeads(null); api.get("/auditoria/leads", { params: { q: q || undefined, tipo: tipo || undefined } }).then((r) => setLeads(r.data)).catch(() => setLeads([])); };
  useEffect(() => { aba === "leads" && verLeads && carregarLeads(); }, [q, tipo, aba]); // eslint-disable-line
  const chip = (ativo) => `rounded-full border px-3 py-1 text-xs font-semibold ${ativo ? "bg-primary text-white" : "bg-card"}`;
  return (
    <div data-testid="atividades-page">
      <PageHead title="Atividades" sub="Feed de eventos, auditoria dos leads e log de auditoria. Ficam guardados por 6 meses." />
      <Tabs value={aba} onValueChange={setAba}>
        <TabsList className="mb-4">
          {verLeads && <TabsTrigger value="leads" data-testid="tab-auditoria-leads">Leads</TabsTrigger>}
          <TabsTrigger value="feed">Feed</TabsTrigger>
          {can("auditoria.ver") && <TabsTrigger value="audit" data-testid="tab-auditoria">Auditoria</TabsTrigger>}
        </TabsList>
        <Busca valor={busca} onChange={setBusca} />
        {verLeads && (
          <TabsContent value="leads">
            <div className="mb-4 flex flex-wrap gap-2">
              {TIPOS_LEAD.map(([k, l]) => (
                <button key={k} onClick={() => setTipo(k)} data-testid={`lead-aud-filtro-${k || "tudo"}`} className={chip(tipo === k)}>{l}</button>
              ))}
            </div>
            <Card className="p-0">
              {leads === null && <div className="p-6 text-sm text-muted-foreground">Carregando…</div>}
              {leads && leads.length === 0 && <div className="p-6"><Empty>Nenhum registro encontrado nos últimos 6 meses.</Empty></div>}
              {leads && leads.map((a, i) => (
                <div key={`${a.lead_id}-${a.data}-${i}`} className="flex items-start gap-3 border-b px-5 py-3 last:border-0" data-testid="lead-aud-item">
                  <span className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${corDe(a.descricao)}`} />
                  <div className="min-w-0 flex-1">
                    <p className="text-sm">
                      <button type="button" onClick={() => setLead(a.lead_id)} className="font-semibold text-primary hover:underline">{a.lead_nome}</button>
                      <span className="text-muted-foreground">{a.produto ? ` · ${a.produto}` : ""}{a.corretor_nome ? ` · corretor: ${a.corretor_nome}` : " · sem corretor"}</span>
                    </p>
                    <p className="text-sm">{a.descricao}</p>
                    <p className="text-xs text-muted-foreground">por {a.usuario || "Sistema"}</p>
                  </div>
                  <span className="whitespace-nowrap text-xs text-muted-foreground">{fmtDateTime(a.data)}</span>
                </div>
              ))}
            </Card>
            {leads && leads.length >= 500 && <p className="mt-2 text-xs text-muted-foreground">Mostrando os 500 registros mais recentes. Use a busca para achar um lead.</p>}
          </TabsContent>
        )}
        <TabsContent value="feed">
          <div className="mb-4 flex flex-wrap gap-2">
            {FILTROS.map(([k, l]) => (
              <button key={k} onClick={() => setEv(k)} data-testid={`feed-filter-${k || "todos"}`} className={chip(ev === k)}>{l}</button>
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
            {aud.length === 0 && <div className="p-6"><Empty>Nenhum registro.</Empty></div>}
            {aud.length > 0 && (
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
            )}
          </Card>
        </TabsContent>
      </Tabs>
      {lead && <LeadDetail id={lead} onClose={() => setLead(null)} onChange={carregarLeads} />}
    </div>
  );
}
