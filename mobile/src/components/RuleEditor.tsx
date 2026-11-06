import { useState } from "react";
import { Pressable, Text, View } from "react-native";
import { Plus, X } from "lucide-react-native";
import { C } from "@/src/theme";
import { Btn, Input, Label, Toggle, s } from "@/src/ui";

const LABELS: Record<string, string> = {
  prazo_reserva_h: "Prazo da reserva simples (horas)", limite_reservas: "Limite de reservas por corretor (0 = geral)", limite_desconto_corretor_pct: "Limite de desconto do corretor (%)",
  validade_orcamento_dias: "Validade do orçamento (dias)", prazo_resposta_extra_h: "Prazo de resposta da reserva extra (h)", aviso_vencimento_h: "Avisar vencimento com antecedência (h)",
  loteadora_sigla: "Sigla da loteadora", desconto_campanha_nome: "Campanha (nome)", desconto_campanha_valor: "Desconto da campanha (R$)", desconto_campanha_validade: "Validade da campanha (aaaa-mm-dd)",
  entrada_min_pct: "Entrada mínima (%)", entrada_padrao_pct: "Entrada padrão da tabela (%)", atalhos_entrada: "Atalhos de entrada (%)", taxa_mensal_pct: "Taxa mensal (%)", planos: "Planos (parcelas)",
  anual_qtd: "Qtd. anuais", anual_mensal_qtd: "Qtd. mensais (plano anual)", anual_pct: "Anual (% do valor promocional)", intermediacao_pct: "Intermediação (% do valor)", div_corretor_pct: "Corretor (% do valor)",
  div_imobiliaria_pct: "Imobiliária (% do valor)", div_gerente_pct: "Gerente (% do valor)", max_parc_loteadora: "Máx. parcelas entrada loteadora", max_parc_intermediacao: "Máx. parcelas intermediação",
  indice: "Índice de correção", periodicidade_correcao: "Periodicidade da correção", projecao_indice_pct: "Projeção do índice (% a.a.)", gestora_nome: "Empresa de gestão", desconto_prevenda_pct: "Desconto de pré-venda (%)",
  desconto_campanha_pct: "Desconto de campanha (%)", entrada_pct: "Entrada (%)", div_ideal_pct: "Parte da gestora na intermediação (%)", luh_corretor_pct: "Corretor na parte da LUH (%)",
  planos_sem_juros: "Planos sem juros (parcelas)", planos_price: "Planos Price (parcelas)", baloes_qtd: "Qtd. balões anuais", baloes_mensais_qtd: "Qtd. mensais (plano balões)", baloes_pct_saldo: "Saldo pago em balões (%)",
  ato_min_pct: "Ato mínimo Urba (%)", comissao_pct: "Comissão imobiliária (%)", faixas_desconto: "Faixas de desconto por entrada", taxas_prazo: "Taxas por prazo", taxa_plano_facil_pct: "Taxa Plano Fácil (%)",
  plano_facil_ativo: "Plano Fácil ativo", pf_qtd: "Plano Fácil — qtd. parcelas", pf_valor: "Plano Fácil — valor (R$)", prazo_max: "Prazo máximo (meses)", prazos_exibir: "Prazos exibidos",
  acrescimo_entrada_parcelada_pct: "Acréscimo entrada parcelada (% tabela)", max_faixas_entrada: "Máx. faixas de parcelas de entrada", inter_taxa_pct: "Taxa intermediárias (% a.m.)",
  modelos: "Modelos de casa", dias_vencimento: "Dias de vencimento permitidos (vazio = livre, 01 a 31)", condicoes: "Condições (sinal, entrada e entrada mínima em %)", lote_base_m2: "Lote base (m²)", valor_m2_adicional: "Valor por m² adicional (R$)", gestao_pct: "Gestão de vendas (% do sinal)",
  sinal_parcelas_max: "Sinal em até (x)", entrada_chaves_pct: "Chaves/intermediária (% do valor)", parc_entrada_qtd: "Parcelas da entrada", chaves_qtd: "Parcelas de chaves (padrão)", mensais_qtd: "Mensais (sem desconto)",
  mensais_qtd_desconto: "Mensais (com desconto)", desconto_vagas: "Casas com desconto promocional", previsao_chaves: "Previsão das chaves (aaaa-mm-dd)", taxa_anuais_aa_pct: "Taxa de desconto das anuais (% a.a.)",
  inter_max_pct: "Intermediárias — total máx. (% valor)", inter_max_mult: "Intermediária — máx. × parcela", idade_max: "Idade máxima ao fim (anos)",
};
export const MOTORES = [{ value: "botanico", label: "Botânico (GRUPOCAP)" }, { value: "reserva_vale", label: "Reserva do Vale" }, { value: "unique", label: "Unique (URBA)" }, { value: "casas_vale", label: "Casas do Vale (casas)" }, { value: "padrao", label: "Sem regras (a definir)" }];
const numStr = (v: string) => (v === "" ? 0 : Number(v.replace(",", ".")));

