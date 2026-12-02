import { useEffect, useState } from "react";
import { Text, View } from "react-native";
import { Trash2, AlertTriangle } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { brl, maskPhone } from "@/src/format";
import { C } from "@/src/theme";
import { Btn, Chip, Chips, Input, P, Sheet, s } from "@/src/ui";
import { toast } from "@/src/toast";

const MOTIVOS = ["Lead duplicado", "Teste", "Spam / número inválido", "Cadastro indevido", "Outro"];
const ROT: Record<string, string> = { acompanhamentos: "acompanhamento(s)/histórico", anotacoes: "anotação(ões)", agenda: "compromisso(s) na agenda", visitas_agendadas: "visita(s) agendada(s)", solicitacoes_orcamento: "solicitação(ões) de simulação", orcamentos: "simulação(ões)", links_orcamento: "link(s) de simulação", autocadastros: "link(s) de autocadastro", notificacoes: "notificação(ões)" };

function AvisoVenda({ pv }: { pv: any[] }) {
  const vs = pv.flatMap((p) => p.propostas);
  if (!vs.length) return null;
  const b = pv.reduce((a, p) => ({ qtd: a.qtd + p.boletos.qtd, abertos: a.abertos + p.boletos.abertos, pagos: a.pagos + p.boletos.pagos, valor: a.valor + p.boletos.valor }), { qtd: 0, abertos: 0, pagos: 0, valor: 0 });
  const c = pv.reduce((a, p) => ({ qtd: a.qtd + p.comissoes.qtd, valor: a.valor + p.comissoes.valor, em_lote: a.em_lote + p.comissoes.em_lote, pagas: [...a.pagas, ...p.comissoes.pagas] }), { qtd: 0, valor: 0, em_lote: 0, pagas: [] as any[] });
  const L = (t: string) => <Text style={[s.p, { color: C.error }]}>• {t}</Text>;
  return (
    <View style={{ borderWidth: 2, borderColor: C.error, backgroundColor: C.errorSoft, borderRadius: 12, padding: 10, gap: 4 }} testID="excluir-lead-aviso-venda">
      <View style={s.row}><AlertTriangle size={16} color={C.error} /><Text style={[s.p, s.bold, s.flex, { color: C.error }]}>ATENÇÃO: este lead possui uma VENDA/PROPOSTA vinculada. Se prosseguir, serão excluídos também dados relevantes:</Text></View>
      {vs.map((v: any) => <View key={v.id}>{L(`${v.venda ? "Venda" : "Proposta"} #${v.numero}: ${v.produto}, quadra ${v.quadra}/lote ${v.lote}, ${brl(v.valor || 0)}, ${v.data ? new Date(v.data).toLocaleDateString("pt-BR") : "-"}`)}</View>)}
      {L(`${b.qtd} boleto(s)/cobrança(s) Pix (${b.abertos} em aberto serão cancelados no Asaas, ${b.pagos} pago(s)) – ${brl(b.valor)}`)}
      {L(`${c.qtd} comissão(ões) e lançamentos de contas a pagar – ${brl(c.valor)}${c.em_lote ? ` (${c.em_lote} já em lote de pagamento)` : ""}`)}
      {L("Pré-contrato/contrato e documentos gerados")}
      {L('Reserva do lote (o lote volta para "Disponível")')}
      {c.pagas.length > 0 && <Text style={[s.p, s.bold, { color: C.error }]} testID="excluir-lead-comissao-paga">{c.pagas.map((x: any) => `Comissão já paga ao ${x.funcao || "beneficiário"} ${x.pessoa || ""}: ${brl(x.valor)}`).join(" · ")} — a exclusão não estorna transferências já feitas.</Text>}
    </View>
  );
}

