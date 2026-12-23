import { useEffect, useRef, useState } from "react";
import { apresentacao } from "@/components/WhatsAcesso";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { FileDown, Send, MessageCircle, CheckCircle2, Circle, XCircle, AlertTriangle, Copy, Search } from "lucide-react";
import { Input } from "@/components/ui/input";
import { api, errMsg, brl, fmtDateTime, openBlob, digits, waNum } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { PageHead, Card, Empty, NativeSelect, TextField, Field } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import ConfirmarEmailCliente, { emailsCliente } from "@/components/ConfirmarEmailCliente";
import CalcResult from "@/components/CalcResult";
import { ImprimirBtn } from "@/components/Impressao";
import { PreContrato } from "@/components/PreContrato";
import { ClienteSelect } from "@/components/ClienteSelect";
import ParcelasImob, { abaixoAtoUrba, difImob, qtdMudou } from "@/components/ParcelasImob";
import DatasPlano from "@/components/DatasPlano";
import { DescTabela } from "@/pages/Orcamento";
import { FiltrosLista, VAZIO, filtrar } from "@/components/FiltrosLista";
import { useLeaves, AVISO_ESPELHO, irAoEspelho, lerRascunho } from "@/pages/Tabelas";
import { AcoesLinha, AlterarProposta, Versoes, MotivoDialog, editavel, DICA_EXCLUIR } from "@/components/PropostaAcoes";
import { CorretorResp, useCorretorResp, TrocarCorretor } from "@/components/CorretorResp";

const docsTxt = (p) => (p.documentos || []).map((d) => d.nome.replace(/\.pdf$/i, "").replace(/_/g, " ")).join(", ") || "documentos";

const ST = { aguardando_aprovacao: "Aguardando aprovação", em_ajuste: "Em ajuste", emitida: "Venda – proposta emitida", assinada: "Assinada", aprovada: "Aprovada pela loteadora", cancelada: "Cancelada" };
const stTone = { aguardando_aprovacao: "st-reservado", em_ajuste: "st-reservado", emitida: "st-reservado", assinada: "st-reservado", aprovada: "st-vendido", cancelada: "st-indisponivel" };

