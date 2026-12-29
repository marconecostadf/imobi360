import { useEffect, useState } from "react";
import { StyleSheet, Text, TextInput, View } from "react-native";
import { brl } from "@/src/format";
import { C, F } from "@/src/theme";
import { Btn, DateInput, Select, Toggle, s } from "@/src/ui";
import { addMes, diasDe, erroData, hojeISO, manterDatas, noDia, seguirData } from "@/src/datasPlano";

/** Parcelas da parte da imobiliária editáveis (mesma regra do web ParcelasImob.jsx). */
export const isImob = (nome: string, regras: any) => {
  if (regras?.boletos_partes?.length) return regras.boletos_partes.includes(nome);
  const n = (nome || "").toLowerCase();
  return (n.includes("imobili") || n.includes("intermedia") || n.includes("luh")) && !n.includes("ideal");
};
/** Máximo de parcelas no parcelamento manual: Botânico (tem max_parc_*) vai de 1 a 6; demais até 12. */
export const maxParcelas = (regras: any, tipo: Tipo = "imob") => {
  if (regras?.max_parc_loteadora == null && regras?.max_parc_intermediacao == null) return 12;
  const m = Number(tipo === "imob" ? regras.max_parc_intermediacao : regras.max_parc_loteadora) || 6;
  return Math.max(1, Math.min(6, m));
};
const r2 = (x: number) => Math.round((x + Number.EPSILON) * 100) / 100;
const iso = (br: string) => (br && br.includes("/") ? br.split("/").reverse().join("-") : br);
type Parc = { valor: number | string; vencimento: string; editada: boolean; data_ajustada?: boolean; data_seguida?: boolean };

export const redistribuir = (total: number, lista: Parc[], desde = 0) => {
  const out = lista.map((x) => ({ ...x }));
  const fixos = out.reduce((t, x, i) => t + (i < desde || x.editada ? Number(x.valor) || 0 : 0), 0);
  const livres = out.map((_, i) => i).filter((i) => i >= desde && !out[i].editada);
  const resto = r2(total - fixos);
  livres.forEach((i, k) => { out[i].valor = k === livres.length - 1 ? r2(resto - r2(resto / livres.length) * (livres.length - 1)) : r2(resto / livres.length); });
  return out;
};

export type Tipo = "imob" | "lot";
/** "imob" = parte da imobiliária; "lot" = parte da loteadora/construtora parcelada (maior nº de parcelas, sem Ideal) — igual ao backend parte_loteadora. */
export const acharParte = (res: any, regras: any, tipo: Tipo = "imob") => {
  const partes: any[] = res?.entrada?.partes || [];
  if (tipo === "imob") return partes.find((x) => isImob(x.nome, regras));
  const c = partes.filter((x) => !isImob(x.nome, regras) && !(x.nome || "").toLowerCase().includes("ideal") && x.parcelas?.length);
  return c.reduce((a: any, x: any) => (!a || x.parcelas.length > a.parcelas.length ? x : a), null);
};
export const qtdMudou = (res: any, regras: any, prev: any[] | undefined, next: any[], tipo: any = "imob") => (prev?.length || acharParte(res, regras, tipo)?.parcelas?.length || 0) !== (next?.length || 0);

export const difImob = (res: any, value: Parc[] | null | undefined, regras: any, tipo: Tipo = "imob") => {
  const parte = acharParte(res, regras, tipo);
  if (!parte || !value?.length) return 0;
  return r2(value.reduce((t, x) => t + (Number(x.valor) || 0), 0) - parte.valor);
};

/** Valor com vírgula: edita como texto e confirma ao sair do campo (aí recalcula as seguintes). */
function Valor({ v, onCommit, disabled, testID }: { v: number | string; onCommit: (n: string) => void; disabled?: boolean; testID: string }) {
  const fmt = (x: any) => (x === "" || x == null ? "" : Number(x).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }));
  const [t, setT] = useState(fmt(v));
  useEffect(() => { setT(fmt(v)); }, [v]);
  const commit = () => { const n = t.replace(/\./g, "").replace(",", "."); if (n !== "" && Number(n) !== Number(v)) onCommit(n); else setT(fmt(v)); };
  return <TextInput value={t} onChangeText={setT} onBlur={commit} onSubmitEditing={commit} editable={!disabled} keyboardType="decimal-pad" style={st.valor} testID={testID} accessibilityLabel="Valor da parcela" />;
}

