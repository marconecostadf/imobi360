import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import { Plus, Search } from "lucide-react-native";
import { api } from "@/src/api";
import { useAuth } from "@/src/auth";
import { maskDoc, maskPhone } from "@/src/format";
import { C, F } from "@/src/theme";
import { Btn, Chip, Chips, Empty, Input, Loading, Screen, s } from "@/src/ui";
import { LimparFiltros } from "@/src/components/LimparFiltros";

const FILTROS: [string, string][] = [["", "Todos"], ["cliente", "Clientes"], ["proprietario", "Proprietários"], ["ambos", "Ambos"]];
// Etiquetas coloridas por papel (cliente azul, proprietário âmbar).
export function PapelTag({ t }: { t: string }) {
  const cli = t === "cliente";
  return <Text style={[st.tag, cli ? st.tagCli : st.tagProp]} testID={`tag-${t}`}>{cli ? "Cliente" : "Proprietário"}</Text>;
}

export default function Pessoas() {
  const sp = useLocalSearchParams<{ tipo?: string }>();
  const { can } = useAuth();
  const router = useRouter();
  const [items, setItems] = useState<any[] | null>(null);
  const [q, setQ] = useState("");
  const [tipo, setTipo] = useState(sp.tipo || "");
  const load = () => api.get("/people", { tipo: tipo || undefined, q: q || undefined }).then(setItems).catch(() => setItems([]));
  useEffect(() => { const t = setTimeout(load, 250); return () => clearTimeout(t); }, [q, tipo]); // eslint-disable-line
  return (
    <Screen back title="Clientes e Proprietários" sub="Base única de pessoas — um CPF/CNPJ nunca se repete." onRefresh={load} testID="pessoas-page">
      <Chips>{FILTROS.map(([v, l]) => <Chip key={v || "todos"} label={l} active={tipo === v} onPress={() => setTipo(v)} testID={`pessoas-filtro-${v || "todos"}`} />)}</Chips>
      <View style={s.row}>
        <View style={s.flex}><Input value={q} onChange={setQ} placeholder="Buscar por nome, CPF ou telefone" testID="pessoas-search" /></View>
        <Search size={20} color={C.muted} />
      </View>
      <LimparFiltros testID="pessoas-limpar-filtros" ativo={!!(q || tipo)} onPress={() => { setQ(""); setTipo(""); if (sp.tipo) router.setParams({ tipo: "" }); }} />
      {can("pessoas.editar") && <Btn label="Novo cadastro" icon={<Plus size={18} color={C.onBrandPrimary} />} onPress={() => router.push(`/pessoa/novo?tipo=${tipo === "proprietario" ? "proprietario" : "cliente"}`)} testID="pessoa-new-btn" />}
      {!items ? <Loading /> : items.length === 0 ? <Empty>Nenhum cadastro encontrado.</Empty> : items.map((p) => (
        <Pressable key={p.id} onPress={() => router.push(`/pessoa/${p.id}?tipo=${p.tipos?.includes("cliente") ? "cliente" : "proprietario"}`)} testID={`pessoa-link-${p.doc_numero}`} style={({ pressed }) => [st.card, pressed && { opacity: 0.8 }]}>
          <View style={st.top}><Text style={st.name} numberOfLines={1}>{p.nome}</Text><Text style={st.funil}>{p.funil || "Novo"}</Text></View>
          <Text style={st.small}>{maskDoc(p.doc_numero)} · {maskPhone(p.whatsapp) || "-"} · {p.endereco?.cidade || "-"}</Text>
          <View style={[st.top, { justifyContent: "flex-start" }]}>{(p.tipos || []).map((t: string) => <PapelTag key={t} t={t} />)}<Text style={st.small}>{p.documentos?.length || 0} doc(s)</Text></View>
        </Pressable>
      ))}
    </Screen>
  );
}

const st = StyleSheet.create({
  tag: { fontFamily: F.bodyBold, fontSize: 11, borderRadius: 999, paddingHorizontal: 8, paddingVertical: 2, overflow: "hidden", borderWidth: 1 },
  tagCli: { color: "#1D4ED8", backgroundColor: "#DBEAFE", borderColor: "#BFDBFE" },
  tagProp: { color: "#B45309", backgroundColor: "#FEF3C7", borderColor: "#FDE68A" },
  card: { backgroundColor: C.surfaceSecondary, borderRadius: 16, borderWidth: 1, borderColor: C.border, padding: 14, gap: 3 },
  top: { flexDirection: "row", justifyContent: "space-between", gap: 8, alignItems: "center" },
  name: { flex: 1, fontFamily: F.bodyBold, fontSize: 15, color: C.onSurface },
  funil: { fontFamily: F.bodyBold, fontSize: 11, color: C.onBrandTertiary, backgroundColor: C.brandTertiary, borderRadius: 999, paddingHorizontal: 8, paddingVertical: 3, overflow: "hidden" },
  small: { fontFamily: F.body, fontSize: 12, color: C.muted },
});