function Nova() {
  const [sp] = useSearchParams();
  const nav = useNavigate();
  const { user, can } = useAuth();
  const { options, leaves } = useLeaves();
  const [clientes, setClientes] = useState([]);
  const [orcs, setOrcs] = useState([]);
  const [f, setF] = useState(() => (sp.get("restaurar") && lerRascunho("proposta")) || { cliente_id: sp.get("cli") || "", orcamento_id: sp.get("orc") || "", cenario: 0, loteamento_id: sp.get("l") || "", lote_id: sp.get("lote") || "", observacoes: "" });
  const [lots, setLots] = useState([]);
  const [val, setVal] = useState(null);
  const [busy, setBusy] = useState(false);
  const resp = useCorretorResp();
  useEffect(() => { api.get("/people", { params: { tipo: "cliente" } }).then((r) => setClientes(r.data)); api.get("/orcamentos").then((r) => setOrcs(r.data)); }, []);
  useEffect(() => {
    let alive = true;
    setLots([]);
    f.loteamento_id && api.get("/lots", { params: { loteamento_id: f.loteamento_id } }).then((r) => alive && setLots(r.data.filter((x) => x.status === "disponivel" || [user.id, f.corretor_id].includes(x.reserva?.corretor_id))));
    return () => { alive = false; };
  }, [f.loteamento_id, user.id, f.corretor_id]);
  const orc = orcs.find((o) => o.id === f.orcamento_id);
  useEffect(() => {
    if (orc && (f.cliente_id !== orc.cliente_id || f.lote_id !== orc.lote_id)) setF((x) => ({ ...x, cliente_id: orc.cliente_id, loteamento_id: orc.loteamento_id, lote_id: orc.lote_id }));
    if (orc && !f.corretor_id && resp.obrigatorio && orc.corretor_id) setF((x) => ({ ...x, corretor_id: orc.corretor_id }));  // sugere o corretor da simulação; o gestor confere
  }, [orc, resp.obrigatorio]); // eslint-disable-line
  const extra = { ...(f.parcelas_imob?.length ? { parcelas_imob: f.parcelas_imob } : {}), ...(f.parcelas_lot?.length ? { parcelas_lot: f.parcelas_lot } : {}), ...(f.aplicar_desconto_tabela === false && !f.orcamento_id ? { aplicar_desconto_tabela: false } : {}),
    ...(f.dia_vencimento ? { dia_vencimento: f.dia_vencimento } : {}), ...(f.data_financiamento || f.data_financiamento === "" ? { data_financiamento: f.data_financiamento } : {}) };
  const body = () => ({ corretor_id: f.corretor_id || null, ...(f.orcamento_id ? { orcamento_id: f.orcamento_id, cenario: Number(f.cenario), observacoes: f.observacoes, params: extra } : { cliente_id: f.cliente_id, loteamento_id: f.loteamento_id, lote_id: f.lote_id, params: extra, plano_id: val?.plano_id, observacoes: f.observacoes }) });
  const ready = f.orcamento_id || (f.cliente_id && f.lote_id);
  const [validando, setValidando] = useState(false);
  const [valErro, setValErro] = useState("");
  const vSeq = useRef(0);
  useEffect(() => {
    if (!ready) { setVal(null); return; }
    const seq = ++vSeq.current;
    const t = setTimeout(() => {
      setValidando(true);
      api.post("/propostas/validar", body()).then((r) => { if (seq === vSeq.current) { setVal(r.data); setValErro(""); } })
        .catch((e) => seq === vSeq.current && setValErro(e.response?.data?.detail?.code === "lead_sem_cliente" ? "" : `Não foi possível recalcular: ${errMsg(e)} Valores anteriores mantidos.`))
        .finally(() => seq === vSeq.current && setValidando(false));
    }, 300);
    return () => clearTimeout(t);
  }, [f.orcamento_id, f.cenario, f.cliente_id, f.lote_id, f.loteamento_id, JSON.stringify(f.parcelas_imob || []), JSON.stringify(f.parcelas_lot || []), f.aplicar_desconto_tabela, f.dia_vencimento, f.primeiro_vencimento, f.data_financiamento, f.corretor_id]); // eslint-disable-line
  const [perguntaEmail, setPerguntaEmail] = useState(false);
  const emitir = async (enviarEmail) => {
    // quem emite direto (venda) escolhe antes se o e-mail vai ao cliente agora
    if (can("propostas.decidir") && enviarEmail === undefined) { setPerguntaEmail(true); return; }
    setPerguntaEmail(false);
    setBusy(true);
    try {
      const { data } = await api.post("/propostas", { ...body(), enviar_email_cliente: enviarEmail !== false });
      toast.success(data.status === "emitida" ? (enviarEmail === false ? `Proposta #${data.numero} aprovada e emitida, sem e-mail ao cliente` : `Proposta #${data.numero} aprovada, emitida e enviada por e-mail`) : `Proposta #${data.numero} enviada para aprovação do gerente`);
      nav(`/propostas/${data.id}`);
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const clienteOrcs = orcs.filter((o) => !f.cliente_id || o.cliente_id === f.cliente_id);
  return (
    <div data-testid="proposta-nova-page">
      <PageHead title="Emitir proposta" sub="Tudo por seleção: cliente, simulação salva ou lote do espelho. O sistema valida antes de gerar.">
        <Button className="rounded-full" disabled={!val || val.erros.length > 0 || val.faltantes.length > 0 || busy || (resp.obrigatorio && !f.corretor_id)} onClick={() => emitir()} data-testid="proposta-emitir-btn">{busy ? "Enviando…" : can("propostas.decidir") ? "Aprovar e emitir (venda)" : "Enviar para aprovação"}</Button>
        <ConfirmarEmailCliente open={perguntaEmail} onClose={() => setPerguntaEmail(false)} onEscolha={emitir} titulo="Emitir a proposta e enviar e-mail ao cliente?"
          acaoSim="Emitir e enviar e-mail" acaoNao="Emitir sem enviar" testid="proposta-confirma-email" />
      </PageHead>
      <Card className="mb-6 grid gap-4 md:grid-cols-3">
        <CorretorResp dados={resp} value={f.corretor_id} onChange={(v) => setF({ ...f, corretor_id: v })} testid="prop-corretor-select" className="md:col-span-3 md:max-w-sm" />
        <ClienteSelect value={f.cliente_id} onChange={(v) => setF({ ...f, cliente_id: v, orcamento_id: "" })} clientes={clientes} testid="prop-cliente-select" />
        <NativeSelect label="Simulação salva (traz as condições)" value={f.orcamento_id} onChange={(v) => setF({ ...f, orcamento_id: v, cenario: 0, parcelas_imob: null, parcelas_lot: null, dia_vencimento: null, primeiro_vencimento: null, data_financiamento: null })} options={clienteOrcs.map((o) => ({ value: o.id, label: `#${o.numero} ${o.cliente_nome || "Sem cliente"} — ${o.loteamento_nome} ${o.quadra}/${o.lote}` }))} placeholder="(sem simulação — usar tabela vigente)" testid="prop-orcamento-select" />
        {orc && !orc.cliente_id && orc.lead_id && <div className="md:col-span-3 flex flex-wrap items-center justify-between gap-2 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-900" data-testid="prop-lead-converter">
          <span>Esta simulação é do lead <b>{orc.cliente_nome}</b>. Para emitir a proposta, transforme-o em cliente — os dados já cadastrados vêm preenchidos; complete só o que faltar.</span>
          <Button size="sm" onClick={() => nav(`/clientes/novo?lead=${orc.lead_id}&retorno=${encodeURIComponent(`/propostas/nova?orc=${orc.id}`)}`)} data-testid="prop-lead-converter-btn">Transformar em cliente</Button>
        </div>}
        {orc ? <>
          <NativeSelect label="Usar este cenário na proposta" value={String(f.cenario)} onChange={(v) => setF({ ...f, cenario: v, parcelas_imob: null, parcelas_lot: null, dia_vencimento: null, primeiro_vencimento: null, data_financiamento: null })} options={orc.cenarios.map((c, i) => ({ value: String(i), label: c.nome || `Cenário ${i + 1}` }))} testid="prop-cenario-select" placeholder="Cenário" />
          <div className="md:col-span-3 rounded-lg bg-secondary/60 px-3 py-2 text-sm" data-testid="prop-orc-resumo">
            <b>{orc.loteamento_nome}</b> · {orc.organizacao} {orc.quadra} · Lote {orc.lote} · condições do {orc.cenarios[f.cenario]?.nome || `Cenário ${Number(f.cenario) + 1}`} da simulação #{orc.numero}
          </div>
        </> : <>
          <NativeSelect label="Loteamento" value={f.loteamento_id} onChange={(v) => {
            if (v === f.loteamento_id) return;
            if (f.lote_id && !window.confirm(AVISO_ESPELHO)) return;
            irAoEspelho(nav, v, "proposta", f.cliente_id, f);
          }} options={options} testid="prop-loteamento-select" />
          <NativeSelect label="Lote" value={f.lote_id} onChange={(v) => setF({ ...f, lote_id: v })} options={lots.map((x) => ({ value: x.id, label: `${leaves.find((l) => l.id === f.loteamento_id)?.organizacao || "Quadra"} ${x.quadra} · Lote ${x.lote} — ${brl(x.valor_final)}` }))} testid="prop-lote-select" />
        </>}
        <Field label="Observações" className="md:col-span-3"><Textarea value={f.observacoes} onChange={(e) => setF({ ...f, observacoes: e.target.value })} data-testid="prop-obs-input" /></Field>
      </Card>
      {validando && <p className="mb-2 flex items-center gap-2 text-xs text-muted-foreground" data-testid="prop-calculando"><span className="h-2 w-2 animate-pulse rounded-full bg-primary" />calculando…</p>}
      {valErro && <p className="mb-2 rounded-lg bg-amber-50 p-2 text-xs text-amber-900" data-testid="prop-erro-rede">{valErro}</p>}
      {val && (
        <div className={`space-y-4 transition-opacity ${validando ? "opacity-70" : ""}`}>
          {(val.erros.length > 0 || val.faltantes.length > 0) ? (
            <div className="space-y-1 rounded-lg bg-red-50 p-4 text-sm text-red-800" data-testid="prop-validacao-erros">
              {val.erros.map((e) => <p key={e} className="flex gap-2"><XCircle className="h-4 w-4" />{e}</p>)}
              {val.faltantes.length > 0 && <p className="flex gap-2"><AlertTriangle className="h-4 w-4" />Campos faltando no cadastro do cliente: {val.faltantes.join(", ")}.</p>}
            </div>
          ) : <div className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-800" data-testid="prop-validacao-ok">Tudo certo: tabela vigente, lote, desconto e campos obrigatórios conferidos.</div>}
          {val.checklist?.length > 0 && <Checklist itens={val.checklist} />}
          {!orc && val.resultado.descontos_tabela?.length > 0 && <DescTabela on={f.aplicar_desconto_tabela !== false} set={(v) => setF({ ...f, aplicar_desconto_tabela: v, parcelas_imob: null, parcelas_lot: null })} />}
          <CalcResult r={val.resultado} plano={orc ? orc.cenarios[f.cenario]?.plano_id : val.plano_id} onPlano={orc ? undefined : (id) => setVal({ ...val, plano_id: id })} compact />
          <DatasPlano res={val.resultado} regras={leaves.find((l) => l.id === (orc?.loteamento_id || f.loteamento_id))?.regras} f={f} setF={setF} />
          <ParcelasImob res={val.resultado} regras={leaves.find((l) => l.id === (orc?.loteamento_id || f.loteamento_id))?.regras} value={f.parcelas_imob} dia={f.dia_vencimento} onChange={(v) => setF({ ...f, parcelas_imob: v, ...(qtdMudou(val.resultado, leaves.find((l) => l.id === (orc?.loteamento_id || f.loteamento_id))?.regras, f.parcelas_imob, v, "imob") ? { data_financiamento: "" } : {}) })} />
          <ParcelasImob tipo="lot" res={val.resultado} regras={leaves.find((l) => l.id === (orc?.loteamento_id || f.loteamento_id))?.regras} value={f.parcelas_lot} dia={f.dia_vencimento} onChange={(v) => setF({ ...f, parcelas_lot: v, ...(qtdMudou(val.resultado, leaves.find((l) => l.id === (orc?.loteamento_id || f.loteamento_id))?.regras, f.parcelas_lot, v, "lot") ? { data_financiamento: "" } : {}) })} />
        </div>
      )}
    </div>
  );
}

function Checklist({ itens }) {
  return (
    <Card className="p-4" data-testid="prop-checklist">
      <h3 className="font-display font-semibold">Documentos do cliente — lembrete</h3>
      <p className="mb-2 text-xs text-muted-foreground">O envio é opcional agora: a falta de documentos não impede salvar nem enviar a proposta. Anexe depois na ficha do cliente.</p>
      <ul className="grid gap-1 text-sm sm:grid-cols-2">
        {itens.map((i) => (
          <li key={i.id} className="flex items-start gap-2" data-testid={`prop-checklist-${i.id}`}>
            {i.status === "Pendente" ? <Circle className="mt-0.5 h-4 w-4 shrink-0 text-amber-500" /> : <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />}
            <span>{i.status === "Pendente" ? `Lembrete: solicitar ${i.descricao.charAt(0).toLowerCase()}${i.descricao.slice(1)}` : i.descricao}<span className="ml-1 text-xs font-semibold">· {i.status === "Pendente" ? "Pendente" : i.status}</span></span>
          </li>
        ))}
      </ul>
    </Card>
  );
}

function Decisao({ p, act }) {
  const [modo, setModo] = useState(null);
  const [motivo, setMotivo] = useState("");
  const [perguntaEmail, setPerguntaEmail] = useState(false);
  const go = (acao, enviarEmail = true) => act(() => api.post(`/propostas/${p.id}/decisao`, { acao, motivo, enviar_email_cliente: enviarEmail }), { aprovar: enviarEmail ? "Proposta aprovada e emitida — venda registrada" : "Proposta aprovada e emitida, sem e-mail ao cliente", devolver: "Devolvida para ajuste", recusar: "Proposta recusada — lote disponível" }[acao]);
  return <>
    <Button className="rounded-full" onClick={() => setPerguntaEmail(true)} data-testid="prop-decisao-aprovar">Aprovar e emitir</Button>
    <ConfirmarEmailCliente open={perguntaEmail} onClose={() => setPerguntaEmail(false)} onEscolha={(v) => { setPerguntaEmail(false); go("aprovar", v); }}
      titulo="Aprovar, emitir e enviar e-mail ao cliente?" emails={emailsCliente(p.cliente)} acaoSim="Emitir e enviar e-mail" acaoNao="Emitir sem enviar" testid="prop-decisao-confirma-email" />
    <Button variant="outline" className="rounded-full" onClick={() => setModo("devolver")} data-testid="prop-decisao-devolver">Devolver para ajuste</Button>
    <Button variant="outline" className="rounded-full text-red-600" onClick={() => setModo("recusar")} data-testid="prop-decisao-recusar">Recusar</Button>
    <Dialog open={!!modo} onOpenChange={() => setModo(null)}>
      <DialogContent>
        <DialogHeader><DialogTitle>{modo === "devolver" ? "Devolver para ajuste" : "Recusar proposta"}</DialogTitle></DialogHeader>
        <TextField label="Motivo" value={motivo} onChange={setMotivo} testid="prop-decisao-motivo" />
        <DialogFooter><Button onClick={() => { go(modo); setModo(null); }} data-testid="prop-decisao-confirmar">Confirmar</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  </>;
}

function Ajuste({ p, act }) {
  const [obs, setObs] = useState(p.observacoes || "");
  const [parc, setParc] = useState(p.params?.parcelas_imob || null);
  const [parcL, setParcL] = useState(p.params?.parcelas_lot || null);
  const body = { orcamento_id: p.orcamento_id, cliente_id: p.cliente_id, loteamento_id: p.loteamento.id, lote_id: p.lote.id, plano_id: p.plano_id, observacoes: obs, params: { ...(p.orcamento_id ? {} : p.params), ...(parc ? { parcelas_imob: parc } : {}), ...(parcL ? { parcelas_lot: parcL } : {}) } };
  return (
    <Card className="mb-6" data-testid="prop-ajuste">
      <h3 className="mb-2 font-display font-semibold">Corrigir e reenviar</h3>
      <p className="mb-3 text-sm text-muted-foreground">Motivo: {p.motivo_ajuste}. Atualize o cadastro do cliente/simulação se preciso, ajuste as parcelas e reenvie.</p>
      <Field label="Observações"><Textarea value={obs} onChange={(e) => setObs(e.target.value)} data-testid="prop-ajuste-obs" /></Field>
      <ParcelasImob res={p.resultado} regras={p.loteamento.regras} value={parc} onChange={setParc} />
      <ParcelasImob tipo="lot" res={p.resultado} regras={p.loteamento.regras} value={parcL} onChange={setParcL} />
      <Button className="mt-3 rounded-full" disabled={Math.abs(difImob(p.resultado, parc, p.loteamento.regras)) >= 0.01 || Math.abs(difImob(p.resultado, parcL, p.loteamento.regras, "lot")) >= 0.01 || abaixoAtoUrba(p.resultado, parcL, p.loteamento.regras)} onClick={() => act(() => api.put(`/propostas/${p.id}`, body), "Reenviada para aprovação")} data-testid="prop-ajuste-reenviar">Reenviar para aprovação</Button>
    </Card>
  );
}

function Detalhe({ id }) {
  const { can, user } = useAuth();
  const [p, setP] = useState(null);
  const [cancel, setCancel] = useState(false);
  const [sp, setSp] = useSearchParams();
  const [alt, setAlt] = useState(sp.get("editar") === "1");
  const [excl, setExcl] = useState(false);
  const [acoes, setAcoes] = useState(null);
  const nav = useNavigate();
  useEffect(() => { api.get(`/propostas/${id}/acoes`).then((r) => setAcoes(r.data)).catch(() => {}); }, [id, p?.versao, p?.status]); // eslint-disable-line
  const [via, setVia] = useState(true);
  const load = () => api.get(`/propostas/${id}`).then((r) => setP(r.data));
  useEffect(() => { load(); }, [id]); // eslint-disable-line
  if (!p) return null;
  const act = async (fn, msg) => { try { await fn(); toast.success(msg); setCancel(false); load(); } catch (e) { toast.error(errMsg(e)); } };
  const fin = ["cancelada", "aprovada", "aguardando_aprovacao", "em_ajuste"].includes(p.status);
  const link = p.assinaturas[0]?.link;
  const msg = `Olá, ${p.cliente.nome.split(" ")[0]}! ${apresentacao()}Segue a proposta nº ${p.numero} do ${p.loteamento.nome} (${p.loteamento.organizacao} ${p.lote.quadra}, Lote ${p.lote.lote}) para você assinar: ${docsTxt(p)}. Abra o link, veja os PDFs e assine na tela: ${link}`;
  const whats = (phone, text) => { window.open(`https://wa.me/${phone ? waNum(phone) : ""}?text=${encodeURIComponent(text)}`, "_blank"); api.post(`/propostas/${id}/registro-envio`, { canal: "whatsapp" }); };
  const cj = p.cliente.conjuge || {};
  const interno = can("comissao.ver");
  return (
    <div data-testid="proposta-detail">
      <PageHead title={`Proposta nº ${p.numero}`} sub={`${p.cliente.nome} · ${p.loteamento.nome} · ${p.loteamento.organizacao} ${p.lote.quadra} Lote ${p.lote.lote} · ${fmtDateTime(p.created_at)}`}>
        <Button asChild variant="ghost" className="rounded-full" data-testid="prop-voltar-lista"><Link to="/propostas">← Voltar à lista</Link></Button>
        {interno && <label className="flex items-center gap-1 text-xs" data-testid="prop-via-cliente-label"><input type="checkbox" checked={via} onChange={(e) => setVia(e.target.checked)} data-testid="prop-via-cliente" />Via do cliente</label>}
        <ImprimirBtn path={() => (p.loteamento?.motor === "botanico" ? `/propostas/${id}/precontrato?tipo=ambos&forcar=true` : `/imprimir/proposta/${id}?via_cliente=${!interno || via}`)} testid="prop-imprimir-btn" nomePdf={`Proposta ${p.numero}.pdf`} onDone={load} />
        {p.status === "aguardando_aprovacao" && can("propostas.decidir") && <Decisao p={p} act={act} />}
        {p.status === "aguardando_aprovacao" && [p.corretor_id, p.lancado_por_id].includes(user.id) && !can("propostas.decidir") && <Button variant="outline" className="rounded-full" onClick={() => act(() => api.post(`/propostas/${id}/retirar`), "Envio cancelado — proposta em ajuste")} data-testid="prop-retirar-btn">Cancelar envio para corrigir</Button>}
        {["emitida", "assinada"].includes(p.status) && can("propostas.aprovar") && <Button className="rounded-full bg-red-600 hover:bg-red-700" onClick={() => act(() => api.post(`/propostas/${id}/aprovar`), "Aprovada — lote vendido")} data-testid="prop-aprovar-btn">Aprovada pela loteadora</Button>}
        {acoes?.editar && editavel(p, user) && <Button variant="outline" className="rounded-full" onClick={() => setAlt(true)} data-testid="prop-editar-btn">Alterar proposta</Button>}
        {acoes && p.status !== "cancelada" && (acoes.excluir ? <Button variant="outline" className="rounded-full text-red-600" onClick={() => setExcl(true)} data-testid="prop-excluir-btn">Excluir</Button>
          : <span title={DICA_EXCLUIR}><Button variant="outline" className="rounded-full" disabled data-testid="prop-excluir-btn">Excluir</Button></span>)}
        {acoes?.cancelar && <Button variant="outline" className="rounded-full" onClick={() => setCancel(true)} data-testid="prop-cancelar-btn">Cancelar proposta</Button>}
        <TrocarCorretor p={p} onDone={load} />
      </PageHead>
      <p className="mb-2 text-sm" data-testid="prop-corretor">Corretor da venda: <b>{p.corretor?.name || "—"}</b>{p.lancado_por_nome ? <span className="text-muted-foreground"> · lançada por {p.lancado_por_nome}</span> : null}</p>
      <span className={`${stTone[p.status]} mb-6 inline-block rounded-full border px-3 py-1 text-xs font-bold`} data-testid="prop-status">{ST[p.status]}</span>
      {p.motivo_cancelamento && <p className="mb-4 text-sm text-muted-foreground">Motivo: {p.motivo_cancelamento}</p>}
      {p.status === "aguardando_aprovacao" && <p className="mb-4 rounded-lg bg-amber-50 p-3 text-sm text-amber-900" data-testid="prop-aguardando">Aguardando aprovação do gerente. Lote reservado – proposta em aprovação. Os PDFs e as parcelas são gerados na aprovação.</p>}
      {p.docs_pendentes?.length > 0 && ["aguardando_aprovacao", "em_ajuste"].includes(p.status) && (
        <div className="mb-4 rounded-lg border border-amber-200 bg-amber-50/60 p-3 text-sm" data-testid="prop-docs-pendentes">
          <p className="font-semibold">Documentos pendentes (apenas informação)</p>
          <ul className="mt-1 list-disc pl-5">{p.docs_pendentes.map((d) => <li key={d}>{d}</li>)}</ul>
        </div>
      )}
      {p.status === "em_ajuste" && [p.corretor_id, p.lancado_por_id].includes(user.id) && <Ajuste p={p} act={act} />}
      {p.status === "em_ajuste" && ![p.corretor_id, p.lancado_por_id].includes(user.id) && <p className="mb-4 text-sm">Em ajuste pelo corretor: {p.motivo_ajuste}</p>}
      <PreContrato p={p} />
      <div className="grid gap-6 lg:grid-cols-3">
        <Card>
          <h3 className="mb-3 font-display font-semibold">Documentos</h3>
          {p.documentos.map((d, i) => (
            <button key={d.nome} onClick={() => openBlob(`/propostas/${id}/doc/${i}`)} className="mb-2 flex w-full items-center gap-2 rounded-lg border px-3 py-2 text-left text-sm hover:bg-secondary" data-testid={`prop-doc-${i}`}><FileDown className="h-4 w-4" />{d.nome}</button>
          ))}
          <p className="mt-2 text-xs text-muted-foreground">Os PDFs incluem a folha de assinaturas atualizada.</p>
        </Card>
        <Card data-testid="prop-assinaturas">
          <h3 className="mb-3 font-display font-semibold">Assinaturas</h3>
          {p.assinaturas.map((a) => (
            <div key={a.papel} className="mb-3 border-b pb-3 last:border-0">
              <p className="flex items-center gap-2 text-sm font-medium">{a.signed_at ? <CheckCircle2 className="h-4 w-4 text-emerald-600" /> : <Circle className="h-4 w-4 text-slate-300" />}{a.rotulo}: {a.nome}</p>
              <p className="text-xs text-muted-foreground">{a.signed_at ? `Assinado em ${fmtDateTime(a.signed_at)}` : "Pendente"}</p>
              {!a.signed_at && !fin && <button className="mt-1 flex items-center gap-1 text-xs text-primary hover:underline" onClick={() => { navigator.clipboard.writeText(a.link); toast.success("Link copiado"); }} data-testid={`prop-link-${a.papel}`}><Copy className="h-3 w-3" />copiar link de assinatura</button>}
            </div>
          ))}
        </Card>
        <Card>
          <h3 className="mb-3 font-display font-semibold">Envio</h3>
          {!fin && <div className="flex flex-wrap gap-2"><Button size="sm" className="bg-[#1fa855] hover:bg-[#168a45]" onClick={() => whats(p.cliente.whatsapp, msg)} data-testid="prop-whatsapp-cliente"><MessageCircle className="mr-1 h-4 w-4" />WhatsApp cliente</Button>
            {cj.whatsapp && p.assinaturas.find((a) => a.papel === "conjuge") && <Button size="sm" variant="outline" onClick={() => whats(cj.whatsapp, msg.replace(link, p.assinaturas.find((a) => a.papel === "conjuge").link))} data-testid="prop-whatsapp-conjuge"><MessageCircle className="mr-1 h-4 w-4" />Cônjuge</Button>}
            <Button size="sm" variant="outline" onClick={() => { const em = emailsCliente(p.cliente); if (window.confirm(`Enviar os e-mails da proposta nº ${p.numero} ao cliente${em ? ` (${em})` : ""}, ao corretor e ao gerente?`)) act(() => api.post(`/propostas/${id}/reenviar`), "E-mails reenviados"); }} data-testid="prop-reenviar-btn"><Send className="mr-1 h-4 w-4" />Reenviar e-mails</Button>
          </div>}
          {["aguardando_aprovacao", "em_ajuste"].includes(p.status) && <p className="text-sm text-muted-foreground" data-testid="prop-envio-aguardando">Disponível após a aprovação do gerente.</p>}
          <div className="mt-4 max-h-48 space-y-1 overflow-auto text-xs">
            {p.envios.map((e, i) => <p key={i} className={e.ok ? "" : "text-red-600"}>{fmtDateTime(e.data)} · {e.canal} {e.email || ""} {e.ok ? "✓" : "falhou"}</p>)}
          </div>
        </Card>
      </div>
      <div className="mt-8"><CalcResult r={p.resultado} plano={p.plano_id} cliente /></div>
      <Versoes p={p} />
      {acoes?.afetados > 0 && <p className="mt-4 rounded-md bg-amber-50 p-2 text-sm text-amber-900" data-testid="prop-boletos-afetados">{acoes.afetados} boleto(s) não pago(s) da versão anterior continuam ativos no Asaas. Use "Cancelar e gerar novamente" na lista de cobranças ao lado após a nova aprovação.
        <Button size="sm" variant="outline" className="ml-2" onClick={() => window.confirm("Cancelar esses boletos no Asaas?") && act(() => api.post(`/propostas/${id}/cobrancas/cancelar`, { ids: acoes.cobrancas.abertos.map((b) => b.id), confirmar: true }), "Boletos cancelados — gere novamente em Boletos")} data-testid="prop-cancelar-gerar">Cancelar e gerar novamente</Button></p>}
      {alt && <AlterarProposta p={p} onClose={() => { setAlt(false); setSp({}); }} onDone={() => { setAlt(false); setSp({}); load(); }} />}
      <MotivoDialog open={cancel} onClose={(ok) => { setCancel(false); if (ok) load(); }} titulo={`Cancelar a proposta nº ${p.numero}`} texto="Status CANCELADA, tudo fica no histórico, o lote reservado volta a ficar disponível e o corretor é avisado." rotulo="Cancelar proposta" testid="prop-cancelar-dialog"
        onConfirm={async (motivo, confirmar_boletos) => { await api.post(`/propostas/${id}/cancelar`, { motivo, confirmar_boletos }); toast.success("Proposta cancelada — lote disponível"); }} />
      <MotivoDialog open={excl} onClose={(ok) => { setExcl(false); if (ok) nav("/propostas"); }} titulo={`Excluir a proposta nº ${p.numero}?`} texto="A proposta some das listas, fica registrada no histórico e o lote reservado volta a ficar disponível." rotulo="Excluir proposta" testid="prop-excluir-dialog"
        onConfirm={async (motivo, confirmar_boletos) => { await api.post(`/propostas/${id}/excluir`, { motivo, confirmar_boletos }); toast.success("Proposta excluída — lote disponível"); }} />
    </div>
  );
}

export default function Propostas() {
  const { id } = useParams();
  const [all, setItems] = useState([]);
  const [f, setF0] = useState(() => { try { return { ...VAZIO, ...JSON.parse(sessionStorage.getItem("luh_prop_filtros") || "{}") }; } catch { return VAZIO; } });
  const setF = (v) => { setF0(v); sessionStorage.setItem("luh_prop_filtros", JSON.stringify(v)); };
  const nav = useNavigate();
  const [rev, setRev] = useState(0);
  const [busca, setBusca] = useState(() => sessionStorage.getItem("luh_prop_busca") || "");
  useEffect(() => { !id && api.get("/propostas").then((r) => { setItems(r.data); setTimeout(() => window.scrollTo(0, Number(sessionStorage.getItem("luh_prop_scroll") || 0)), 50); }); }, [id, rev]);
  const abrir = (pid) => { sessionStorage.setItem("luh_prop_scroll", String(window.scrollY)); nav(`/propostas/${pid}`); };
  if (id === "nova") return <Nova />;
  if (id) return <Detalhe id={id} />;
  const semAc = (s) => String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const items = filtrar(all, f, (p) => p.status, (p) => p.created_at).filter((p) => !busca.trim() || semAc(p.cliente?.nome).includes(semAc(busca.trim())));
  return (
    <div data-testid="propostas-page">
      <PageHead title="Propostas e contratos"><Button asChild className="rounded-full" data-testid="proposta-new-btn"><Link to="/propostas/nova">Emitir proposta</Link></Button></PageHead>
      <FiltrosLista f={f} setF={setF} prefix="propostas" opcoes={Object.entries(ST).map(([value, label]) => ({ value, label }))} />
      <div className="relative mb-4 max-w-sm">
        <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
        <Input className="pl-9" placeholder="Buscar pelo nome do cliente" value={busca} onChange={(e) => { setBusca(e.target.value); sessionStorage.setItem("luh_prop_busca", e.target.value); }} data-testid="propostas-busca-cliente" />
      </div>
      {items.length === 0 ? <Empty>{all.length ? "Nenhuma proposta com estes filtros." : "Nenhuma proposta emitida."}</Empty> : (
        <Card className="overflow-x-auto p-0">
          <table className="w-full text-sm">
            <thead className="bg-secondary/60 text-left text-xs uppercase text-muted-foreground"><tr>{["Nº", "Cliente", "Lote", "Corretor", "Assinaturas", "Status", "Emitida", "Ações"].map((h) => <th key={h} className="px-4 py-3">{h}</th>)}</tr></thead>
            <tbody>
              {items.map((p) => (
                <tr key={p.id} className="cursor-pointer border-t hover:bg-secondary/30" onClick={() => abrir(p.id)} data-testid={`prop-row-${p.numero}`}>
                  <td className="px-4 py-3"><Link to={`/propostas/${p.id}`} className="font-semibold text-primary hover:underline" data-testid={`prop-row-link-${p.numero}`}>#{p.numero}</Link></td>
                  <td className="px-4 py-3">{p.cliente.nome}</td>
                  <td className="px-4 py-3">{p.loteamento.nome} · {p.lote.quadra}/{p.lote.lote}</td>
                  <td className="px-4 py-3">{p.corretor.name}</td>
                  <td className="px-4 py-3 tabular">{p.assinaturas.filter((a) => a.signed_at).length}/{p.assinaturas.length}</td>
                  <td className="px-4 py-3"><span className={`${stTone[p.status]} rounded-full border px-2 py-0.5 text-xs font-semibold`}>{ST[p.status]}</span></td>
                  <td className="px-4 py-3 tabular">{fmtDateTime(p.created_at)}</td>
                  <td className="px-2 py-2"><AcoesLinha p={p} onDone={() => setRev((x) => x + 1)} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}