/** Unique, entrada toda no ato: a 1ª parcela da loteadora é o Ato Urba e não pode ficar menor que ele (mesma regra do backend _parcelas_edit). */
export const abaixoAtoUrba = (res: any, value: Parc[] | null | undefined, regras: any) => {
  const parte = acharParte(res, regras, "lot");
  return parte?.nome === "Ato Urba" && !!value?.length && (Number(value[0].valor) || 0) < parte.valor - 0.005;
};

/** Divide a parte em N parcelas iguais (a última absorve o centavo), mensais a partir do 1º vencimento atual. */
export const parcelar = (total: number, lista: Parc[], n: number): Parc[] => {
  const d0 = lista[0]?.vencimento || "";
  const out = Array.from({ length: n }, (_, k): Parc => ({ valor: 0, editada: false, vencimento: d0 ? addMes(d0, k) : "" }));
  return redistribuir(total, out);
};

export function ParcelasImob({ res, regras, value, onChange, readOnly, tipo = "imob", dia, pedeAutorizacao }: { res: any; regras: any; value?: Parc[] | null; onChange?: (v: Parc[]) => void; readOnly?: boolean; tipo?: Tipo; dia?: number; pedeAutorizacao?: boolean }) {
  const [errs, setErrs] = useState<Record<number, string>>({});
  useEffect(() => setErrs({}), [JSON.stringify(value || [])]); // eslint-disable-line
  const parte = acharParte(res, regras, tipo);
  const T = tipo === "imob" ? "parcela-imob" : "parcela-lot";
  const G = T.replace("parcela", "parcelas");
  const rot = tipo === "imob" ? "imobiliária" : "loteadora/construtora";
  if (!parte) return null;
  const base: Parc[] = value?.length ? value : parte.parcelas.map((x: any) => ({ valor: x.valor, vencimento: iso(x.vencimento), editada: false, ...(x.data_ajustada ? { data_ajustada: true } : {}), ...(x.data_seguida ? { data_seguida: true } : {}) }));
  // Unique: a data sugerida é a da Urba (vem do cálculo); a ajustada à mão fica como o usuário escolheu
  const lista: Parc[] = parte.datas_urba ? base.map((x, i) => (x.data_ajustada || x.data_seguida ? x : { ...x, vencimento: iso(parte.parcelas[i]?.vencimento) || x.vencimento })) : base;
  const soma = r2(lista.reduce((t, x) => t + (Number(x.valor) || 0), 0));
  const dif = r2(soma - parte.valor);
  const abaixoAto = tipo === "lot" && !readOnly && abaixoAtoUrba(res, lista, regras);
  const iguais = lista.every((x) => Math.abs(Number(x.valor) - Number(lista[0].valor)) < 0.005);
  const setValor = (i: number, v: string) => onChange?.(redistribuir(parte.valor, lista.map((x, k) => (k === i ? { ...x, valor: Number(v), editada: true } : x)), i + 1));
  const setData = (i: number, v: string) => {
    const e = erroData(v, i, pedeAutorizacao ? [] : diasDe(regras), hojeISO(), lista[i - 1]?.vencimento);
    setErrs({ ...errs, [i]: e });
    if (!e) onChange?.(seguirData(lista, i, v, diasDe(regras)));
  };
  const setQtd = (n: number) => {
    const novas = parcelar(parte.valor, lista, n);
    onChange?.(manterDatas(novas, lista, diasDe(regras)) || noDia(novas, dia, diasDe(regras), hojeISO()));
  };
  return (
    <View style={st.box} testID={G}>
      <Text style={s.bold}>{/^parcelas/i.test(parte.nome) ? parte.nome : `Parcelas da ${parte.nome}`} — {brl(parte.valor)}</Text>
      {iguais && lista.length > 1 && <Text style={[s.p, s.muted]} testID={`${G}-resumo`}>{lista.length} × {brl(lista[0].valor)}</Text>}
      {!readOnly && <Select label="Parcelar em" value={String(lista.length)} allowEmpty={false} options={Array.from({ length: maxParcelas(regras, tipo) }, (_, i) => ({ value: String(i + 1), label: String(i + 1) }))} onChange={(v) => setQtd(Number(v))} testID={`${G}-qtd`} />}
      {!readOnly && <Btn small variant="outline" label="Redistribuir igualmente" onPress={() => onChange?.(redistribuir(parte.valor, lista.map((x) => ({ ...x, editada: false }))))} testID={`${G}-redistribuir`} style={{ alignSelf: "flex-start" }} />}
      {lista.map((x, i) => (
        <View key={i} style={[st.row, x.editada && st.editada]} testID={`${T}-${i}`}>
          <Text style={st.n}>{i + 1}ª</Text>
          <Valor v={x.valor} disabled={readOnly} onCommit={(v) => setValor(i, v)} testID={`${T}-valor-${i}`} />
          {readOnly ? <Text style={s.p}>{(x.vencimento || "").split("-").reverse().join("/")}</Text> : <DateInput style={s.flex} value={x.vencimento} onChange={(v) => setData(i, v)} testID={`${T}-data-${i}`} />}
          {(x as any).data_ajustada && <Text style={{ color: "#B45309", fontSize: 11 }} testID={`${T}-ajustada-${i}`}>✎ ajustada</Text>}
          {!!errs[i] && <Text style={st.dif} testID={`${T}-data-erro-${i}`}>{errs[i]}</Text>}
        </View>
      ))}
      {(res?.erros_parcelas || []).filter((e: string) => e.startsWith(`Parcelas da ${rot}:`)).map((e: string) => <Text key={e} style={st.dif} testID={`${G}-erro`}>{e}</Text>)}
      {!readOnly && lista.length > 1 && <Text style={s.p} testID={`${G}-datas-dica`}>Ao mudar uma data, as parcelas seguintes vão para o mesmo dia nos meses seguintes. Cada data continua editável.</Text>}
      {abaixoAto && <Text style={st.dif} testID={`${G}-ato-urba-erro`}>O valor da entrada ({brl(Number(lista[0].valor) || 0)}) não pode ser menor que o Ato Urba ({brl(parte.valor)}). {pedeAutorizacao ? (Math.abs(dif) >= 0.01 ? "Para pedir a autorização do gerente, divida o que falta em mais parcelas." : "Só com a autorização do gerente.") : "Salvar e enviar ficam bloqueados."}</Text>}
      {parte.datas_urba && <Text style={s.p} testID={`${G}-datas-urba`}>As parcelas da imobiliária vencem nas mesmas datas das parcelas da Urba, a não ser que você mude a data.</Text>}
      {(!abaixoAto || pedeAutorizacao) && Math.abs(dif) >= 0.01 && <Text style={st.dif} testID={`${G}-diferenca`}>Diferença de {brl(Math.abs(dif))} {dif > 0 ? "a mais" : "a menos"}: a soma ({brl(soma)}) deve ser igual à parte da {rot}. Salvar e enviar ficam bloqueados.</Text>}
    </View>
  );
}

const st = StyleSheet.create({
  box: { borderWidth: 1, borderColor: C.border, borderRadius: 14, padding: 12, gap: 8, backgroundColor: C.surface },
  row: { flexDirection: "row", alignItems: "center", gap: 8, borderWidth: 1, borderColor: C.border, borderRadius: 10, padding: 6 },
  editada: { borderColor: "#FBBF24", backgroundColor: "#FFFBEB" },
  n: { width: 26, fontFamily: F.bodyBold, fontSize: 12, color: C.onSurface },
  valor: { width: 104, minHeight: 44, borderWidth: 1, borderColor: C.borderStrong, borderRadius: 8, paddingHorizontal: 8, fontFamily: F.body, fontSize: 14, color: C.onSurface, backgroundColor: "#fff" },
  dif: { fontFamily: F.bodyBold, fontSize: 13, color: C.error },
});

/** "Aplicar desconto de tabela" — só quando o lote tem desconto de tabela; ligado por padrão. */
export const DescTabela = ({ on, set }: { on: boolean; set: (v: boolean) => void }) => (
  <Toggle label="Aplicar desconto de tabela" value={on} onChange={set} testID="aplicar-desconto-tabela-switch" />
);
