import { TermoSelo } from "@/components/Termometro";
import { NotaField, TextoLongo } from "@/components/NotaField";
import { DistribuirBtn } from "@/components/Distribuir";
import { LinkCadastroBtn } from "@/components/LinkCadastro";
import { EditarLeadBtn, PedidoTelGerente } from "@/components/LeadEdit";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { Phone, MessageCircle, UserCheck, CalendarPlus, AlertTriangle } from "lucide-react";
import { api, errMsg, maskPhone, fmtDateTime, fmtAgenda, fileUrl, waNum, montarDataHora, localParaIso } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { LEAD_STATUS, leadStatus, AG_STATUS, agStatus, AG_TIPOS } from "@/lib/leads";
import { NativeSelect, TextField, Field } from "@/components/Kit";
import { DateInput } from "@/components/Inputs";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Sheet, SheetContent, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { SolicitarOrcamentoBtn } from "@/components/SolicitarOrcamento";
import { OrcarBtn, OrcamentosLead } from "@/components/OrcamentosLead";
import { InteresseCampo } from "@/components/FlyersMsgs";
import { TermoVisitaBtn, TermosVisitaLead } from "@/components/TermoVisita";
import { FolhaVisitaBtn } from "@/components/FolhaVisita";
import { avisarContato } from "@/lib/contatoLead";
import { Alterado, AlterarAndamentoBtn, RegistrosCadencia } from "@/components/Andamento";
import CadenciaLead from "@/components/CadenciaLead";

const today = () => new Date().toISOString().slice(0, 10);
const toIso = (d, t) => montarDataHora(d, t);

export function DataHora({ d, t, setD, setT, testid }) {
  return (
    <div className="flex gap-2">
      <div className="flex-1"><DateInput value={d} onChange={setD} min={today()} testid={`${testid}-date`} /></div>
      <Input type="time" className="w-28" value={t} onChange={(e) => setT(e.target.value)} data-testid={`${testid}-time`} />
    </div>
  );
}

