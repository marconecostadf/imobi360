import { ImportarPlanilha, TermoFiltro, TermoRelatorio, TermoSelo, termoDe } from "@/components/Termometro";
import { NotaField, TextoLongo } from "@/components/NotaField";
import { DateInput } from "@/components/Inputs";
import { LimparFiltros } from "@/components/LimparFiltros";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { Phone, MessageCircle, Settings2, Archive, UserRound } from "lucide-react";
import { api, errMsg, maskPhone, fmtDateTime, digits, waNum, localParaIso } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { PageHead, Card, TextField, NativeSelect, Empty, Field } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { ExcluirLeadBtn } from "@/components/ExcluirLead";
import { ReentradaBadge, TransferenciaPendenteBox, cardReentrada } from "@/components/Reentrada";
import { CORES_KANBAN, momentoLead } from "@/lib/kanbanCores";
import { avisarContato } from "@/lib/contatoLead";
import LeadTimer from "@/components/LeadTimer";
import { OrcarBtn, OrcarOuVer, OrcamentosLead } from "@/components/OrcamentosLead";
import { TopScroll } from "@/components/TopScroll";
import { Alterado, AlterarAndamentoBtn, RegistrosCadencia } from "@/components/Andamento";
import { CanalResultado, ContatosLead, Efetividade } from "@/components/FuCanal";
import { ColunaTodos, FuPadraoBox, FollowupsPainel, TransferirBtn } from "@/components/RodadaCrm";
import { ApagarColuna, MenuColuna, mover as moverCol, ordenar, useOrdemPessoal } from "@/components/KanbanColunas";
import { BuscaCliente, Realce, ZoomKanban, useBuscaCliente, useZoomKanban } from "@/components/KanbanBusca";
import { InteresseCampo, EnvioFlyer, MetricasFlyer } from "@/components/FlyersMsgs";
import { FiltroProduto, ModoCard, WhatsBtn, passaProduto, statusCard, useFiltroProduto, useModoCard, SeloInteresse } from "@/components/KanbanModo";
import { TesteTag } from "@/pages/DadosTeste";
import { FixarBtns, useFixoKanban, useTituloTela } from "@/components/KanbanFixo";

const COR = { verde: "bg-emerald-500", amarelo: "bg-amber-400", vermelho: "bg-red-500" };
const local = (iso) => (iso ? new Date(new Date(iso).getTime() - new Date().getTimezoneOffset() * 6e4).toISOString().slice(0, 16) : "");

// Nome do corretor responsável no card (só quando a tela mostra a equipe).
function CorretorCard({ ld, mostrar, className = "" }) {
  if (!mostrar || !ld.corretor_nome) return null;
  return <p className={`truncate text-[11px] ${className}`} title={`Corretor: ${ld.corretor_nome}`} data-testid={`crm-card-corretor-${ld.id}`}><UserRound className="mr-0.5 inline h-3 w-3 -translate-y-px" /><span className="text-muted-foreground">Corretor:</span> <b className="font-semibold text-primary">{ld.corretor_nome}</b></p>;
}

function CardLead({ ld, onOpen, onDrag, colorido, reload, reduzido, mostrarCorretor }) {
  const alerta = cardReentrada(ld);
  const cor = alerta ? `${alerta} ring-2 ring-red-400` : colorido ? `${CORES_KANBAN[momentoLead(ld)].web}` : "bg-white";
  const [aberto, setAberto] = useState(false);
  const seta = reduzido && <button type="button" onClick={(e) => { e.stopPropagation(); setAberto(!aberto); }} className="rounded px-1 text-xs hover:bg-secondary" aria-label={aberto ? "Reduzir" : "Expandir"} data-testid={`crm-card-seta-${ld.id}`}>{aberto ? "▲" : "▼"}</button>;
  if (reduzido && !aberto) {
    const st = statusCard(ld);
    return (
      <div draggable onDragStart={(e) => { e.dataTransfer.setData("lead", ld.id); onDrag?.(ld.id); }} onClick={() => onOpen(ld)}
        className={`cursor-pointer rounded-lg border px-2 py-1.5 text-xs shadow-sm hover:shadow-md ${cor}`} data-testid={`crm-card-${ld.id}`} data-reduzido="1">
        <div className="flex items-center justify-between gap-1"><p className="truncate font-semibold"><Realce texto={ld.nome} busca={ld.busca} campo="nome" /><TesteTag r={ld} /></p>{seta}</div>
        <div className="flex items-center gap-1 tabular text-muted-foreground"><Realce texto={maskPhone(ld.telefone)} busca={ld.busca} campo="telefone" /><WhatsBtn ld={ld} onDone={reload} /></div>
        <div className="flex flex-wrap items-center gap-1"><TermoSelo ld={ld} onChange={reload} testid={`crm-termo-${ld.id}`} />{ld.interesse ? <SeloInteresse ld={ld} testid={`crm-card-interesse-${ld.id}`} /> : <span className="truncate">{ld.produto?.nome}</span>}</div>
        {st && <p className="text-[11px] font-semibold text-primary" data-testid={`crm-card-status-${ld.id}`}>{st}</p>}
      </div>);
  }
  return (
    <div draggable onDragStart={(e) => { e.dataTransfer.setData("lead", ld.id); onDrag?.(ld.id); }} onClick={() => onOpen(ld)}
      className={`cursor-pointer rounded-xl border p-3 text-sm shadow-sm transition-shadow hover:shadow-md ${cor}`} data-testid={`crm-card-${ld.id}`} data-momento={colorido ? momentoLead(ld) : undefined}>
      <div className="flex items-start justify-between gap-2">
        <p className="font-semibold leading-tight"><Realce texto={ld.nome} busca={ld.busca} campo="nome" /><TesteTag r={ld} />{ld.cliente_id && <span className="ml-1 rounded bg-emerald-100 px-1.5 text-[10px] text-emerald-800" data-testid={`crm-card-cliente-${ld.id}`}>cliente</span>}</p>
        {ld.followup_cor && <span className={`mt-1 h-2.5 w-2.5 shrink-0 rounded-full ${COR[ld.followup_cor]}`} title="Próximo follow-up" data-testid={`crm-fu-cor-${ld.id}`} />}
        {seta}
      </div>
      <p className="tabular text-xs text-muted-foreground"><Realce texto={maskPhone(ld.telefone)} busca={ld.busca} campo="telefone" /></p>
      <CorretorCard ld={ld} mostrar={mostrarCorretor} className="mt-0.5" />
      <div className="mt-1"><TermoSelo ld={ld} onChange={reload} testid={`crm-termo-${ld.id}`} /></div>
      <p className="mt-1 text-xs">{ld.interesse ? <SeloInteresse ld={ld} testid={`crm-card-interesse-${ld.id}`} /> : ld.produto?.nome}{ld.tipo_imovel ? ` · ${ld.tipo_imovel}` : ""}</p>
      <p className="mt-1 text-[11px] text-muted-foreground">Último contato: {ld.ultimo_contato ? fmtDateTime(ld.ultimo_contato) : "—"}</p>
      <p className="text-[11px] text-muted-foreground">Próximo follow-up: {ld.proximo_followup ? fmtDateTime(ld.proximo_followup) : "—"}{ld.fu_origem === "padrao" && ld.fu_padrao?.etapa_n ? ` · padrão etapa ${ld.fu_padrao.etapa_n}` : ""}</p>
      {ld.followup_cor === "vermelho" && <p className="mt-1 inline-block rounded bg-red-600 px-1.5 text-[10px] font-bold text-white" data-testid={`crm-fu-atrasado-${ld.id}`}>Follow-up atrasado</p>}
      {!mostrarCorretor && ld.corretor_nome && <p className="text-[11px] text-muted-foreground">{ld.corretor_nome}</p>}
      {ld.timer_restante_s != null && <div className="mt-1"><LeadTimer l={ld} testid={`crm-timer-${ld.id}`} /></div>}
      <ReentradaBadge ld={ld} />
      <div className="mt-2"><OrcarOuVer ld={ld} className="h-7 px-2 text-xs" testid={`crm-card-orcar-${ld.id}`} /></div>
    </div>
  );
}

