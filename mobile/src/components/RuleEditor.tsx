import { comMarca } from "@/src/marca";
import { useEffect, useState } from "react";
import { Pressable, Text, View } from "react-native";
import { Plus, X } from "lucide-react-native";
import { api } from "@/src/api";
import { fmtDateTime } from "@/src/format";
import { C, F } from "@/src/theme";
import { Btn, Input, Label, Select, Toggle, s } from "@/src/ui";

const LABELS: Record<string, string> = {
  prazo_reserva_sem_cliente_min: "Prazo da reserva SEM cliente", prazo_reserva_com_cliente_min: "Prazo da reserva COM cliente cadastrado",
  aviso_reserva_sem_cliente_min: "Avisar antes de vencer — reserva sem cliente", aviso_reserva_com_cliente_min: "Avisar antes de vencer — reserva com cliente",
  limite_reservas: "Limite de reservas por corretor (0 = geral)", limite_desconto_corretor_pct: "Limite de desconto do corretor (%)",
  validade_orcamento_dias: "Prazo de validade da simulação (dias)", prazo_resposta_extra_h: "Prazo de resposta da reserva extra (h)",
  loteadora_sigla: "Sigla da loteadora", desconto_campanha_nome: "Campanha (nome)", desconto_campanha_valor: "Desconto da campanha (R$)", desconto_campanha_validade: "Validade da campanha (aaaa-mm-dd)",
  entrada_min_pct: "Entrada mínima (%)", entrada_padrao_pct: "Entrada padrão da tabela (%)", atalhos_entrada: "Atalhos de entrada (%)", taxa_mensal_pct: "Taxa mensal (%)",
  intermediacao_pct: "Intermediação (% do valor)", div_corretor_pct: "Corretor (% do valor)",
  div_imobiliaria_pct: "Imobiliária (% do valor)", div_gerente_pct: "Gerente (% do valor)", max_parc_loteadora: "Máx. parcelas entrada loteadora", max_parc_intermediacao: "Máx. parcelas intermediação",
  indice: "Índice de correção", periodicidade_correcao: "Periodicidade da correção", projecao_indice_pct: "Projeção do índice (% a.a.)", gestora_nome: "Empresa de gestão", desconto_prevenda_pct: "Desconto de pré-venda (%)",
  desconto_campanha_pct: "Desconto de campanha (%)", entrada_pct: "Entrada (%)", div_ideal_pct: "Parte da gestora na intermediação (%)", get luh_corretor_pct() { return comMarca("Corretor na parte da LUH (%)"); },
  planos_sem_juros: "Planos sem juros (parcelas)", planos_price: "Planos Price (parcelas)", baloes_qtd: "Qtd. balões anuais", baloes_mensais_qtd: "Qtd. mensais (plano balões)", baloes_pct_saldo: "Saldo pago em balões (%)",
  ato_min_pct: "Ato mínimo Urba (%)", comissao_pct: "Comissão imobiliária (%)", faixas_desconto: "Desconto Urba por faixa de Ato Urba mínimo (%) — À VISTA", taxas_prazo: "Taxas por prazo", taxa_plano_facil_pct: "Taxa do Plano Fácil (% a.m.)", pf_taxa_modo: "Taxa do Plano Fácil aplicada em",
  plano_facil_ativo: "Plano Fácil ativo", pf_qtd: "Plano Fácil — qtd. parcelas", pf_valor: "Plano Fácil — valor (R$)", prazo_max: "Prazo máximo (meses)", prazos_exibir: "Prazos exibidos",
  acrescimo_entrada_parcelada_pct: "Acréscimo entrada parcelada (% tabela)", max_faixas_entrada: "Máx. faixas de parcelas de entrada", inter_taxa_pct: "Taxa intermediárias (% a.m.)",
  modelos: "Modelos de casa", dias_vencimento: "Dias de vencimento permitidos (vazio = livre, 01 a 31)", condicoes: "Condições (sinal, entrada e entrada mínima em %)", lote_base_m2: "Lote base (m²)", valor_m2_adicional: "Valor por m² adicional (R$)", gestao_pct: "Gestão de vendas (% do sinal)",
  sinal_parcelas_max: "Sinal em até (x)", entrada_chaves_pct: "Chaves/intermediária (% do valor)", parc_entrada_qtd: "Parcelas da entrada", chaves_qtd: "Parcelas de chaves (padrão)", mensais_qtd: "Mensais (sem desconto)",
  mensais_qtd_desconto: "Mensais (com desconto)", desconto_vagas: "Casas com desconto promocional", previsao_chaves: "Previsão das chaves (aaaa-mm-dd)", taxa_anuais_aa_pct: "Taxa de desconto das anuais (% a.a.)",
  planos_anuais: "Planos com 1 anual por ano (mensais; valor da anual vem da tabela do lote)", coordenacao_pct: "Coordenação (% do valor, cobrada à parte)",
  previsao_entrega: "Prazo de entrega",
  taxa_anual_pct: "Taxa de juros anual (% a.a.)", anual_pct: "% anual", anual_base: "Base do % anual", anual_qtd: "Qtd. máx. de anuais", anual_mensal_qtd: "Qtd. máx. de mensais (plano com anuais)",
  planos: "Prazos do plano direto (meses)", entrada_urba_pct: "% de referência do Ato Urba (diferença até ele é parcelada; sobre o valor sem desconto)", comissao_base: "Base da comissão",
  pf_parcelas_financiamento: "Plano Fácil — prazo do financiamento (meses)", capitalizacao: "Tipo de capitalização", inter_periodicidades: "Intermediárias — periodicidades",
  inter_max_qtd_longo: "Intermediárias — qtd. máx. (prazo ≥ corte)", inter_max_qtd_curto: "Intermediárias — qtd. máx. (prazo < corte)", inter_prazo_corte: "Intermediárias — prazo de corte (meses)",
  ipca_estimado_am_pct: "IPCA estimado para projeção (% a.m.)", divisao_entrada: "Divisão da entrada",
  entrada_imobiliaria_pct: "Entrada da imobiliária (% do valor apurado; vazio = divisão não configurada)",
  inter_max_pct: "Intermediárias — total máx. (% valor)", inter_max_mult: "Intermediária — máx. × parcela", idade_max: "Idade máxima ao fim (anos)",
};
export const MOTORES = [{ value: "botanico", label: "Botânico (GRUPOCAP)" }, { value: "reserva_vale", label: "Reserva do Vale" }, { value: "unique", label: "Unique (URBA)" }, { value: "casas_vale", label: "Casas do Vale (casas)" }, { value: "padrao", label: "Sem regras (a definir)" }];
const BASES = [{ value: "valor_apurado", label: "VALOR APURADO" }, { value: "saldo_apos_entrada", label: "SALDO APÓS A ENTRADA" }];
const numStr = (v: string) => (v === "" ? 0 : Number(v.replace(",", ".")));

