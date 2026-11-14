import { StyleSheet, Text, View } from "react-native";
import { useAuth } from "@/src/auth";
import { F } from "@/src/theme";
import { HeaderActions } from "@/src/ui";
import { Logo } from "@/src/marca";

/** Faixa de boas-vindas da dashboard (mesmas cores do web BoasVindas.jsx): ocupa a largura, entra atrás da barra de status. */
export function BoasVindas({ top }: { top: number }) {
  const { user, meta } = useAuth();
  const nome = user?.role === "ADMIN" && !user?.name ? "Administrador" : String(user?.name || "").split(" ")[0];
  const perfil = meta?.role_label?.[user?.perfil || user?.role] || user?.role;
  const h = new Date().toLocaleDateString("pt-BR", { weekday: "long", day: "2-digit", month: "long" });
  return (
    <View style={[st.band, { paddingTop: Math.max(top, 20) + 8 }]} testID="boas-vindas-mobile">
      <View style={st.txt}>
        <Text style={st.nome} numberOfLines={1} testID="boas-vindas-nome">Olá, {nome}</Text>
        <Text style={st.perfil} testID="boas-vindas-perfil">{perfil}</Text>
        <Text style={st.data} testID="boas-vindas-data">{h.charAt(0).toUpperCase() + h.slice(1)}</Text>
      </View>
      <View style={st.dir}>
        <Logo escuro size={40} width={104} testID="boas-vindas-logo" />
        <View style={st.acts}><HeaderActions /></View>
      </View>
    </View>
  );
}

const st = StyleSheet.create({
  band: { backgroundColor: "#0D3B2A", paddingHorizontal: 20, paddingBottom: 20, flexDirection: "row", alignItems: "center", gap: 12 },
  txt: { flex: 1, gap: 2 },
  nome: { fontFamily: F.display, fontSize: 26, color: "#fff" },
  perfil: { fontFamily: F.body, fontSize: 14, color: "rgba(209,250,229,0.85)" },
  data: { fontFamily: F.body, fontSize: 12, color: "#FCD34D", marginTop: 4 },
  dir: { alignItems: "flex-end", gap: 8 },
  acts: { backgroundColor: "rgba(255,255,255,0.92)", borderRadius: 999 },
});