export function AgStatusActions({ ag, onDone }) {
  const [st, setSt] = useState(null);
  const [obs, setObs] = useState("");
  const [d, setD] = useState("");
  const [t, setT] = useState("09:00");
  const [real, setReal] = useState("");
  if (ag.status === "visitou") return <FolhaVisitaBtn ag={ag} />;
  if (["no_show", "remarcado"].includes(ag.status)) return null;
  const termo = ag.tipo === "visita" && ["agendado", "confirmado"].includes(ag.status);
  const open = (s) => { setSt(s); setObs(""); setD(""); setReal(""); };
  const go = async (s = st) => {
    try {
      await api.post(`/agenda/${ag.id}/status`, { status: s, observacao: obs, nova_data: s === "remarcado" ? toIso(d, t) : null, realizado_em: real ? localParaIso(real) : null });
      toast.success(`Status: ${agStatus(s).label}`);
      setSt(null);
      onDone?.();
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <>
      <div className="flex flex-wrap gap-1">
        {ag.status === "agendado" && <Button size="sm" variant="outline" className="h-7 border-lime-500 text-xs" onClick={() => go("confirmado")} data-testid={`ag-${ag.id}-confirmar`}>Confirmado</Button>}
        <Button size="sm" variant="outline" className="h-7 border-emerald-600 text-xs" onClick={() => open("visitou")} data-testid={`ag-${ag.id}-visitou`}>Visitou</Button>
        <Button size="sm" variant="outline" className="h-7 border-red-500 text-xs" onClick={() => open("no_show")} data-testid={`ag-${ag.id}-noshow`}>Não compareceu</Button>
        <Button size="sm" variant="outline" className="h-7 border-orange-500 text-xs" onClick={() => open("remarcado")} data-testid={`ag-${ag.id}-remarcar`}>Remarcou</Button>
        {termo && <TermoVisitaBtn agendaId={ag.id} className="h-7 text-xs" label="Termo de visita (assinar)" />}
        <FolhaVisitaBtn ag={ag} />
      </div>
      <Dialog open={!!st} onOpenChange={() => setSt(null)}>
        <DialogContent data-testid="ag-status-dialog">
          <DialogHeader><DialogTitle>{st && agStatus(st).label} · {ag.lead_nome}</DialogTitle></DialogHeader>
          {st === "remarcado" && <Field label="Nova data e horário"><DataHora d={d} t={t} setD={setD} setT={setT} testid="ag-remarcar" /></Field>}
          {st === "visitou" && <Field label="Data/hora real do comparecimento (opcional)"><Input type="datetime-local" value={real} onChange={(e) => setReal(e.target.value)} data-testid="ag-realizado-input" /></Field>}
          <NotaField label={st === "remarcado" ? "Observação (opcional)" : "Observação do atendimento"} value={obs} onChange={setObs} testid="ag-obs-input" />
          <DialogFooter><Button onClick={() => go()} disabled={(st === "remarcado" && !d) || (st !== "remarcado" && !obs.trim())} data-testid="ag-status-confirm">Salvar</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}

function NovoAgendamento({ lead, onDone }) {
  const [f, setF] = useState({ d: "", t: "09:00", tipo: "visita", descricao: "" });
  const save = async () => {
    try { await agendar({ lead_id: lead.id, inicio: toIso(f.d, f.t), tipo: f.tipo, descricao: f.descricao }); toast.success("Agendamento criado"); setF({ ...f, d: "", descricao: "" }); onDone(); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <div className="space-y-2 rounded-lg border bg-secondary/30 p-3" data-testid="novo-agendamento">
      <p className="flex items-center gap-1 text-xs font-semibold uppercase text-muted-foreground"><CalendarPlus className="h-3.5 w-3.5" />Agendar</p>
      <DataHora d={f.d} t={f.t} setD={(v) => setF((x) => ({ ...x, d: v }))} setT={(v) => setF((x) => ({ ...x, t: v }))} testid="ag-novo" />
      <NativeSelect label="" value={f.tipo} onChange={(v) => setF({ ...f, tipo: v })} options={Object.entries(AG_TIPOS).map(([value, label]) => ({ value, label }))} testid="ag-novo-tipo" />
      <Input placeholder="Descrição" value={f.descricao} onChange={(e) => setF({ ...f, descricao: e.target.value })} data-testid="ag-novo-descricao" />
      <Button size="sm" onClick={save} disabled={!f.d || !lead.corretor_id} data-testid="ag-novo-salvar">Agendar</Button>
      {!lead.corretor_id && <p className="text-xs text-muted-foreground">Atribua o lead a um corretor para agendar.</p>}
    </div>
  );
}


import { ReentradaBadge, TransferenciaPendenteBox } from "@/components/Reentrada";
import { AvisarCorretorBtn } from "@/components/AvisarCorretor";
import { ExcluirLeadBtn } from "@/components/ExcluirLead";
import { agendar } from "@/lib/agendaVencida";
import { AgendarWhatsBtn } from "@/components/AgendarWhats";

export default function LeadDetail({ id, onClose, onChange }) {
  const nav = useNavigate();
  const { can, user } = useAuth();
  const [ld, setLd] = useState(null);
  const [obs, setObs] = useState("");
  const [perda, setPerda] = useState(null);
  const [cadRev, setCadRev] = useState(0); // recarrega o cartão da cadência depois de alterar um registro
  const load = () => api.get(`/leads/${id}`).then((r) => setLd(r.data)).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { if (id) { setLd(null); load(); api.post(`/leads/${id}/visto`).catch(() => {}); } }, [id]); // eslint-disable-line
  const reload = () => { load(); onChange?.(); };
  const status = async (s, motivo = "") => {
    try { await api.post(`/leads/${id}/status`, { status: s, motivo }); setPerda(null); reload(); } catch (e) { toast.error(errMsg(e)); }
  };
  const addObs = async () => {
    try { await api.post(`/leads/${id}/observacoes`, { texto: obs }); setObs(""); load(); } catch (e) { toast.error(errMsg(e)); }
  };
  const tel = ld && waNum(ld.telefone);
  const contato = (tipo) => avisarContato(id, tipo, reload);
  return (
    <Sheet open={!!id} onOpenChange={onClose}>
      <SheetContent className="w-full overflow-y-auto sm:max-w-xl" data-testid="lead-detail-sheet">
        {!ld ? <p className="text-sm text-muted-foreground">Carregando…</p> : (
          <div className="space-y-6">
            <SheetHeader><SheetTitle className="font-display text-2xl" data-testid="lead-detail-nome">{ld.nome}</SheetTitle></SheetHeader>
            <TermoSelo ld={ld} onChange={() => load()} testid="lead-termo" />
            <div className="flex flex-wrap items-center gap-2">
              <span className={`rounded-full border px-3 py-1 text-xs font-bold ${leadStatus(ld.status).cls}`} data-testid="lead-detail-status">{leadStatus(ld.status).label}</span>
              {ld.alerta_contato && <span className="flex items-center gap-1 rounded-full bg-red-100 px-2 py-1 text-xs font-semibold text-red-800"><AlertTriangle className="h-3 w-3" />Faça novo contato</span>}
              <ReentradaBadge ld={ld} />
            </div>
            <TransferenciaPendenteBox ld={ld} onDone={reload} />
            {ld.corretor_id && !["perdido", "convertido"].includes(ld.status) && <CadenciaLead key={cadRev} ld={ld} onChange={reload} />}
            <RegistrosCadencia lid={ld.id} rev={ld} onDone={() => { reload(); setCadRev((x) => x + 1); }} />
            <InteresseCampo ld={ld} onChange={reload} />
            {(ld.interesses_anteriores || []).length > 0 && <p className="text-xs text-muted-foreground" data-testid="lead-interesses-anteriores">Interesses anteriores: {ld.interesses_anteriores.map((x) => x.nome).join(", ")}</p>}
            <dl className="grid grid-cols-2 gap-3 text-sm">
              {[["Telefone", maskPhone(ld.telefone)], ["E-mail", ld.email || "-"], ["Produto", ld.produto.imovel_nome ? `${ld.produto.nome}: ${ld.produto.imovel_nome}` : ld.produto.nome], ["Origem", ld.origem || "-"], ["Entrada", fmtDateTime(ld.created_at)], ["Corretor", ld.corretor_nome || "Não atribuído"]].map(([k, v]) => (
                <div key={k}><dt className="text-xs uppercase text-muted-foreground">{k}</dt><dd className="font-medium">{v}</dd></div>
              ))}
              {ld.motivo_perda && <div className="col-span-2"><dt className="text-xs uppercase text-muted-foreground">Motivo da perda</dt><dd>{ld.motivo_perda}</dd></div>}
              {ld.interesse_detalhe && <div className="col-span-2"><dt className="text-xs uppercase text-muted-foreground">Imóvel/lote citado</dt><dd>{ld.interesse_detalhe}</dd></div>}
              {Object.entries(ld.info_comercial || {}).map(([k, v]) => <div key={k}><dt className="text-xs uppercase text-muted-foreground">{k.replace(/_/g, " ")}</dt><dd className="font-medium">{v}</dd></div>)}
            </dl>
            {ld.timer && <p className="text-xs text-muted-foreground" data-testid="lead-timer-info">{ld.timer.atendido_em ? `1º atendimento em ${fmtDateTime(ld.timer.atendido_em)} (${ld.timer.no_prazo ? "no prazo" : "após vencer"})` : ld.timer.vencido_em ? `Timer vencido em ${fmtDateTime(ld.timer.vencido_em)}` : `Timer iniciado em ${fmtDateTime(ld.timer.inicio)} · prazo ${Math.round(ld.timer.prazo_s / 60)} min${ld.timer.modo === "horario" ? " (horário de atendimento)" : ""}`}</p>}
            {ld.anexos?.length > 0 && <div className="flex flex-wrap gap-2" data-testid="lead-anexos">{ld.anexos.map((a) => <a key={a.file_id} href={fileUrl(a.file_id)} target="_blank" rel="noreferrer" className="rounded-full border px-3 py-1 text-xs hover:bg-secondary">{a.nome}</a>)}</div>}
            <div className="flex flex-wrap gap-2">
              <Button asChild size="sm" variant="outline"><a href={`tel:+${tel}`} onClick={() => contato("ligacao")} data-testid="lead-call-btn"><Phone className="mr-1 h-4 w-4" />Ligar</a></Button>
              <Button asChild size="sm" className="bg-[#1fa855] hover:bg-[#168a45]"><a href={`https://wa.me/${tel}`} onClick={() => contato("whatsapp")} target="_blank" rel="noreferrer" data-testid="lead-whatsapp-btn"><MessageCircle className="mr-1 h-4 w-4" />WhatsApp</a></Button>
              <AvisarCorretorBtn ld={ld} onDone={reload} />
              <AgendarWhatsBtn ld={ld} onDone={reload} />
              {ld.corretor_id && <TermoVisitaBtn leadId={ld.id} />}
              {ld.status !== "convertido" && can("pessoas.editar") && <Button size="sm" variant="outline" onClick={() => nav(`/clientes/novo?lead=${ld.id}`)} data-testid="lead-converter-btn"><UserCheck className="mr-1 h-4 w-4" />Transformar em cliente</Button>}
              {can("pessoas.editar") && <LinkCadastroBtn leadId={ld.id} produtoId={ld.produto?.id} testid="lead-link-cadastro-btn" onDone={reload} />}
              {(user.role !== "CORRETOR" || (ld.proprio && ld.corretor_id === user.id) || ld.pode_editar_nome) && <EditarLeadBtn lid={ld.id} onDone={reload} />}
              {ld.cliente_id && <Button size="sm" variant="ghost" onClick={() => nav(`/clientes/${ld.cliente_id}`)} data-testid="lead-ver-cliente">Ver cliente</Button>}
              <ExcluirLeadBtn ids={[ld.id]} onDone={() => { onClose(); onChange?.(); }} />
            </div>
            {["GERENTE", "ADMIN"].includes(user.role) && <PedidoTelGerente ld={ld} onDone={reload} />}
            <div className="mt-2 flex flex-wrap gap-2">
              <OrcarBtn ld={ld} />
              {ld.corretor_id && <SolicitarOrcamentoBtn leadId={ld.id} />}
              {!ld.oferta && <DistribuirBtn ids={[ld.id]} onDone={reload} size="sm" testid="lead-distribuir-btn" redistribuir={!!ld.corretor_id} />}
            </div>
            {ld.oferta && <p className="rounded-lg bg-amber-50 p-2 text-xs text-amber-900" data-testid="lead-oferta-info">Aguardando aceite de {ld.oferta.nome} até {fmtDateTime(ld.oferta.expira_em)} (roleta)</p>}
            {ld.passagens?.length > 0 && (
              <section><h4 className="mb-2 font-display font-semibold">Passagens pela roleta</h4>
                <ol className="space-y-1 text-xs" data-testid="lead-passagens">{ld.passagens.map((p, i) => <li key={i}>{fmtDateTime(p.ofertado_em)} · {p.nome}: <b>{{ pendente: "aguardando", aceito: "aceitou", recusado: "recusou", expirado: "não atendido (expirou)" }[p.resultado]}</b>{p.resolvido_em ? ` às ${fmtDateTime(p.resolvido_em)}` : ""}</li>)}</ol>
              </section>
            )}
            {ld.status !== "convertido" && (
              <div className="flex flex-wrap gap-1" data-testid="lead-status-actions">
                {["em_atendimento", "perdido"].filter((s) => s !== ld.status).map((s) => (
                  <Button key={s} size="sm" variant="ghost" className="h-7 text-xs" onClick={() => (s === "perdido" ? setPerda("") : status(s))} data-testid={`lead-status-${s}`}>Marcar {LEAD_STATUS[s].label.toLowerCase()}</Button>
                ))}
              </div>
            )}
            <OrcamentosLead lista={ld.orcamentos} tel={ld.telefone} onSent={load} />
            <section>
              <h4 className="mb-2 font-display font-semibold">Agendamentos</h4>
              <div className="mb-3"><TermosVisitaLead leadId={ld.id} reload={ld} /></div>
              {ld.status !== "convertido" && ld.status !== "perdido" && <NovoAgendamento lead={ld} onDone={reload} />}
              <div className="mt-3 space-y-2">
                {ld.agendamentos.map((a) => (
                  <div key={a.id} className={`rounded-lg border-l-4 p-3 text-sm ${agStatus(a.status).cls}`} data-testid={`lead-ag-${a.id}`}>
                    <div className="flex justify-between gap-2"><p className="font-semibold">{AG_TIPOS[a.tipo]} · {fmtAgenda(a.inicio)}</p><span className="text-xs font-bold">{agStatus(a.status).label}</span></div>
                    {a.descricao && <p className="text-xs">{a.descricao}</p>}
                    {a.observacao && <p className="mt-1 text-xs italic">“{a.observacao}”</p>}
                    <div className="mt-2"><AgStatusActions ag={a} onDone={reload} /></div>
                  </div>
                ))}
              </div>
            </section>
            <section>
              <h4 className="mb-2 font-display font-semibold">Observações</h4>
              <NotaField value={obs} onChange={setObs} placeholder="Nova anotação…" testid="lead-obs-input" /><Button onClick={addObs} disabled={!obs.trim()} data-testid="lead-obs-add">Salvar</Button>
              <div className="mt-3 space-y-2">
                {[...(ld.observacoes || [])].reverse().map((o) => (
                  <div key={o.id} className="rounded-lg bg-secondary/50 p-3 text-sm"><p><TextoLongo texto={o.texto} testid={`lead-obs-texto-${o.id}`} /></p><div className="mt-1 flex flex-wrap items-center justify-between gap-2"><p className="text-[11px] text-muted-foreground">{o.autor} · {fmtDateTime(o.data)}<Alterado em={o.alterado_em} /></p><AlterarAndamentoBtn lid={ld.id} tipo="observacao" reg={o} onDone={load} /></div></div>
                ))}
              </div>
            </section>
            <section>
              <h4 className="mb-2 font-display font-semibold">Histórico</h4>
              <ol className="space-y-1.5 border-l pl-4 text-xs" data-testid="lead-historico">
                {[...(ld.historico || [])].reverse().map((h, i) => <li key={i}><span className="text-muted-foreground">{fmtDateTime(h.data)} · {h.usuario}:</span> {h.descricao}</li>)}
              </ol>
            </section>
          </div>
        )}
        <Dialog open={perda !== null} onOpenChange={() => setPerda(null)}>
          <DialogContent data-testid="lead-perda-dialog">
            <DialogHeader><DialogTitle>Motivo da perda</DialogTitle></DialogHeader>
            <TextField label="Motivo" value={perda || ""} onChange={setPerda} testid="lead-perda-motivo" />
            <DialogFooter><Button onClick={() => status("perdido", perda)} disabled={!perda?.trim()} data-testid="lead-perda-confirm">Marcar como perdido</Button></DialogFooter>
          </DialogContent>
        </Dialog>
      </SheetContent>
    </Sheet>
  );
}
