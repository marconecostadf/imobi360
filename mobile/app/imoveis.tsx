import { useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import { Image } from "expo-image";
import { Plus } from "lucide-react-native";
import { api, fileUrl } from "@/src/api";
import { useAuth } from "@/src/auth";
import { useLoad } from "@/src/hooks";
import { brl } from "@/src/format";
import { C, F } from "@/src/theme";
import { Btn, Chip, Chips, Empty, Loading, Screen, StatusPill } from "@/src/ui";
import { LimparFiltros } from "@/src/components/LimparFiltros";

export const IMV_ST: Record<string, string> = { disponivel: "Disponível", reservado: "Reservado", vendido: "Vendido", suspenso: "Suspenso" };

export default function Imoveis() {
  const { can } = useAuth();
  const router = useRouter();
  const [stt, setSt] = useState("");
  const [items, load] = useLoad(() => api.get("/imoveis", { status: stt || undefined }), [stt]);
  return (
    <Screen back title="Imóveis de terceiros" sub="Carteira captada pela equipe — todos os corretores podem vender." onRefresh={load} testID="imoveis-page">
      {can("imoveis.editar") && <Btn label="Captar imóvel" icon={<Plus size={18} color={C.onBrandPrimary} />} onPress={() => router.push("/imovel/novo")} testID="imovel-new-btn" />}
      <Chips>{[["", "Todos"], ...Object.entries(IMV_ST)].map(([k, l]) => <Chip key={k} label={l} status={k || undefined} active={stt === k} onPress={() => setSt(k)} testID={`imoveis-filter-${k || "todos"}`} />)}</Chips>
      <LimparFiltros testID="imoveis-limpar-filtros" ativo={!!stt} onPress={() => setSt("")} />
      {!items ? <Loading /> : items.length === 0 ? <Empty>Nenhum imóvel na carteira.</Empty> : items.map((i: any) => (
        <Pressable key={i.id} onPress={() => router.push(`/imovel/${i.id}`)} testID={`imovel-card-${i.id}`} style={({ pressed }) => [st.card, pressed && { opacity: 0.85 }]}>
          <View style={st.img}>
            {i.foto_principal_id && <Image source={{ uri: fileUrl(i.foto_principal_id) }} style={StyleSheet.absoluteFill} contentFit="cover" />}
            <View style={st.badges}><StatusPill status={i.status} label={IMV_ST[i.status]} />{i.publicacao !== "aprovado" && <Text style={st.pub}>{i.publicacao === "pendente" ? "aguardando gerente" : "recusado"}</Text>}</View>
          </View>
          <View style={st.body}>
            <Text style={st.tipo}>{i.tipo}</Text>
            <Text style={st.title}>{i.titulo}</Text>
            <Text style={st.small}>{i.endereco?.bairro} {i.endereco?.cidade ? `· ${i.endereco.cidade}/${i.endereco.uf}` : ""}</Text>
            <Text style={st.val}>{brl(i.valor_negocio)}{i.situacao?.tipo === "agio" && <Text style={st.small}> (ágio + saldo)</Text>}</Text>
            <Text style={st.small}>Captador: {i.captador_name} · comissão {brl(i.comissao_calc?.total)}</Text>
          </View>
        </Pressable>
      ))}
    </Screen>
  );
}

const st = StyleSheet.create({
  card: { backgroundColor: C.surfaceSecondary, borderRadius: 20, borderWidth: 1, borderColor: C.border, overflow: "hidden" },
  img: { height: 150, backgroundColor: C.brand },
  badges: { position: "absolute", top: 10, left: 10, right: 10, flexDirection: "row", justifyContent: "space-between" },
  pub: { backgroundColor: C.accent, color: "#FFFFFF", fontFamily: F.bodyBold, fontSize: 10, borderRadius: 999, paddingHorizontal: 8, paddingVertical: 3, overflow: "hidden" },
  body: { padding: 14, gap: 3 },
  tipo: { fontFamily: F.bodyBold, fontSize: 11, color: C.muted, textTransform: "uppercase" },
  title: { fontFamily: F.displaySemi, fontSize: 18, color: C.onSurface },
  small: { fontFamily: F.body, fontSize: 12, color: C.muted },
  val: { fontFamily: F.bodyBold, fontSize: 16, color: C.onSurface, marginTop: 4 },
});
