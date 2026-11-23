import { useEffect, useState } from "react";
import { Pressable, Text, View } from "react-native";
import * as DocumentPicker from "expo-document-picker";
import { FileSpreadsheet } from "lucide-react-native";
import { api, errMsg, uploadMany, openFile } from "@/src/api";
import { useAuth } from "@/src/auth";
import { C, F } from "@/src/theme";
import { Btn, Chip, Input, P, Select, Sheet, confirm, s } from "@/src/ui";
import { toast } from "@/src/toast";

export const TERMO: any = {
  nao_avaliado: { rot: "Não avaliado", ic: "○", bg: "#F5F5F4", fg: "#57534E" },
  frio: { rot: "Frio", ic: "❄", bg: "#E0F2FE", fg: "#075985" },
  morno: { rot: "Morno", ic: "☀", bg: "#FEF3C7", fg: "#92400E" },
  quente: { rot: "Quente", ic: "🔥", bg: "#FEE2E2", fg: "#B91C1C" },
};
export const termoDe = (ld: any) => ld?.termometro?.valor || "nao_avaliado";
const vencido = (ld: any, dias = 3) => !ld?.encerrado && new Date(ld?.termometro?.em || ld?.created_at || 0).getTime() < Date.now() - dias * 864e5;

/** Selo do termômetro: toque para trocar (não muda a cor do card). */
export function TermoSelo({ ld, onChange, testID }: { ld: any; onChange?: () => void; testID: string }) {
  const [abrir, setAbrir] = useState(false);
  const [obs, setObs] = useState("");
  const v = termoDe(ld), T = TERMO[v];
  const set = async (nv: string) => {
    try { await api.put(`/leads/${ld.id}/termometro`, { valor: nv, obs }); toast.success(`Termômetro: ${TERMO[nv].rot}`); setAbrir(false); setObs(""); onChange?.(); } catch (e) { toast.error(errMsg(e)); }
  };
  return (<>
    <View style={[s.row, { flexWrap: "wrap", gap: 4 }]}>
      <Pressable onPress={() => setAbrir(true)} style={{ backgroundColor: T.bg, borderRadius: 99, paddingHorizontal: 8, paddingVertical: 2 }} testID={testID}>
        <Text style={{ color: T.fg, fontFamily: F.bodyBold, fontSize: 11 }}>{T.ic} {T.rot}</Text></Pressable>
      {vencido(ld) && <Text style={{ backgroundColor: "#292524", color: "#fff", fontSize: 10, paddingHorizontal: 4, borderRadius: 4 }} testID={`${testID}-atualizar`}>Atualizar termômetro</Text>}
    </View>
    <Sheet visible={abrir} onClose={() => setAbrir(false)} title={`Termômetro · ${ld.nome}`} testID={`${testID}-menu`}>
      {["frio", "morno", "quente", "nao_avaliado"].map((k) => <Btn key={k} variant={k === v ? "primary" : "outline"} label={`${TERMO[k].ic} ${TERMO[k].rot}`} onPress={() => set(k)} testID={`${testID}-op-${k}`} />)}
      <Input label="Observação (opcional)" value={obs} onChange={setObs} testID={`${testID}-obs`} />
    </Sheet>
  </>);
}

export function TermoFiltro({ valor, onChange }: { valor: string; onChange: (v: string) => void }) {
  return (
    <View style={[s.row, { flexWrap: "wrap" }]} testID="crm-filtro-termo">
      {["", ...Object.keys(TERMO)].map((k) => <Chip key={k || "todos"} label={k ? `${TERMO[k].ic} ${TERMO[k].rot}` : "Termômetro: todos"} active={valor === k} onPress={() => onChange(k)} testID={`crm-filtro-termo-${k || "todos"}`} />)}
    </View>
  );
}

export { ImportarPlanilha } from "@/src/components/ImportarPlanilha";

export function ImportacaoCfg() {
  const [c, setC] = useState<any>(null);
  useEffect(() => { api.get("/importacao/config").then(setC).catch(() => {}); }, []);
  if (!c) return null;
  return (
    <View style={{ gap: 8 }} testID="importacao-cfg">
      <Input label="Máximo de linhas por importação" keyboardType="number-pad" value={String(c.max_linhas)} onChange={(v) => setC({ ...c, max_linhas: v })} testID="imp-cfg-max" />
      <Input label="Follow-ups de importados por dia útil" keyboardType="number-pad" value={String(c.fu_por_dia)} onChange={(v) => setC({ ...c, fu_por_dia: v })} testID="imp-cfg-fu" />
      <Input label="Lembrete do termômetro após (dias)" keyboardType="number-pad" value={String(c.termometro_dias)} onChange={(v) => setC({ ...c, termometro_dias: v })} testID="imp-cfg-termo" />
      <Input label="DDD padrão da imobiliária (telefones sem DDD)" keyboardType="number-pad" value={String(c.ddd_padrao || "")} onChange={(v) => setC({ ...c, ddd_padrao: v })} testID="imp-cfg-ddd" />
      <Btn label="Salvar" onPress={() => api.put("/importacao/config", c).then(() => toast.success("Parâmetros salvos")).catch((e) => toast.error(errMsg(e)))} testID="imp-cfg-salvar" />
    </View>
  );
}
