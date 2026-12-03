import { useState } from "react";
import { Platform, Pressable, StyleSheet, Text, View } from "react-native";
import { useLocalSearchParams } from "expo-router";
import * as WebBrowser from "expo-web-browser";
import { CheckCircle2, Circle, Copy, FileDown, MessageCircle, PenLine, Send, Share2 } from "lucide-react-native";
import { api, errMsg, openFile, shareFile } from "@/src/api";
import { ImprimirBtn } from "@/src/components/Impressao";
import { PreContrato } from "@/src/components/PreContrato";
import { useAuth } from "@/src/auth";
import { apresentacao } from "@/src/components/WhatsAcesso";
import { copy, openWhatsApp, useLoad } from "@/src/hooks";
import { fmtDateTime } from "@/src/format";
import { C, F } from "@/src/theme";
import { Banner, Btn, Card, H, Input, Loading, P, Screen, Sheet, StatusPill, Toggle, s } from "@/src/ui";
import { CalcResult } from "@/src/components/CalcResult";
import { ParcelasImob } from "@/src/components/ParcelasImob";
import { PROP_ST as ST, PROP_TONE as TONE } from "@/src/components/financeiro/consts";
import { Ajuste, Decisao } from "@/src/components/PropostaDecisao";
import { toast } from "@/src/toast";
import { DocsPendentes } from "@/src/components/PropChecklist";
import { TrocarCorretor } from "@/src/components/CorretorResp";

const docsTxt = (p: any) => (p.documentos || []).map((d: any) => d.nome.replace(/\.pdf$/i, "").replace(/_/g, " ")).join(", ") || "documentos";


const openLink = (url: string) => (Platform.OS === "web" ? window.open(url, "_blank") : WebBrowser.openBrowserAsync(url));

