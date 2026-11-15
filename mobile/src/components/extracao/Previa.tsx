import { Pressable, StyleSheet, Text, View } from "react-native";
import { maskPhone } from "@/src/format";
import { openWhatsApp } from "@/src/hooks";
import { C, F } from "@/src/theme";
import { Card, Empty } from "@/src/ui";

/** Pré-visualização: total de registros + tabela com rolagem lateral (até 50 linhas, como no web). */
export function Previa({ prev, base, marc, setMarc, onOpen }: { prev: any; base: string; marc: string[]; setMarc: (v: string[]) => void; onOpen: (r: any) => void }) {
  if (!prev) return null;
  if (prev.total === 0) return <Empty testID="ext-preview-vazio">Nenhum registro com estes filtros.</Empty>;
  const cols = prev.colunas.filter((c: any) => c.id !== "nome");
  return (
    <View style={{ gap: 8 }} testID="ext-preview-tabela">
      <Text style={st.total} testID="ext-total">{prev.total} {base === "leads" ? "leads" : "clientes"} encontrados</Text>
      {prev.linhas.map((r: any, i: number) => {
        const on = marc.includes(r._id);
        return (
          <Pressable key={r._id} onPress={() => onOpen(r)} onLongPress={() => setMarc(on ? marc.filter((x) => x !== r._id) : [...marc, r._id])} testID={`ext-linha-${i}`}>
            <Card style={on ? { borderColor: C.brandPrimary, borderWidth: 2 } : undefined}>
              <View style={{ flexDirection: "row", justifyContent: "space-between", gap: 8 }}>
                <Text style={st.total} numberOfLines={1}>{r.nome}</Text>
                <Pressable onPress={() => setMarc(on ? marc.filter((x) => x !== r._id) : [...marc, r._id])} testID={`ext-sel-${i}`}><Text style={{ color: C.brandPrimary, fontFamily: F.bodyBold }}>{on ? "☑" : "☐"}</Text></Pressable>
              </View>
              {cols.slice(0, 6).map((c: any) => r[c.id] ? <Text key={c.id} style={st.td2} numberOfLines={1}>{c.label}: {c.id === "telefone" ? maskPhone(r[c.id]) : String(r[c.id])}</Text> : null)}
              {!!r.telefone && <Pressable onPress={() => openWhatsApp(r.telefone, "")} testID={`ext-whats-${i}`}><Text style={{ color: "#1fa855", fontFamily: F.bodyBold, marginTop: 4 }}>WhatsApp</Text></Pressable>}
            </Card>
          </Pressable>
        );
      })}
    </View>
  );
}

const st = StyleSheet.create({
  total: { fontFamily: F.bodyBold, fontSize: 15, color: C.onSurface },
  tr: { flexDirection: "row", borderBottomWidth: StyleSheet.hairlineWidth, borderBottomColor: C.borderStrong },
  head: { backgroundColor: C.surfaceTertiary },
  td2: { fontFamily: F.body, fontSize: 12, color: C.onSurface },
  td: { width: 140, paddingHorizontal: 8, paddingVertical: 6, fontFamily: F.body, fontSize: 12, color: C.onSurface },
  th: { fontFamily: F.bodyBold },
});