function Detalhe({ ld, cfg, onClose, reload, mostrarCorretor }) {
  const nav = useNavigate();
  const [nota, setNota] = useState("");
  const [perfil, setPerfil] = useState(ld.perfil_cliente || {});
  const [tipoIm, setTipoIm] = useState(ld.tipo_imovel || "");
  const [canal, setCanal] = useState("");
  const [res, setRes] = useState("");
  const [rev, setRev] = useState(0);
  const [ctxt, setCtxt] = useState("");
  const [prox, setProx] = useState("");
  const [fu, setFu] = useState(local(ld.proximo_followup));
  const [vis, setVis] = useState({ inicio: "", local: ld.produto?.nome || "" });
  const [enc, setEnc] = useState({ motivo: "", texto: "", recontatar_em: "" });
  const [dsc, setDsc] = useState({ motivo: "", texto: "" });
  const [full, setFull] = useState(null);
  const [envio, setEnvio] = useState(false);
  useEffect(() => { api.get(`/leads/${ld.id}`).then((r) => setFull(r.data)).catch(() => {}); }, [ld.id]);
  const run = async (fn, ok) => { try { await fn(); toast.success(ok); reload(); api.get(`/leads/${ld.id}`).then((r) => setFull(r.data)).catch(() => {}); return true; } catch (e) { toast.error(errMsg(e)); return false; } };
  const recarregar = () => { reload(); api.get(`/leads/${ld.id}`).then((r) => setFull(r.data)).catch(() => {}); };
  const tel = digits(ld.telefone);
  const contatar = (tipo) => { setCanal(tipo); avisarContato(ld.id, tipo, () => { reload(); setRev((x) => x + 1); }); };
  return (
    <Dialog open onOpenChange={onClose}>
      <DialogContent className="max-h-[90vh] max-w-3xl overflow-y-auto" data-testid="crm-detalhe">
        <DialogHeader><DialogTitle>{ld.nome} · {cfg.colunas.find((c) => c.id === (full?.crm_etapa || ld.crm_etapa))?.nome}</DialogTitle>
          <p className="tabular text-base font-semibold" data-testid="crm-detalhe-telefone">{maskPhone((full || ld).telefone)}</p>
          {mostrarCorretor && <p className="text-sm" data-testid="crm-detalhe-corretor"><UserRound className="mr-1 inline h-4 w-4 -translate-y-px" /><span className="text-muted-foreground">Corretor:</span> <b className="font-semibold text-primary">{(full || ld).corretor_nome || "Sem corretor"}</b></p>}</DialogHeader>
        <ReentradaBadge ld={full || ld} />
        <TransferenciaPendenteBox ld={full || ld} onDone={reload} />
        <InteresseCampo ld={full || ld} onChange={reload} />
        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant="outline" asChild><a href={`tel:${tel}`} onClick={() => contatar("ligacao")} data-testid="crm-ligar"><Phone className="mr-1 h-4 w-4" />Ligar</a></Button>
          <Button size="sm" variant="outline" asChild><a href={`https://wa.me/${waNum(tel)}`} target="_blank" rel="noreferrer" onClick={() => contatar("whatsapp")} data-testid="crm-whatsapp"><MessageCircle className="mr-1 h-4 w-4" />WhatsApp</a></Button>
          <OrcarBtn ld={full || ld} testid="crm-novo-orcamento" />
          <Button size="sm" variant="outline" onClick={() => nav(`/solicitacoes?lead=${ld.id}`)} data-testid="crm-solicitar-sdr">Solicitar simulação ao SDR</Button>
          <ExcluirLeadBtn ids={[ld.id]} onDone={onClose} testid="crm-excluir-lead" />
          <TransferirBtn ids={[ld.id]} leads={[full || ld]} onDone={onClose} size="sm" testid="crm-transferir-lead" />
          {!ld.cliente_id && <Button size="sm" variant="outline" onClick={() => nav(`/pessoas/novo?papel=cliente&lead=${ld.id}`)} data-testid="crm-converter">Transformar em cliente</Button>}
          <NativeSelect className="w-44" label="" value={ld.crm_etapa} onChange={(v) => run(() => api.post(`/crm/leads/${ld.id}/etapa`, { etapa: v }), "Situação alterada").then(onClose)} options={cfg.colunas.map((c) => ({ value: c.id, label: c.nome }))} testid="crm-etapa-select" />
        </div>
        <FuPadraoBox ld={ld} reload={() => { reload(); setRev((x) => x + 1); }} />
        <ContatosLead lid={ld.id} rev={rev} onDone={recarregar} />
        <RegistrosCadencia lid={ld.id} rev={rev} onDone={recarregar} />
        <Card className="p-4"><OrcamentosLead lista={full?.orcamentos} tel={ld.telefone} onSent={() => api.get(`/leads/${ld.id}`).then((r) => setFull(r.data)).catch(() => {})} /></Card>
        <div className="grid gap-4 md:grid-cols-2">
          <Card className="space-y-2 p-4">
            <div className="flex items-center justify-between gap-2"><h4 className="font-semibold">Follow-up</h4><Button size="sm" className="bg-emerald-600 hover:bg-emerald-700" onClick={() => setEnvio(true)} data-testid="crm-envio-flyer"><MessageCircle className="mr-1 h-4 w-4" />Flyer + mensagem</Button></div>
            {envio && <EnvioFlyer ld={full || ld} onClose={() => setEnvio(false)} onSent={() => api.get(`/leads/${ld.id}`).then((r) => setFull(r.data)).catch(() => {})} />}
            <CanalResultado canal={canal} setCanal={setCanal} resultado={res} setResultado={setRes} prefix="crm" />
            <TextField label="Próximo (opcional)" type="datetime-local" value={prox} onChange={setProx} testid="crm-proximo" />
            <NotaField label="O que foi conversado" value={ctxt} onChange={setCtxt} testid="crm-contato-texto" />
            <Button size="sm" onClick={() => { if (!canal) return toast.error("Informe o CANAL UTILIZADO"); if (!res) return toast.error("Informe o RESULTADO DO CONTATO"); return run(() => api.post(`/crm/leads/${ld.id}/contato`, { canal, resultado: res, texto: ctxt, proximo: prox ? localParaIso(prox) : null }), "Contato registrado").then((ok) => { if (ok) { setCanal(""); setRes(""); setCtxt(""); setRev((x) => x + 1); } }); }} data-testid="crm-registrar-contato">Registrar contato</Button>
            <div className="flex items-end gap-2"><TextField className="flex-1" label="Ajustar próximo follow-up" type="datetime-local" value={fu} onChange={setFu} testid="crm-ajustar-fu" />
              <Button size="sm" variant="outline" onClick={() => run(() => api.post(`/crm/leads/${ld.id}/followup`, { data: fu ? localParaIso(fu) : null }), "Follow-up ajustado")} data-testid="crm-salvar-fu">Salvar</Button></div>
          </Card>
          <Card className="space-y-2 p-4">
            <h4 className="font-semibold">Agendar visita</h4>
            <TextField label="Data e horário" type="datetime-local" value={vis.inicio} onChange={(v) => setVis({ ...vis, inicio: v })} testid="crm-visita-inicio" />
            <TextField label="Local/produto" value={vis.local} onChange={(v) => setVis({ ...vis, local: v })} testid="crm-visita-local" />
            <Button size="sm" disabled={!vis.inicio} onClick={() => run(() => api.post(`/crm/leads/${ld.id}/visita`, { inicio: localParaIso(vis.inicio), local: vis.local }), "Visita agendada — imobiliária notificada")} data-testid="crm-agendar-visita">Agendar visita</Button>
            {(full?.agendamentos || []).filter((a) => a.tipo === "visita").slice(0, 3).map((a) => <p key={a.id} className="text-xs text-muted-foreground">{fmtDateTime(a.inicio)} · {a.status}</p>)}
          </Card>
          <Card className="space-y-2 p-4">
            <h4 className="font-semibold">Anotações e perfil do cliente</h4>
            <div className="grid grid-cols-2 gap-2">
              {[["renda", "Renda aprox."], ["entrada", "Entrada disponível"], ["regiao", "Região"], ["finalidade", "Finalidade"]].map(([k, l]) => <TextField key={k} label={l} value={perfil[k] || ""} onChange={(v) => setPerfil({ ...perfil, [k]: v })} testid={`crm-perfil-${k}`} />)}
              <NativeSelect label="Tipo de imóvel de interesse" value={tipoIm} onChange={setTipoIm} options={cfg.tipos_imovel} testid="crm-tipo-imovel" />
            </div>
            <NotaField label="Nova anotação" value={nota} onChange={setNota} testid="crm-nota" />
            <Button size="sm" onClick={() => run(() => api.post(`/crm/leads/${ld.id}/anotacao`, { texto: nota, perfil, tipo_imovel: tipoIm }), "Anotação salva").then((ok) => ok && setNota(""))} data-testid="crm-salvar-nota">Salvar anotação/perfil</Button>
            <div className="max-h-80 space-y-1 overflow-auto">{[...(full?.observacoes || [])].reverse().map((o) => <p key={o.id} className="text-xs" data-testid={`crm-obs-${o.id}`}><b>{fmtDateTime(o.data)}</b>{o.autor ? ` · ${o.autor}` : ""} <TextoLongo texto={o.texto} testid={`crm-obs-texto-${o.id}`} /><Alterado em={o.alterado_em} /><AlterarAndamentoBtn lid={ld.id} tipo="observacao" reg={o} onDone={recarregar} /></p>)}</div>
          </Card>
          <Card className="space-y-2 p-4">
            <h4 className="font-semibold">Encerrar atendimento</h4>
            <NativeSelect label="Motivo (obrigatório)" value={enc.motivo} onChange={(v) => setEnc({ ...enc, motivo: v })} options={cfg.motivos} testid="crm-motivo" />
            {enc.motivo === "Outro" && <TextField label="Descreva o motivo" value={enc.texto} onChange={(v) => setEnc({ ...enc, texto: v })} testid="crm-motivo-texto" />}
            <TextField label="Recontatar em (opcional)" type="date" value={enc.recontatar_em} onChange={(v) => setEnc({ ...enc, recontatar_em: v })} testid="crm-recontatar-em" />
            <p className="text-[11px] text-muted-foreground">Encerrado: o lead ainda pode ser contatado no futuro. Ele sai do seu perfil e vai para "Encerrados – pode contatar".</p>
            <Button size="sm" variant="destructive" disabled={!enc.motivo} onClick={() => run(() => api.post(`/crm/leads/${ld.id}/encerrar`, { ...enc, recontatar_em: enc.recontatar_em || null }), "Lead encerrado — saiu do seu perfil").then((ok) => ok && onClose())} data-testid="crm-encerrar">Encerrar</Button>
            <h4 className="pt-2 font-semibold">Descartar lead</h4>
            <NativeSelect label="Motivo do descarte (obrigatório)" value={dsc.motivo} onChange={(v) => setDsc({ ...dsc, motivo: v })} options={cfg.motivos_descarte || []} testid="crm-descarte-motivo" />
            <TextField label={dsc.motivo === "Outro" ? "Descreva o motivo" : "Observação (opcional)"} value={dsc.texto} onChange={(v) => setDsc({ ...dsc, texto: v })} testid="crm-descarte-texto" />
            <p className="text-[11px] text-muted-foreground">Descartar: lead que não serve (telefone inválido, duplicado, spam…). Sai do seu perfil e vai para análise do gerente.</p>
            <Button size="sm" variant="outline" className="border-red-300 text-red-700" disabled={!dsc.motivo} onClick={() => run(() => api.post(`/crm/leads/${ld.id}/descartar`, dsc), "Descarte enviado para análise do gerente").then((ok) => ok && onClose())} data-testid="crm-descartar">Descartar</Button>
            <h4 className="pt-2 font-semibold">Histórico</h4>
            <div className="max-h-32 space-y-1 overflow-auto">{[...(full?.historico || [])].reverse().map((h, i) => <p key={i} className="text-xs"><b>{fmtDateTime(h.data)}</b> {h.descricao}</p>)}</div>
          </Card>
        </div>
      </DialogContent>
    </Dialog>
  );
}