// Número: guarda o texto digitado para aceitar vírgula/ponto decimal (ex.: "4,5").
function NumInput({ label, edit, v, k, onChange }: any) {
  const [t, setT] = useState(String(v).replace(".", ","));
  useEffect(() => { if (numStr(t) !== v) setT(String(v).replace(".", ",")); }, [v]); // eslint-disable-line react-hooks/exhaustive-deps
  return <Input label={label} editable={edit} value={t} keyboardType="decimal-pad" testID={`rule-${k}`} onChange={(x) => { setT(x); onChange(numStr(x)); }} />;
}

// Lista de números (ex.: dias de vencimento "5, 10, 18, 24"); guarda o texto para permitir digitar a vírgula.
function ArrInput({ label, edit, v, k, onChange }: any) {
  const [t, setT] = useState(v.join(", "));
  return <Input label={label} editable={edit} value={t} keyboardType="numbers-and-punctuation" testID={`rule-${k}`}
    onChange={(x) => { setT(x); onChange(x.split(/[,;\s]+/).filter(Boolean).map(Number).filter((n: number) => !isNaN(n))); }} />;
}

// Lista de textos (ex.: periodicidades "anual, semestral").
function StrArrInput({ label, edit, v, k, onChange }: any) {
  const [t, setT] = useState(v.join(", "));
  return <Input label={label} editable={edit} value={t} testID={`rule-${k}`} onChange={(x) => { setT(x); onChange(x.split(",").map((y: string) => y.trim()).filter(Boolean)); }} />;
}

