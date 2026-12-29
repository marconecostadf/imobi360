import { useEffect, useState } from "react";
import { Link, useParams, useNavigate, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { Plus, FileDown, AlertTriangle } from "lucide-react";
import { api, errMsg, fmtDate, brl, openBlob } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { PageHead, Card, Empty } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import SimulacaoSalva, { Recolhido } from "@/components/SimulacaoSalva";
import { ImprimirBtn } from "@/components/Impressao";
import EnvioOrcamento, { EnvioBadge, LinksPainel, ReenvioBanner } from "@/components/EnvioOrcamento";
import { FiltrosLista, VAZIO, filtrar } from "@/components/FiltrosLista";
import { SituacaoDesconto } from "@/components/AprovacaoDesconto";
import { ClienteSelect } from "@/components/ClienteSelect";

/** Simulação salva sem cliente: o corretor associa depois a um cliente ou lead. */
function AssociarCliente({ o, onDone }) {
  const [clientes, setClientes] = useState([]);
  const [leads, setLeads] = useState([]);
  const [cli, setCli] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { api.get("/people", { params: { tipo: "cliente" } }).then((r) => setClientes(r.data)).catch(() => {}); api.get("/orcamento-leads").then((r) => setLeads(r.data)).catch(() => {}); }, []);
  const salvar = async () => {
    setBusy(true);
    try {
      const { data } = await api.post(`/orcamentos/${o.id}/cliente`, cli.startsWith("lead:") ? { lead_id: cli.slice(5) } : { cliente_id: cli });
      toast.success(`Simulação associada a ${data.cliente_nome}`); onDone();
    } catch (e) { toast.error(errMsg(e)); }
    setBusy(false);
  };
  return (
    <Card className="mb-4" data-testid="orc-associar-cliente">
      <p className="mb-2 text-sm font-semibold">Simulação sem cliente</p>
      <div className="flex flex-col gap-2 sm:flex-row sm:items-end">
        <ClienteSelect value={cli} onChange={setCli} clientes={clientes} leads={leads} label="Associar a um lead ou cliente" testid="orc-associar-select" className="flex-1" />
        <Button className="rounded-full" disabled={!cli || busy} onClick={salvar} data-testid="orc-associar-btn">Associar</Button>
      </div>
    </Card>
  );
}

const STATUS = { valido: "Válido", aguardando_desconto: "Aguardando autorização do gerente", desconto_recusado: "Recusado pelo gerente" };

function Detail({ id }) {
  const { can } = useAuth();
  const nav = useNavigate();
  const [o, setO] = useState(null);
  const [sp, setSp] = useSearchParams();
  const load = () => api.get(`/orcamentos/${id}`).then((r) => setO(r.data));
  useEffect(() => { load(); }, [id]); // eslint-disable-line
  if (!o) return null;
  const escolherLote = () => { if (window.confirm("Esta é uma SIMULAÇÃO POR VALOR, sem lote definido. Para gerar proposta ou reserva, escolha o lote no espelho — o cálculo será refeito com o valor da tabela. Abrir o espelho agora?")) nav(`/espelho?l=${o.loteamento_id}&para=orcamento${o.cliente_id ? `&cli=${o.cliente_id}` : o.lead_id ? `&cli=lead:${o.lead_id}` : ""}`); };
  const decidir = async (aprovar) => { try { await api.post(`/orcamentos/${id}/desconto`, { aprovar }); toast.success("Decisão registrada"); load(); } catch (e) { toast.error(errMsg(e)); load(); } };
  const decide = can("orcamento.autorizar") || (can("desconto.aprovar") && !o.desconto_pedido?.criticas?.length);
  const travada = o.status !== "valido" && !decide; // PDF e impressão só depois da aprovação do pedido
  return (
    <div data-testid="orcamento-detail">
      <PageHead title={`Simulação #${o.numero}`} sub={`${o.cliente_nome || "Sem cliente"} · ${o.loteamento_nome} · ${o.simulacao ? `SIMULAÇÃO POR VALOR – sem lote definido (${brl(o.valor_simulacao)})` : `${o.organizacao} ${o.quadra} Lote ${o.lote}`}`}>
        <Button variant="outline" className="rounded-full" onClick={() => nav("/orcamentos")}>Voltar</Button>
        {can("orcamento.criar") && !o.solicitacao_id && <Button variant="outline" className="rounded-full" onClick={() => nav(`/orcamento/novo?de=${id}`)} data-testid="orc-editar">Editar</Button>}
        {can("propostas.emitir") && o.status === "valido" && <Button variant="outline" className="rounded-full" onClick={() => (o.simulacao ? escolherLote() : !o.cliente_id && o.lead_id ? nav(`/clientes/novo?lead=${o.lead_id}&retorno=${encodeURIComponent(`/propostas/nova?orc=${id}`)}`) : nav(`/propostas/nova?orc=${id}`))} data-testid="orc-emitir-proposta">Emitir proposta</Button>}
        <ImprimirBtn disabled={travada} path={`/imprimir/orcamento/${id}`} testid="orcamento-imprimir-btn" nomePdf={o.pdf_nome || "Orcamento.pdf"} />
        <Button size="icon" disabled={travada} className="justify-center rounded-full" onClick={() => openBlob(`/imprimir/orcamento/${id}`, o.pdf_nome || true)} title="PDF" aria-label="PDF" data-testid="orcamento-pdf-btn"><FileDown className="h-4 w-4" /></Button>
      </PageHead>
      {o.simulacao && <div className="mb-4 rounded-lg border-2 border-dashed border-amber-400 bg-amber-50 px-4 py-2 text-sm font-semibold text-amber-900" data-testid="orc-simulacao-banner">Simulação por valor, sem lote definido. Para proposta ou reserva, escolha o lote.</div>}
      {o.tabela_mudou && <div className="mb-4 flex gap-2 rounded-lg bg-amber-50 p-3 text-sm text-amber-900" data-testid="orc-tabela-mudou"><AlertTriangle className="h-4 w-4" />A tabela deste loteamento mudou desde a emissão. A simulação permanece válida até o vencimento.</div>}
      <div className="mb-4 flex items-center gap-3">
        <span className={`rounded-full px-3 py-1 text-xs font-semibold ${o.vencido ? "bg-red-100 text-red-800" : "bg-secondary"}`} data-testid="orc-status">{o.vencido ? "Vencido" : STATUS[o.status]}</span>
        {!o.vencido && <span className="text-xs text-muted-foreground" data-testid="orc-validade">válida até {fmtDate(o.validade)}</span>}
        {o.vencido && <span className="text-xs text-red-700" data-testid="orc-vencido-aviso">Para gerar proposta, recalcule com a tabela vigente (Editar → Salvar). Simulação vencida é excluída automaticamente 5 dias após o vencimento.</span>}
      </div>
      <SituacaoDesconto o={o} podeDecidir={decide} onDecidir={decidir} recarregar={load} />
      {can("orcamento.criar") && !o.cliente_id && !o.lead_id && !o.solicitacao_id && <AssociarCliente o={o} onDone={load} />}
      <ReenvioBanner o={o} forcar={sp.get("reenviar") === "1"} onSent={() => { setSp({}, { replace: true }); load(); }} />
      {o.status === "valido" && <EnvioOrcamento key={JSON.stringify(o.envio_status)} o={o} />}
      <div className="space-y-10">
        {o.cenarios.map((c, i) => (
          <section key={i}>
            <SimulacaoSalva r={c.resultado} plano={c.plano_id} titulo={c.nome} />
          </section>
        ))}
      </div>
      {o.historico?.length > 0 && (
        <div className="mt-6"><Recolhido titulo={`Histórico de edições (${o.historico.length})`} testid="orc-historico">
          {o.historico.map((h, i) => <p key={i} className="text-sm" data-testid={`orc-historico-${i}`}>{fmtDate(h.data)} · {h.descricao}</p>)}
        </Recolhido></div>
      )}
    </div>
  );
}

