import { NotaInput, TextoLongo } from "@/src/components/NotaInput";
import { useEffect, useState } from "react";
import { Text, View } from "react-native";
import { useRouter } from "expo-router";
import { CalendarDays, MessageCircle, Phone } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { digits, fmtDateTime, maskPhone } from "@/src/format";
import { C, F } from "@/src/theme";
import { Btn, Card, DateInput, H, Input, Select, Sheet, TimeInput, s, todayISO } from "@/src/ui";
import { AutoLinkBtn } from "@/src/components/AutoLinkBtn";
import { toast } from "@/src/toast";
import { ligar, whats } from "./Extras";
import { avisarContato } from "@/src/contatoLead";
import { OrcarBtn, OrcamentosLead } from "@/src/components/OrcamentosLead";
import { FuPadraoBox, TransferirBox } from "@/src/components/RodadaCrm";
import { CanalResultado, ContatosLead } from "@/src/components/FuCanal";

const PERFIL: [string, string][] = [["renda", "Renda aprox."], ["entrada", "Entrada disponível"], ["regiao", "Região"], ["finalidade", "Finalidade"]];
const pad = (n: number) => String(n).padStart(2, "0");
const partes = (iso?: string) => { if (!iso) return { d: "", t: "" }; const x = new Date(iso); return { d: `${x.getFullYear()}-${pad(x.getMonth() + 1)}-${pad(x.getDate())}`, t: `${pad(x.getHours())}:${pad(x.getMinutes())}` }; };
const iso = (v: { d: string; t: string }) => (v.d ? new Date(`${v.d}T${v.t || "09:00"}:00`).toISOString() : null);

/** Data + hora (horário local) para follow-up e visita. */
function DataHora({ label, v, set, tid }: { label: string; v: { d: string; t: string }; set: (x: any) => void; tid: string }) {
  return (
    <View style={s.row}>
      <View style={{ flex: 3 }}><DateInput label={label} value={v.d} onChange={(d) => set({ ...v, d })} min={todayISO()} testID={`${tid}-data`} /></View>
      <View style={{ flex: 2 }}><TimeInput label="Hora" value={v.t} onChange={(t) => set({ ...v, t })} testID={`${tid}-hora`} /></View>
    </View>
  );
}

