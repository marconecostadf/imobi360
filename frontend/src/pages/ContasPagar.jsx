import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { Download } from "lucide-react";
import { api, errMsg, brl, openBlob, fileUrl } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { PageHead, Card, NativeSelect, TextField, Field, Empty } from "@/components/Kit";
import { DateInput } from "@/components/Inputs";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import { dBR } from "@/pages/BoletosAGerar";

export const FUNC = { corretor: "Corretor", captador: "Captador", supervisor: "Supervisor", gerente: "Gerente", diretor: "Diretor" };
export const ST_COM = { prevista: "Prevista", liberada: "Liberada", agendada: "Agendada", paga: "Paga", cancelada: "Cancelada/Estornada" };
const DIAS = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"];
const qs = (o) => new URLSearchParams(Object.entries(o).filter(([, v]) => v)).toString();
const Totais = ({ t, labels, testid }) => <div className="flex flex-wrap gap-2 text-xs" data-testid={testid}>{Object.entries(t || {}).map(([k, v]) => <span key={k} className="rounded-full bg-secondary px-2 py-1">{(labels && labels[k]) || k || "—"}: <b>{brl(v)}</b></span>)}</div>;

function Lancamentos() {
  const [f, setF] = useState({});
  const [d, setD] = useState(null);
  const [opts, setOpts] = useState({ produtos: [], pessoas: [] });
  useEffect(() => { api.get("/comissoes", { params: f }).then((r) => setD(r.data)); }, [JSON.stringify(f)]); // eslint-disable-line
  useEffect(() => {
    api.get("/loteamentos").then((r) => setOpts((o) => ({ ...o, produtos: r.data.map((l) => ({ value: l.id, label: l.nome })) })));
    api.get("/users/options").then((r) => setOpts((o) => ({ ...o, pessoas: r.data.map((u) => ({ value: u.id, label: u.name })) }))).catch(() => {});
  }, []);
  return <>
    <Card className="mb-4 grid gap-3 sm:grid-cols-3 lg:grid-cols-7">
      <NativeSelect label="Função" value={f.funcao || ""} onChange={(v) => setF({ ...f, funcao: v })} placeholder="Todas" options={Object.entries(FUNC).map(([value, label]) => ({ value, label }))} testid="cp-filtro-funcao" />
      <NativeSelect label="Pessoa" value={f.pessoa_id || ""} onChange={(v) => setF({ ...f, pessoa_id: v })} placeholder="Todas" options={opts.pessoas} testid="cp-filtro-pessoa" />
      <TextField label="Venda nº" value={f.venda || ""} onChange={(v) => setF({ ...f, venda: v })} testid="cp-filtro-venda" />
      <NativeSelect label="Produto" value={f.produto || ""} onChange={(v) => setF({ ...f, produto: v })} placeholder="Todos" options={opts.produtos} testid="cp-filtro-produto" />
      <NativeSelect label="Status" value={f.status || ""} onChange={(v) => setF({ ...f, status: v })} placeholder="Todos" options={Object.entries(ST_COM).map(([value, label]) => ({ value, label }))} testid="cp-filtro-status" />
      <Field label="De"><DateInput value={f.de || ""} onChange={(v) => setF({ ...f, de: v })} testid="cp-filtro-de" /></Field>
      <Field label="Até"><DateInput value={f.ate || ""} onChange={(v) => setF({ ...f, ate: v })} testid="cp-filtro-ate" /></Field>
    </Card>
    {d && <div className="mb-3 space-y-2"><Totais t={d.por_status} labels={ST_COM} testid="cp-totais-status" /><Totais t={d.por_funcao} labels={FUNC} testid="cp-totais-funcao" /><Totais t={d.por_pessoa} testid="cp-totais-pessoa" />
      <div className="flex gap-2">{["xlsx", "pdf"].map((fm) => <Button key={fm} size="sm" variant="outline" onClick={() => openBlob(`/comissoes/exportar?${qs({ ...f, formato: fm })}`)} data-testid={`cp-exportar-${fm}`}><Download className="mr-1 h-4 w-4" />{fm === "xlsx" ? "Excel" : "PDF"}</Button>)}</div></div>}
    {d && (!d.items.length ? <Empty>Nenhum lançamento.</Empty> : <TabelaCom items={d.items} />)}
  </>;
}