export default function Orcamentos() {
  const { id } = useParams();
  const [all, setItems] = useState([]);
  const [f, setF] = useState(VAZIO);
  useEffect(() => { !id && api.get("/orcamentos").then((r) => setItems(r.data)); }, [id]);
  if (id) return <Detail id={id} />;
  const items = filtrar(all, f, (o) => (o.vencido ? "vencido" : o.status), (o) => o.created_at);
  return (
    <div data-testid="orcamentos-page">
      <PageHead title="Simulações">
        <Button asChild className="rounded-full" data-testid="orcamento-new-btn"><Link to="/orcamento/novo"><Plus className="mr-1 h-4 w-4" /> Nova simulação</Link></Button>
      </PageHead>
      <LinksPainel />
      <FiltrosLista f={f} setF={setF} prefix="orcamentos" opcoes={[...Object.entries(STATUS).map(([value, label]) => ({ value, label })), { value: "vencido", label: "Vencido" }]} />
      {items.length === 0 ? <Empty>{all.length ? "Nenhuma simulação com estes filtros." : "Nenhuma simulação ainda."}</Empty> : (
        <Card className="overflow-x-auto p-0">
          <table className="w-full text-sm">
            <thead className="bg-secondary/60 text-left text-xs uppercase text-muted-foreground"><tr>{["#", "Cliente", "Lote", "Corretor", "Entrada", "Validade", "Status", "Envio"].map((h) => <th key={h} className="px-4 py-3">{h}</th>)}</tr></thead>
            <tbody>
              {items.map((o) => (
                <tr key={o.id} className="border-t hover:bg-secondary/30">
                  <td className="px-4 py-3"><Link to={`/orcamentos/${o.id}`} className="font-semibold text-primary hover:underline" data-testid={`orc-link-${o.numero}`}>#{o.numero}</Link></td>
                  <td className="px-4 py-3">{o.cliente_nome || <span className="text-muted-foreground">Sem cliente</span>}</td>
                  <td className="px-4 py-3">{o.loteamento_nome} · {o.simulacao ? <span className="font-semibold text-amber-800">Simulação por valor</span> : `${o.quadra}/${o.lote}`}
                    {o.cenarios.length > 1 && <span className="block text-[11px] text-muted-foreground" data-testid={`orc-cenarios-${o.numero}`}>{o.cenarios.length} cenários: {o.cenarios.map((c) => c.nome).join(" · ")}</span>}</td>
                  <td className="px-4 py-3">{o.corretor_name}</td>
                  <td className="tabular px-4 py-3">{brl(o.cenarios[0]?.resultado?.entrada?.total)}</td>
                  <td className="tabular px-4 py-3">{fmtDate(o.validade)}{o.vencido && <span className="ml-1 text-xs text-red-600">vencido</span>}</td>
                  <td className="px-4 py-3 text-xs">{STATUS[o.status]}{o.tabela_mudou && <span className="ml-1 text-amber-700">· tabela mudou</span>}</td>
                  <td className="px-4 py-3"><EnvioBadge e={o.envio} testid={`orc-envio-${o.numero}`} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}
