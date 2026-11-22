import { comMarca } from "@/src/marca";
import { useEffect, useRef, useState } from "react";
import { Platform, StyleSheet, Text, View } from "react-native";
import { Image } from "expo-image";
import * as Sharing from "expo-sharing";
import { captureRef } from "react-native-view-shot";
import { Copy, ImageDown, MessageCircle } from "lucide-react-native";
import { api, fileUrl } from "@/src/api";
import { copy, openWhatsApp, useClientes } from "@/src/hooks";
import { brl } from "@/src/format";
import { C, F } from "@/src/theme";
import { Btn, Card, Input, P, Select, s } from "@/src/ui";
import { toast } from "@/src/toast";
import { ClienteSelect } from "@/src/components/ClienteSelect";

export function CardEnvio({ l, edit, onSaveMsg }: { l: any; edit: boolean; onSaveMsg: (m: string) => void }) {
  const clientes = useClientes();
  const [cid, setCid] = useState("");
  const [card, setCard] = useState<any>(null);
  const [tpl, setTpl] = useState(l.mensagem_card || "");
  const ref = useRef<any>(null);
  useEffect(() => { api.get(`/loteamentos/${l.id}/card`, { cliente_id: cid || undefined }).then(setCard).catch(() => {}); }, [cid, l.id, l.mensagem_card]);
  const reg = (canal: string) => api.post(`/loteamentos/${l.id}/card/envio`, { cliente_id: cid || null, canal }).catch(() => {});
  const cli = clientes.find((c) => c.id === cid);
  const img = async () => {
    try {
      if (Platform.OS === "web") return toast.info("No navegador, use o print da tela; no app o card é compartilhado como imagem.");
      const uri = await captureRef(ref, { format: "png", quality: 1, result: "tmpfile" });
      await Sharing.shareAsync(uri, { mimeType: "image/png", dialogTitle: `Card ${l.nome}` });
      reg("imagem");
    } catch (e: any) { toast.error(e?.message || "Não foi possível gerar a imagem"); }
  };
  if (!card) return null;
  const m = card.minimos;
  return (
    <View style={{ gap: 14 }}>
      <View ref={ref} collapsable={false} style={st.card} testID="card-preview">
        <View style={st.hero}>
          {l.foto_principal_id && <Image source={{ uri: fileUrl(l.foto_principal_id) }} style={StyleSheet.absoluteFill} contentFit="cover" />}
          <View style={st.shade} />
          <Text style={st.brand}>{comMarca("LUH IMÓVEIS")}</Text>
          <Text style={st.title}>{l.nome}</Text>
        </View>
        <View style={st.body}>
          {!!l.descricao_curta && <Text style={s.p}>{l.descricao_curta}</Text>}
          {!!l.diferenciais && <Text style={[s.p, s.muted, { fontSize: 12 }]}>{l.diferenciais}</Text>}
          <View style={st.mins}>
            {[["A partir de", m?.a_partir_de], ["Entrada", m?.entrada_minima], ["Parcelas", m?.parcela_minima]].map(([k, v]) => (
              <View key={k} style={st.min}><Text style={st.minK}>{k}</Text><Text style={st.minV}>{v ? brl(v) : "consulte"}</Text></View>
            ))}
          </View>
          <Text style={[s.p, s.muted, { fontSize: 12 }]}>{card.vars?.corretor} · {card.vars?.telefone_corretor}</Text>
        </View>
      </View>
      <Card>
        <ClienteSelect value={cid} onChange={setCid} clientes={clientes} novo={false} placeholder="(sem cliente)" testID="card-cliente-select" />
        <Input label="Mensagem pronta" value={card.mensagem} multiline editable={false} testID="card-mensagem" />
        <Btn variant="whatsapp" label="Enviar por WhatsApp" icon={<MessageCircle size={18} color="#FFFFFF" />} onPress={() => { openWhatsApp(cli?.whatsapp, card.mensagem); reg("WhatsApp"); }} testID="card-whatsapp-btn" />
        <View style={s.row}>
          <Btn style={s.flex} variant="outline" label="Copiar" icon={<Copy size={16} color={C.onSurface} />} onPress={() => { copy(card.mensagem, "Mensagem copiada"); reg("cópia"); }} testID="card-copy-btn" />
          <Btn iconOnly variant="outline" label="Baixar imagem" icon={<ImageDown size={16} color={C.onSurface} />} onPress={img} testID="card-image-btn" />
        </View>
        {edit && (
          <View style={{ gap: 8, borderTopWidth: 1, borderTopColor: C.divider, paddingTop: 12 }}>
            <Input label="Modelo da mensagem" multiline value={tpl} onChange={setTpl} testID="card-template-input" />
            <P muted>Variáveis: {"{cliente} {corretor} {PRIMEIRO_NOME_USUARIO} {CARGO_USUARIO} {telefone_corretor} {loteamento} {a_partir_de} {entrada_minima} {parcela_minima} {link}"}</P>
            <Btn small label="Salvar modelo" onPress={() => onSaveMsg(tpl)} testID="card-template-save" />
          </View>
        )}
      </Card>
    </View>
  );
}

const st = StyleSheet.create({
  card: { borderRadius: 22, overflow: "hidden", backgroundColor: "#FFFFFF", borderWidth: 1, borderColor: C.border },
  hero: { height: 200, backgroundColor: C.brandPrimary, justifyContent: "flex-end", padding: 18 },
  shade: { position: "absolute", top: 0, left: 0, right: 0, bottom: 0, backgroundColor: "rgba(0,0,0,0.28)" },
  brand: { fontFamily: F.bodyBold, fontSize: 11, letterSpacing: 3, color: C.accent },
  title: { fontFamily: F.display, fontSize: 24, color: "#FFFFFF" },
  body: { padding: 16, gap: 10 },
  mins: { flexDirection: "row", gap: 8 },
  min: { flex: 1, backgroundColor: C.brandTertiary, borderRadius: 12, padding: 8, alignItems: "center" },
  minK: { fontFamily: F.bodyBold, fontSize: 9.5, textTransform: "uppercase", color: C.onBrandTertiary },
  minV: { fontFamily: F.bodyBold, fontSize: 13, color: C.onBrandSecondary },
});