export const TabelaCom = ({ items }) => (
  <Card className="overflow-x-auto p-0"><table className="w-full text-sm" data-testid="cp-tabela">
    <thead className="bg-secondary/60 text-left text-xs uppercase"><tr>{["Pessoa", "Função", "Venda", "Produto", "Cliente", "Parcela", "Status", "Valor", "Pagamento previsto"].map((h) => <th key={h} className="px-3 py-2">{h}</th>)}</tr></thead>
    <tbody>{items.map((c) => <tr key={c.id} className="border-t" data-testid={`cp-row-${c.id}`}><td className="px-3 py-2">{c.pessoa_nome}</td><td className="px-3 py-2">{FUNC[c.funcao]}{c.tipo === "debito" ? " (débito)" : ""}</td>
      <td className="px-3 py-2">#{c.venda_numero}</td><td className="px-3 py-2">{c.produto}</td><td className="px-3 py-2">{c.cliente_nome}</td><td className="px-3 py-2">{c.parcela_n}/{c.parcela_qtd || ""}</td>
      <td className="px-3 py-2">{ST_COM[c.status]}{c.lote_numero ? ` (lote #${c.lote_numero})` : ""}{c.revisar && <span className="ml-1 rounded bg-red-100 px-1.5 py-0.5 text-[11px] font-semibold text-red-800" title={c.revisar_motivo || ""} data-testid={`cp-revisar-${c.id}`}>{c.revisar}</span>}</td><td className="px-3 py-2 tabular">{brl(c.valor)}</td><td className="px-3 py-2">{dBR(c.data_prevista)}</td></tr>)}</tbody>
  </table></Card>
);

function LoteDia({ onCriado }) {
  const [data, setData] = useState("");
  const [pv, setPv] = useState(null);
  const [sel, setSel] = useState([]);
  const [rev, setRev] = useState(false);
  const load = () => api.get("/lotes/preview", { params: { data } }).then((r) => { setPv(r.data); setSel(r.data.pessoas.flatMap((p) => p.itens.map((i) => i.id))); setRev(false); }).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { load(); }, [data]); // eslint-disable-line
  if (!pv) return null;
  const pend = pv.pendencias;
  const fechar = async () => { try { const { data: d } = await api.post("/lotes", { data: pv.data, comissao_ids: sel, revisado: rev }); toast.success(`Lote #${d.numero} montado`); onCriado(); } catch (e) { toast.error(errMsg(e)); } };
  return <>
    <div className="mb-3 flex flex-wrap items-end gap-3"><Field label="Dia de pagamento"><DateInput value={data || pv.data} onChange={setData} testid="lote-data" /></Field><span className="text-sm text-muted-foreground">({pv.dia}; carência {pv.cfg.carencia_dias} dias; nota {pv.cfg.pct_nota}%)</span></div>
    {(pend.qtd > 0 || pend.sem_pix.length > 0) && (
      <Card className="mb-4 border-amber-300 bg-amber-50" data-testid="lote-pendencias">
        <p className="font-semibold">Pendências de semanas anteriores</p>
        <p className="text-sm">{pend.qtd} comissão(ões) em atraso, total {brl(pend.total)}{pend.pessoas.length ? ` — ${pend.pessoas.join(", ")}` : ""}. {pend.erros ? `${pend.erros} pagamento(s) com erro. ` : ""}</p>
        {pend.sem_pix.length > 0 && <p className="text-sm font-semibold text-red-700">Sem chave Pix (complete o cadastro): {pend.sem_pix.join(", ")}</p>}
        {pend.acumuladas.length > 0 && <p className="text-sm">Abaixo do mínimo acumuladas há várias semanas: {pend.acumuladas.join(", ")}</p>}
        {pend.qtd > 0 && <label className="mt-2 flex items-center gap-2 text-sm"><Switch checked={rev} onCheckedChange={setRev} data-testid="lote-revisado" />Revisei as pendências</label>}
      </Card>
    )}
    {!pv.pessoas.length ? <Empty>Nenhuma comissão liberada para este dia.</Empty> : pv.pessoas.map((p) => (
      <Card key={p.pessoa_id} className="mb-2" data-testid={`lote-pessoa-${p.pessoa_id}`}>
        <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
          <b>{p.pessoa_nome} <span className="font-normal text-muted-foreground">({p.funcoes.map((f) => FUNC[f]).join(", ")})</span></b>
          <span>Pix: {p.pix || <span className="text-red-600">sem chave</span>} · bruto {brl(p.credito)} − nota {brl(p.desconto_nota)} − retenções {brl(p.retencao)} {p.debitos ? `+ débitos ${brl(p.debitos)}` : ""} = <b>{brl(p.liquido)}</b>{p.abaixo_minimo ? " (abaixo do mínimo — acumula)" : ""}</span>
        </div>
        <div className="mt-1 space-y-0.5 text-xs">{p.itens.map((i) => (
          <label key={i.id} className="flex items-center gap-2"><input type="checkbox" checked={sel.includes(i.id)} onChange={() => setSel(sel.includes(i.id) ? sel.filter((x) => x !== i.id) : [...sel, i.id])} data-testid={`lote-item-${i.id}`} />
            Venda #{i.venda_numero} · {i.cliente_nome} · parcela {i.parcela_n} · {FUNC[i.funcao]} · {brl(i.valor)} · liberada {dBR(i.liberada_em)}{i.atrasada && <span className="rounded bg-red-100 px-1 font-semibold text-red-700">Atrasada</span>}</label>
        ))}</div>
      </Card>
    ))}
    {pv.pessoas.length > 0 && <Button className="mt-2" disabled={pend.qtd > 0 && !rev} onClick={fechar} data-testid="lote-fechar">Fechar lote</Button>}
  </>;
}