function SaidasPainel({ f }) {
  const [rows, setRows] = useState([]);
  useEffect(() => { api.get("/crm/saidas-painel", { params: { ...(f.de ? { de: f.de } : {}), ...(f.ate ? { ate: f.ate } : {}) } }).then((r) => setRows(r.data)).catch(() => {}); }, [f.de, f.ate]);
  return (
    <Card className="overflow-x-auto p-0" data-testid="saidas-painel">
      <h4 className="px-3 pt-3 text-sm font-semibold">Encerrados x descartados por corretor</h4>
      <table className="w-full text-sm"><thead className="bg-secondary/60 text-left text-xs uppercase"><tr><th className="px-3 py-2">Corretor</th><th className="px-3 py-2">Encerrados</th><th className="px-3 py-2">Descartados</th><th className="px-3 py-2">Motivos</th></tr></thead>
        <tbody>{rows.map((r) => <tr key={r.corretor_nome} className="border-t"><td className="px-3 py-2">{r.corretor_nome}</td><td className="px-3 py-2">{r.encerrados}</td><td className="px-3 py-2">{r.descartados}</td>
          <td className="px-3 py-2 text-xs">{Object.entries(r.motivos_encerramento).map(([m, n]) => `${m}: ${n}`).join(" · ")}{Object.keys(r.motivos_descarte).length ? ` | Descarte: ${Object.entries(r.motivos_descarte).map(([m, n]) => `${m}: ${n}`).join(" · ")}` : ""}</td></tr>)}</tbody></table>
    </Card>
  );
}

