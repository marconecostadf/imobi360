import { useState } from "react";
import { Image, Linking, Platform, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import * as WebBrowser from "expo-web-browser";
import { Barcode, Copy, FileDown, Mail, MessageCircle, Phone, QrCode } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { copy, openWhatsApp } from "@/src/hooks";
import { apresentacao } from "@/src/components/WhatsAcesso";
import { brl, digits, fmtDateTime } from "@/src/format";
import { C } from "@/src/theme";
import { toast } from "@/src/toast";
import { Btn, Sheet, s } from "@/src/ui";
import { AGUARDANDO, ST_PARC, dBR, fs } from "./consts";

const abrir = (url: string) => (Platform.OS === "web" ? window.open(url, "_blank") : WebBrowser.openBrowserAsync(url));
export const ligar = (fone: string) => Linking.openURL(`tel:+55${fone}`);

/** Ícones de WhatsApp e ligação ao lado do nome do cliente. */
export function Contato({ c, tid }: { c: any; tid: string }) {
  const fone = digits(c?.whatsapp || c?.telefone);
  if (!fone) return null;
  return (
    <View style={st.contato}>
      <Pressable style={[st.circ, { backgroundColor: C.whatsapp }]} onPress={() => openWhatsApp(fone, "")} accessibilityLabel="WhatsApp" testID={`${tid}-whatsapp`}><MessageCircle size={16} color="#fff" /></Pressable>
      <Pressable style={[st.circ, st.outline]} onPress={() => ligar(fone)} accessibilityLabel="Ligar" testID={`${tid}-ligar`}><Phone size={16} color={C.onSurface} /></Pressable>
    </View>
  );
}

/** Parcela da imobiliária em Minhas Vendas: com boleto gerado → boleto, QR Pix, copia e cola, linha digitável, WhatsApp, e-mail. */
export function ParcelaImob({ p, cliente, reload }: { p: any; cliente: any; reload: () => void }) {
  const [pix, setPix] = useState<any>(null);
  const [show, setShow] = useState(false);
  const ativo = ["boleto_gerado", "vencido"].includes(p.status);
  const reg = (canal: string) => api.post(`/parcelas/${p.id}/envio`, { canal }).then(reload).catch((e) => toast.error(errMsg(e)));
  const getPix = async () => { try { const d = await api.get(`/parcelas/${p.id}/pix`); setPix(d); return d; } catch (e) { toast.error(errMsg(e)); return null; } };
  const linha = async () => { try { const d = await api.get(`/parcelas/${p.id}/linha-digitavel`); copy(d.linha, "Linha digitável copiada"); } catch (e) { toast.error(errMsg(e)); } };
  const whats = async () => {
    const px = pix || (await getPix());
    const txt = `Olá, ${cliente.nome.split(" ")[0]}! ${apresentacao()}Segue o boleto da parcela ${p.n}/${p.qtd} (${brl(p.valor)}, vencimento ${dBR(p.vencimento)}): ${p.invoice_url || p.bank_slip_url}${px?.copia_cola ? `\n\nPix copia e cola:\n${px.copia_cola}` : ""}`;
    openWhatsApp(cliente.whatsapp || cliente.telefone, txt); reg("whatsapp");
  };
  const sit = p.status === "pago" ? `Paga em ${dBR(p.pago_em)}` : AGUARDANDO.includes(p.status) ? "Aguardando geração de boleto" : ST_PARC[p.status];
  const I = ({ label, onPress, children, t }: any) => <Btn small iconOnly variant="outline" label={label} icon={children} onPress={onPress} testID={`mv-${t}-${p.id}`} style={st.ic} />;
  return (
    <View style={fs.linha} testID={`mv-parcela-${p.id}`}>
      <View style={s.between}><Text style={s.bold}>{p.parte} {p.n}/{p.qtd}</Text><Text style={fs.valor}>{brl(p.valor)}</Text></View>
      <Text style={[s.p, s.muted]}>Vencimento {dBR(p.vencimento)} · <Text style={p.status === "vencido" ? fs.red : undefined} testID={`mv-situacao-${p.id}`}>{sit}</Text></Text>
      {ativo && (
        <View style={st.acoes}>
          <I label="Boleto (PDF) / 2ª via" t="boleto" onPress={() => abrir(p.bank_slip_url || p.invoice_url)}><FileDown size={18} color={C.onSurface} /></I>
          <I label="QR Code Pix" t="qr" onPress={async () => { if (await getPix()) setShow(true); }}><QrCode size={18} color={C.onSurface} /></I>
          <I label="Copiar Pix copia e cola" t="copia-cola" onPress={async () => { const d = pix || (await getPix()); if (d?.copia_cola) copy(d.copia_cola, "Pix copia e cola copiado"); }}><Copy size={18} color={C.onSurface} /></I>
          <I label="Copiar linha digitável" t="linha" onPress={linha}><Barcode size={18} color={C.onSurface} /></I>
          <I label="Enviar pelo WhatsApp" t="whats" onPress={whats}><MessageCircle size={18} color={C.onSurface} /></I>
          <I label="Enviar por e-mail" t="email" onPress={() => api.post(`/parcelas/${p.id}/envio`, { canal: "email" }).then(() => { toast.success("E-mail enviado"); reload(); }).catch((e) => toast.error(errMsg(e)))}><Mail size={18} color={C.onSurface} /></I>
        </View>
      )}
      {(p.historico || []).filter((h: any) => /envi/i.test(h.acao)).slice(-2).map((h: any, i: number) => <Text key={i} style={[s.p, s.muted, { fontSize: 11 }]}>{fmtDateTime(h.data)} · {h.acao}</Text>)}
      <Sheet visible={show && !!pix} onClose={() => setShow(false)} title={`Pix — parcela ${p.n}/${p.qtd}`} testID="mv-qr-sheet">
        {!!pix?.imagem && <Image source={{ uri: `data:image/png;base64,${pix.imagem}` }} style={st.qr} testID="mv-qr-img" accessibilityLabel="QR Code Pix" />}
        <TextInput value={pix?.copia_cola || ""} editable={false} multiline style={st.cc} testID="mv-qr-copia-cola" />
        <Btn variant="outline" label="Copiar Pix copia e cola" icon={<Copy size={16} color={C.onSurface} />} onPress={() => copy(pix.copia_cola, "Pix copia e cola copiado")} testID="mv-qr-copiar" />
      </Sheet>
    </View>
  );
}

const st = StyleSheet.create({
  contato: { flexDirection: "row", gap: 6 },
  circ: { width: 36, height: 36, borderRadius: 18, alignItems: "center", justifyContent: "center" },
  outline: { borderWidth: 1, borderColor: C.borderStrong },
  acoes: { flexDirection: "row", justifyContent: "space-between", marginTop: 6 },
  ic: { flex: 1, marginHorizontal: 2, paddingHorizontal: 0, minWidth: 0 },
  qr: { width: 224, height: 224, alignSelf: "center" },
  cc: { minHeight: 90, borderWidth: 1, borderColor: C.border, borderRadius: 10, padding: 8, fontSize: 12, color: C.onSurface },
});
