import { useEffect, useState } from "react";
import { Pressable, Text, View } from "react-native";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { Pin, PinOff, PanelTopOpen } from "lucide-react-native";
import { C } from "@/src/theme";

// Fixar kanban: salvo por usuário neste aparelho
export function useFixoKanban(uid?: string): [boolean, (v: boolean) => void] {
  const k = `kanban_fixo_${uid}`;
  const [f, setF] = useState(false);
  useEffect(() => { AsyncStorage.getItem(k).then((v) => setF(v === "1")).catch(() => {}); }, [k]);
  return [f, (v: boolean) => { setF(v); AsyncStorage.setItem(k, v ? "1" : "0").catch(() => {}); }];
}

export const tituloFixo = () => `MEU CRM · ${new Date().toLocaleDateString("pt-BR", { weekday: "short", day: "2-digit", month: "2-digit" })}`;

export function FixarBtns({ fixo, setFixo, resumo, setResumo }: { fixo: boolean; setFixo: (v: boolean) => void; resumo: boolean; setResumo: (v: boolean) => void }) {
  const b = (on: boolean, cor: string, ico: any, txt: string, onPress: () => void, testID: string) => (
    <Pressable onPress={onPress} testID={testID} accessibilityLabel={txt}
      style={{ flexDirection: "row", alignItems: "center", gap: 4, paddingHorizontal: 10, paddingVertical: 6, borderRadius: 999, borderWidth: 1, borderColor: C.border, backgroundColor: on ? cor : "transparent" }}>
      {ico}<Text style={{ fontSize: 11, fontWeight: "700", color: on ? "#fff" : C.onSurface }}>{txt}</Text></Pressable>);
  return (
    <View style={{ flexDirection: "row", gap: 6 }}>
      {fixo && b(resumo, "#F59E0B", <PanelTopOpen size={14} color={resumo ? "#fff" : C.onSurface} />, "RESUMO", () => setResumo(!resumo), "crm-resumo-btn")}
      {b(fixo, C.brandPrimary, fixo ? <PinOff size={14} color="#fff" /> : <Pin size={14} color={C.onSurface} />, fixo ? "DESAFIXAR" : "FIXAR", () => { setFixo(!fixo); setResumo(false); }, "crm-fixar-btn")}
    </View>
  );
}