function Encerrados({ cfg, corretores }) {
  const [f, setF] = useState({ motivo: "", corretor_id: "", de: "", ate: "" });
  const [d, setD] = useState({ leads: [], painel: [] });
  const [re, setRe] = useState(null);
  const load = () => api.get("/crm/encerrados", { params: Object.fromEntries(Object.entries(f).filter(([, v]) => v)) }).then((r) => setD(r.data));
  useEffect(() => { load(); }, [JSON.stringify(f)]); // eslint-disable-line
  const reativar = async (body) => {
    try {
      const { data } = await api.post(`/crm/leads/${re.id}/reativar`, body);
      toast.success(data.roleta ? `Reativado e enviado à roleta ${data.roleta}` : "Lead reativado"); setRe(null); load();
    } catch (e) {
      const det = e.response?.data?.detail;
      if (det?.code === "produto_nao_atendido" && window.confirm(`${det.message}. Atribuir mesmo assim?`)) return reativar({ ...body, confirmar_excecao: true });
      toast.error(errMsg(e));
    }
  };
  return (
    <div className="space-y-4" data-testid="crm-encerrados">
      <div className="flex flex-wrap gap-2">
        <NativeSelect className="w-56" label="Motivo" value={f.motivo} onChange={(v) => setF({ ...f, motivo: v })} options={cfg.motivos} placeholder="Todos" testid="enc-filtro-motivo" />
        <NativeSelect className="w-56" label="Corretor" value={f.corretor_id} onChange={(v) => setF({ ...f, corretor_id: v })} options={corretores.map((c) => ({ value: c.id, label: c.name }))} placeholder="Todos" testid="enc-filtro-corretor" />
        <Field label="De"><DateInput value={f.de} onChange={(v) => setF({ ...f, de: v })} testid="enc-de" /></Field>
        <Field label="Até"><DateInput value={f.ate} onChange={(v) => setF({ ...f, ate: v })} testid="enc-ate" /></Field>
        <LimparFiltros testid="enc-limpar-filtros" ativo={Object.values(f).some(Boolean)} onClick={() => setF({ motivo: "", corretor_id: "", de: "", ate: "" })} />
      </div>
      <SaidasPainel f={f} />
      <Card className="overflow-x-auto p-0" data-testid="enc-painel">
        <table className="w-full text-sm"><thead className="bg-secondary/60 text-left text-xs uppercase"><tr><th className="px-3 py-2">Corretor</th><th className="px-3 py-2">Total</th><th className="px-3 py-2">Motivos</th></tr></thead>
          <tbody>{d.painel.map((r) => <tr key={r.corretor_nome} className="border-t"><td className="px-3 py-2">{r.corretor_nome}</td><td className="px-3 py-2">{r.total}</td><td className="px-3 py-2 text-xs">{Object.entries(r.motivos).map(([m, n]) => `${m}: ${n}`).join(" · ")}</td></tr>)}</tbody></table>
      </Card>
      {d.leads.length === 0 ? <Empty>Nenhum lead encerrado.</Empty> : d.leads.map((ld) => (
        <Card key={ld.id} className="flex flex-wrap items-center justify-between gap-2 p-3 text-sm" data-testid={`enc-lead-${ld.id}`}>
          <div><b>{ld.nome}</b> · {ld.produto?.nome}<p className="text-xs text-muted-foreground">{ld.encerrado.motivo}{ld.encerrado.texto ? ` — ${ld.encerrado.texto}` : ""} · {fmtDateTime(ld.encerrado.em)} · corretor {ld.encerrado.corretor_nome || "-"} · encerrado por {ld.encerrado.por_nome}</p></div>
          <Button size="sm" variant="outline" onClick={() => setRe(ld)} data-testid={`enc-reativar-${ld.id}`}>Reativar</Button>
        </Card>
      ))}
      <Dialog open={!!re} onOpenChange={() => setRe(null)}>
        <DialogContent data-testid="enc-reativar-dialog">
          <DialogHeader><DialogTitle>Reativar {re?.nome}</DialogTitle></DialogHeader>
          <NativeSelect label="Atribuir ao corretor" value={re?._c || ""} onChange={(v) => setRe({ ...re, _c: v })} options={corretores.map((c) => ({ value: c.id, label: c.name }))} testid="enc-reativar-corretor" />
          <DialogFooter>
            <Button variant="outline" onClick={() => reativar({ roleta: true })} data-testid="enc-reativar-roleta">Enviar à roleta</Button>
            <Button disabled={!re?._c} onClick={() => reativar({ corretor_id: re._c })} data-testid="enc-reativar-atribuir">Atribuir</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

function ConfigCRM({ cfg, onClose }) {
  const [c, setC] = useState({ ...cfg, motivosTxt: cfg.motivos.join("\n") });
  const save = async (confirmar = false) => {
    try { await api.put("/crm/config", { ...c, confirmar, motivos: c.motivosTxt.split("\n"), motivos_descarte: (c.descTxt ?? (cfg.motivos_descarte || []).join("\n")).split("\n") }); toast.success("Configuração do CRM salva"); onClose(true); } catch (e) { const d = e.response?.data?.detail; if (d?.code === "confirmar_migracao") { if (window.confirm(d.message)) save(true); return; } toast.error(errMsg(e)); }
  };
  return (
    <Dialog open onOpenChange={() => onClose(false)}>
      <DialogContent className="max-h-[90vh] max-w-2xl overflow-y-auto" data-testid="crm-config-dialog">
        <DialogHeader><DialogTitle>Configurar CRM</DialogTitle></DialogHeader>
        <p className="text-xs font-semibold uppercase text-muted-foreground">Colunas e prazo de follow-up (dias)</p>
        <p className="text-xs text-muted-foreground" data-testid="crm-cfg-fileiras-dica">Para remover, ordenar ou mudar a cor das colunas, use Configurações → Fileiras do Kanban (os leads são migrados automaticamente).</p>
        {c.colunas.map((col, i) => (
          <div key={col.id} className="flex gap-2">
            <TextField className="flex-1" label="" value={col.nome} onChange={(v) => setC({ ...c, colunas: c.colunas.map((x, j) => (j === i ? { ...x, nome: v } : x)) })} testid={`crm-cfg-coluna-${i}`} />
            <TextField className="w-28" label="" type="number" value={c.prazos[col.id] ?? ""} onChange={(v) => setC({ ...c, prazos: { ...c.prazos, [col.id]: v } })} testid={`crm-cfg-prazo-${col.id}`} />
          </div>
        ))}
        <Button size="sm" variant="outline" onClick={() => setC({ ...c, colunas: [...c.colunas, { id: "", nome: "Nova coluna" }] })} data-testid="crm-cfg-add-coluna">Adicionar coluna</Button>
        <label className="text-xs font-semibold uppercase text-muted-foreground">Motivos de encerramento (um por linha)</label>
        <textarea className="min-h-32 rounded-md border p-2 text-sm" value={c.motivosTxt} onChange={(e) => setC({ ...c, motivosTxt: e.target.value })} data-testid="crm-cfg-motivos" />
        <label className="text-xs font-semibold uppercase text-muted-foreground">Motivos de descarte (um por linha)</label>
        <textarea className="min-h-28 rounded-md border p-2 text-sm" value={c.descTxt ?? (cfg.motivos_descarte || []).join("\n")} onChange={(e) => setC({ ...c, descTxt: e.target.value })} data-testid="crm-cfg-motivos-descarte" />
        <div className="grid grid-cols-2 gap-2">
          <TextField label="Lembrete de visita no dia anterior (hora)" value={c.visita_dia_anterior_hora} onChange={(v) => setC({ ...c, visita_dia_anterior_hora: v })} testid="crm-cfg-vespera" />
          <TextField label="Lembrete de visita (horas antes)" type="number" value={c.visita_horas_antes} onChange={(v) => setC({ ...c, visita_horas_antes: v })} testid="crm-cfg-horas" />
          <TextField label="Antecipar follow-ups no plantão (até X dias)" type="number" value={c.antecipar_plantao_dias} onChange={(v) => setC({ ...c, antecipar_plantao_dias: v })} testid="crm-cfg-antecipar" />
          <TextField label="Avisar gerente após X dias de atraso" type="number" value={c.atraso_gerente_dias} onChange={(v) => setC({ ...c, atraso_gerente_dias: v })} testid="crm-cfg-atraso" />
          <TextField label="Horário do resumo do dia (push)" value={c.resumo_hora || "08:00"} onChange={(v) => setC({ ...c, resumo_hora: v })} testid="crm-cfg-resumo-hora" />
          <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={c.resumo_ativo !== false} onChange={(e) => setC({ ...c, resumo_ativo: e.target.checked })} data-testid="crm-cfg-resumo-ativo" />Enviar resumo do dia automaticamente</label>
        </div>
        <DialogFooter><Button onClick={() => save()} data-testid="crm-cfg-salvar">Salvar</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function Resumo8h() {
  const [s, setS] = useState(null);
  const load = () => api.get("/crm/resumo-8h").then((r) => setS(r.data)).catch(() => {});
  useEffect(() => { load(); }, []);
  if (!s) return null;
  const tog = async () => { try { await api.put("/crm/resumo-8h", { receber: !s.receber }); load(); } catch (e) { toast.error(errMsg(e)); } };
  const teste = async () => {
    try {
      const { data } = await api.post("/crm/resumo-8h/teste");
      toast.success(data.dispositivos_web + data.dispositivos_app ? `Resumo enviado para ${data.dispositivos_web + data.dispositivos_app} dispositivo(s)` : "Resumo salvo nos avisos do sistema. Ative as notificações (sino no topo) para recebê-lo no celular.");
    } catch (e) { toast.error(errMsg(e)); }
  };
  const disp = s.dispositivos_web + s.dispositivos_app;
  return (
    <div className="mt-3 flex flex-wrap items-center gap-3 border-t pt-3 text-xs" data-testid="crm-resumo-8h">
      <label className="flex items-center gap-2 font-medium"><input type="checkbox" checked={s.receber} onChange={tog} data-testid="crm-resumo-8h-toggle" />Receber este resumo todo dia às {s.hora} no celular</label>
      <span className={disp ? "text-emerald-700" : "text-amber-700"} data-testid="crm-resumo-8h-dispositivos">{disp ? `${disp} dispositivo(s) com avisos ativos` : "Nenhum dispositivo com avisos ativos — toque no sino do topo neste celular"}</span>
      {!s.ativo_geral && <span className="text-red-700">Envio automático desligado pelo ADMINISTRADOR</span>}
      <Button size="sm" variant="outline" onClick={teste} data-testid="crm-resumo-8h-teste">Enviar teste agora</Button>
      {s.gestor && <>
        <label className="flex items-center gap-2 font-medium"><input type="checkbox" checked={s.receber_gestor} onChange={async () => { await api.put("/crm/resumo-gestor", { receber: !s.receber_gestor }); load(); }} data-testid="crm-resumo-gestor-toggle" />Receber às {s.hora} o resumo da equipe (atrasados e visitas)</label>
        <Button size="sm" variant="outline" onClick={async () => { try { await api.post("/crm/resumo-gestor/teste"); toast.success("Resumo da equipe enviado aos seus avisos"); } catch (e) { toast.error(errMsg(e)); } }} data-testid="crm-resumo-gestor-teste">Testar resumo da equipe</Button>
      </>}
    </div>
  );
}

function ResumoDia({ corr, abrir, versao }) {
  const [r, setR] = useState(null);
  const chave = `crm-resumo-${new Date().toISOString().slice(0, 10)}`;
  const [aberto, setAberto] = useState(() => localStorage.getItem(chave) !== "fechado");
  useEffect(() => { api.get("/crm/resumo-dia", { params: corr ? { corretor_id: corr } : {} }).then((x) => setR(x.data)).catch(() => {}); }, [corr, versao]);
  if (!r) return null;
  const tot = r.followups_hoje.length + r.atrasados.length + r.visitas_hoje.length;
  const toggle = () => { localStorage.setItem(chave, aberto ? "fechado" : "aberto"); setAberto(!aberto); };
  const hora = (s) => new Date(s).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit", timeZone: "America/Sao_Paulo" });
  const Col = ({ titulo, cor, itens, render, testid }) => (
    <div className="min-w-0" data-testid={testid}>
      <p className={`mb-2 text-xs font-semibold uppercase tracking-wide ${cor}`}>{titulo} ({itens.length})</p>
      {itens.length === 0 ? <p className="text-xs text-muted-foreground">Nada por aqui.</p> : (
        <div className="max-h-48 space-y-1 overflow-auto">{itens.map(render)}</div>
      )}
    </div>
  );
  const Item = ({ id, children, testid }) => (
    <button type="button" onClick={() => abrir(id)} className="block w-full truncate rounded-lg px-2 py-1 text-left text-sm hover:bg-secondary" data-testid={testid}>{children}</button>
  );
  return (
    <Card className="mb-4 p-4" data-testid="crm-resumo-dia">
      <div className="flex items-center justify-between gap-2">
        <p className="font-display font-semibold">Resumo do dia · {new Date(r.data + "T12:00").toLocaleDateString("pt-BR", { weekday: "long", day: "2-digit", month: "2-digit" })}
          <span className="ml-2 text-sm font-normal text-muted-foreground" data-testid="crm-resumo-total">{tot === 0 ? "tudo em dia" : `${tot} item(ns)`}</span></p>
        <Button size="sm" variant="ghost" onClick={toggle} data-testid="crm-resumo-toggle">{aberto ? "Ocultar" : "Mostrar"}</Button>
      </div>
      {aberto && (
        <div className="mt-3 grid gap-4 md:grid-cols-3">
          <Col titulo="Atrasados" cor="text-red-700" itens={r.atrasados} testid="crm-resumo-atrasados"
            render={(x) => <Item key={x.id} id={x.id} testid={`resumo-atrasado-${x.id}`}><span className="mr-1 inline-block h-2 w-2 rounded-full bg-red-500" />{x.nome} · {x.dias_atraso} dia(s){x.corretor_nome && corr === "" ? ` · ${x.corretor_nome}` : ""}</Item>} />
          <Col titulo="Follow-ups de hoje" cor="text-amber-700" itens={r.followups_hoje} testid="crm-resumo-hoje"
            render={(x) => <Item key={x.id} id={x.id} testid={`resumo-hoje-${x.id}`}><span className="mr-1 inline-block h-2 w-2 rounded-full bg-amber-400" />{hora(x.proximo_followup)} · {x.nome} · {x.produto?.nome}</Item>} />
          <Col titulo="Visitas de hoje" cor="text-emerald-700" itens={r.visitas_hoje} testid="crm-resumo-visitas"
            render={(x) => <Item key={x.id} id={x.lead_id} testid={`resumo-visita-${x.id}`}><span className="mr-1 inline-block h-2 w-2 rounded-full bg-emerald-500" />{hora(x.inicio)} · {x.lead_nome} · {x.local || x.produto_nome}</Item>} />
        </div>
      )}
      {!corr && <Resumo8h />}
    </Card>
  );
}

function MetaDia({ corr, versao }) {
  const [m, setM] = useState(null);
  useEffect(() => { api.get("/crm/meta-dia", { params: corr ? { corretor_id: corr } : {} }).then((x) => setM(x.data)).catch(() => {}); }, [corr, versao]);
  if (!m) return null;
  const cor = m.pct >= 100 ? "bg-emerald-500" : m.pct >= 50 ? "bg-amber-400" : "bg-red-500";
  return (
    <Card className="mb-4 flex flex-wrap items-center gap-4 p-4" data-testid="crm-meta-dia">
      <p className="font-display font-semibold">Meta do dia</p>
      <p className="tabular text-2xl font-bold" data-testid="crm-meta-valor">{m.concluidos}<span className="text-base font-normal text-muted-foreground"> de {m.previstos} follow-ups</span></p>
      <div className="h-2 min-w-[8rem] flex-1 overflow-hidden rounded-full bg-secondary"><div className={`h-full ${cor} transition-all`} style={{ width: `${Math.min(m.pct, 100)}%` }} /></div>
      <p className="text-xs text-muted-foreground" data-testid="crm-meta-detalhe">{m.pct}% · faltam {m.pendentes_hoje} de hoje e {m.atrasados} atrasado(s)</p>
    </Card>
  );
}

function Ranking() {
  const [sem, setSem] = useState(0);
  const [r, setR] = useState(null);
  useEffect(() => { api.get("/crm/ranking-semanal", { params: { semana: sem } }).then((x) => setR(x.data)).catch(() => {}); }, [sem]);
  if (!r) return null;
  const br = (d) => d.split("-").reverse().slice(0, 2).join("/");
  const max = Math.max(1, ...r.ranking.map((x) => x.concluidos));
  return (
    <Card className="mb-4 p-4" data-testid="crm-ranking-semanal">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <p className="font-display font-semibold">Ranking semanal de follow-ups concluídos · {br(r.inicio)} a {br(r.fim)}</p>
        <div className="flex gap-1">
          <Button size="sm" variant="outline" onClick={() => setSem(sem + 1)} disabled={sem >= 12} data-testid="ranking-anterior">Semana anterior</Button>
          <Button size="sm" variant="outline" onClick={() => setSem(Math.max(0, sem - 1))} disabled={sem === 0} data-testid="ranking-proxima">Próxima</Button>
        </div>
      </div>
      <div className="grid gap-x-6 gap-y-1 md:grid-cols-2">
        {r.ranking.map((x) => (
          <div key={x.corretor_id} className="flex items-center gap-2 text-sm" data-testid={`ranking-${x.corretor_id}`}>
            <span className="w-6 text-right font-bold tabular">{x.posicao}º</span>
            <span className="w-28 truncate">{x.corretor_nome}</span>
            <div className="h-2 flex-1 overflow-hidden rounded-full bg-secondary"><div className="h-full bg-primary" style={{ width: `${(x.concluidos / max) * 100}%` }} /></div>
            <span className="w-8 text-right font-semibold tabular">{x.concluidos}</span>
          </div>
        ))}
      </div>
    </Card>
  );
}

function PainelGestor({ abrir }) {
  const [d, setD] = useState(null);
  useEffect(() => { api.get("/crm/painel-gestor").then((x) => setD(x.data)).catch((e) => toast.error(errMsg(e))); }, []);
  if (!d) return null;
  return (
    <div data-testid="crm-painel-gestor">
      <Ranking />
      <p className="mb-3 text-sm text-muted-foreground" data-testid="painel-totais">Equipe hoje: {d.totais.concluidos} de {d.totais.previstos} follow-ups concluídos · {d.totais.atrasados} atrasado(s) · {d.totais.pendentes_hoje} pendente(s) de hoje</p>
      {d.equipe.length === 0 ? <Empty>Nenhum corretor na sua equipe.</Empty> : (
        <div className="flex gap-3 overflow-x-auto pb-4">
          {d.equipe.map((r) => (
            <div key={r.corretor_id} className="w-64 shrink-0 rounded-2xl bg-secondary/50 p-3" data-testid={`painel-corretor-${r.corretor_id}`}>
              <p className="font-semibold">{r.corretor_nome}</p>
              <p className="text-xs text-muted-foreground">Meta do dia: <b>{r.concluidos} de {r.previstos}</b> ({r.pct}%) · hoje pendentes {r.pendentes_hoje}</p>
              <p className={`mt-2 text-xs font-semibold uppercase ${r.atrasados ? "text-red-700" : "text-emerald-700"}`}>Atrasados ({r.atrasados})</p>
              <div className="mt-1 max-h-80 space-y-1 overflow-auto">
                {r.atrasados_lista.map((x) => (
                  <button key={x.id} type="button" onClick={() => abrir(x)} className="block w-full rounded-lg bg-white px-2 py-1 text-left text-xs shadow-sm hover:shadow" data-testid={`painel-atrasado-${x.id}`}>
                    <span className="mr-1 inline-block h-2 w-2 rounded-full bg-red-500" /><b>{x.nome}</b> · {x.dias_atraso} dia(s)<span className="block truncate text-muted-foreground">{x.produto?.nome}</span>
                  </button>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default function MeuCRM() {
  const { can, user } = useAuth();
  const [d, setD] = useState(null);
  const [colorido, setColoridoS] = useState(() => localStorage.getItem("crm_kanban_colorido") === "1");
  // Preferência de cores gravada no servidor (vale em qualquer aparelho, após logout ou limpar cache).
  useEffect(() => { api.get("/me/prefs/kanban").then((r) => { if (r.data?.modo) { setColoridoS(r.data.modo === "colorido"); localStorage.setItem("crm_kanban_colorido", r.data.modo === "colorido" ? "1" : "0"); } }).catch(() => {}); }, []);
  const setColorido = (v) => {
    if (v === colorido) return;
    setColoridoS(v); localStorage.setItem("crm_kanban_colorido", v ? "1" : "0");
    api.put("/me/prefs/kanban", { modo: v ? "colorido" : "normal" }).then(() => toast.success("Preferência de cores salva", { id: "kanban-pref" })).catch((e) => toast.error(errMsg(e)));
  };
  const [aba, setAba] = useState(() => new URLSearchParams(window.location.search).get("aba") || "kanban");
  const [sel, setSel] = useState(null);
  useEffect(() => {
    const lid = new URLSearchParams(window.location.search).get("lead");
    if (lid) api.get(`/leads/${lid}`).then((r) => setSel(r.data)).catch(() => {});
  }, []);
  const [corr, setCorr] = useState("");
  const [corretores, setCorretores] = useState([]);
  const [cfgOpen, setCfgOpen] = useState(false);
  const [tipos, setTipos] = useState([]);
  const equipe = can("leads.gerenciar") && user.role !== "SDR";
  const gestor = ["ADMIN", "GERENTE", "SUPERVISOR"].includes(user.role) && can("leads.gerenciar");
  const load = () => api.get("/crm", { params: corr ? { corretor_id: corr } : {} }).then((r) => setD(r.data)).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { load(); }, [corr, aba]); // eslint-disable-line
  useEffect(() => {
    api.get("/crm/config").then((r) => setTipos(r.data.tipos_imovel));
    if (can("leads.gerenciar")) api.get("/leads-corretores").then((r) => setCorretores(r.data)).catch(() => {});
  }, []); // eslint-disable-line
  const [revTodos, setRevTodos] = useState(0);
  const busca = useBuscaCliente(corr);
  const [zoom, setZoom] = useZoomKanban(user.id);
  const [modo, setModo] = useModoCard(user.id);
  const fProd = useFiltroProduto(user);
  const [ordem, salvarOrdem] = useOrdemPessoal();
  const [apagar, setApagar] = useState(null);
  const [arrastaCol, setArrastaCol] = useState(null);
  const [termo, setTermo] = useState("");
  const [fixo, setFixo] = useFixoKanban(user.id);
  const [resumo, setResumo] = useState(false);
  const fx = fixo && aba === "kanban";
  useTituloTela(fx ? "Meu CRM" : "");
  useEffect(() => {
    if (!resumo) return undefined;
    const f = () => setResumo(false);
    const k = (e) => e.key === "Escape" && f();
    window.addEventListener("scroll", f, { passive: true }); window.addEventListener("keydown", k);
    return () => { window.removeEventListener("scroll", f); window.removeEventListener("keydown", k); };
  }, [resumo]);
  const mover = async (lid, etapa) => {
    const ld = d.leads.find((x) => x.id === lid) || busca.res?.leads.find((x) => x.id === lid);
    if (!lid || ld?.crm_etapa === etapa) return;
    if (ld) setD((x) => ({ ...x, leads: x.leads.map((l) => (l.id === lid ? { ...l, crm_etapa: etapa } : l)) }));
    busca.mover(lid, etapa);
    try { await api.post(`/crm/leads/${lid}/etapa`, { etapa }); load(); setRevTodos((r) => r + 1); if (busca.ativa) busca.refresh(); } catch (e) { toast.error(errMsg(e)); load(); if (busca.ativa) busca.refresh(); }
  };
  if (!d) return null;
  const cfg = { ...d.config, tipos_imovel: tipos };
  const cols = ordenar(cfg.colunas, ordem);
  const cabecalho = (
      <PageHead title="Meu CRM" sub="Arraste as caixinhas entre as situações (no celular, toque e escolha a situação). Verde: no prazo · Amarelo: vence hoje · Vermelho: atrasado. Use Kanban Colorido para pintar as caixinhas pelo momento do lead.">
        {gestor && <Button variant={aba === "gestor" ? "default" : "outline"} className="rounded-full" onClick={() => setAba(aba === "gestor" ? "kanban" : "gestor")} data-testid="crm-aba-gestor">Painel do gestor</Button>}
        <Button variant={aba === "efetividade" ? "default" : "outline"} className="rounded-full" onClick={() => setAba(aba === "efetividade" ? "kanban" : "efetividade")} data-testid="crm-aba-efetividade">Efetividade do follow-up</Button>
        {can("followup.equipe") && <Button variant={aba === "followups" ? "default" : "outline"} className="rounded-full" onClick={() => setAba(aba === "followups" ? "kanban" : "followups")} data-testid="crm-aba-followups">Follow-ups</Button>}
        {can("leads.gerenciar") && <Button variant={aba === "encerrados" ? "default" : "outline"} className="rounded-full" onClick={() => setAba(aba === "encerrados" ? "kanban" : "encerrados")} data-testid="crm-aba-encerrados"><Archive className="mr-1 h-4 w-4" />Encerrados</Button>}
        {can("leads.importar") && <ImportarPlanilha onDone={() => { load(); setRevTodos((r) => r + 1); }} />}
        {can("config.gerenciar") && <Button variant="outline" className="rounded-full" onClick={() => setCfgOpen(true)} data-testid="crm-config-btn"><Settings2 className="mr-1 h-4 w-4" />Configurar</Button>}
      </PageHead>
  );
  const indicadores = <>
        {(!equipe || corr) && <MetaDia corr={corr} versao={JSON.stringify(d.leads.map((l) => [l.id, l.proximo_followup]))} />}
        <ResumoDia corr={corr} versao={JSON.stringify(d.leads.map((l) => [l.id, l.proximo_followup, l.crm_etapa]))} abrir={(lid) => { const ld = d.leads.find((x) => x.id === lid); if (ld) { setResumo(false); setSel(ld); } else toast.info("Lead fora do quadro atual"); }} />
  </>;
  return (
    <div data-testid="meu-crm-page" data-fixo={fx ? "1" : "0"}>
      {!fx && cabecalho}
      {aba === "efetividade" ? <><Efetividade />{can("followup.metricas_flyer") && <div className="mt-4"><MetricasFlyer /></div>}</> : aba === "followups" ? <FollowupsPainel abrir={(x) => api.get(`/leads/${x.id}`).then((r) => setSel(r.data)).catch(() => {})} /> : aba === "gestor" ? <><TermoRelatorio /><div className="h-3" /><PainelGestor abrir={(x) => setSel({ ...x, crm_etapa: x.crm_etapa || "novo" })} /></> : aba === "encerrados" ? <Encerrados cfg={cfg} corretores={corretores} /> : (
        <div className={fx ? "relative flex h-[calc(100vh-9.5rem)] flex-col sm:h-[calc(100vh-10.5rem)]" : ""} data-testid="crm-kanban-area">
        {!fx && indicadores}
        {fx && resumo && <><div className="fixed inset-0 z-30" onClick={() => setResumo(false)} data-testid="crm-resumo-fundo" />
          <div className="relative z-40 mb-3 max-h-[60vh] shrink-0 overflow-auto rounded-2xl border bg-background p-4 shadow-2xl" data-testid="crm-resumo-painel">{cabecalho}{indicadores}</div></>}
        <div className="mb-2 flex flex-wrap items-center gap-2 text-xs" data-testid="crm-kanban-modo">
          <span className="font-semibold">Kanban:</span>
          {[[false, "Normal"], [true, "Colorido"]].map(([v, l]) => <button key={l} onClick={() => setColorido(v)} data-testid={`crm-kanban-${v ? "colorido" : "normal"}`} className={`rounded-full border px-3 py-1 font-semibold ${colorido === v ? "bg-primary text-white" : "bg-card"}`}>{l}</button>)}
          {colorido && Object.entries(CORES_KANBAN).map(([k, c]) => <span key={k} className={`rounded-full border px-2 py-0.5 ${c.web}`} data-testid={`crm-legenda-${k}`}>{c.rot}</span>)}
          {colorido && <span className="rounded-full border-2 border-red-500 bg-red-50 px-2 py-0.5 font-semibold text-red-800">Entrou novamente / Transferência pendente</span>}
          {colorido && <button className="rounded-full border px-2 py-0.5 font-semibold underline" onClick={() => setColorido(false)} data-testid="crm-kanban-restaurar">Restaurar cores padrão</button>}
          {ordem.length > 0 && <button className="rounded-full border px-2 py-0.5 font-semibold underline" onClick={() => salvarOrdem([])} data-testid="crm-ordem-restaurar">Restaurar ordem padrão</button>}
        </div>
        {equipe && <div className={`mb-2 flex flex-wrap items-center gap-2 text-xs ${fx && resumo ? "relative z-40" : ""}`} data-testid="crm-linha-corretor">
          <span className="font-semibold">Corretor:</span>
          <NativeSelect className="w-60" label="" value={corr} onChange={setCorr} options={corretores.map((c) => ({ value: c.id, label: c.name }))} placeholder="Todos os corretores" testid="crm-filtro-corretor" />
          {corr ? <span className="text-muted-foreground" data-testid="crm-filtro-corretor-info">Mostrando só os leads de <b>{corretores.find((c) => c.id === corr)?.name || "corretor"}</b> ({d.leads.length})</span> : <span className="text-muted-foreground">Mostrando os leads de todos os corretores ({d.leads.length})</span>}
          <LimparFiltros testid="crm-limpar-filtros" ativo={!!corr} onClick={() => setCorr("")} />
        </div>}
        <div className="mb-2 flex items-center gap-3" data-testid="crm-linha-termo"><div className="shrink-0"><TermoFiltro valor={termo} onChange={setTermo} /></div>
          <FiltroProduto f={fProd} user={user} leads={(busca.ativa ? (busca.res?.leads || []) : d.leads).filter((l) => !termo || termoDe(l) === termo)} /></div>
        <div className={`mb-2 flex flex-wrap items-center justify-between gap-2 ${fx && resumo ? "relative z-40" : ""}`} data-testid="crm-kanban-topo"><BuscaCliente b={busca} filtro={(l) => passaProduto(fProd, l) && (!termo || termoDe(l) === termo)} /><div className="flex flex-wrap items-center gap-2"><FixarBtns fixo={fx} setFixo={setFixo} resumo={resumo} setResumo={setResumo} /><ModoCard modo={modo} setModo={setModo} /><ZoomKanban z={zoom} setZ={setZoom} /></div></div>
        <TopScroll className={fx ? "flex min-h-0 flex-1 gap-3 overflow-auto pb-4" : "flex gap-3 overflow-x-auto pb-4"} onScroll={() => resumo && setResumo(false)} testid="crm-kanban">
          <div className="flex min-w-full gap-3" style={{ zoom: zoom / 100 }} data-testid="crm-kanban-zoom">
          {can("crm.todos") && user.role !== "CORRETOR" && !busca.ativa && <ColunaTodos rev={revTodos} termo={termo} passa={(l) => passaProduto(fProd, l)} cfg={cfg} corretores={corretores} onOpen={setSel} reload={load} mover={mover} />}
          {cols.map((col, idx) => {
            const items = (busca.ativa ? (busca.res?.leads || []) : d.leads).filter((l) => l.crm_etapa === col.id && (!termo || termoDe(l) === termo) && passaProduto(fProd, l));
            return (
              <div key={col.id} onDragOver={(e) => e.preventDefault()} onDrop={(e) => { if (arrastaCol) { salvarOrdem(moverCol(cols, arrastaCol, idx)); setArrastaCol(null); return; } mover(e.dataTransfer.getData("lead"), col.id); }}
                className={`w-60 shrink-0 rounded-2xl bg-secondary/50 p-2 ${zoom === 100 ? "xl:w-auto xl:min-w-[11rem] xl:flex-1" : ""}`} data-testid={`crm-coluna-${col.id}`}>
                <div className="mb-2 flex cursor-grab items-center justify-between gap-1 px-1" draggable onDragStart={(e) => { e.dataTransfer.setData("coluna", col.id); setArrastaCol(col.id); }} onDragEnd={() => setArrastaCol(null)} data-testid={`crm-coluna-cabecalho-${col.id}`} title="Arraste para mudar a ordem (só no seu kanban)">
                  <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">{col.nome} <span className="ml-1">({items.length})</span></p>
                  <MenuColuna col={col} idx={idx} total={cols.length} onMover={(p) => salvarOrdem(moverCol(cols, col.id, p))} podeApagar={can("crm.colunas_apagar")} onApagar={() => setApagar(col.id)} />
                </div>
                <div className="space-y-2">{items.map((ld) => <CardLead key={ld.id} ld={ld} onOpen={setSel} colorido={colorido} reload={load} reduzido={modo === "reduzido"} mostrarCorretor={equipe} />)}</div>
              </div>
            );
          })}
          </div>
        </TopScroll>
        </div>
      )}
      {sel && <Detalhe ld={sel} cfg={cfg} mostrarCorretor={equipe} onClose={() => { setSel(null); load(); }} reload={load} />}
      {apagar && <ApagarColuna cid={apagar} onClose={() => setApagar(null)} onDone={() => { setApagar(null); load(); setRevTodos((r) => r + 1); }} />}
      {cfgOpen && <ConfigCRM cfg={cfg} onClose={(ok) => { setCfgOpen(false); if (ok) load(); }} />}
    </div>
  );
}
