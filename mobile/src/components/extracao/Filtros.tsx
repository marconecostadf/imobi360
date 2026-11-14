import { StyleSheet, Text, View } from "react-native";
import { C, F } from "@/src/theme";
import { Card, DateInput, Input, Select, Toggle, s } from "@/src/ui";
import { LimparFiltros } from "@/src/components/LimparFiltros";
import { FILTROS } from "./consts";

/** Filtros da extração em duas colunas; opções vindas de listas (corretores, loteamentos, CRM). */
export function Filtros({ base, f, setF, opts, masc, setMasc, obrig }: { base: string; f: any; setF: (f: any) => void; opts: Record<string, [string, string][]>; masc: boolean; setMasc: (v: boolean) => void; obrig: boolean }) {
  const set = (k: string) => (v: string) => setF({ ...f, [k]: v });
  return (
    <Card testID="extracao-filtros">
      <Text style={st.sec}>Filtros</Text>
      <View style={st.grid}>
        {FILTROS[base].map(([k, l, o]) => (
          <View key={k} style={[st.cell, o === "date" && st.full]}>
            {o === "date" ? <DateInput label={l} value={f[k] || ""} onChange={set(k)} testID={`ext-filtro-${k}`} />
              : o ? <Select label={l} value={f[k] || ""} placeholder="Todos" onChange={set(k)} options={(Array.isArray(o) ? o : opts[o] || []).map(([value, label]) => ({ value, label }))} testID={`ext-filtro-${k}`} />
                : <Input label={l} value={f[k] || ""} onChange={set(k)} testID={`ext-filtro-${k}`} />}
          </View>
        ))}
      </View>
      <LimparFiltros testID="ext-limpar-filtros" ativo={Object.values(f).some(Boolean)} onPress={() => setF({})} />
      <Toggle label={`Mascarar CPF/documentos${obrig ? " (obrigatório para o seu perfil)" : ""}`} value={obrig || masc} disabled={obrig} onChange={setMasc} testID="ext-mascarar" />
      {!obrig && !masc && <Text style={[s.p, { color: C.warning }]} testID="ext-mascarar-aviso">CPF e documentos sairão completos na extração.</Text>}
    </Card>
  );
}

const st = StyleSheet.create({
  sec: { fontFamily: F.bodyBold, fontSize: 12, letterSpacing: 1, color: C.muted, textTransform: "uppercase" },
  grid: { flexDirection: "row", flexWrap: "wrap", marginHorizontal: -4 },
  cell: { width: "50%", paddingHorizontal: 4 },
  full: { width: "100%" },
});