// Prazo guardado em minutos; o usuário informa em minutos ou horas (trocar a unidade só muda a exibição, como no web).
function MinutosInput({ label, edit, v, k, onChange }: any) {
  const [un, setUn] = useState(v && v % 60 === 0 && v >= 60 ? "h" : "min");
  const show = (x: number, u: string) => String(u === "h" ? Math.round((x / 60) * 100) / 100 : x).replace(".", ",");
  const [t, setT] = useState(show(v, un));
  const conv = (x: string, u: string) => Math.round(numStr(x) * (u === "h" ? 60 : 1));
  useEffect(() => { if (conv(t, un) !== v) setT(show(v, un)); }, [v]); // eslint-disable-line react-hooks/exhaustive-deps, react-hooks/set-state-in-effect
  return (
    <View style={[s.row, { alignItems: "flex-end" }]}>
      <Input style={{ flex: 1 }} label={label} editable={edit} value={t} keyboardType="decimal-pad" testID={`rule-${k}`} onChange={(x) => { setT(x); onChange(conv(x, un)); }} />
      <Select style={{ width: 120 }} label="Unidade" value={un} allowEmpty={false} options={[{ value: "min", label: "minutos" }, { value: "h", label: "horas" }]} testID={`rule-${k}-unidade`}
        onChange={(u) => { setUn(u); setT(show(v, u)); }} />
    </View>
  );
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
      {Object.entries(regras).filter(([k]) => !["cri_operacoes", "regras_versao", "promocao", "desconto_max_corretor"].includes(k)).map(([k, v]: any) => {
        const label = LABELS[k] || k;
        if (k === "anual_base") return edit ? <Select key={k} label={label} value={v} onChange={(x) => set(k, x)} allowEmpty={false} options={BASES} testID="rule-anual_base" />
          : <Input key={k} label={label} editable={false} value={BASES.find((o) => o.value === v)?.label || v} testID="rule-anual_base" />;
        if (k === "pf_taxa_modo") return <Select key={k} label={label} value={v} allowEmpty={false} testID="rule-pf_taxa_modo" onChange={(x) => set(k, x)}
          options={[{ value: "todos", label: "Todos os prazos (igual ao simulador da Urba)" }, { value: "faixa", label: "Só no 24 + 156; demais à taxa da faixa" }]} />;
        if (k.endsWith("_cliente_min")) return <MinutosInput key={k} label={label} edit={edit} v={Number(v) || 0} k={k} onChange={(x: number) => set(k, x)} />;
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
        if (Array.isArray(v) && typeof v[0] === "string") return <StrArrInput key={k} label={label} edit={edit} v={v} k={k} onChange={(x: string[]) => set(k, x)} />;
        if (Array.isArray(v)) return <ArrInput key={k} label={label} edit={edit} v={v} k={k} onChange={(x: number[]) => set(k, x)} />;
        if (typeof v === "number") return <NumInput key={k} label={label} edit={edit} v={v} k={k} onChange={(x: number) => set(k, x)} />;
        // Percentual opcional guardado como texto ("2,5" ou vazio = não configurado); o backend valida.
        if (k === "entrada_imobiliaria_pct") return <Input key={k} label={label} editable={edit} value={v == null ? "" : String(v)} placeholder="vazio = não configurado" keyboardType="decimal-pad" testID={`rule-${k}`} onChange={(x) => set(k, x.replace(/[^\d.,]/g, ""))} />;
        return <Input key={k} label={label} editable={edit} value={v ?? ""} testID={`rule-${k}`} onChange={(x) => set(k, x)} />;
      })}
    </View>
  );
}

const fmtV = (x: any) => (x == null ? "—" : typeof x === "object" ? JSON.stringify(x) : String(x));

/** Histórico de alterações das regras (GET /loteamentos/{id}/regras/historico — só quem gerencia loteamentos). */
export function RegrasHistorico({ lid }: { lid: string }) {
  const [items, setItems] = useState<any[] | null>(null);
  useEffect(() => { api.get(`/loteamentos/${lid}/regras/historico`).then(setItems).catch(() => setItems([])); }, [lid]);
  if (!items?.length) return null;
  return (
    <View style={{ gap: 8, marginTop: 8 }} testID="regras-historico">
      <Label>Histórico de alterações</Label>
      {items.map((h, i) => (
        <View key={h.id || i} style={{ borderWidth: 1, borderColor: C.border, borderRadius: 12, padding: 10, gap: 2 }} testID={`regras-hist-${h.id || i}`}>
          <Text style={[s.p, s.bold]}>{LABELS[h.campo] || h.campo}</Text>
          <Text style={{ fontFamily: F.body, fontSize: 12, color: C.muted }}>{fmtDateTime(h.em)} · {h.usuario}</Text>
          <Text style={{ fontFamily: F.body, fontSize: 12.5, color: C.onSurface }}>De: <Text style={{ color: C.muted }}>{fmtV(h.de)}</Text></Text>
          <Text style={{ fontFamily: F.body, fontSize: 12.5, color: C.onSurface }}>Para: <Text style={s.bold}>{fmtV(h.para)}</Text></Text>
        </View>
      ))}
    </View>
  );
}