/** Lead aberto no Meu CRM: situação, follow-up, visita, anotações/perfil, encerramento e histórico. */
export function DetalheCRM({ ld, cfg, onClose, reload }: { ld: any; cfg: any; onClose: () => void; reload: () => void }) {
  const router = useRouter();
  const [full, setFull] = useState<any>(null);
  const [nota, setNota] = useState("");
  const [perfil, setPerfil] = useState<any>(ld.perfil_cliente || {});
  const [tipoIm, setTipoIm] = useState(ld.tipo_imovel || "");
  const [canal, setCanal] = useState("");
  const [res, setRes] = useState("");
  const [rev, setRev] = useState(0);
  const [ctxt, setCtxt] = useState("");
  const [prox, setProx] = useState({ d: "", t: "" });
  const [fu, setFu] = useState(partes(ld.proximo_followup));
  const [vis, setVis] = useState({ d: "", t: "", local: ld.produto?.nome || "" });
  const [enc, setEnc] = useState({ motivo: "", texto: "", recontatar_em: "" });
  const [dsc, setDsc] = useState({ motivo: "", texto: "" });
  const carregar = () => api.get(`/leads/${ld.id}`).then(setFull).catch(() => {});
  useEffect(() => { carregar(); }, [ld.id]); // eslint-disable-line
  useEffect(() => { if (full?.proximo_followup) setFu(partes(full.proximo_followup)); }, [full?.proximo_followup]);
  const run = async (fn: () => Promise<any>, ok: string) => { try { await fn(); toast.success(ok); reload(); carregar(); return true; } catch (e) { toast.error(errMsg(e)); return false; } };
  const tel = digits(ld.telefone);
  const contatar = (tipo: "whatsapp" | "ligacao") => { setCanal(tipo); avisarContato(ld.id, tipo, () => { reload(); carregar(); setRev((x) => x + 1); }); };
  const etapa = full?.crm_etapa || ld.crm_etapa;
  const visitas = (full?.agendamentos || []).filter((a: any) => a.tipo === "visita").slice(0, 3);
  return (
    <Sheet visible onClose={onClose} title={`${ld.nome} · ${cfg.colunas.find((c: any) => c.id === etapa)?.nome || ""}`} testID="crm-detalhe">
      <Text style={[s.p, { fontFamily: F.bodyBold, fontSize: 16 }]} selectable testID="crm-detalhe-telefone">{maskPhone((full || ld).telefone)}</Text>
      <View style={[s.row, { flexWrap: "wrap" }]}>
        <Btn small variant="outline" label="Ligar" icon={<Phone size={16} color={C.onSurface} />} onPress={() => { contatar("ligacao"); ligar(tel); }} testID="crm-ligar" />
        <Btn small variant="outline" label="WhatsApp" icon={<MessageCircle size={16} color={C.onSurface} />} onPress={() => { contatar("whatsapp"); whats(tel); }} testID="crm-whatsapp" />
        <OrcarBtn ld={full || ld} onPress={onClose} testID="crm-novo-orcamento" />
        {!ld.cliente_id && <Btn small variant="outline" label="Transformar em cliente" onPress={() => { onClose(); router.push(`/pessoa/novo?tipo=cliente&lead=${ld.id}` as any); }} testID="crm-converter" />}
        {!ld.cliente_id && <AutoLinkBtn small leadId={ld.id} testID="crm-autocadastro-btn" />}
        {!!ld.cliente_id && <Btn small variant="ghost" label="Ver cliente" onPress={() => { onClose(); router.push(`/pessoa/${ld.cliente_id}?tipo=cliente` as any); }} testID="crm-ver-cliente" />}
        <TransferirBox ids={[ld.id]} leads={[full || ld]} onDone={onClose} testID="crm-transferir-lead" />
      </View>
      <FuPadraoBox ld={ld} reload={() => { reload(); setRev((x) => x + 1); }} />
      <ContatosLead lid={ld.id} rev={rev} />
      <Select label="Situação" value={etapa} allowEmpty={false} onChange={(v) => v !== etapa && run(() => api.post(`/crm/leads/${ld.id}/etapa`, { etapa: v }), "Situação alterada")} options={cfg.colunas.map((c: any) => ({ value: c.id, label: c.nome }))} testID="crm-etapa-select" />
      <Text style={[s.p, s.muted]} testID="crm-proximo-atual">Próximo follow-up: {full?.proximo_followup ? fmtDateTime(full.proximo_followup) : ld.proximo_followup ? fmtDateTime(ld.proximo_followup) : "—"}</Text>
      <Card><OrcamentosLead lista={full?.orcamentos} tel={ld.telefone} onSent={carregar} onOpen={onClose} /></Card>
      <Card>
        <H>Follow-up</H>
        <CanalResultado canal={canal} setCanal={setCanal} resultado={res} setResultado={setRes} prefix="crm" />
        <NotaInput label="O que foi conversado" value={ctxt} onChange={setCtxt} testID="crm-contato-texto" />
        <DataHora label="Próximo (opcional)" v={prox} set={setProx} tid="crm-proximo" />
        <Btn small label="Registrar contato" onPress={() => { if (!canal) return toast.error("Informe o CANAL UTILIZADO"); if (!res) return toast.error("Informe o RESULTADO DO CONTATO"); run(() => api.post(`/crm/leads/${ld.id}/contato`, { canal, resultado: res, texto: ctxt, proximo: iso(prox) }), "Contato registrado").then((ok) => { if (ok) { setCtxt(""); setCanal(""); setRes(""); setRev((x) => x + 1); } }); }} testID="crm-registrar-contato" />
        <DataHora label="Ajustar próximo follow-up" v={fu} set={setFu} tid="crm-ajustar-fu" />
        <Btn small variant="outline" label="Salvar follow-up" onPress={() => run(() => api.post(`/crm/leads/${ld.id}/followup`, { data: iso(fu) }), "Follow-up ajustado")} testID="crm-salvar-fu" />
      </Card>
      <Card>
        <H>Agendar visita</H>
        <DataHora label="Data da visita" v={vis} set={(x: any) => setVis({ ...vis, ...x })} tid="crm-visita" />
        <Input label="Local/produto" value={vis.local} onChange={(v) => setVis({ ...vis, local: v })} testID="crm-visita-local" />
        <Btn small label="Agendar visita" disabled={!vis.d || !vis.t} onPress={() => run(() => api.post(`/crm/leads/${ld.id}/visita`, { inicio: iso(vis), local: vis.local }), "Visita agendada — imobiliária notificada")} testID="crm-agendar-visita" />
        {visitas.map((a: any) => <Text key={a.id} style={[s.p, s.muted]} testID={`crm-visita-${a.id}`}>{fmtDateTime(a.inicio)} · {a.status}</Text>)}
        {visitas.length > 0 && <Btn small variant="ghost" label="Remarcar ou cancelar na Agenda" icon={<CalendarDays size={16} color={C.brandPrimary} />} onPress={() => { onClose(); router.push("/agenda"); }} testID="crm-abrir-agenda" />}
      </Card>
      <Card>
        <H>Anotações e perfil do cliente</H>
        {PERFIL.map(([k, l]) => <Input key={k} label={l} value={perfil[k] || ""} onChange={(v) => setPerfil({ ...perfil, [k]: v })} testID={`crm-perfil-${k}`} />)}
        <Select label="Tipo de imóvel de interesse" value={tipoIm} onChange={setTipoIm} options={cfg.tipos_imovel || []} testID="crm-tipo-imovel" />
        <NotaInput label="Nova anotação" value={nota} onChange={setNota} testID="crm-nota" />
        <Btn small label="Salvar anotação/perfil" onPress={() => run(() => api.post(`/crm/leads/${ld.id}/anotacao`, { texto: nota, perfil, tipo_imovel: tipoIm }), "Anotação salva").then((ok) => ok && setNota(""))} testID="crm-salvar-nota" />
        {[...(full?.observacoes || [])].reverse().slice(0, 5).map((o: any) => <View key={o.id} testID={`crm-obs-${o.id}`}><Text style={[s.p, s.bold]}>{fmtDateTime(o.data)}{o.autor ? ` · ${o.autor}` : ""}</Text><TextoLongo texto={o.texto} testID={`crm-obs-texto-${o.id}`} /></View>)}
      </Card>
      <Card>
        <H>Encerrar atendimento</H>
        <Select label="Motivo (obrigatório)" value={enc.motivo} onChange={(v) => setEnc({ ...enc, motivo: v })} options={cfg.motivos} testID="crm-motivo" />
        {enc.motivo === "Outro" && <Input label="Descreva o motivo" value={enc.texto} onChange={(v) => setEnc({ ...enc, texto: v })} testID="crm-motivo-texto" />}
        <DateInput label="Recontatar em (opcional)" value={enc.recontatar_em} onChange={(v) => setEnc({ ...enc, recontatar_em: v })} testID="crm-recontatar-em" />
        <Text style={[s.p, s.muted]}>Encerrado: ainda pode ser contatado no futuro. Sai do seu perfil e vai para "Encerrados – pode contatar".</Text>
        <Btn small variant="danger" label="Encerrar" disabled={!enc.motivo} onPress={() => run(() => api.post(`/crm/leads/${ld.id}/encerrar`, { ...enc, recontatar_em: enc.recontatar_em || null }), "Lead encerrado — saiu do seu perfil").then((ok) => ok && onClose())} testID="crm-encerrar" />
      </Card>
      <Card>
        <H>Descartar lead</H>
        <Select label="Motivo do descarte (obrigatório)" value={dsc.motivo} onChange={(v) => setDsc({ ...dsc, motivo: v })} options={cfg.motivos_descarte || []} testID="crm-descarte-motivo" />
        <Input label={dsc.motivo === "Outro" ? "Descreva o motivo" : "Observação (opcional)"} value={dsc.texto} onChange={(v) => setDsc({ ...dsc, texto: v })} testID="crm-descarte-texto" />
        <Text style={[s.p, s.muted]}>Descartar: lead que não serve (telefone inválido, duplicado, spam…). Sai do seu perfil e vai para análise do gerente.</Text>
        <Btn small variant="outline" label="Descartar" disabled={!dsc.motivo} onPress={() => run(() => api.post(`/crm/leads/${ld.id}/descartar`, dsc), "Descarte enviado para análise do gerente").then((ok) => ok && onClose())} testID="crm-descartar" />
      </Card>
      <Card>
        <H>Histórico</H>
        {[...(full?.historico || [])].reverse().slice(0, 10).map((h: any, i: number) => <Text key={i} style={s.p}><Text style={s.bold}>{fmtDateTime(h.data)}</Text> {h.descricao}</Text>)}
      </Card>
    </Sheet>
  );
}
