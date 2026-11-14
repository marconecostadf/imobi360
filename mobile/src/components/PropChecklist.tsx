import { StyleSheet, Text, View } from "react-native";
import { CheckCircle2, Circle } from "lucide-react-native";
import { C, F } from "@/src/theme";
import { Card, P } from "@/src/ui";

const low = (x: string) => (x.length > 1 && x[1] === x[1].toLowerCase() ? x.charAt(0).toLowerCase() + x.slice(1) : x);

/** Checklist de documentos da proposta: só lembrete (Anexado/Pendente), nunca bloqueia salvar ou enviar. */
export function PropChecklist({ itens }: { itens: any[] }) {
  if (!itens?.length) return null;
  return (
    <Card testID="prop-checklist">
      <Text style={st.h}>Documentos do cliente — lembrete</Text>
      <P muted>O envio é opcional agora: a falta de documentos não impede salvar nem enviar a proposta. Anexe depois na ficha do cliente.</P>
      {itens.map((i) => {
        const pend = i.status === "Pendente";
        return (
          <View key={i.id || i.descricao} style={st.row} testID={`prop-checklist-${i.id}`}>
            {pend ? <Circle size={16} color={C.accent} /> : <CheckCircle2 size={16} color={C.success} />}
            <Text style={st.txt}>{pend ? `Lembrete: solicitar ${low(i.descricao)}` : i.descricao}<Text style={st.st}> · {i.status}</Text></Text>
          </View>
        );
      })}
    </Card>
  );
}

/** Na aprovação: documentos pendentes da proposta, apenas como informação. */
export function DocsPendentes({ docs }: { docs?: string[] }) {
  if (!docs?.length) return null;
  return (
    <View style={st.box} testID="prop-docs-pendentes">
      <Text style={st.bold}>Documentos pendentes (apenas informação)</Text>
      {docs.map((d) => <Text key={d} style={st.txt}>• {d}</Text>)}
    </View>
  );
}

const st = StyleSheet.create({
  h: { fontFamily: F.displaySemi, fontSize: 16, color: C.onSurface },
  row: { flexDirection: "row", gap: 8, alignItems: "flex-start" },
  txt: { flex: 1, fontFamily: F.body, fontSize: 13, color: C.onSurface, lineHeight: 19 },
  st: { fontFamily: F.bodyBold, fontSize: 12, color: C.muted },
  bold: { fontFamily: F.bodyBold, fontSize: 13, color: C.onSurface },
  box: { gap: 4, borderWidth: 1, borderColor: "#FDE68A", backgroundColor: "#FFFBEB", borderRadius: 12, padding: 12 },
});
