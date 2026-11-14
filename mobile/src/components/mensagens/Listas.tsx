import { Image, Linking, Platform, Text, View } from "react-native";
import { MessageCircle } from "lucide-react-native";
import { api, BASE } from "@/src/api";
import { fmtDateTime, isoToBR } from "@/src/format";
import { Btn, Card, Empty, Loading, Sheet, s } from "@/src/ui";
import { st } from "./styles";

/** "Envio WhatsApp de hoje": abre cada conversa (wa.me) e marca como enviado. */
export function WhatsHoje({ wa, reload }: { wa: any[] | null; reload: () => void }) {
  if (!wa) return <Loading />;
  if (wa.length === 0) return <Empty testID="msg-wa-vazio">Nenhum envio de WhatsApp gerado hoje.</Empty>;
  const abrir = async (e: any) => {
    await api.post(`/mensagens-whatsapp/${e.id}/enviado`).catch(() => {});
    if (Platform.OS === "web") window.open(e.whatsapp_url, "_blank"); else Linking.openURL(e.whatsapp_url);
    reload();
  };
  return (
    <Card testID="msg-whatsapp-lista">
      {wa.map((e) => (
        <View key={e.id} style={st.linha} testID={`msg-wa-${e.id}`}>
          <Text style={s.bold}>{e.destinatario}</Text>
          <Text style={[s.p, s.muted]}>{e.titulo} · {e.status}</Text>
          <Text style={s.p} numberOfLines={3}>{e.texto}</Text>
          <Btn small label="Abrir conversa" icon={<MessageCircle size={16} color="#fff" />} onPress={() => abrir(e)} testID={`msg-wa-abrir-${e.id}`} style={{ alignSelf: "flex-start", marginTop: 6 }} />
        </View>
      ))}
    </Card>
  );
}

/** Aniversariantes: cadastro sem data de nascimento aparece com aviso (não recebe). */
export function Aniversariantes({ aniv, publico }: { aniv: any[] | null; publico: string }) {
  if (!aniv) return <Loading />;
  if (aniv.length === 0) return <Empty>Nenhum cadastro.</Empty>;
  const sem = aniv.filter((x) => x.sem_data).length;
  return (
    <Card testID="msg-aniversariantes">
      {sem > 0 && <Text style={[s.p, st.warn]} testID="msg-aniv-aviso">{sem} cadastro(s) sem data de nascimento — não recebem a mensagem de aniversário.</Text>}
      {aniv.map((x) => (
        <View key={x.id} style={st.linha} testID={`msg-aniv-${x.id}`}>
          <Text style={s.bold}>{x.nome}{x.perfil ? ` · ${x.perfil}` : ""}</Text>
          <Text style={[s.p, x.sem_data ? st.warn : s.muted]}>{x.sem_data ? "Sem data de nascimento — não recebe" : isoToBR(x.nascimento)}{publico === "clientes" && !x.aceita ? " · não aceita mensagens" : ""}</Text>
        </View>
      ))}
    </Card>
  );
}

export function Preview({ prev, onClose }: { prev: any; onClose: () => void }) {
  return (
    <Sheet visible={!!prev} onClose={onClose} title={prev?.titulo || "Pré-visualização"} testID="msg-preview">
      <Text style={s.p} testID="msg-preview-texto">{prev?.texto}</Text>
      {(prev?.fotos || []).map((f: string) => <Image key={f} source={{ uri: `${BASE}${f}` }} style={st.prevImg} resizeMode="cover" />)}
    </Sheet>
  );
}

export function Historico({ hist, onClose }: { hist: any[] | null; onClose: () => void }) {
  return (
    <Sheet visible={!!hist} onClose={onClose} title="Histórico de envios" testID="msg-historico">
      {(hist || []).length === 0 ? <Empty>Nenhum envio ainda.</Empty> : (hist || []).map((e) => (
        <View key={e.id} style={st.linha}>
          <Text style={s.bold}>{e.destinatario}</Text>
          <Text style={[s.p, s.muted]}>{fmtDateTime(e.enviado_em)} · {e.canal} · {e.status}{e.canal === "app" ? (e.lida ? " · lida" : " · não lida") : ""}{e.teste ? " · teste" : ""}</Text>
        </View>
      ))}
    </Sheet>
  );
}
