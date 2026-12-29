import { TermoSelo } from "@/src/components/Termometro";
import { NotaInput, TextoLongo } from "@/src/components/NotaInput";
import { useEffect, useState } from "react";
import { AppState, Linking, Platform, StyleSheet, Text, View } from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import { AlertTriangle, CalendarPlus, CheckCircle2, MessageCircle, Paperclip, Phone, UserCheck } from "lucide-react-native";
import { api, errMsg, openFile } from "@/src/api";
import { avisarContato } from "@/src/contatoLead";
import { LeadTimer } from "@/src/components/LeadTimer";
import { useAuth } from "@/src/auth";
import { openWhatsApp } from "@/src/hooks";
import { digits, fmtDateTime, maskPhone, waNum } from "@/src/format";
import { AG_STATUS, AG_TIPOS, LEAD_STATUS, toIso, validTime } from "@/src/leads";
import { AgStatusActions, DataHora } from "@/src/components/AgendaKit";
import { SolicitarOrcamentoBtn } from "@/src/components/SolicitarOrcamento";
import { C, F } from "@/src/theme";
import { Btn, Card, H, Input, KV, Loading, P, Screen, Select, Sheet, s } from "@/src/ui";
import { AutoLinkBtn } from "@/src/components/AutoLinkBtn";
import { EditarLeadBtn, PedidoTelGerente } from "@/src/components/LeadEdit";
import { AvisarCorretorBtn } from "@/src/components/AvisarCorretor";
import { ExcluirLeadBtn } from "@/src/components/ExcluirLead";
import { toast } from "@/src/toast";
import { ReentradaBadge, TransferenciaPendenteBox } from "@/src/components/Reentrada";
import { DistribuirBox } from "@/src/components/Distribuir";
import { OrcarBtn, OrcamentosLead } from "@/src/components/OrcamentosLead";
import { agendar } from "@/src/agendaVencida";
import { TermoVisitaBtn } from "@/src/components/TermoVisita";

const TIPO_OPTS = Object.entries(AG_TIPOS).map(([value, label]) => ({ value, label }));


function NovoAgendamento({ lead, onDone }: { lead: any; onDone: () => void }) {
  const [f, setF] = useState({ d: "", t: "09:00", tipo: "visita", descricao: "" });
  const [busy, setBusy] = useState(false);
  const save = async () => {
    setBusy(true);
    try { await agendar({ lead_id: lead.id, inicio: toIso(f.d, f.t), tipo: f.tipo, descricao: f.descricao }); toast.success("Agendamento criado"); setF({ ...f, d: "", descricao: "" }); onDone(); }
    catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <View style={st.novo} testID="novo-agendamento">
      <View style={s.row}><CalendarPlus size={16} color={C.muted} /><Text style={s.label}>Agendar</Text></View>
      <DataHora d={f.d} t={f.t} setD={(v) => setF((x) => ({ ...x, d: v }))} setT={(v) => setF((x) => ({ ...x, t: v }))} testid="ag-novo" />
      <Select label="Tipo" value={f.tipo} onChange={(v) => setF({ ...f, tipo: v })} options={TIPO_OPTS} allowEmpty={false} testID="ag-novo-tipo" />
      <Input label="Descrição" value={f.descricao} onChange={(v) => setF({ ...f, descricao: v })} testID="ag-novo-descricao" />
      <Btn label="Agendar" onPress={save} loading={busy} disabled={!f.d || !validTime(f.t) || !lead.corretor_id} testID="ag-novo-salvar" />
      {!lead.corretor_id && <P muted>Atribua o lead a um corretor para agendar.</P>}
    </View>
  );
}

