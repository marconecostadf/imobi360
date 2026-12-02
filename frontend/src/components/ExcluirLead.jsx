import { useEffect, useState } from "react";
import { Trash2, AlertTriangle } from "lucide-react";
import { toast } from "sonner";
import { api, errMsg, maskPhone, brl } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";

const MOTIVOS = ["Lead duplicado", "Teste", "Spam / número inválido", "Cadastro indevido", "Outro"];
const ROT = { acompanhamentos: "acompanhamento(s)/histórico", anotacoes: "anotação(ões)", agenda: "compromisso(s) na agenda", visitas_agendadas: "visita(s) agendada(s)", solicitacoes_orcamento: "solicitação(ões) de simulação", orcamentos: "simulação(ões)", links_orcamento: "link(s) de simulação", autocadastros: "link(s) de autocadastro", notificacoes: "notificação(ões)" };
const R = (v) => brl(v || 0);

function Resumo({ pv }) {
  const tot = {};
  pv.forEach((p) => Object.entries(p.contagem).forEach(([k, v]) => { tot[k] = (tot[k] || 0) + v; }));
  const itens = Object.entries(tot).filter(([, v]) => v).map(([k, v]) => `${v} ${ROT[k] || k}`);
  return <p className="text-sm" data-testid="excluir-lead-cascata">Será apagado junto: {itens.length ? itens.join(", ") : "nenhum outro registro"}.</p>;
}

