import { useState } from "react";
import { ActivityIndicator, Image, Pressable, View } from "react-native";
import { Camera, X } from "lucide-react-native";
import { errMsg, upload } from "@/src/api";
import { pickFile } from "@/src/pick";
import { C } from "@/src/theme";
import { toast } from "@/src/toast";
import { fotoUrl } from "./consts";
import { st } from "./styles";

/** Fotos da mensagem: câmera/galeria → /mensagens/fotos; toque no × remove. */
export function Fotos({ fotos, onChange }: { fotos: string[]; onChange: (f: string[]) => void }) {
  const [busy, setBusy] = useState(false);
  const add = async () => {
    try {
      const f = await pickFile({ pdf: false });
      if (!f) return;
      setBusy(true);
      const r = await upload("/mensagens/fotos", f);
      onChange([...fotos, r.id]);
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <View style={st.fotos} testID="msg-fotos">
      {fotos.map((f, i) => (
        <View key={f}>
          <Image source={{ uri: fotoUrl(f) }} style={st.foto} testID={`msg-foto-${i}`} />
          <Pressable style={st.fotoX} onPress={() => onChange(fotos.filter((x) => x !== f))} hitSlop={8} testID={`msg-foto-remover-${i}`}><X size={14} color="#fff" /></Pressable>
        </View>
      ))}
      <Pressable style={st.addFoto} onPress={add} disabled={busy} testID="msg-foto-add" accessibilityLabel="Adicionar foto">
        {busy ? <ActivityIndicator color={C.brandPrimary} /> : <Camera size={24} color={C.muted} />}
      </Pressable>
    </View>
  );
}
