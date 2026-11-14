import { useState } from "react";
import { Text, View } from "react-native";
import { api, errMsg } from "@/src/api";
import { toast } from "@/src/toast";
import { Btn, Input, Select, Sheet, Toggle, s } from "@/src/ui";
import { Agendamento } from "./Agendamento";
import { Destinatarios, Listas } from "./Destinatarios";
import { Fotos } from "./Fotos";
import { TIPOS_CLI, VARS } from "./consts";
import { st } from "./styles";

/** Cadastro/edição da mensagem (mesmo corpo do web: POST /mensagens ou PUT /mensagens/{id}). */
export function Editor({ m, setM, listas, comemorativas, proprio, onSaved, onPreview }: { m: any; setM: (m: any) => void; listas: Listas; comemorativas: string[]; proprio: boolean; onSaved: () => void; onPreview: (m: any) => void }) {
  const [busy, setBusy] = useState(false);
  const cli = m?.publico === "clientes";
  const salvar = async () => {
    setBusy(true);
    try {
      if (m.id) await api.put(`/mensagens/${m.id}`, m); else await api.post("/mensagens", m);
      toast.success("Mensagem salva"); onSaved();
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <Sheet visible={!!m} onClose={() => setM(null)} title={m?.id ? "Editar mensagem" : "Nova mensagem"} testID="msg-editor">
      {m && <View style={st.gap}>
        {cli && <Select label="Tipo" value={m.tipo_cliente} allowEmpty={false} onChange={(v) => setM({ ...m, tipo_cliente: v })} testID="msg-tipo"
          options={[...TIPOS_CLI, ...comemorativas.map((c) => [c, c])].map(([value, label]) => ({ value, label }))} />}
        <Input label="Título" value={m.titulo} onChange={(v) => setM({ ...m, titulo: v })} testID="msg-titulo" />
        <Input label="Texto" multiline value={m.texto} onChange={(v) => setM({ ...m, texto: v })} testID="msg-texto" />
        <Text style={[s.p, s.muted]} testID="msg-variaveis">Variáveis: {VARS[m.publico]}</Text>
        <Text style={st.sec}>Fotos</Text>
        <Fotos fotos={m.fotos || []} onChange={(fotos) => setM({ ...m, fotos })} />
        {cli && <Input label="Link opcional (página do empreendimento/imóvel)" value={m.link} onChange={(v) => setM({ ...m, link: v })} autoCapitalize="none" keyboardType="url" testID="msg-link" />}
        <Text style={st.sec}>Destinatários</Text>
        <Destinatarios m={m} setM={setM} listas={listas} proprio={proprio} />
        <Text style={st.sec}>Agendamento</Text>
        <Agendamento m={m} setM={setM} />
        <Text style={st.sec}>Status e canais</Text>
        <Toggle label="Ativa" value={m.status === "ativa"} onChange={(v) => setM({ ...m, status: v ? "ativa" : "pausada" })} testID="msg-status" />
        {cli && <Toggle label="E-mail (automático)" value={!!m.canais?.email} onChange={(v) => setM({ ...m, canais: { ...m.canais, email: v } })} testID="msg-canal-email" />}
        <Toggle label="Lista de envio WhatsApp" value={!!m.canais?.whatsapp} onChange={(v) => setM({ ...m, canais: { ...m.canais, whatsapp: v } })} testID="msg-canal-whatsapp" />
        <View style={st.row2}>
          <Btn style={st.half} variant="outline" label="Pré-visualizar" onPress={() => onPreview(m)} testID="msg-editor-preview" />
          <Btn style={st.half} label="Salvar" onPress={salvar} loading={busy} testID="msg-salvar" />
        </View>
      </View>}
    </Sheet>
  );
}
