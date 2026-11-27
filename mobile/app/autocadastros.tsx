import { useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import { api } from "@/src/api";
import { useLoad } from "@/src/hooks";
import { fmtDateTime, maskPhone } from "@/src/format";
import { C, F } from "@/src/theme";
import { Chip, Chips, Empty, Loading, Screen, s } from "@/src/ui";
import { AUTO_ST, EnviarLinkAutocadastro, stLink } from "@/src/components/AutoLinkBtn";


export default function Autocadastros() {
  const router = useRouter();
  const [f, setF] = useState("recebido");
  const [items, load] = useLoad(() => api.get("/autocadastros", { status: f && f !== "expirado" ? f : undefined }), [f]);
  const shown = (items || []).filter((a: any) => f !== "expirado" || a.status === "expirado");
  return (
    <Screen back title="Autocadastros" sub="Cadastros preenchidos pelos clientes pelo link — confira, corrija e valide." onRefresh={load} testID="autocadastros-page">
      <EnviarLinkAutocadastro onDone={load} />
      <Chips>{[["", "Todos"], ...Object.entries(AUTO_ST)].map(([k, l]) => <Chip key={k || "todos"} label={l} active={f === k} onPress={() => setF(k)} testID={`auto-filtro-${k || "todos"}`} />)}</Chips>
      {!items ? <Loading /> : !shown.length ? <Empty testID="auto-vazio">Nenhum cadastro neste status.</Empty> : shown.map((a: any) => (
        <Pressable key={a.id} onPress={() => router.push(`/autocadastro/${a.id}`)} style={({ pressed }) => [st.card, pressed && { opacity: 0.85 }]} testID={`auto-card-${a.id}`}>
          <View style={s.between}><Text style={st.nome} numberOfLines={1}>{a.dados?.nome || a.prefill?.nome || "—"}</Text><Text style={[st.st, a.status === "recebido" && { color: C.warning }]} testID={`auto-status-${a.id}`}>{stLink(a)}</Text></View>
          <Text style={st.small}>{maskPhone(a.prefill?.whatsapp || "")} · enviado por {a.corretor_nome}{a.canal === "copiar" ? " (link copiado)" : a.canal ? " (WhatsApp)" : ""} · {fmtDateTime(a.created_at)}{a.aberto_em ? ` · aberto ${fmtDateTime(a.aberto_em)}` : ""}{a.recebido_em ? ` · preenchido ${fmtDateTime(a.recebido_em)}` : ""}</Text>
        </Pressable>
      ))}
    </Screen>
  );
}

const st = StyleSheet.create({
  card: { gap: 4, backgroundColor: C.surfaceSecondary, borderWidth: 1, borderColor: C.border, borderRadius: 16, padding: 14 },
  nome: { flex: 1, fontFamily: F.bodyBold, fontSize: 15, color: C.brandPrimary },
  st: { fontFamily: F.bodyBold, fontSize: 11, color: C.muted },
  small: { fontFamily: F.body, fontSize: 12, color: C.muted },
});
