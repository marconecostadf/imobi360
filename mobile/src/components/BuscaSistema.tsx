import { useState } from "react";
import { Modal, Pressable, ScrollView, Text, TextInput, View } from "react-native";
import { useRouter } from "expo-router";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { Search, X } from "lucide-react-native";
import { useAuth } from "@/src/auth";
import { buscar, visiveis } from "@/src/buscaSistema";
import { C } from "@/src/theme";

// Lupa no cabeçalho do app: "BUSCAR NO SISTEMA" com as opções que o perfil pode acessar
export function BuscaSistema({ btnStyle }: { btnStyle?: any }) {
  const { can, user } = useAuth();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const [rec, setRec] = useState<string[]>([]);
  const lista = visiveis(can);
  const chave = `busca_recentes_${user?.id}`;
  const abrirBusca = async () => { setQ(""); setOpen(true); setRec(JSON.parse((await AsyncStorage.getItem(chave)) || "[]")); };
  const res = q.trim().length >= 2 ? buscar(lista, q) : rec.map((k) => lista.find((o) => o.to + o.label === k)).filter(Boolean) as any[];
  const ir = async (o: any) => {
    await AsyncStorage.setItem(chave, JSON.stringify([o.to + o.label, ...rec.filter((x) => x !== o.to + o.label)].slice(0, 6)));
    setOpen(false); router.push(o.to as any);
  };
  return (<>
    <Pressable onPress={abrirBusca} style={btnStyle} testID="busca-sistema-btn" accessibilityLabel="Buscar no sistema"><Search size={20} color={C.onSurface} /></Pressable>
    <Modal visible={open} animationType="slide" onRequestClose={() => setOpen(false)}>
      <View style={{ flex: 1, backgroundColor: C.surface, paddingTop: 48, paddingHorizontal: 16, gap: 10 }} testID="busca-sistema">
        <View style={{ flexDirection: "row", alignItems: "center", gap: 8, borderWidth: 1, borderColor: C.border, borderRadius: 999, paddingHorizontal: 12 }}>
          <Search size={18} color={C.muted} />
          <TextInput autoFocus value={q} onChangeText={setQ} placeholder="Buscar no sistema" placeholderTextColor={C.muted} style={{ flex: 1, height: 44, color: C.onSurface }} testID="busca-sistema-input" />
          <Pressable onPress={() => setOpen(false)} testID="busca-sistema-fechar"><X size={20} color={C.onSurface} /></Pressable>
        </View>
        {q.trim().length < 2 && res.length > 0 && <Text style={{ fontSize: 11, fontWeight: "700", color: C.muted }}>ÚLTIMAS ACESSADAS</Text>}
        <ScrollView keyboardShouldPersistTaps="handled">
          {res.map((o: any, i: number) => (
            <Pressable key={o.to + o.label} onPress={() => ir(o)} style={{ paddingVertical: 12, borderBottomWidth: 1, borderColor: C.border }} testID={`busca-opcao-${i}`}>
              <Text style={{ fontWeight: "700", color: C.onSurface }}>{o.label}</Text>
              {o.caminho !== o.label && <Text style={{ fontSize: 12, color: C.muted }}>{o.caminho}</Text>}
            </Pressable>))}
          {q.trim().length >= 2 && !res.length && <Text style={{ color: C.muted }} testID="busca-sem-resultado">Nenhuma opção encontrada</Text>}
        </ScrollView>
      </View>
    </Modal>
  </>);
}
