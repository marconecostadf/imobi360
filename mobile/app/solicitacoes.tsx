import { useCallback, useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useFocusEffect, useLocalSearchParams, useRouter } from "expo-router";
import { Calculator, FileDown, MessageCircle } from "lucide-react-native";
import { api, BASE, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { fmtDateTime, maskPhone } from "@/src/format";
import { fillMsg, getMensagens, openUrl, waUrl } from "@/src/components/WhatsAcesso";
import { C, F } from "@/src/theme";
import { Btn, Card, Chip, Chips, DateInput, Empty, H, Input, KV, Loading, P, Screen, Select, Sheet, s } from "@/src/ui";
import { LimparFiltros } from "@/src/components/LimparFiltros";
import { toast } from "@/src/toast";
import { LinksPainel } from "@/src/components/EnvioOrcamento";

const SOL_F = { corretor_id: "", loteamento_id: "", de: "", ate: "" };

export const SOL_ST: Record<string, { label: string; bg: string; border: string }> = {
  nova: { label: "Nova", bg: "#FFFBEB", border: "#FBBF24" },
  em_elaboracao: { label: "Em elaboração", bg: "#F0F9FF", border: "#38BDF8" },
  enviada: { label: "Enviada", bg: "#ECFDF5", border: "#10B981" },
  cancelada: { label: "Cancelada", bg: "#F5F5F4", border: "#D6D3D1" },
};
const atrasada = (x: any) => ["nova", "em_elaboracao"].includes(x.status) && x.prazo_retorno && x.prazo_retorno < new Date().toISOString();
const pdfUrl = (t: string) => `${BASE}/api/public/orcamentos/${t}/pdf`;

function Envio({ sol, o, reload }: { sol: any; o: any; reload: () => void }) {
  const [txt, setTxt] = useState("");
  const [para, setPara] = useState<string | null>(null);
  const abrir = async (alvo: string) => {
    const m = await getMensagens();
    setPara(alvo);
    setTxt(fillMsg(m.orcamento_whatsapp, { NOME_CLIENTE: sol.cliente_nome.split(" ")[0], NOME_CORRETOR: sol.corretor_nome, QUADRA: o.quadra, LOTE: o.lote, LOTEAMENTO: sol.loteamento_nome,
      LINK_DO_ORCAMENTO: "{LINK_DO_ORCAMENTO}", TELEFONE_CORRETOR: maskPhone(sol.corretor_phone) }));
  };
  const enviar = async () => {
    const numero = para === "cliente" ? sol.cliente_telefone : sol.corretor_phone;
    try {
      const d = await api.post(`/solicitacoes/${sol.id}/envio`, { orcamento_id: o.id, para, numero });
      openUrl(waUrl(numero, txt.split("{LINK_DO_ORCAMENTO}").join(d.url)));
      toast.success("WhatsApp aberto — é só tocar em enviar"); setPara(null); reload();
    } catch (e) { toast.error(errMsg(e)); }
  };
  const ok = o.status === "valido";
  return (
    <View style={st.env} testID={`sol-orc-${o.numero}`}>
      <Text style={st.n}>Orçamento #{o.numero} · {o.quadra}/{o.lote}{!ok ? " (aguardando aprovação de desconto)" : ""}</Text>
      <View style={[s.row, { flexWrap: "wrap" }]}>
        {!!o.public_token && <Btn small variant="ghost" label="PDF" icon={<FileDown size={14} color={C.onSurface} />} onPress={() => openUrl(pdfUrl(o.public_token))} testID={`sol-orc-pdf-${o.numero}`} />}
        <Btn small variant="whatsapp" label="Enviar por WhatsApp" icon={<MessageCircle size={14} color="#FFF" />} disabled={!ok || !sol.cliente_telefone} onPress={() => abrir("cliente")} testID={`sol-whats-cliente-${o.numero}`} />
        <Btn small variant="outline" label="Ao corretor" disabled={!ok || !sol.corretor_phone} onPress={() => abrir("corretor")} testID={`sol-whats-corretor-${o.numero}`} />
      </View>
      {para && <>
        <P muted>Para {para === "cliente" ? `${sol.cliente_nome} (${maskPhone(sol.cliente_telefone)})` : `${sol.corretor_nome} (${maskPhone(sol.corretor_phone)})`} — edite se quiser:</P>
        <Input multiline value={txt} onChange={setTxt} testID="sol-whats-texto" />
        <Btn small label="Abrir WhatsApp" onPress={enviar} testID="sol-whats-abrir" />
      </>}
    </View>
  );
}

function Detalhe({ id, onClose, onChange }: { id: string | null; onClose: () => void; onChange: () => void }) {
  const router = useRouter();
  const { can, user } = useAuth();
  const [x, setX] = useState<any>(null);
  const load = () => api.get(`/solicitacoes/${id}`).then(setX).catch((e: any) => toast.error(errMsg(e)));
  useEffect(() => { setX(null); if (id) load(); }, [id]); // eslint-disable-line
  const reload = () => { load(); onChange(); };
  const status = async (v: string) => { try { await api.post(`/solicitacoes/${id}/status`, { status: v }); reload(); } catch (e) { toast.error(errMsg(e)); } };
  const atende = can("solicitacoes.atender");
  const t = x && (SOL_ST[x.status] || SOL_ST.nova);
  return (
    <Sheet visible={!!id} onClose={onClose} title={x ? `#${x.numero} · ${x.cliente_nome}` : "Solicitação"} testID="sol-detail-sheet">
      {!x ? <Loading /> : <>
        <Text style={[st.pill, { backgroundColor: t.bg, borderColor: t.border }]} testID="sol-detail-status">{t.label}</Text>
        <KV k="Corretor" v={`${x.corretor_nome} · ${maskPhone(x.corretor_phone)}`} /><KV k="Cliente" v={maskPhone(x.cliente_telefone) || "-"} />
        <KV k="Loteamento" v={x.loteamento_nome} /><KV k="Lotes" v={x.lotes.map((l: any) => `${l.quadra}/${l.lote}`).join(", ")} />
        <KV k="Entrada" v={x.condicao.entrada || "-"} /><KV k="Prazo" v={x.condicao.prazo || "-"} />
        <KV k="Retorno até" v={x.prazo_retorno ? fmtDateTime(x.prazo_retorno) : "-"} /><KV k="SDR" v={x.sdr_nome || "Fila"} />
        {!!x.condicao.observacoes && <P>{x.condicao.observacoes}</P>}
        {atende && x.status === "nova" && <Btn variant="outline" label="Assumir" onPress={() => status("em_elaboracao")} testID="sol-assumir-btn" />}
        {atende && !["enviada", "cancelada"].includes(x.status) && x.lote_ids.map((lid: string) => {
          const l = x.lotes.find((y: any) => y.id === lid);
          return <Btn key={lid} label={`Montar orçamento ${l?.quadra}/${l?.lote}`} icon={<Calculator size={16} color={C.onBrandPrimary} />} onPress={() => { onClose(); router.push(`/orcamento/novo?sol=${x.id}&lote=${lid}&l=${x.loteamento_id}`); }} testID={`sol-montar-${lid}`} />;
        })}
        {!["enviada", "cancelada"].includes(x.status) && (atende || x.corretor_id === user.id) && <Btn variant="ghost" label="Cancelar solicitação" onPress={() => status("cancelada")} testID="sol-cancelar-btn" />}
        {x.lote_ids.length > 1 && atende && <P muted>Mais de um lote: monte um orçamento por lote e envie-os juntos para o cliente comparar.</P>}
        {x.orcamentos.length > 0 && <H>Orçamentos</H>}
        {x.orcamentos.map((o: any) => (atende ? <Envio key={o.id} sol={x} o={o} reload={reload} />
          : <Btn key={o.id} variant="outline" label={`Orçamento #${o.numero} · ${o.quadra}/${o.lote}`} onPress={() => { onClose(); router.push(`/orcamento/${o.id}`); }} />))}
        <H>Histórico</H>
        <View testID="sol-historico">{[...x.historico].reverse().map((h: any, i: number) => <Text key={i} style={st.sub}>{fmtDateTime(h.data)} · {h.usuario}: {h.descricao}</Text>)}</View>
      </>}
    </Sheet>
  );
}

function Painel() {
  const [p, setP] = useState<any>(null);
  useEffect(() => { api.get("/solicitacoes-painel").then(setP).catch(() => {}); }, []);
  if (!p) return null;
  const L = ({ t, d }: { t: string; d: any }) => <Card style={st.kpi}><Text style={st.kl}>{t}</Text>{Object.entries(d).map(([k, v]: any) => <View key={k} style={s.between}><Text style={st.sub}>{k}</Text><Text style={st.n}>{v}</Text></View>)}{!Object.keys(d).length && <Text style={st.sub}>—</Text>}</Card>;
  return (
    <View style={[s.grid2, { gap: 10 }]} testID="sol-painel">
      <Card style={st.kpi}><Text style={st.kl}>Tempo médio</Text><Text style={st.kv} testID="sol-tempo-medio">{p.tempo_medio_min == null ? "-" : `${p.tempo_medio_min.toLocaleString("pt-BR")} min`}</Text></Card>
      <Card style={[st.kpi, p.atrasadas ? { borderColor: C.error } : {}] as any}><Text style={st.kl}>Fora do prazo</Text><Text style={st.kv} testID="sol-atrasadas">{p.atrasadas}</Text></Card>
      <L t="Por SDR" d={p.por_sdr} /><L t="Por corretor" d={p.por_corretor} />
    </View>
  );
}

export default function Solicitacoes() {
  const { can } = useAuth();
  const sp = useLocalSearchParams<{ abrir?: string }>();
  const [items, setItems] = useState<any[] | null>(null);
  const [open, setOpen] = useState<string | null>(sp.abrir || null);
  const [col, setCol] = useState("nova");
  const [f, setF] = useState(SOL_F);
  // Opções de corretor/loteamento acumuladas (não somem ao filtrar).
  const [opc, setOpc] = useState<{ cors: Record<string, string>; lots: Record<string, string> }>({ cors: {}, lots: {} });
  const fk = JSON.stringify(f);
  const load = useCallback(() => api.get("/solicitacoes", Object.fromEntries(Object.entries(f).filter(([, v]) => v))).then((r: any[]) => {
    setItems(r);
    setOpc((o) => ({ cors: { ...o.cors, ...Object.fromEntries(r.filter((x) => x.corretor_id).map((x) => [x.corretor_id, x.corretor_nome])) }, lots: { ...o.lots, ...Object.fromEntries(r.filter((x) => x.loteamento_id).map((x) => [x.loteamento_id, x.loteamento_nome])) } }));
  }).catch(() => setItems([])), [fk]); // eslint-disable-line react-hooks/exhaustive-deps
  useFocusEffect(useCallback(() => { load(); }, [load]));
  useEffect(() => { if (sp.abrir) setOpen(sp.abrir); }, [sp.abrir]);
  const atende = can("solicitacoes.atender");
  const toOpts = (m: Record<string, string>) => Object.entries(m).map(([value, label]) => ({ value, label }));
  const sf = (k: string) => (v: string) => setF({ ...f, [k]: v });
  const shown = (items || []).filter((x) => x.status === col);
  return (
    <Screen back title="Solicitações de orçamento" sub={atende ? "Quadro do SDR: assuma, monte e envie os orçamentos." : "Seus pedidos de orçamento ao SDR."} onRefresh={load} testID="solicitacoes-page">
      {atende && <Painel />}
      {atende && <LinksPainel />}
      <Card testID="sol-filtros">
        {atende && <Select label="Corretor" value={f.corretor_id} onChange={sf("corretor_id")} options={toOpts(opc.cors)} placeholder="Todos" testID="sol-filtro-corretor" />}
        <Select label="Loteamento" value={f.loteamento_id} onChange={sf("loteamento_id")} options={toOpts(opc.lots)} placeholder="Todos" testID="sol-filtro-loteamento" />
        <View style={s.grid2}>
          <DateInput style={s.half} label="De" value={f.de} onChange={sf("de")} testID="sol-filtro-de" />
          <DateInput style={s.half} label="Até" value={f.ate} onChange={sf("ate")} testID="sol-filtro-ate" />
        </View>
        <LimparFiltros testID="sol-limpar-filtros" ativo={Object.values(f).some(Boolean)} onPress={() => setF(SOL_F)} />
      </Card>
      <Chips>{Object.entries(SOL_ST).map(([k, v]) => <Chip key={k} label={`${v.label} · ${(items || []).filter((x) => x.status === k).length}`} active={col === k} onPress={() => setCol(k)} testID={`sol-col-${k}`} />)}</Chips>
      {!items ? <Loading /> : !shown.length ? <Empty>Nenhuma solicitação aqui.</Empty> : shown.map((x) => {
        const t = SOL_ST[x.status];
        return (
          <Pressable key={x.id} onPress={() => setOpen(x.id)} style={[st.card, { backgroundColor: t.bg, borderColor: atrasada(x) ? C.error : t.border }]} testID={`sol-card-${x.id}`}>
            <View style={s.between}><Text style={st.n}>#{x.numero} · {x.cliente_nome}</Text>{atrasada(x) && <Text style={st.atr}>ATRASADA</Text>}</View>
            <Text style={st.sub}>{x.loteamento_nome} · {x.lotes?.map((l: any) => `${l.quadra}/${l.lote}`).join(", ")}</Text>
            <Text style={st.sub}>Corretor {x.corretor_nome} · SDR {x.sdr_nome || "fila"}{x.prazo_retorno ? ` · até ${fmtDateTime(x.prazo_retorno)}` : ""}</Text>
          </Pressable>
        );
      })}
      <Detalhe id={open} onClose={() => setOpen(null)} onChange={load} />
    </Screen>
  );
}

const st = StyleSheet.create({
  card: { borderWidth: 2, borderRadius: 14, padding: 12, gap: 3 },
  n: { fontFamily: F.bodyBold, fontSize: 14, color: C.onSurface, flexShrink: 1 },
  sub: { fontFamily: F.body, fontSize: 12, color: C.muted },
  atr: { fontFamily: F.bodyBold, fontSize: 10, color: C.error },
  pill: { alignSelf: "flex-start", fontFamily: F.bodyBold, fontSize: 12, borderWidth: 1, borderRadius: 999, paddingHorizontal: 12, paddingVertical: 4, overflow: "hidden", color: C.onSurface },
  env: { gap: 8, borderWidth: 1, borderColor: C.border, borderRadius: 12, padding: 10 },
  kpi: { flexBasis: "47%", flexGrow: 1, gap: 4, padding: 12 },
  kl: { fontFamily: F.bodyBold, fontSize: 10, color: C.muted, textTransform: "uppercase" },
  kv: { fontFamily: F.display, fontSize: 22, color: C.onSurface },
});