export default function LeadDetail() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const router = useRouter();
  const { can, user } = useAuth();
  const [ld, setLd] = useState<any>(null);
  const [obs, setObs] = useState("");
  const [perda, setPerda] = useState<string | null>(null);
  const load = () => api.get(`/leads/${id}`).then(setLd).catch((e: any) => toast.error(errMsg(e)));
  useEffect(() => { setLd(null); load(); api.post(`/leads/${id}/visto`).catch(() => {}); }, [id]); // eslint-disable-line
  // Ao voltar do WhatsApp/discador, recarrega para refletir o timer parado pelo backend.
  useEffect(() => { const sub = AppState.addEventListener("change", (s2) => { if (s2 === "active") load(); }); return () => sub.remove(); }, [id]); // eslint-disable-line
  const status = async (x: string, motivo = "") => {
    try { await api.post(`/leads/${id}/status`, { status: x, motivo }); setPerda(null); load(); } catch (e) { toast.error(errMsg(e)); }
  };
  const addObs = async () => { try { await api.post(`/leads/${id}/observacoes`, { texto: obs }); setObs(""); load(); } catch (e) { toast.error(errMsg(e)); } };
  if (!ld) return <Screen back title="Lead"><Loading /></Screen>;
  const t = LEAD_STATUS[ld.status] || LEAD_STATUS.novo;
  const tel = waNum(ld.telefone);
  const contato = (tipo: "whatsapp" | "ligacao") => avisarContato(id as string, tipo, load);
  const ligar = () => { contato("ligacao"); if (Platform.OS === "web") window.open(`tel:+${tel}`); else Linking.openURL(`tel:+${tel}`).catch(() => toast.error("Não foi possível ligar")); };
  const tm = ld.timer;
  const ativo = !["convertido", "perdido"].includes(ld.status);
  return (
    <Screen back title={ld.nome} sub="Detalhe do lead" onRefresh={load} testID="lead-detail-sheet">
      <View style={[s.row, { flexWrap: "wrap" }]}>
        <Text style={[st.pill, { backgroundColor: t.bg, borderColor: t.border, color: t.text }]} testID="lead-detail-status">{t.label}</Text>
        {ld.alerta_contato && <View style={st.alert}><AlertTriangle size={13} color={C.error} /><Text style={st.alertTxt}>Faça novo contato</Text></View>}
        <ReentradaBadge ld={ld} />
        <TermoSelo ld={ld} onChange={load} testID="lead-termo" />
      </View>
      <TransferenciaPendenteBox ld={ld} onDone={load} />
      {(ld.interesses_anteriores || []).length > 0 && <Text style={[s.p, s.muted]} testID="lead-interesses-anteriores">Interesses anteriores: {ld.interesses_anteriores.map((x: any) => x.nome).join(", ")}</Text>}
      <Card>
        <KV k="Telefone" v={maskPhone(ld.telefone)} /><KV k="E-mail" v={ld.email || "-"} />
        <KV k="Produto" v={ld.produto.imovel_nome ? `${ld.produto.nome}: ${ld.produto.imovel_nome}` : ld.produto.nome} /><KV k="Origem" v={ld.origem || "-"} />
        <KV k="Entrada" v={fmtDateTime(ld.created_at)} /><KV k="Corretor" v={ld.corretor_nome || "Não atribuído"} testID="lead-detail-corretor" />
        {!!ld.motivo_perda && <KV k="Motivo da perda" v={ld.motivo_perda} />}
        {!!ld.interesse_detalhe && <KV k="Imóvel/lote citado" v={ld.interesse_detalhe} testID="lead-interesse-detalhe" />}
        {Object.entries(ld.info_comercial || {}).filter(([, v]) => !!v).map(([k, v]) => <KV key={k} k={k.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase())} v={String(v)} />)}
      </Card>
      {!!tm && <View style={s.row}>{tm.atendido_em ? <View style={st.ok} testID="lead-timer-atendido"><CheckCircle2 size={12} color="#FFFFFF" /><Text style={st.okTxt}>ATENDIDO</Text></View> : <LeadTimer l={ld} testID="lead-detail-timer" />}<P muted testID="lead-timer-info" style={s.flex}>{tm.atendido_em ? `1º atendimento em ${fmtDateTime(tm.atendido_em)} (${tm.no_prazo ? "no prazo" : "após vencer"})` : tm.vencido_em ? `Timer vencido em ${fmtDateTime(tm.vencido_em)}` : `Timer iniciado em ${fmtDateTime(tm.inicio)} · prazo ${Math.round(tm.prazo_s / 60)} min${tm.modo === "horario" ? " (horário de atendimento)" : ""}`}</P></View>}
      {!!ld.anexos?.length && (
        <View style={[s.row, { flexWrap: "wrap" }]} testID="lead-anexos">
          {ld.anexos.map((a: any) => <Btn key={a.file_id} small variant="outline" label={a.nome} icon={<Paperclip size={14} color={C.onSurface} />} onPress={() => openFile(`/files/${a.file_id}`).catch((e) => toast.error(errMsg(e)))} testID={`lead-anexo-${a.file_id}`} />)}
        </View>
      )}
      <View style={s.row}>
        <Btn style={s.flex} variant="outline" label="Ligar" icon={<Phone size={16} color={C.onSurface} />} onPress={ligar} testID="lead-call-btn" />
        <Btn style={s.flex} variant="whatsapp" label="WhatsApp" icon={<MessageCircle size={16} color="#FFFFFF" />} onPress={() => { contato("whatsapp"); openWhatsApp(ld.telefone, ""); }} testID="lead-whatsapp-btn" />
      </View>
      <AvisarCorretorBtn ld={ld} onDone={load} />
      {ld.corretor_id && <TermoVisitaBtn leadId={ld.id} />}
      {ld.status !== "convertido" && can("pessoas.editar") && <Btn variant="outline" label="Transformar em cliente" icon={<UserCheck size={16} color={C.onSurface} />} onPress={() => router.push(`/pessoa/novo?tipo=cliente&lead=${ld.id}`)} testID="lead-converter-btn" />}
      {!ld.cliente_id && <AutoLinkBtn leadId={ld.id} testID="lead-autocadastro-btn" />}
      {(user?.role !== "CORRETOR" || (ld.proprio && ld.corretor_id === user?.id) || ld.pode_editar_nome) && <EditarLeadBtn lid={ld.id} onDone={load} />}
      {["GERENTE", "ADMIN"].includes(user?.role) && <PedidoTelGerente ld={ld} onDone={load} />}
      {!!ld.cliente_id && <Btn variant="ghost" label="Ver cliente" onPress={() => router.push(`/pessoa/${ld.cliente_id}?tipo=cliente`)} testID="lead-ver-cliente" />}
      <ExcluirLeadBtn ids={[ld.id]} onDone={() => router.back()} />
      <OrcarBtn ld={ld} small={false} />
      {!!ld.corretor_id && <SolicitarOrcamentoBtn leadId={ld.id} />}
      {!ld.oferta && can("leads.distribuir") && <Card><DistribuirBox ids={[ld.id]} onDone={load} testID="lead-distribuir" rev={`${ld.nome}|${ld.origem}|${ld.interesse?.id}|${ld.produto?.id}|${ld.corretor_id}`} /></Card>}
      {!!ld.oferta && <P testID="lead-oferta-info" style={{ color: "#92400E" }}>Aguardando aceite de {ld.oferta.nome} até {fmtDateTime(ld.oferta.expira_em)}</P>}
      {!!ld.passagens?.length && <>
        <H>Passagens pela roleta</H>
        <View testID="lead-passagens">{ld.passagens.map((p: any, i: number) => <Text key={i} style={st.histTxt}>{fmtDateTime(p.ofertado_em)} · {p.nome}: {({ pendente: "aguardando", aceito: "aceitou", recusado: "recusou", expirado: "não atendeu no prazo" } as any)[p.resultado] || p.resultado}</Text>)}</View>
      </>}
      {ld.status !== "convertido" && (
        <View style={s.row} testID="lead-status-actions">
          {["em_atendimento", "perdido"].filter((x) => x !== ld.status).map((x) => (
            <Btn key={x} small variant="ghost" style={s.flex} label={`Marcar ${LEAD_STATUS[x].label.toLowerCase()}`} onPress={() => (x === "perdido" ? setPerda("") : status(x))} testID={`lead-status-${x}`} />
          ))}
        </View>
      )}
      <OrcamentosLead lista={ld.orcamentos} tel={ld.telefone} onSent={load} />
      <H>Agendamentos</H>
      {ativo && <NovoAgendamento lead={ld} onDone={load} />}
      {ld.agendamentos.map((a: any) => {
        const at = AG_STATUS[a.status] || AG_STATUS.agendado;
        return (
          <View key={a.id} style={[st.ag, { backgroundColor: at.bg, borderLeftColor: at.border }]} testID={`lead-ag-${a.id}`}>
            <View style={s.between}><Text style={[st.agT, { color: at.text }]}>{AG_TIPOS[a.tipo]} · {fmtDateTime(a.inicio)}</Text><Text style={[st.agS, { color: at.text }]}>{at.label}</Text></View>
            {!!a.descricao && <Text style={[st.small, { color: at.text }]}>{a.descricao}</Text>}
            {!!a.observacao && <Text style={[st.small, { color: at.text, fontStyle: "italic" }]}>“{a.observacao}”</Text>}
            <AgStatusActions ag={a} onDone={load} />
          </View>
        );
      })}
      <H>Observações</H>
      <NotaInput value={obs} onChange={setObs} placeholder="Nova anotação…" testID="lead-obs-input" />
      <Btn small label="Salvar anotação" onPress={addObs} disabled={!obs.trim()} testID="lead-obs-add" />
      {[...(ld.observacoes || [])].reverse().map((o: any) => (
        <View key={o.id} style={st.obs}><TextoLongo texto={o.texto} testID={`lead-obs-texto-${o.id}`} /><Text style={st.small}>{o.autor} · {fmtDateTime(o.data)}</Text></View>
      ))}
      <H>Histórico</H>
      <View style={st.hist} testID="lead-historico">
        {[...(ld.historico || [])].reverse().map((h: any, i: number) => <Text key={i} style={st.histTxt}><Text style={s.muted}>{fmtDateTime(h.data)} · {h.usuario}:</Text> {h.descricao}</Text>)}
      </View>
      <Sheet visible={perda !== null} onClose={() => setPerda(null)} title="Motivo da perda" testID="lead-perda-dialog">
        <Input label="Motivo" value={perda || ""} onChange={setPerda} testID="lead-perda-motivo" />
        <Btn variant="danger" label="Marcar como perdido" onPress={() => status("perdido", perda || "")} disabled={!perda?.trim()} testID="lead-perda-confirm" />
      </Sheet>
    </Screen>
  );
}