export default function PropostaDetalhe() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { can, user } = useAuth();
  const [p, load] = useLoad(() => api.get(`/propostas/${id}`), [id]);
  const [cancel, setCancel] = useState(false);
  const [via, setVia] = useState(true);
  const [motivo, setMotivo] = useState("");
  if (!p) return <Screen back title="Proposta"><Loading /></Screen>;
  const act = async (fn: () => Promise<any>, msg: string) => { try { await fn(); toast.success(msg); setCancel(false); load(); } catch (e) { toast.error(errMsg(e)); } };
  const fin = ["cancelada", "aprovada", "aguardando_aprovacao", "em_ajuste"].includes(p.status);
  const espera = ["aguardando_aprovacao", "em_ajuste"].includes(p.status);
  const decide = can("propostas.decidir");
  const link = p.assinaturas[0]?.link;
  const msg = `Olá, ${p.cliente.nome.split(" ")[0]}! ${apresentacao()}Segue a proposta nº ${p.numero} do ${p.loteamento.nome} (${p.loteamento.organizacao} ${p.lote.quadra}, Lote ${p.lote.lote}) para você assinar: ${docsTxt(p)}. Abra o link, veja os PDFs e assine na tela: ${link}`;
  const whats = (phone: string, text: string) => { openWhatsApp(phone, text); api.post(`/propostas/${id}/registro-envio`, { canal: "whatsapp" }).catch(() => {}); };
  const cj = p.cliente.conjuge || {};
  const conjSig = p.assinaturas.find((a: any) => a.papel === "conjuge");
  const doc = (i: number, nome: string, share: boolean) => (share ? shareFile(`/propostas/${id}/doc/${i}`, `${nome}.pdf`) : openFile(`/propostas/${id}/doc/${i}`)).catch((e) => toast.error(errMsg(e)));
  return (
    <Screen back title={`Proposta nº ${p.numero}`} sub={`${p.cliente.nome} · ${p.loteamento.nome} · ${p.loteamento.organizacao} ${p.lote.quadra} Lote ${p.lote.lote} · ${fmtDateTime(p.created_at)}`} onRefresh={load} testID="proposta-detail">
      <StatusPill status={TONE[p.status]} label={ST[p.status]} testID="prop-status" />
      {can("comissao.ver") && <Toggle label="Via do cliente (sem divisão interna da comissão)" value={via} onChange={setVia} testID="prop-via-cliente" />}
      <ImprimirBtn path={() => (p.loteamento?.motor === "botanico" ? `/propostas/${id}/precontrato?tipo=ambos&forcar=true` : `/imprimir/proposta/${id}?via_cliente=${!can("comissao.ver") || via}`)} testID="prop-imprimir-btn" nomePdf={`Proposta ${p.numero}.pdf`} />
      <P testID="prop-corretor">Corretor da venda: {p.corretor?.name || "—"}{p.lancado_por_nome ? ` · lançada por ${p.lancado_por_nome}` : ""}</P>
      <TrocarCorretor p={p} onDone={load} />
      {!!p.motivo_cancelamento && <P muted testID="prop-motivo-cancelamento">Motivo: {p.motivo_cancelamento}</P>}
      {p.status === "aguardando_aprovacao" && <Banner testID="prop-aguardando">Aguardando aprovação do gerente. Lote reservado – proposta em aprovação. Os PDFs e as parcelas são gerados na aprovação.</Banner>}
      {espera && <DocsPendentes docs={p.docs_pendentes} />}
      {p.status === "aguardando_aprovacao" && decide && <Decisao id={id} act={act} />}
      {p.status === "aguardando_aprovacao" && [p.corretor_id, p.lancado_por_id].includes(user?.id) && !decide && <Btn variant="outline" label="Cancelar envio para corrigir" onPress={() => act(() => api.post(`/propostas/${id}/retirar`), "Envio cancelado — proposta em ajuste")} testID="prop-retirar-btn" />}
      {espera && decide && <Btn variant="outline" label="Cancelar proposta" onPress={() => setCancel(true)} testID="prop-cancelar-espera-btn" />}
      {p.status === "em_ajuste" && [p.corretor_id, p.lancado_por_id].includes(user?.id) && <Ajuste p={p} act={act} />}
      {p.status === "em_ajuste" && ![p.corretor_id, p.lancado_por_id].includes(user?.id) && <Banner testID="prop-em-ajuste">Em ajuste pelo corretor: {p.motivo_ajuste}</Banner>}
      {["emitida", "assinada"].includes(p.status) && can("propostas.aprovar") && (
        <View style={s.row}>
          <Btn style={s.flex} small variant="danger" label="Aprovada pela loteadora" onPress={() => act(() => api.post(`/propostas/${id}/aprovar`), "Aprovada — lote vendido")} testID="prop-aprovar-btn" />
          <Btn style={s.flex} small variant="outline" label="Cancelar" onPress={() => setCancel(true)} testID="prop-cancelar-btn" />
        </View>
      )}
      <PreContrato p={p} />
      <Card>
        <H>Documentos</H>
        {p.documentos.map((d: any, i: number) => (
          <View key={d.nome} style={st.doc}>
            <Pressable style={st.docMain} onPress={() => doc(i, d.nome, false)} testID={`prop-doc-${i}`}><FileDown size={18} color={C.brandPrimary} /><Text style={st.docTxt}>{d.nome}</Text></Pressable>
            <Pressable style={st.iconBtn} onPress={() => doc(i, d.nome, true)} testID={`prop-doc-share-${i}`}><Share2 size={18} color={C.onSurface} /></Pressable>
          </View>
        ))}
        <P muted>Os PDFs incluem a folha de assinaturas atualizada.</P>
      </Card>
      <Card testID="prop-assinaturas">
        <H>Assinaturas</H>
        {p.assinaturas.map((a: any) => (
          <View key={a.papel} style={st.sig}>
            <View style={s.row}>{a.signed_at ? <CheckCircle2 size={18} color={C.success} /> : <Circle size={18} color={C.borderStrong} />}<Text style={[s.p, s.flex, s.bold]}>{a.rotulo}: {a.nome}</Text></View>
            <Text style={[s.p, s.muted]}>{a.signed_at ? `Assinado em ${fmtDateTime(a.signed_at)}` : "Pendente"}</Text>
            {!a.signed_at && !fin && (
              <View style={s.row}>
                <Btn small variant="ghost" label="Copiar link" icon={<Copy size={14} color={C.brandPrimary} />} onPress={() => copy(a.link, "Link copiado")} testID={`prop-link-${a.papel}`} />
                <Btn small variant="ghost" label="Assinar agora" icon={<PenLine size={14} color={C.brandPrimary} />} onPress={() => openLink(a.link)} testID={`prop-assinar-${a.papel}`} />
              </View>
            )}
          </View>
        ))}
      </Card>
      <Card>
        <H>Envio</H>
        {!fin && (
          <View style={{ gap: 8 }}>
            <Btn variant="whatsapp" label="WhatsApp cliente" icon={<MessageCircle size={18} color="#FFFFFF" />} onPress={() => whats(p.cliente.whatsapp, msg)} testID="prop-whatsapp-cliente" />
            {!!cj.whatsapp && conjSig && <Btn variant="outline" label="WhatsApp cônjuge" icon={<MessageCircle size={18} color={C.onSurface} />} onPress={() => whats(cj.whatsapp, msg.replace(link, conjSig.link))} testID="prop-whatsapp-conjuge" />}
            <Btn variant="outline" label="Reenviar e-mails" icon={<Send size={18} color={C.onSurface} />} onPress={() => act(() => api.post(`/propostas/${id}/reenviar`), "E-mails reenviados")} testID="prop-reenviar-btn" />
          </View>
        )}
        {espera && <P muted testID="prop-envio-aguardando">Disponível após a aprovação do gerente.</P>}
        {p.envios.map((e: any, i: number) => <Text key={i} style={[st.env, !e.ok && { color: C.error }]}>{fmtDateTime(e.data)} · {e.canal} {e.email || ""} {e.ok ? "✓" : "falhou"}</Text>)}
      </Card>
      <CalcResult r={p.resultado} plano={p.plano_id} cliente />
      {!!p.params?.parcelas_imob?.length && p.status !== "em_ajuste" && <ParcelasImob readOnly res={p.resultado} regras={p.loteamento.regras} value={p.params.parcelas_imob} />}
      {!!p.params?.parcelas_lot?.length && p.status !== "em_ajuste" && <ParcelasImob tipo="lot" readOnly res={p.resultado} regras={p.loteamento.regras} value={p.params.parcelas_lot} />}
      <Sheet visible={cancel} onClose={() => setCancel(false)} title="Cancelar proposta" testID="prop-cancelar-sheet">
        <Input label="Motivo" value={motivo} onChange={setMotivo} testID="prop-motivo-input" />
        <Btn label="Confirmar" onPress={() => act(() => api.post(`/propostas/${id}/cancelar`, { motivo }), "Proposta cancelada — lote disponível")} testID="prop-cancelar-confirm" />
      </Sheet>
    </Screen>
  );
}

const st = StyleSheet.create({
  doc: { flexDirection: "row", alignItems: "center", borderWidth: 1, borderColor: C.border, borderRadius: 12 },
  docMain: { flex: 1, flexDirection: "row", alignItems: "center", gap: 10, minHeight: 50, paddingHorizontal: 12 },
  docTxt: { flex: 1, fontFamily: F.bodyMed, fontSize: 14, color: C.onSurface },
  iconBtn: { width: 48, height: 48, alignItems: "center", justifyContent: "center", borderLeftWidth: 1, borderLeftColor: C.border },
  sig: { borderTopWidth: 1, borderTopColor: C.divider, paddingTop: 8, gap: 2 },
  env: { fontFamily: F.body, fontSize: 12, color: C.muted },
});