function AvisoVenda({ pv }) {
  const vs = pv.flatMap((p) => p.propostas);
  if (!vs.length) return null;
  const b = pv.reduce((a, p) => ({ qtd: a.qtd + p.boletos.qtd, abertos: a.abertos + p.boletos.abertos, pagos: a.pagos + p.boletos.pagos, valor: a.valor + p.boletos.valor }), { qtd: 0, abertos: 0, pagos: 0, valor: 0 });
  const c = pv.reduce((a, p) => ({ qtd: a.qtd + p.comissoes.qtd, valor: a.valor + p.comissoes.valor, em_lote: a.em_lote + p.comissoes.em_lote, pagas: [...a.pagas, ...p.comissoes.pagas] }), { qtd: 0, valor: 0, em_lote: 0, pagas: [] });
  return (
    <div className="space-y-1 rounded-lg border-2 border-red-500 bg-red-50 p-3 text-sm text-red-900" data-testid="excluir-lead-aviso-venda">
      <p className="flex items-center gap-1 font-bold"><AlertTriangle className="h-4 w-4" />ATENÇÃO: este lead possui uma VENDA/PROPOSTA vinculada. Se prosseguir, serão excluídos também dados relevantes:</p>
      <ul className="ml-5 list-disc">
        {vs.map((v) => <li key={v.id}>{v.venda ? "Venda" : "Proposta"} #{v.numero}: {v.produto}, quadra {v.quadra}/lote {v.lote}, {R(v.valor)}, {v.data ? new Date(v.data).toLocaleDateString("pt-BR") : "-"}</li>)}
        <li>{b.qtd} boleto(s)/cobrança(s) Pix ({b.abertos} em aberto serão cancelados no Asaas, {b.pagos} pago(s)) – {R(b.valor)}</li>
        <li>{c.qtd} comissão(ões) e lançamentos de contas a pagar – {R(c.valor)}{c.em_lote ? ` (${c.em_lote} já em lote de pagamento)` : ""}</li>
        <li>Pré-contrato/contrato e documentos gerados</li>
        <li>Reserva do lote (o lote volta para "Disponível")</li>
      </ul>
      {c.pagas.length > 0 && <p className="font-bold" data-testid="excluir-lead-comissao-paga">{c.pagas.map((x) => `Comissão já paga ao ${x.funcao || "beneficiário"} ${x.pessoa || ""}: ${R(x.valor)}`).join(" · ")} — a exclusão não estorna transferências já feitas.</p>}
    </div>
  );
}

export function ExcluirLeadDialog({ ids, open, onClose, onDone }) {
  const [pv, setPv] = useState(null);
  const [motivo, setMotivo] = useState("");
  const [texto, setTexto] = useState("");
  const [cli, setCli] = useState(null);
  const [conf, setConf] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (!open) return;
    setPv(null); setMotivo(""); setTexto(""); setCli(null); setConf("");
    api.post("/leads/exclusao/preview", { lead_ids: ids }).then((r) => setPv(r.data)).catch((e) => toast.error(errMsg(e)));
  }, [open]); // eslint-disable-line
  const temCli = pv?.some((p) => p.clientes.length);
  const venda = pv?.some((p) => p.tem_venda);
  const pode = pv && motivo && (motivo !== "Outro" || texto.trim()) && (!temCli || cli !== null) && (!venda || conf.trim().toUpperCase() === "EXCLUIR");
  const go = async () => {
    setBusy(true);
    try {
      const { data } = await api.post("/leads/excluir", { lead_ids: ids, motivo, motivo_texto: texto, excluir_cliente: !!cli, confirmacao: conf });
      toast.success(`${data.excluidos} lead(s) excluído(s) definitivamente`); onClose(); onDone?.();
    } catch (e) { toast.error(errMsg(e)); }
    setBusy(false);
  };
  const um = pv?.length === 1 ? pv[0].lead : null;
  return (
    <Dialog open={open} onOpenChange={onClose}>
      <DialogContent className="max-h-[90vh] max-w-xl overflow-y-auto" data-testid="excluir-lead-dialog">
        <DialogHeader><DialogTitle>Excluir {um ? "lead" : `${ids.length} leads`}</DialogTitle></DialogHeader>
        {!pv ? <p className="text-sm text-muted-foreground">Carregando…</p> : (
          <div className="space-y-3">
            <p className="font-semibold" data-testid="excluir-lead-alvo">{um ? `${um.nome} · ${maskPhone(um.telefone || "")}` : `${pv.length} leads selecionados`}</p>
            <Resumo pv={pv} />
            <AvisoVenda pv={pv} />
            <div className="space-y-1">
              <p className="text-xs font-semibold uppercase text-muted-foreground">Motivo *</p>
              <div className="flex flex-wrap gap-2">{MOTIVOS.map((m) => <button key={m} type="button" onClick={() => setMotivo(m)} data-testid={`excluir-motivo-${m.split(" ")[0].toLowerCase()}`} className={`rounded-full border px-3 py-1 text-sm ${motivo === m ? "bg-primary text-white" : "bg-card hover:bg-secondary"}`}>{m}</button>)}</div>
              {motivo === "Outro" && <Input value={texto} onChange={(e) => setTexto(e.target.value)} placeholder="Descreva o motivo" data-testid="excluir-motivo-texto" />}
            </div>
            {temCli && (
              <div className="space-y-1" data-testid="excluir-cliente-pergunta">
                <p className="text-sm font-semibold">Excluir também o cadastro do cliente? ({pv.flatMap((p) => p.clientes.map((c) => c.nome)).join(", ")})</p>
                <div className="flex gap-2">
                  <Button size="sm" variant={cli === true ? "default" : "outline"} onClick={() => setCli(true)} data-testid="excluir-cliente-sim">Sim</Button>
                  <Button size="sm" variant={cli === false ? "default" : "outline"} onClick={() => setCli(false)} data-testid="excluir-cliente-nao">Não</Button>
                </div>
              </div>
            )}
            {venda && <Input value={conf} onChange={(e) => setConf(e.target.value)} placeholder="Digite EXCLUIR para prosseguir" data-testid="excluir-confirmacao-input" />}
            <p className="text-sm font-bold text-red-700">Esta ação não pode ser desfeita.</p>
          </div>
        )}
        <DialogFooter>
          <Button variant="outline" onClick={onClose} data-testid="excluir-cancelar">Cancelar</Button>
          <Button className="bg-red-600 hover:bg-red-700" disabled={!pode || busy} onClick={go} data-testid="excluir-confirmar">{busy ? "Excluindo…" : venda ? "Prosseguir com a exclusão" : "Confirmar exclusão"}</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export function ExcluirLeadBtn({ ids, onDone, label = "Excluir lead", testid = "lead-excluir-btn" }) {
  const { user } = useAuth();
  const [open, setOpen] = useState(false);
  if (user?.role !== "ADMIN" || !ids.length) return null;
  return (
    <>
      <Button size="sm" variant="outline" className="border-red-300 text-red-700 hover:bg-red-50" onClick={() => setOpen(true)} data-testid={testid}><Trash2 className="mr-1 h-4 w-4" />{label}</Button>
      <ExcluirLeadDialog ids={ids} open={open} onClose={() => setOpen(false)} onDone={onDone} />
    </>
  );
}