const st = StyleSheet.create({
  pill: { fontFamily: F.bodyBold, fontSize: 12, borderWidth: 1, borderRadius: 999, paddingHorizontal: 12, paddingVertical: 4, overflow: "hidden" },
  alert: { flexDirection: "row", alignItems: "center", gap: 4, backgroundColor: C.errorSoft, borderRadius: 999, paddingHorizontal: 10, paddingVertical: 4 },
  alertTxt: { fontFamily: F.bodyBold, fontSize: 12, color: C.error },
  novo: { gap: 10, borderWidth: 1, borderColor: C.border, borderRadius: 16, padding: 12, backgroundColor: C.surfaceSecondary },
  ag: { borderLeftWidth: 5, borderRadius: 12, padding: 12, gap: 6 },
  agT: { fontFamily: F.bodyBold, fontSize: 14, flex: 1, marginRight: 8 },
  agS: { fontFamily: F.bodyBold, fontSize: 12 },
  small: { fontFamily: F.body, fontSize: 12, color: C.muted },
  obs: { backgroundColor: C.surfaceTertiary, borderRadius: 12, padding: 12, gap: 4 },
  hist: { borderLeftWidth: 2, borderLeftColor: C.border, paddingLeft: 12, gap: 6 },
  histTxt: { fontFamily: F.body, fontSize: 12, color: C.onSurface },
  ok: { flexDirection: "row", alignItems: "center", gap: 4, backgroundColor: C.success, borderRadius: 999, paddingHorizontal: 8, paddingVertical: 2 },
  okTxt: { fontFamily: F.bodyBold, fontSize: 11, color: "#FFFFFF" },
});
