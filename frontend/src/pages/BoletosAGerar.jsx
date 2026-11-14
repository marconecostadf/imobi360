import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api, errMsg, brl } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { PageHead, Card, NativeSelect, TextField, Field, Empty } from "@/components/Kit";
import { DateInput } from "@/components/Inputs";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";

export const ST_PARC = { aguardando_boleto: "Aguardando geração de boleto", solicitado: "Aguardando aprovação", aprovado: "Aprovado (gera antes do vencimento)", erro: "Erro ao gerar",
  boleto_gerado: "Boleto gerado", vencido: "Vencida", pago: "Paga", cancelado: "Cancelada", estornado: "Estornada", consulta: "Consulta" };
export const dBR = (s) => (!s ? "" : s.length > 10 ? new Date(s).toLocaleDateString("pt-BR") : s.split("-").reverse().join("/"));

export default function BoletosAGerar() {
  const { can } = useAuth();
  const [f, setF] = useState({ status: "aguardando_boleto" });
  const [items, setItems] = useState([]);
  const [sel, setSel] = useState([]);
  const [opts, setOpts] = useState({ produtos: [], corretores: [] });
  const [recusa, setRecusa] = useState(false);
  const [motivo, setMotivo] = useState("");
  const [edit, setEdit] = useState(null);
  const load = () => api.get("/boletos-a-gerar", { params: f }).then((r) => { setItems(r.data); setSel([]); });
  useEffect(() => { load(); }, [JSON.stringify(f)]); // eslint-disable-line
  useEffect(() => {
    api.get("/loteamentos").then((r) => setOpts((o) => ({ ...o, produtos: r.data.map((l) => ({ value: l.id, label: l.nome })) })));
    api.get("/users/options").then((r) => setOpts((o) => ({ ...o, corretores: r.data.map((u) => ({ value: u.id, label: u.name })) }))).catch(() => {});
  }, []);
  const act = async (fn, msg) => { try { const { data } = await fn(); toast.success(msg(data)); load(); } catch (e) { toast.error(errMsg(e)); } };
  const toggle = (id) => setSel(sel.includes(id) ? sel.filter((x) => x !== id) : [...sel, id]);
  const vendas = items.reduce((acc, i) => { (acc[i.venda_id] ||= { ...i, parcelas: [] }).parcelas.push(i); return acc; }, {});
  return (
    <div data-testid="boletos-page">
      <PageHead title="Boletos a Gerar" sub="Solicite (financeiro/gerente), aprove e gere no Asaas os boletos da parte da imobiliária. O corretor não solicita boletos." />
      <Card className="mb-4 grid gap-3 sm:grid-cols-3 lg:grid-cols-6">
        <NativeSelect label="Situação" value={f.status} onChange={(v) => setF({ ...f, status: v })} placeholder="Todas" options={["aguardando_boleto", "solicitado", "aprovado", "erro", "boleto_gerado", "vencido"].map((k) => ({ value: k, label: ST_PARC[k] }))} testid="bol-filtro-status" />
        <NativeSelect label="Produto" value={f.produto || ""} onChange={(v) => setF({ ...f, produto: v })} placeholder="Todos" options={opts.produtos} testid="bol-filtro-produto" />
        <NativeSelect label="Corretor" value={f.corretor_id || ""} onChange={(v) => setF({ ...f, corretor_id: v })} placeholder="Todos" options={opts.corretores} testid="bol-filtro-corretor" />
        <Field label="Venda de"><DateInput value={f.venda_de || ""} onChange={(v) => setF({ ...f, venda_de: v })} testid="bol-filtro-venda-de" /></Field>
        <Field label="Vencimento de"><DateInput value={f.venc_de || ""} onChange={(v) => setF({ ...f, venc_de: v })} testid="bol-filtro-venc-de" /></Field>
        <Field label="Vencimento até"><DateInput value={f.venc_ate || ""} onChange={(v) => setF({ ...f, venc_ate: v })} testid="bol-filtro-venc-ate" /></Field>
      </Card>
      <div className="mb-3 flex flex-wrap gap-2">
        {can("boletos.solicitar") && <Button disabled={!sel.length} onClick={() => act(() => api.post("/boletos/solicitar", { parcela_ids: sel }), (d) => `${d.solicitados} boleto(s) solicitados`)} data-testid="bol-solicitar">Solicitar boletos ({sel.length})</Button>}
        {can("boletos.aprovar") && <Button variant="outline" disabled={!sel.length} onClick={() => act(() => api.post("/boletos/decidir", { parcela_ids: sel, acao: "aprovar" }), (d) => `${d.processados} aprovados, ${d.gerados} gerados no Asaas`)} data-testid="bol-aprovar">Aprovar e gerar</Button>}
        {can("boletos.aprovar") && <Button variant="outline" className="text-red-600" disabled={!sel.length} onClick={() => setRecusa(true)} data-testid="bol-recusar">Recusar</Button>}
      </div>
      {!items.length ? <Empty>Nenhuma parcela nesta situação.</Empty> : Object.values(vendas).map((v) => (
        <Card key={v.venda_id} className="mb-3" data-testid={`bol-venda-${v.venda_numero}`}>
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
            <p className="text-sm font-semibold">Venda #{v.venda_numero} · {v.cliente_nome} · {v.loteamento_nome} Q{v.quadra} L{v.lote} · {v.corretor_nome} · vendida em {dBR(v.venda_em)}</p>
            <Button size="sm" variant="ghost" onClick={() => setSel([...new Set([...sel, ...v.parcelas.map((p) => p.id)])])} data-testid={`bol-sel-venda-${v.venda_numero}`}>Selecionar todas</Button>
          </div>
          <table className="w-full text-sm"><tbody>{v.parcelas.map((p) => (
            <tr key={p.id} className="border-t">
              <td className="w-8 py-1"><input type="checkbox" checked={sel.includes(p.id)} onChange={() => toggle(p.id)} data-testid={`bol-check-${p.id}`} /></td>
              <td>{p.parte} {p.n}/{p.qtd}</td><td className="tabular">{brl(p.valor)}</td><td>{dBR(p.vencimento)}</td>
              <td><span className="rounded-full bg-secondary px-2 text-xs">{ST_PARC[p.status]}</span>{p.erro && <span className="ml-1 text-xs text-red-600">{p.erro}</span>}</td>
              <td className="text-xs text-muted-foreground">{p.historico?.slice(-1)[0]?.acao} {p.historico?.slice(-1)[0]?.usuario}</td>
              <td className="text-right">{can("boletos.aprovar") && ["aguardando_boleto", "solicitado", "aprovado", "erro"].includes(p.status) && <Button size="sm" variant="ghost" onClick={() => setEdit({ ...p })} data-testid={`bol-editar-${p.id}`}>Editar</Button>}
                {p.invoice_url && <a className="text-xs text-primary underline" href={p.invoice_url} target="_blank" rel="noreferrer">boleto</a>}</td>
            </tr>
          ))}</tbody></table>
        </Card>
      ))}
      <Dialog open={recusa} onOpenChange={setRecusa}>
        <DialogContent><DialogHeader><DialogTitle>Recusar boletos</DialogTitle></DialogHeader>
          <TextField label="Motivo" value={motivo} onChange={setMotivo} testid="bol-recusa-motivo" />
          <DialogFooter><Button disabled={!motivo.trim()} onClick={() => { setRecusa(false); act(() => api.post("/boletos/decidir", { parcela_ids: sel, acao: "recusar", motivo }), () => "Recusados"); setMotivo(""); }} data-testid="bol-recusa-confirmar">Confirmar</Button></DialogFooter>
        </DialogContent>
      </Dialog>
      <Dialog open={!!edit} onOpenChange={() => setEdit(null)}>
        <DialogContent><DialogHeader><DialogTitle>Editar parcela</DialogTitle></DialogHeader>
          {edit && <><TextField label="Valor" type="number" value={String(edit.valor)} onChange={(v) => setEdit({ ...edit, valor: v })} testid="bol-edit-valor" />
            <Field label="Vencimento"><DateInput value={edit.vencimento} onChange={(v) => setEdit({ ...edit, vencimento: v })} testid="bol-edit-venc" /></Field>
            <p className="text-xs text-muted-foreground">Parcela aprovada que for editada volta para "Aguardando aprovação".</p></>}
          <DialogFooter><Button onClick={() => { const e = edit; setEdit(null); act(() => api.put(`/parcelas/${e.id}`, { valor: Number(e.valor), vencimento: e.vencimento }), () => "Parcela atualizada"); }} data-testid="bol-edit-salvar">Salvar</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
