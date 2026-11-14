import { useState } from "react";
import { StyleSheet, Text, View } from "react-native";
import { Save, Trash2 } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { C, F } from "@/src/theme";
import { toast } from "@/src/toast";
import { Btn, Card, Input, Select, confirm } from "@/src/ui";

/** Modelos de extração salvos (filtros + colunas) do próprio usuário. */
export function Modelos({ base, modelos, reload, f, sel, aplicar }: { base: string; modelos: any[]; reload: () => void; f: any; sel: string[]; aplicar: (m: any) => void }) {
  const [nome, setNome] = useState("");
  const [atual, setAtual] = useState("");
  const salvar = async () => {
    try { await api.post(`/extracao/${base}/modelos`, { nome, filtros: f, colunas: sel }); toast.success("Modelo salvo"); setNome(""); reload(); } catch (e) { toast.error(errMsg(e)); }
  };
  const excluir = async () => {
    const m = modelos.find((x) => x.id === atual);
    if (!m || !(await confirm("Excluir modelo", `Excluir o modelo "${m.nome}"?`))) return;
    try { await api.del(`/extracao/modelos/${m.id}`); setAtual(""); toast.success("Modelo excluído"); reload(); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Card testID="ext-modelos">
      <Text style={st.sec}>Modelos salvos</Text>
      <Select label="Carregar modelo" value={atual} placeholder={modelos.length ? "Escolha um modelo" : "Nenhum modelo salvo"} testID="ext-modelo-carregar"
        options={modelos.map((m) => ({ value: m.id, label: m.nome }))} onChange={(v) => { setAtual(v); const m = modelos.find((x) => x.id === v); if (m) aplicar(m); }} />
      {!!atual && <Btn small variant="outline" label="Excluir este modelo" icon={<Trash2 size={14} color={C.error} />} onPress={excluir} testID="ext-modelo-excluir" style={{ alignSelf: "flex-start" }} />}
      <View style={st.row}>
        <Input style={{ flex: 1 }} label="Nome do modelo" value={nome} onChange={setNome} testID="ext-modelo-nome" />
        <View style={{ paddingTop: 22 }}><Btn variant="outline" label="Salvar" icon={<Save size={16} color={C.onSurface} />} onPress={salvar} disabled={!nome.trim()} testID="ext-modelo-salvar" /></View>
      </View>
    </Card>
  );
}

const st = StyleSheet.create({
  sec: { fontFamily: F.bodyBold, fontSize: 12, letterSpacing: 1, color: C.muted, textTransform: "uppercase" },
  row: { flexDirection: "row", gap: 8, alignItems: "flex-start" },
});