function Lotes() {
  const { can } = useAuth();
  const [ls, setLs] = useState([]);
  const load = () => api.get("/lotes").then((r) => setLs(r.data));
  useEffect(() => { load(); }, []);
  const act = async (fn, msg) => { try { const { data } = await fn(); toast.success(typeof msg === "function" ? msg(data) : msg); load(); } catch (e) { toast.error(errMsg(e)); } };
  const upload = (lid, pessoa_id) => {
    const inp = document.createElement("input"); inp.type = "file";
    inp.onchange = () => { const fd = new FormData(); fd.append("comprovante", inp.files[0]); fd.append("pessoa_id", pessoa_id || ""); act(() => api.post(`/lotes/${lid}/pagar-manual`, fd), "Pagamento registrado"); };
    inp.click();
  };
  if (!ls.length) return <Empty>Nenhum lote.</Empty>;
  return ls.map((l) => (
    <Card key={l.id} className="mb-3" data-testid={`lote-${l.numero}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm"><b>Lote #{l.numero}</b> · {dBR(l.data)} · {l.pessoas.length} pessoa(s) · {brl(l.total)} · <span className="rounded-full bg-secondary px-2 text-xs font-semibold" data-testid={`lote-status-${l.numero}`}>{l.status}</span>
          <span className="text-xs text-muted-foreground"> · montado por {l.montado_por}{l.aprovado_por ? ` · aprovado por ${l.aprovado_por}` : ""}</span></p>
        <div className="flex flex-wrap gap-2">
          {["xlsx", "pdf"].map((fm) => <Button key={fm} size="sm" variant="outline" onClick={() => openBlob(`/lotes/${l.id}/exportar?formato=${fm}`)} data-testid={`lote-exp-${fm}-${l.numero}`}>{fm === "xlsx" ? "Excel" : "PDF"}</Button>)}
          {l.status === "montado" && can("lotes.aprovar") && <Button size="sm" onClick={() => act(() => api.post(`/lotes/${l.id}/aprovar`), "Lote aprovado")} data-testid={`lote-aprovar-${l.numero}`}>Aprovar</Button>}
          {["aprovado", "parcial"].includes(l.status) && can("lotes.aprovar") && <>
            <Button size="sm" variant="outline" onClick={() => upload(l.id)} data-testid={`lote-pagar-manual-${l.numero}`}>Comprovante do lote (pagar todos)</Button>
            <Button size="sm" variant="outline" onClick={() => act(() => api.post(`/lotes/${l.id}/pagar-asaas`), (d) => `${d.enviados} Pix enviado(s)${d.sem_pix.length ? ` · sem chave Pix: ${d.sem_pix.join(", ")}` : ""}${d.erros.length ? ` · com erro (voltaram para Liberada): ${d.erros.join("; ")}` : ""}`)} data-testid={`lote-pagar-asaas-${l.numero}`}>Pagar via Pix Asaas</Button></>}
          {l.pessoas.every((p) => p.status === "pendente") && <Button size="sm" variant="ghost" onClick={() => act(() => api.delete(`/lotes/${l.id}`), "Lote desfeito")} data-testid={`lote-desfazer-${l.numero}`}>Desfazer</Button>}
        </div>
      </div>
      <table className="mt-2 w-full table-fixed text-xs"><tbody>{l.pessoas.map((p) => (
        <tr key={p.pessoa_id} className="border-t"><td className="py-1">{p.pessoa_nome}</td><td>{p.funcoes.map((f) => FUNC[f]).join(", ")}</td><td>{p.pix || "sem Pix"}</td><td className="tabular">{brl(p.liquido)}</td>
          <td>{p.status}{p.erro && p.status !== "pago" ? ` — ${p.erro}` : ""}{p.comprovante_id && <a href={fileUrl(p.comprovante_id)} target="_blank" rel="noreferrer" className="ml-1 text-primary underline" data-testid={`lote-comprovante-${p.pessoa_id}`}>comprovante</a>}</td>
          <td className="text-right">{["aprovado", "parcial"].includes(l.status) && ["pendente", "erro"].includes(p.status) && can("lotes.aprovar") && <Button size="sm" variant="ghost" onClick={() => upload(l.id, p.pessoa_id)} data-testid={`lote-pagar-pessoa-${l.numero}-${p.pessoa_id}`}>Anexar comprovante</Button>}</td></tr>
      ))}</tbody></table>
    </Card>
  ));
}

function Atrasadas() {
  const [f, setF] = useState({ dias: 0 });
  const [it, setIt] = useState([]);
  useEffect(() => { api.get("/comissoes/atrasadas", { params: f }).then((r) => setIt(r.data)); }, [JSON.stringify(f)]); // eslint-disable-line
  return <>
    <div className="mb-3 grid gap-3 sm:grid-cols-3">
      <NativeSelect label="Função" value={f.funcao || ""} onChange={(v) => setF({ ...f, funcao: v })} placeholder="Todas" options={Object.entries(FUNC).map(([value, label]) => ({ value, label }))} testid="atr-filtro-funcao" />
      <TextField label="Atraso mínimo (dias)" type="number" value={String(f.dias)} onChange={(v) => setF({ ...f, dias: Number(v) || 0 })} testid="atr-filtro-dias" />
    </div>
    {!it.length ? <Empty>Nenhuma comissão em atraso.</Empty> : <Card className="p-0"><table className="w-full text-sm" data-testid="atr-tabela"><tbody>{it.map((c) => <tr key={c.id} className="border-t"><td className="px-3 py-2">{c.pessoa_nome}</td><td>{FUNC[c.funcao]}</td><td>#{c.venda_numero}</td><td className="tabular">{brl(c.valor)}</td><td>previsto {dBR(c.data_prevista)}</td><td className="font-semibold text-red-600">{c.dias_atraso} dias</td></tr>)}</tbody></table></Card>}
  </>;
}

function Parametros() {
  const [c, setC] = useState(null);
  useEffect(() => { api.get("/config/financeiro").then((r) => setC(r.data)); }, []);
  if (!c) return null;
  const n = (k) => (v) => setC({ ...c, [k]: v });
  const salvar = () => api.put("/config/financeiro", { ...c, ...Object.fromEntries(["dia_pagamento", "carencia_dias", "semanas_acumulo_alerta", "boletos_dias_antes"].map((k) => [k, parseInt(c[k], 10) || 0])),
    ...Object.fromEntries(["valor_minimo", "pct_nota", "retencao_pct", "multa_pct", "juros_pct_mes"].map((k) => [k, Number(c[k]) || 0])) }).then(() => toast.success("Parâmetros salvos")).catch((e) => toast.error(errMsg(e)));
  return (
    <Card className="grid gap-3 sm:grid-cols-3" data-testid="fin-parametros">
      <NativeSelect label="Dia de pagamento" value={String(c.dia_pagamento)} onChange={n("dia_pagamento")} options={DIAS.map((d, i) => ({ value: String(i), label: d }))} allowEmpty={false} testid="fin-dia" />
      <TextField label="Carência após o pagamento do cliente (dias)" type="number" value={String(c.carencia_dias)} onChange={n("carencia_dias")} testid="fin-carencia" />
      <TextField label="Valor mínimo para pagamento (R$)" type="number" value={String(c.valor_minimo)} onChange={n("valor_minimo")} testid="fin-minimo" />
      <TextField label="Desconto da nota fiscal (%) — todos" type="number" value={String(c.pct_nota)} onChange={n("pct_nota")} testid="fin-nota" />
      <TextField label="Outras retenções (%)" type="number" value={String(c.retencao_pct)} onChange={n("retencao_pct")} testid="fin-retencao" />
      <TextField label="Alerta de acumulado abaixo do mínimo (semanas)" type="number" value={String(c.semanas_acumulo_alerta)} onChange={n("semanas_acumulo_alerta")} testid="fin-semanas" />
      <NativeSelect label="Forma de pagamento padrão" value={c.forma_padrao} onChange={n("forma_padrao")} allowEmpty={false} options={[{ value: "manual", label: "Manual com comprovante" }, { value: "asaas", label: "Pix via Asaas" }]} testid="fin-forma" />
      <NativeSelect label="Gerar boletos aprovados" value={c.boletos_quando} onChange={n("boletos_quando")} allowEmpty={false} options={[{ value: "imediato", label: "Imediatamente" }, { value: "dias_antes", label: "X dias antes do vencimento" }]} testid="fin-boletos-quando" />
      {c.boletos_quando === "dias_antes" && <TextField label="Dias antes do vencimento" type="number" value={String(c.boletos_dias_antes)} onChange={n("boletos_dias_antes")} testid="fin-dias-antes" />}
      <TextField label="Multa por atraso (%)" type="number" value={String(c.multa_pct)} onChange={n("multa_pct")} testid="fin-multa" />
      <TextField label="Juros ao mês (%)" type="number" value={String(c.juros_pct_mes)} onChange={n("juros_pct_mes")} testid="fin-juros" />
      <label className="flex items-center gap-2 text-sm"><Switch checked={c.exigir_aprovacao_lote} onCheckedChange={n("exigir_aprovacao_lote")} data-testid="fin-aprovacao" />Exigir aprovação do lote</label>
      <div className="sm:col-span-3"><Button onClick={salvar} data-testid="fin-salvar">Salvar parâmetros</Button></div>
    </Card>
  );
}

export default function ContasPagar() {
  const [sp, setSp] = useSearchParams();
  const aba = sp.get("aba") || "lancamentos";
  const [k, setK] = useState(0);
  return (
    <div data-testid="contas-pagar-page">
      <PageHead title="Contas a Pagar – Comissões" sub="Todos os participantes: corretor, captador, supervisor, gerente e diretor. Prevista → Liberada → Agendada → Paga." />
      <Tabs value={aba} onValueChange={(v) => setSp({ aba: v })}>
        <TabsList className="mb-4">{[["lancamentos", "Lançamentos"], ["lote", "Lote do dia"], ["lotes", "Histórico de lotes"], ["atrasadas", "Comissões em atraso"], ["parametros", "Parâmetros"]].map(([v, l]) => <TabsTrigger key={v} value={v} data-testid={`cp-aba-${v}`}>{l}</TabsTrigger>)}</TabsList>
        <TabsContent value="lancamentos"><Lancamentos /></TabsContent>
        <TabsContent value="lote"><LoteDia key={k} onCriado={() => { setK(k + 1); setSp({ aba: "lotes" }); }} /></TabsContent>
        <TabsContent value="lotes"><Lotes /></TabsContent>
        <TabsContent value="atrasadas"><Atrasadas /></TabsContent>
        <TabsContent value="parametros"><Parametros /></TabsContent>
      </Tabs>
    </div>
  );
}