// Lista de números (ex.: dias de vencimento "5, 10, 18, 24"); guarda o texto para permitir digitar a vírgula.
function ArrInput({ label, edit, v, k, onChange }: any) {
  const [t, setT] = useState(v.join(", "));
  return <Input label={label} editable={edit} value={t} keyboardType="numbers-and-punctuation" testID={`rule-${k}`}
    onChange={(x) => { setT(x); onChange(x.split(/[,;\s]+/).filter(Boolean).map(Number).filter((n: number) => !isNaN(n))); }} />;
}

function ObjList({ value, onChange, k, edit }: any) {
  const fields = Object.keys(value[0] || { a: 0 });
  return (
    <View style={{ gap: 8 }}>
      {value.map((row: any, i: number) => (
        <View key={i} style={[s.row, { flexWrap: "wrap", borderWidth: 1, borderColor: C.border, borderRadius: 12, padding: 8 }]}>
          {fields.map((f) => <Input key={f} style={{ minWidth: 90, flexGrow: 1 }} label={f} editable={edit} keyboardType={typeof row[f] === "string" ? "default" : "numeric"} value={String(row[f] ?? "")} testID={`rule-${k}-${i}-${f}`}
            onChange={(v) => onChange(value.map((r: any, j: number) => (j === i ? { ...r, [f]: typeof row[f] === "string" ? v : numStr(v) } : r)))} />)}
          {edit && <Pressable onPress={() => onChange(value.filter((_: any, j: number) => j !== i))} style={{ padding: 10 }}><X size={16} color={C.muted} /></Pressable>}
        </View>
      ))}
      {edit && <Btn small variant="outline" label="Linha" icon={<Plus size={14} color={C.onSurface} />} onPress={() => onChange([...value, Object.fromEntries(fields.map((f) => [f, 0]))])} />}
    </View>
  );
}

export function RuleEditor({ regras, onChange, edit }: { regras: any; onChange: (r: any) => void; edit: boolean }) {
  const set = (k: string, v: any) => onChange({ ...regras, [k]: v });
  return (
    <View style={{ gap: 12 }}>
      {Object.entries(regras).filter(([k]) => k !== "cri_operacoes").map(([k, v]: any) => {
        const label = LABELS[k] || k;
        if (typeof v === "boolean") return <Toggle key={k} label={label} value={v} disabled={!edit} onChange={(x) => set(k, x)} testID={`rule-${k}`} />;
        if (Array.isArray(v) && typeof v[0] === "object") return <View key={k}><Label>{label}</Label><ObjList value={v} onChange={(x: any) => set(k, x)} k={k} edit={edit} /></View>;
        if (v && typeof v === "object" && !Array.isArray(v)) return (
          <View key={k} style={{ gap: 6 }}><Label>{label}</Label>
            {Object.entries(v).map(([sk, sv]: any) => (
              <View key={sk} style={{ borderWidth: 1, borderColor: C.border, borderRadius: 12, padding: 8, gap: 6 }}>
                <Text style={[s.p, s.bold]}>{sk}</Text>
                <View style={[s.row, { flexWrap: "wrap" }]}>{Object.entries(sv || {}).map(([f, fv]: any) => <Input key={f} style={{ minWidth: 90, flexGrow: 1 }} label={f} editable={edit} keyboardType="numeric" value={String(fv)} testID={`rule-${k}-${sk}-${f}`} onChange={(x) => set(k, { ...v, [sk]: { ...sv, [f]: numStr(x) } })} />)}</View>
              </View>
            ))}
          </View>
        );
        if (Array.isArray(v)) return <ArrInput key={k} label={label} edit={edit} v={v} k={k} onChange={(x: number[]) => set(k, x)} />;
        if (typeof v === "number") return <Input key={k} label={label} editable={edit} keyboardType="numeric" value={String(v)} testID={`rule-${k}`} onChange={(x) => set(k, numStr(x))} />;
        return <Input key={k} label={label} editable={edit} value={v ?? ""} testID={`rule-${k}`} onChange={(x) => set(k, x)} />;
      })}
    </View>
  );
}
