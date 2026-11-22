import { useState } from "react";
import { KeyboardAvoidingView, Modal, Platform, Pressable, Text, TextInput, View } from "react-native";
import { C, F } from "@/src/theme";
import { Btn, s } from "@/src/ui";

export const MAX_NOTA = 5000;
const LH = 20;

/** Campo de anotação: 6 linhas, cresce até 15 (depois rola), "Expandir" em tela cheia, limite 5.000 com contador. */
export function NotaInput({ label, value, onChange, testID, placeholder }: { label?: string; value: string; onChange: (v: string) => void; testID: string; placeholder?: string }) {
  const [h, setH] = useState(LH * 6);
  const [cheio, setCheio] = useState<string | null>(null);
  const st = { borderWidth: 1, borderColor: C.border, borderRadius: 10, padding: 10, fontFamily: F.body, fontSize: 14, lineHeight: LH, color: C.onSurface, textAlignVertical: "top" as const, width: "100%" as const };
  return (
    <View style={{ gap: 4, width: "100%" }}>
      <View style={[s.row, { justifyContent: "space-between" }]}>
        {label ? <Text style={[s.p, s.bold]}>{label}</Text> : <View />}
        <Pressable onPress={() => setCheio(value || "")} testID={`${testID}-expandir`}><Text style={{ color: C.accent, fontFamily: F.bodyBold, fontSize: 12 }}>Expandir</Text></Pressable>
      </View>
      <TextInput multiline maxLength={MAX_NOTA} value={value} onChangeText={onChange} placeholder={placeholder} scrollEnabled={h >= LH * 15}
        onContentSizeChange={(e) => setH(Math.min(Math.max(e.nativeEvent.contentSize.height, LH * 6), LH * 15))} style={[st, { height: h + 20 }]} testID={testID} />
      <Text style={[s.p, s.muted, { textAlign: "right", fontSize: 11 }]} testID={`${testID}-contador`}>{(value || "").length}/{MAX_NOTA}</Text>
      <Modal visible={cheio != null} animationType="slide" onRequestClose={() => setCheio(null)}>
        <KeyboardAvoidingView behavior={Platform.OS === "ios" ? "padding" : "height"} style={{ flex: 1, padding: 16, gap: 8, backgroundColor: C.surface }}>
          <Text style={[s.p, s.bold]}>{label || "Anotação"}</Text>
          <TextInput autoFocus multiline maxLength={MAX_NOTA} value={cheio || ""} onChangeText={setCheio} style={[st, { flex: 1 }]} testID={`${testID}-cheio-texto`} />
          <Text style={[s.p, s.muted, { textAlign: "right", fontSize: 11 }]}>{(cheio || "").length}/{MAX_NOTA}</Text>
          <View style={s.row}><Btn style={s.flex} variant="outline" label="Cancelar" onPress={() => setCheio(null)} testID={`${testID}-cheio-cancelar`} />
            <Btn style={s.flex} label="Salvar" onPress={() => { onChange(cheio || ""); setCheio(null); }} testID={`${testID}-cheio-salvar`} /></View>
        </KeyboardAvoidingView>
      </Modal>
    </View>
  );
}

/** Texto do histórico com quebras de linha e "ver mais / ver menos". */
export function TextoLongo({ texto, testID, limite = 400 }: { texto: string; testID?: string; limite?: number }) {
  const [aberto, setAberto] = useState(false);
  const longo = (texto || "").length > limite;
  return (
    <Text style={s.p} testID={testID}>{longo && !aberto ? `${texto.slice(0, limite)}…` : texto}
      {longo && <Text onPress={() => setAberto(!aberto)} style={{ color: C.accent, fontFamily: F.bodyBold }} testID={testID && `${testID}-ver`}>{aberto ? " ver menos" : " ver mais"}</Text>}</Text>
  );
}
