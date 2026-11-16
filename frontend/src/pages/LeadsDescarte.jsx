import { useEffect, useState } from "react";
import { useAuth } from "@/context/Auth";
import { toast } from "sonner";
import { api, errMsg, fmtDateTime } from "@/lib/api";
import { Card, NativeSelect, PageHead, Empty } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";

/** Leads para descarte: somente GERENTE e GERENTE MASTER analisam (excluir, encerrar ou reativar e atribuir), inclusive em lote. */
import { ExcluirLeadBtn } from "@/components/ExcluirLead";

function LogExclusoes() {
  const { user } = useAuth();
  const [l, setL] = useState(null);
  if (user?.role !== "ADMIN") return null;
  return (
    <details className="mt-6 rounded-xl border p-3" data-testid="exclusoes-log" onToggle={(e) => e.currentTarget.open && !l && api.get("/lead-exclusoes/log").then((r) => setL(r.data)).catch(() => setL([]))}>
      <summary className="cursor-pointer text-sm font-semibold">Registro de exclusões definitivas (auditoria)</summary>
      {!l ? <p className="mt-2 text-xs text-muted-foreground">Carregando…</p> : !l.length ? <p className="mt-2 text-xs text-muted-foreground">Nenhuma exclusão registrada.</p> : (
        <div className="mt-2 space-y-1 text-xs">{l.map((x) => <p key={x.id} data-testid={`exclusao-log-${x.id}`}><b>{x.nome}</b> ({x.telefone}) · {x.motivo}{x.texto ? `: ${x.texto}` : ""} · por {x.excluido_por} em {new Date(x.excluido_em).toLocaleString("pt-BR")}{x.venda ? " · com VENDA" : ""}{x.cliente_excluido ? " · cliente excluído" : ""}</p>)}</div>
      )}
    </details>
  );
}

export default function LeadsDescarte() {
  const [items, setItems] = useState(null);
  const [sel, setSel] = useState([]);
  const [re, setRe] = useState(null);
  const [cors, setCors] = useState([]);
  const load = () => api.get("/crm/descartes").then((r) => { setItems(r.data); setSel([]); }).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { load(); api.get("/users/options", { params: { role: "CORRETOR" } }).then((r) => setCors(r.data)).catch(() => {}); }, []);
  const decidir = async (ids, acao, extra = {}) => {
    if (acao === "excluir" && !window.confirm(`Excluir ${ids.length} lead(s) da base ativa? Fica só o registro mínimo da exclusão.`)) return;
    try {
      const { data } = await api.post("/crm/descartes/decidir", { lead_ids: ids, acao, ...extra });
      toast.success(`${data.feitos} lead(s) – ${acao === "excluir" ? "excluído(s)" : acao === "encerrar" ? "encerrado(s)" : "reativado(s)"}`); setRe(null); load();
    } catch (e) {
      const d = e.response?.data?.detail;
      if (d?.code === "produto_nao_atendido" && window.confirm(`${d.message}. Atribuir mesmo assim?`)) return decidir(ids, acao, { ...extra, confirmar_excecao: true });
      toast.error(errMsg(e));
    }
  };
  if (!items) return null;
  return (
    <div data-testid="leads-descarte-page">
      <PageHead title="Leads para descarte" sub="Pedidos de descarte dos corretores – decida excluir, encerrar (pode contatar) ou reativar e atribuir." />
      {items.length > 0 && <div className="mb-3 flex flex-wrap items-center gap-2">
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={sel.length === items.length} onChange={(e) => setSel(e.target.checked ? items.map((x) => x.id) : [])} data-testid="descarte-sel-todos" />Selecionar todos</label>
        <Button size="sm" variant="destructive" disabled={!sel.length} onClick={() => decidir(sel, "excluir")} data-testid="descarte-lote-excluir">Excluir selecionados ({sel.length})</Button>
        <Button size="sm" variant="outline" disabled={!sel.length} onClick={() => decidir(sel, "encerrar")} data-testid="descarte-lote-encerrar">Não excluir → Encerrar</Button>
        <ExcluirLeadBtn ids={sel} onDone={load} label="Excluir definitivamente (cascata)" testid="descarte-lote-excluir-cascata" />
      </div>}
      {items.length === 0 ? <Empty>Nenhum lead aguardando análise de descarte.</Empty> : items.map((ld) => (
        <Card key={ld.id} className="mb-2 space-y-2 p-4 text-sm" data-testid={`descarte-lead-${ld.id}`}>
          <div className="flex flex-wrap items-start justify-between gap-2">
            <label className="flex items-start gap-2"><input type="checkbox" className="mt-1" checked={sel.includes(ld.id)} onChange={() => setSel(sel.includes(ld.id) ? sel.filter((x) => x !== ld.id) : [...sel, ld.id])} data-testid={`descarte-sel-${ld.id}`} />
              <span><b>{ld.nome}</b> · {ld.produto?.nome}<span className="block text-xs text-muted-foreground">Motivo: <b>{ld.descarte?.motivo}</b>{ld.descarte?.texto ? ` — ${ld.descarte.texto}` : ""} · pedido por {ld.descarte?.por_nome} em {fmtDateTime(ld.descarte?.em)} · corretor {ld.descarte?.corretor_nome || "-"}</span></span></label>
            <div className="flex flex-wrap gap-2">
              <Button size="sm" variant="destructive" onClick={() => decidir([ld.id], "excluir")} data-testid={`descarte-excluir-${ld.id}`}>Excluir</Button>
              <Button size="sm" variant="outline" onClick={() => decidir([ld.id], "encerrar")} data-testid={`descarte-encerrar-${ld.id}`}>Não excluir → Encerrar</Button>
              <Button size="sm" onClick={() => setRe(ld)} data-testid={`descarte-reativar-${ld.id}`}>Reativar e atribuir</Button>
              <ExcluirLeadBtn ids={[ld.id]} onDone={load} label="Excluir definitivamente" testid={`descarte-excluir-cascata-${ld.id}`} />
            </div>
          </div>
          <details><summary className="cursor-pointer text-xs text-muted-foreground">Histórico</summary>
            <div className="mt-1 max-h-40 space-y-1 overflow-auto">{[...(ld.historico || [])].reverse().map((h, i) => <p key={i} className="text-xs"><b>{fmtDateTime(h.data)}</b> {h.descricao}</p>)}</div></details>
        </Card>
      ))}
      <Dialog open={!!re} onOpenChange={() => setRe(null)}>
        <DialogContent data-testid="descarte-reativar-dialog">
          <DialogHeader><DialogTitle>Reativar {re?.nome}</DialogTitle></DialogHeader>
          <NativeSelect label="Atribuir ao corretor" value={re?._c || ""} onChange={(v) => setRe({ ...re, _c: v })} options={cors.map((c) => ({ value: c.id, label: c.name }))} testid="descarte-reativar-corretor" />
          <DialogFooter>
            <Button variant="outline" onClick={() => decidir([re.id], "reativar", { roleta: true })} data-testid="descarte-reativar-roleta">Enviar à roleta</Button>
            <Button disabled={!re?._c} onClick={() => decidir([re.id], "reativar", { corretor_id: re._c })} data-testid="descarte-reativar-atribuir">Atribuir</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
      <LogExclusoes />
    </div>
  );
}
