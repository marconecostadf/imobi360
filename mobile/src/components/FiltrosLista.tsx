import { Text, View } from "react-native";
import { DateInput, Select } from "@/src/ui";
import { LimparFiltros } from "@/src/components/LimparFiltros";

export type Filtro = { sit: string; de: string; ate: string };
export const VAZIO: Filtro = { sit: "", de: "", ate: "" };

const dia = (iso?: string) => {
  if (!iso) return "";
  const d = new Date(iso);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};

export const filtrar = (items: any[], f: Filtro, sitDe: (x: any) => string, dataDe: (x: any) => string) => items.filter((x) => {
  const d = dia(dataDe(x));
  return (!f.sit || sitDe(x) === f.sit) && (!f.de || d >= f.de) && (!f.ate || d <= f.ate);
});

type P = { f: Filtro; setF: (f: Filtro) => void; opcoes?: { value: string; label: string }[]; prefix: string; semSituacao?: boolean; ativo?: boolean; onLimpar?: () => void };
export function FiltrosLista({ f, setF, opcoes = [], prefix, semSituacao, ativo, onLimpar }: P) {
  return (
    <View style={{ gap: 6 }} testID={`${prefix}-filtros`}>
      {!semSituacao && <Select label="Situação" value={f.sit} onChange={(v) => setF({ ...f, sit: v })} options={opcoes} placeholder="Todas" testID={`${prefix}-filtro-situacao`} />}
      <View style={{ flexDirection: "row", gap: 8 }}>
        <DateInput style={{ flex: 1 }} label="De" value={f.de} onChange={(v) => setF({ ...f, de: v })} max={f.ate || undefined} testID={`${prefix}-filtro-de`} />
        <DateInput style={{ flex: 1 }} label="Até" value={f.ate} onChange={(v) => setF({ ...f, ate: v })} min={f.de || undefined} testID={`${prefix}-filtro-ate`} />
      </View>
      {!!f.de && !!f.ate && f.ate < f.de && <Text style={{ color: "#B91C1C", fontSize: 12 }} testID={`${prefix}-filtro-periodo-erro`}>{'A data "Até" é anterior à data "De".'}</Text>}
      <LimparFiltros testID={`${prefix}-limpar-filtros`} ativo={ativo ?? Object.values(f).some(Boolean)} onPress={onLimpar || (() => setF(VAZIO))} />
    </View>
  );
}