export function ExcluirLeadSheet({ ids, visible, onClose, onDone }: { ids: string[]; visible: boolean; onClose: () => void; onDone?: () => void }) {
  const [pv, setPv] = useState<any[] | null>(null);
  const [motivo, setMotivo] = useState("");
  const [texto, setTexto] = useState("");
  const [cli, setCli] = useState<boolean | null>(null);
  const [conf, setConf] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (!visible) return;
    setPv(null); setMotivo(""); setTexto(""); setCli(null); setConf("");
    api.post("/leads/exclusao/preview", { lead_ids: ids }).then((r: any) => setPv(r?.data ?? r)).catch((e: any) => toast.error(errMsg(e)));
  }, [visible]); // eslint-disable-line
  const temCli = pv?.some((p) => p.clientes.length);
  const venda = pv?.some((p) => p.tem_venda);
  const pode = !!pv && !!motivo && (motivo !== "Outro" || !!texto.trim()) && (!temCli || cli !== null) && (!venda || conf.trim().toUpperCase() === "EXCLUIR");
  const tot: Record<string, number> = {};
  (pv || []).forEach((p) => Object.entries(p.contagem).forEach(([k, v]: any) => { tot[k] = (tot[k] || 0) + v; }));
  const itens = Object.entries(tot).filter(([, v]) => v).map(([k, v]) => `${v} ${ROT[k] || k}`);
  const go = async () => {
    setBusy(true);
    try {
      const r: any = await api.post("/leads/excluir", { lead_ids: ids, motivo, motivo_texto: texto, excluir_cliente: !!cli, confirmacao: conf });
      toast.success(`${(r?.data ?? r).excluidos} lead(s) excluído(s) definitivamente`); onClose(); onDone?.();
    } catch (e) { toast.error(errMsg(e)); }
    setBusy(false);
  };
  const um = pv?.length === 1 ? pv[0].lead : null;
  return (
    <Sheet visible={visible} onClose={onClose} title={um ? "Excluir lead" : `Excluir ${ids.length} leads`} testID="excluir-lead-dialog">
      {!pv ? <P muted>Carregando…</P> : <>
        <Text style={[s.p, s.bold]} testID="excluir-lead-alvo">{um ? `${um.nome} · ${maskPhone(um.telefone || "")}` : `${pv.length} leads selecionados`}</Text>
        <P testID="excluir-lead-cascata">Será apagado junto: {itens.length ? itens.join(", ") : "nenhum outro registro"}.</P>
        <AvisoVenda pv={pv} />
        <P>Motivo *</P>
        <Chips>{MOTIVOS.map((m) => <Chip key={m} label={m} active={motivo === m} onPress={() => setMotivo(m)} testID={`excluir-motivo-${m.split(" ")[0].toLowerCase()}`} />)}</Chips>
        {motivo === "Outro" && <Input label="Descreva o motivo" value={texto} onChange={setTexto} testID="excluir-motivo-texto" />}
        {temCli && <View testID="excluir-cliente-pergunta" style={{ gap: 6 }}>
          <P>Excluir também o cadastro do cliente? ({pv.flatMap((p) => p.clientes.map((c: any) => c.nome)).join(", ")})</P>
          <View style={s.row}>
            <Btn small style={s.flex} variant={cli === true ? "primary" : "outline"} label="Sim" onPress={() => setCli(true)} testID="excluir-cliente-sim" />
            <Btn small style={s.flex} variant={cli === false ? "primary" : "outline"} label="Não" onPress={() => setCli(false)} testID="excluir-cliente-nao" />
          </View>
        </View>}
        {venda && <Input label="Digite EXCLUIR para prosseguir" value={conf} onChange={setConf} autoCapitalize="characters" testID="excluir-confirmacao-input" />}
        <Text style={[s.p, s.bold, { color: C.error }]}>Esta ação não pode ser desfeita.</Text>
        <Btn variant="danger" label={busy ? "Excluindo…" : venda ? "Prosseguir com a exclusão" : "Confirmar exclusão"} onPress={go} disabled={!pode || busy} loading={busy} testID="excluir-confirmar" />
        <Btn variant="ghost" label="Cancelar" onPress={onClose} testID="excluir-cancelar" />
      </>}
    </Sheet>
  );
}

export function ExcluirLeadBtn({ ids, onDone, label = "Excluir lead", testID = "lead-excluir-btn" }: { ids: string[]; onDone?: () => void; label?: string; testID?: string }) {
  const { user } = useAuth() as any;
  const [open, setOpen] = useState(false);
  if (user?.role !== "ADMIN" || !ids.length) return null;
  return <>
    <Btn variant="outline" label={label} icon={<Trash2 size={16} color={C.error} />} onPress={() => setOpen(true)} testID={testID} />
    <ExcluirLeadSheet ids={ids} visible={open} onClose={() => setOpen(false)} onDone={onDone} />
  </>;
}
