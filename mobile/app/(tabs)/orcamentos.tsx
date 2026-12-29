import { Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import { Plus } from "lucide-react-native";
import { api } from "@/src/api";
import { useLoad } from "@/src/hooks";
import { brl, fmtDate } from "@/src/format";
import { C, F } from "@/src/theme";
import { Btn, Empty, Loading, Screen, s } from "@/src/ui";
import { EnvioBadge, LinksPainel } from "@/src/components/EnvioOrcamento";
import { useState } from "react";
import { FiltrosLista, VAZIO, filtrar } from "@/src/components/FiltrosLista";

const STATUS: Record<string, string> = { valido: "Válido", aguardando_desconto: "Aguardando autorização do gerente", desconto_recusado: "Recusado pelo gerente" };

export default function Orcamentos() {
  const router = useRouter();
  const [all, load] = useLoad(() => api.get("/orcamentos"), []);
  const [f, setF] = useState(VAZIO);
  const items = all && filtrar(all, f, (o) => (o.vencido ? "vencido" : o.status), (o) => o.created_at);
  return (
    <Screen title="Simulações" onRefresh={load} testID="orcamentos-page">
      <Btn label="Nova simulação" icon={<Plus size={18} color={C.onBrandPrimary} />} onPress={() => router.push("/orcamento/novo")} testID="orcamento-new-btn" />
      <LinksPainel />
      <FiltrosLista f={f} setF={setF} prefix="orcamentos" opcoes={[...Object.entries(STATUS).map(([value, label]) => ({ value, label })), { value: "vencido", label: "Vencido" }]} />
      {!items ? <Loading /> : items.length === 0 ? <Empty>{all.length ? "Nenhuma simulação com estes filtros." : "Nenhuma simulação ainda."}</Empty> : items.map((o: any) => (
        <Pressable key={o.id} onPress={() => router.push(`/orcamento/${o.id}`)} testID={`orc-link-${o.numero}`} style={({ pressed }) => [st.card, pressed && st.pressed]}>
          <View style={st.top}><Text style={st.num}>#{o.numero}</Text><Text style={st.val}>{brl(o.cenarios[0]?.resultado?.entrada?.total)}<Text style={st.small}> entrada</Text></Text></View>
          <Text style={st.cli}>{o.cliente_nome || "Sem cliente"}</Text>
          <Text style={st.small}>{o.loteamento_nome} · {o.simulacao ? "Simulação por valor" : `${o.quadra}/${o.lote}`} · {o.corretor_name}</Text>
          {o.cenarios.length > 1 && <Text style={st.small} testID={`orc-cenarios-${o.numero}`}>{o.cenarios.length} cenários: {o.cenarios.map((c: any) => c.nome).join(" · ")}</Text>}
          <View style={[s.row, { flexWrap: "wrap" }]}>
            <Text style={[st.small, o.vencido && { color: C.error }]}>Validade {fmtDate(o.validade)}{o.vencido ? " · vencido" : ""}</Text>
            <Text style={[st.small, { color: o.status === "valido" ? C.success : C.warning }]}>· {STATUS[o.status]}</Text>
            {o.tabela_mudou && <Text style={[st.small, { color: C.warning }]}>· tabela mudou</Text>}
          </View>
          <EnvioBadge e={o.envio} testID={`orc-envio-${o.numero}`} />
        </Pressable>
      ))}
    </Screen>
  );
}

const st = StyleSheet.create({
  card: { backgroundColor: C.surfaceSecondary, borderRadius: 18, borderWidth: 1, borderColor: C.border, padding: 14, gap: 3 },
  pressed: { opacity: 0.8 },
  top: { flexDirection: "row", justifyContent: "space-between", alignItems: "baseline" },
  num: { fontFamily: F.display, fontSize: 18, color: C.brandPrimary },
  val: { fontFamily: F.bodyBold, fontSize: 15, color: C.onSurface },
  cli: { fontFamily: F.bodyMed, fontSize: 15, color: C.onSurface },
  small: { fontFamily: F.body, fontSize: 12, color: C.muted },
});
