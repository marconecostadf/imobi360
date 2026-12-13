import { comMarca, nomeMarca } from "@/components/Marca";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { Button } from "@/components/ui/button";
import { Plus, X } from "lucide-react";

const LABELS = {
  prazo_reserva_dias: "Prazo da reserva (dias) — vale com ou sem cliente, fora dos dias de lançamento",
  datas_lancamento: "Dias de lançamento — nesses dias vale o prazo em horas abaixo (tem prioridade sobre o prazo em dias)",
  prazo_reserva_sem_cliente_min: "Dia de lançamento — prazo da reserva SEM cliente", prazo_reserva_com_cliente_min: "Dia de lançamento — prazo da reserva COM cliente cadastrado",
  aviso_reserva_sem_cliente_min: "Avisar antes de vencer — reserva sem cliente", aviso_reserva_com_cliente_min: "Avisar antes de vencer — reserva com cliente",
  limite_reservas: "Limite de reservas por corretor neste loteamento (0 = geral)",
  limite_desconto_corretor_pct: "Limite de desconto do corretor (%)", validade_orcamento_dias: "Prazo de validade da simulação (dias)",
  prazo_resposta_extra_h: "Prazo de resposta da reserva extra (horas)",
  loteadora_sigla: "Sigla da loteadora", desconto_campanha_nome: "Campanha (nome)", desconto_campanha_valor: "Desconto da campanha (R$)",
  desconto_campanha_validade: "Validade da campanha (aaaa-mm-dd)", entrada_min_pct: "Entrada mínima (%)", entrada_padrao_pct: "Entrada padrão da tabela (%)",
  atalhos_entrada: "Atalhos de entrada (%)", taxa_mensal_pct: "Taxa mensal (%)", 
  intermediacao_pct: "Intermediação (% do valor)",
  div_corretor_pct: "Corretor (% do valor)", div_imobiliaria_pct: "Imobiliária (% do valor)", div_gerente_pct: "Gerente (% do valor)",
  max_parc_loteadora: "Máx. parcelas entrada loteadora", max_parc_intermediacao: "Máx. parcelas intermediação", max_parc_entrada: "Máx. parcelas da entrada (0 = sem limite)", indice: "Índice de correção",
  periodicidade_correcao: "Periodicidade da correção", projecao_indice_pct: "Projeção do índice (% a.a., informativo)",
  gestora_nome: "Empresa de gestão", desconto_prevenda_pct: "Desconto de pré-venda (%)", desconto_campanha_pct: "Desconto de campanha (%)",
  entrada_pct: "Entrada (%)", div_ideal_pct: "Parte da gestora na intermediação (%)", get luh_corretor_pct() { return comMarca("Corretor na parte da LUH (%) — restante gerente", nomeMarca()); },
  planos_sem_juros: "Planos sem juros (parcelas)", planos_price: "Planos Price (parcelas)", baloes_qtd: "Qtd. balões anuais", baloes_mensais_qtd: "Qtd. mensais (plano balões)",
  baloes_pct_saldo: "Parcela do saldo paga em balões (%)", ato_min_pct: "Ato mínimo Urba (%)", comissao_pct: "Comissão imobiliária (%)",
  faixas_desconto: "Desconto Urba por faixa de Ato Urba mínimo (%) — À VISTA", taxas_prazo: "Taxas por prazo", taxa_plano_facil_pct: "Taxa do Plano Fácil (% a.m.)", pf_taxa_modo: "Taxa do Plano Fácil aplicada em", plano_facil_ativo: "Plano Fácil ativo",
  pf_qtd: "Plano Fácil — qtd. parcelas", pf_valor: "Plano Fácil — valor (R$)", prazo_max: "Prazo máximo (meses)", prazos_exibir: "Prazos exibidos",
  acrescimo_entrada_parcelada_pct: "Acréscimo entrada parcelada (% tabela)", max_faixas_entrada: "Máx. faixas de parcelas de entrada", inter_taxa_pct: "Taxa intermediárias (% a.m.)",
  modelos: "Modelos de casa (valor p/ lote base, desconto promocional, entrada maior, parcelas de chaves)", dias_vencimento: "Dias de vencimento permitidos (vazio = livre, 01 a 31)", condicoes: "Condições (sinal, entrada e entrada mínima em %)",
  lote_base_m2: "Lote base (m²)", valor_m2_adicional: "Valor por m² adicional de lote (R$)", gestao_pct: "Gestão de vendas (% do sinal)", sinal_parcelas_max: "Sinal em até (x)",
  entrada_chaves_pct: "Chaves/intermediária (% do valor)", parc_entrada_qtd: "Parcelas da entrada", chaves_qtd: "Parcelas de chaves (padrão)", mensais_qtd: "Mensais (sem desconto)",
  mensais_qtd_desconto: "Mensais (com desconto)", desconto_vagas: "Casas com desconto promocional", previsao_chaves: "Previsão das chaves (aaaa-mm-dd)",
  taxa_anuais_aa_pct: "Taxa de desconto das anuais (% a.a.)",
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

function ObjList({ value, onChange, k }) {
  const fields = Object.keys(value[0] || { a: 0 });
  return (
    <div className="space-y-2">
      {value.map((row, i) => (
        <div key={i} className="flex items-center gap-2">
          {fields.map((f) => (
            <label key={f} className="flex items-center gap-1 text-xs text-muted-foreground">{f}
              <Input className={typeof row[f] === "string" ? "h-8 w-44" : "h-8 w-28"} type={typeof row[f] === "string" ? "text" : "number"} step="any" value={row[f]} data-testid={`rule-${k}-${i}-${f}`}
                onChange={(e) => onChange(value.map((r, j) => (j === i ? { ...r, [f]: typeof row[f] === "string" ? e.target.value : Number(e.target.value) } : r)))} />
            </label>
          ))}
          <button onClick={() => onChange(value.filter((_, j) => j !== i))}><X className="h-4 w-4 text-muted-foreground" /></button>
        </div>
      ))}
      <Button size="sm" variant="outline" onClick={() => onChange([...value, Object.fromEntries(fields.map((f) => [f, 0]))])}><Plus className="h-3 w-3" /></Button>
    </div>
  );
}

function MinutosInput({ k, v, onChange }) {
  const [un, setUn] = useState(v && v % 60 === 0 && v >= 60 ? "h" : "min");
  const shown = un === "h" ? v / 60 : v;
  return (
    <div className="flex gap-2">
      <Input type="number" step="any" min="0" value={shown} data-testid={`rule-${k}`} onChange={(e) => onChange(e.target.value === "" ? 0 : Math.round(Number(e.target.value) * (un === "h" ? 60 : 1)))} />
      <select className="h-9 rounded-md border px-2 text-sm" value={un} onChange={(e) => setUn(e.target.value)} data-testid={`rule-${k}-unidade`}>
        <option value="min">minutos</option><option value="h">horas</option>
      </select>
    </div>
  );
}

function DiasInput({ v, onChange }) {
  const ilim = !(Number(v) > 0);
  return (
    <div className="flex items-center gap-3">
      <Input type="number" min="1" step="1" className="w-28" disabled={ilim} value={ilim ? "" : v} placeholder={ilim ? "sem prazo" : ""} data-testid="rule-prazo_reserva_dias"
        onChange={(e) => onChange(e.target.value === "" ? 1 : Math.max(1, Number(e.target.value)))} />
      <span className="text-sm text-muted-foreground">dias</span>
      <label className="flex items-center gap-2 text-sm"><Switch checked={ilim} onCheckedChange={(x) => onChange(x ? 0 : 3)} data-testid="rule-prazo_reserva_dias-ilimitado" />Ilimitado</label>
    </div>
  );
}

function DatasInput({ v, onChange }) {
  const [nova, setNova] = useState("");
  const hoje = new Date().toLocaleDateString("sv-SE", { timeZone: "America/Sao_Paulo" });
  const fmt = (d) => d.split("-").reverse().join("/");
  const add = (d) => { if (d && !v.includes(d)) onChange([...v, d].sort()); setNova(""); };
  return (
    <div className="space-y-2" data-testid="rule-datas_lancamento">
      <div className="flex flex-wrap gap-2">
        {v.length === 0 && <span className="text-xs text-muted-foreground">Nenhum dia de lançamento: vale sempre o prazo em dias.</span>}
        {v.map((d) => (
          <span key={d} className={`flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs ${d === hoje ? "border-amber-500 bg-amber-100 font-semibold" : ""}`} data-testid={`rule-lancamento-${d}`}>
            {fmt(d)}{d === hoje ? " (hoje)" : ""}<button onClick={() => onChange(v.filter((x) => x !== d))}><X className="h-3 w-3" /></button>
          </span>))}
      </div>
      <div className="flex items-center gap-2">
        <Input type="date" className="h-8 w-44" value={nova} onChange={(e) => setNova(e.target.value)} data-testid="rule-lancamento-nova" />
        <Button size="sm" variant="outline" onClick={() => add(nova)} disabled={!nova} data-testid="rule-lancamento-add"><Plus className="h-3 w-3" /></Button>
        {!v.includes(hoje) && <Button size="sm" variant="outline" onClick={() => add(hoje)} data-testid="rule-lancamento-hoje">Hoje é lançamento</Button>}
      </div>
    </div>
  );
}

const ORDEM_RESERVA = ["prazo_reserva_dias", "datas_lancamento", "prazo_reserva_sem_cliente_min", "prazo_reserva_com_cliente_min"];
const ordenar = (es) => [...es].sort(([a], [b]) => (ORDEM_RESERVA.includes(a) ? ORDEM_RESERVA.indexOf(a) : 99) - (ORDEM_RESERVA.includes(b) ? ORDEM_RESERVA.indexOf(b) : 99));

export default function RuleEditor({ regras, onChange }) {
  const set = (k, v) => onChange({ ...regras, [k]: v });
  return (
    <div className="grid gap-x-6 gap-y-4 md:grid-cols-2">
      {ordenar(Object.entries(regras)).filter(([k]) => !["cri_operacoes", "regras_versao", "promocao", "desconto_max_corretor"].includes(k)).map(([k, v]) => {
        const label = LABELS[k] || k;
        let input;
        if (k === "anual_base") input = (
          <select className="h-9 w-full rounded-md border px-2 text-sm" value={v} onChange={(e) => set(k, e.target.value)} data-testid="rule-anual_base">
            <option value="valor_apurado">VALOR APURADO</option><option value="saldo_apos_entrada">SALDO APÓS A ENTRADA</option>
          </select>);
        else if (k === "prazo_reserva_dias") input = <DiasInput v={v} onChange={(x) => set(k, x)} />;
        else if (k === "datas_lancamento") input = <DatasInput v={Array.isArray(v) ? v : []} onChange={(x) => set(k, x)} />;
        else if (k.endsWith("_cliente_min")) input = <MinutosInput k={k} v={Number(v) || 0} onChange={(x) => set(k, x)} />;
        else if (k === "pf_taxa_modo") input = (
          <select className="h-9 w-full rounded-md border px-2 text-sm" value={v} onChange={(e) => set(k, e.target.value)} data-testid="rule-pf_taxa_modo">
            <option value="todos">Todos os prazos (igual ao simulador da Urba)</option>
            <option value="faixa">Só no 24 + 156; demais prazos à taxa da faixa</option>
          </select>
        );
        else if (typeof v === "boolean") input = <Switch checked={v} onCheckedChange={(x) => set(k, x)} data-testid={`rule-${k}`} />;
        else if (Array.isArray(v) && typeof v[0] === "object") input = <ObjList value={v} onChange={(x) => set(k, x)} k={k} />;
        else if (v && typeof v === "object" && !Array.isArray(v)) input = (
          <div className="space-y-1 rounded-lg border p-2">{Object.entries(v).map(([sk, sv]) => (
            <div key={sk} className="flex flex-wrap items-center gap-2 text-xs"><span className="w-20 font-semibold">{sk}</span>
              {Object.entries(sv || {}).map(([f, fv]) => <label key={f} className="flex items-center gap-1 text-muted-foreground">{f}
                <Input className="h-8 w-20" type="number" step="any" value={fv} data-testid={`rule-${k}-${sk}-${f}`} onChange={(e) => set(k, { ...v, [sk]: { ...sv, [f]: Number(e.target.value) } })} /></label>)}
            </div>))}</div>);
        else if (Array.isArray(v) && typeof v[0] === "string") input = <Input value={v.join(", ")} data-testid={`rule-${k}`} onChange={(e) => set(k, e.target.value.split(",").map((x) => x.trim()).filter(Boolean))} />;
        else if (Array.isArray(v)) input = <Input value={v.join(", ")} data-testid={`rule-${k}`} onChange={(e) => set(k, e.target.value.split(",").map((s) => s.trim()).filter(Boolean).map(Number).filter((n) => !isNaN(n)))} />;
        else if (typeof v === "number") input = <Input type="number" step="any" value={v} data-testid={`rule-${k}`} onChange={(e) => set(k, e.target.value === "" ? 0 : Number(e.target.value))} />;
        else input = <Input value={v ?? ""} data-testid={`rule-${k}`} onChange={(e) => set(k, e.target.value)} />;
        return (
          <div key={k} className={k === "datas_lancamento" || (Array.isArray(v) && typeof v[0] === "object") || (v && typeof v === "object" && !Array.isArray(v)) ? "md:col-span-2" : ""}>
            <p className="mb-1 text-xs font-semibold text-muted-foreground">{label}</p>
            {input}
          </div>
        );
      })}
    </div>
  );
}

export function RegrasHistorico({ lid }) {
  const [items, setItems] = useState(null);
  useEffect(() => { api.get(`/loteamentos/${lid}/regras/historico`).then((r) => setItems(r.data)).catch(() => setItems([])); }, [lid]);
  const fmt = (x) => (x == null ? "—" : typeof x === "object" ? JSON.stringify(x) : String(x));
  if (!items?.length) return null;
  return (
    <div className="mt-8" data-testid="regras-historico">
      <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Histórico de alterações</p>
      <div className="max-h-72 overflow-auto rounded-lg border">
        <table className="w-full text-xs">
          <thead className="bg-secondary/40 text-left"><tr><th className="px-2 py-1">Quando</th><th className="px-2 py-1">Quem</th><th className="px-2 py-1">Campo</th><th className="px-2 py-1">De</th><th className="px-2 py-1">Para</th></tr></thead>
          <tbody>{items.map((h) => (
            <tr key={h.id} className="border-t align-top" data-testid={`regras-hist-${h.id}`}>
              <td className="whitespace-nowrap px-2 py-1">{new Date(h.em).toLocaleString("pt-BR")}</td><td className="px-2 py-1">{h.usuario}</td>
              <td className="px-2 py-1">{LABELS[h.campo] || h.campo}</td><td className="max-w-[16rem] break-words px-2 py-1 text-muted-foreground">{fmt(h.de)}</td><td className="max-w-[16rem] break-words px-2 py-1">{fmt(h.para)}</td>
            </tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
