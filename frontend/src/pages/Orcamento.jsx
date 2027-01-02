import { comMarca, nomeMarca } from "@/components/Marca";
import { useEffect, useRef, useState } from "react";
import { ImprimirBtn } from "@/components/Impressao";
import { useNavigate, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { Download, Plus, X } from "lucide-react";
import { api, errMsg, brl, nomeArquivo } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { PageHead, Card, NativeSelect, TextField, Field } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import ParcelasImob from "@/components/ParcelasImob";
import { EnviarSimulacao } from "@/components/EnviarSimulacao";
import { PEDIR, PedirAprovacao } from "@/components/AprovacaoDesconto";
import { limiteCorretor } from "@/lib/desconto";
import { BarraParcela, EntradaDestaque, PlanoEscolhido, EvolucaoParcela, LinhaDoTempo } from "@/components/SimulacaoCelular";
import CalcResult, { linhasEntrada, ordemPlano } from "@/components/CalcResult";
import { ClienteSelect } from "@/components/ClienteSelect";
import { DateField, DateInput } from "@/components/Inputs";
import { toISO } from "@/lib/datasPlano";
import { nomeAuto, chaveCen } from "@/lib/nomeOrc";
import { useLeaves, AVISO_TROCA, AVISO_ESPELHO, irAoEspelho, lerRascunho } from "@/pages/Tabelas";
import { ContatoCampos, useContato } from "@/components/ContatoOrcamento";
import { CorretorResp, useCorretorResp } from "@/components/CorretorResp";
import { MoneyInput, converter } from "@/components/RodadaCrm";

const atoUrba = (r) => (r?.entrada?.urba_pct != null ? `${brl(r.entrada.urba)} (${String(Math.round(r.entrada.urba_pct * 100) / 100).replace(".", ",")}%)` : "—");

const TIPOS = ["Boleto", "Pix", "Transferência", "Cartão", "Cheque"];
const n = (v) => (v === "" || v == null ? "" : v);
const vazio = (v) => v === "" || v == null;
/** % da entrada em uso: o digitado (modo %) ou o que o cálculo aplicou (vazio = padrão, ou modo R$). */
const pctEntradaAtual = (motor, p, res) => {
  if (motor === "unique") return res?.entrada?.urba_pct != null ? Math.round(res.entrada.urba_pct * 100) / 100 : p.entrada_tipo !== "valor" && !vazio(p.entrada_valor) ? Number(String(p.entrada_valor).replace(",", ".")) : null;
  if (p.entrada_tipo !== "valor" && !vazio(p.entrada_valor)) return Number(String(p.entrada_valor).replace(",", "."));
  return res?.entrada?.pct != null ? Math.round(res.entrada.pct * 100) / 100 : null;
};
const today = () => new Date().toISOString().slice(0, 10);
/** Botânico: parcelas da entrada (GRUPOCAP e imobiliária) só de 1 a 6. */
const maxParcBot = (m) => Math.max(1, Math.min(6, Number(m) || 6));
const opcoesParc = (n) => Array.from({ length: n }, (_, i) => ({ value: String(i + 1), label: String(i + 1) }));
const LARG_PADRAO = 340, LARG_MIN = 280; // coluna das condições na simulação (arrastável no PC)
const FIN_KEYS = ["entrada_valor", "entrada_tipo", "desconto_valor", "desconto_tipo"];
// mudam as datas da entrada: a data editada do 1º pagamento do financiamento volta a ser a calculada
const DATA_KEYS = ["primeiro_vencimento", "dia_vencimento", "parc_loteadora_qtd", "parc_inter_qtd", "parc_ideal_qtd", "parc_luh_qtd", "entrada_parcelas", "sinal_parcelas", "parc_entrada_qtd", "plano_facil", "prazo_direto"];
// tamanho do lote ao lado do número (mesmo formato do PDF): " (360 m²)", " (412,5 m²)"; vazio sem área
const tamLote = (a) => {
  const v = Number(String(a ?? "").replace(",", "."));
  return v > 0 ? ` (${v.toLocaleString("pt-BR", { maximumFractionDigits: 2 })} m²)` : "";
};
const DEFAULTS = { parc_loteadora_qtd: 1, parc_inter_qtd: 1, parc_ideal_qtd: 1, parc_luh_qtd: 1, entrada_parcelas: 0, intermediarias: [], plano_facil: false, sinal_parcelas: "", parc_entrada_qtd: "", entrada_maior: false, entrada_maior_valor: "" };

function AtoImob({ p, set, res }) {
  const e = res?.entrada;
  const [erro, setErro] = useState("");
  useEffect(() => { if (e?.ato_imob_ajustado && e.ato_imob_max != null) set({ ...p, ato_imob_tipo: "valor", ato_imob_valor: String(e.ato_imob_max) }); }, [e?.ato_imob_ajustado, e?.ato_imob_max]); // eslint-disable-line
  if (!e?.ato_imob_visivel) return null;
  const tipo = p.ato_imob_tipo || "pct";
  const base = Number(e.ato_imob_base || 0);
  const max = Number(e.ato_imob_max || 0);
  const mudar = (v) => {
    const x = Number(String(v).replace(",", "."));
    const val = v === "" ? null : tipo === "pct" ? (base * x) / 100 : x;
    if (val != null && (Number.isNaN(x) || x < 0 || val > max + 0.005)) { setErro(`O Ato Imob não pode ser maior que a comissão da imobiliária (${brl(max)})`); return; }
    setErro(""); set({ ...p, ato_imob_valor: v });
  };
  return (
    <Field label="ATO IMOB" title="Parte da comissão da imobiliária paga no ato (0 até a comissão); o restante é parcelado junto com a entrada da Urba">
      <div className="flex gap-1">
        {tipo === "valor" ? <MoneyInput disabled={e.ato_imob_travado} value={p.ato_imob_valor ?? ""} placeholder={brl(e.ato_imob ?? 0)} onChange={mudar} testid="param-ato-imob" />
          : <Input type="number" step="any" min="0" disabled={e.ato_imob_travado} value={p.ato_imob_valor ?? ""} placeholder={String(e.ato_imob_pct ?? "")} onChange={(ev) => mudar(ev.target.value)} data-testid="param-ato-imob" />}
        <select className="rounded-md border px-2 text-sm" value={tipo} disabled={e.ato_imob_travado} onChange={(ev) => { setErro(""); set({ ...p, ato_imob_tipo: ev.target.value, ato_imob_valor: converter(p.ato_imob_valor, tipo, base) }); }} data-testid="param-ato-imob-tipo"><option value="pct">%</option><option value="valor">R$</option></select>
      </div>
      {erro ? <p className="mt-1 text-[11px] font-semibold text-red-700" data-testid="param-ato-imob-erro">{erro}</p>
        : <p className="mt-1 text-[11px] text-muted-foreground" data-testid="param-ato-imob-calc">{e.ato_imob_travado ? "Sem parcelamento da entrada da Urba: comissão da imobiliária paga integralmente no ato" : `${brl(e.ato_imob)} · ${String(e.ato_imob_pct ?? 0).replace(".", ",")}% · máx. ${brl(max)}${e.comissao_parcelas?.length ? ` · restante ${e.comissao_parcelas.length} × ${brl(e.comissao_parcelas[0])}` : ""}`}{e.ato_imob_ajustado ? " (ajustado para o máximo)" : ""}</p>}
    </Field>
  );
}

const SEM_ESP = { desconto_especial: undefined, desconto_especial_valor: undefined, desconto_especial_tipo: undefined };
/** Unique: desconto digitado à mão, no mesmo formato do automático; entra no lugar dele (entrada menor ou outra condição) e depende da autorização do gerente, menos para quem tem a função. */
function DescontoEspecial({ p, set, res, autoAoDesligar }) {
  const on = !!p.desconto_especial, tipo = p.desconto_especial_tipo || "valor";
  const liga = (v) => set({ ...p, ...SEM_ESP, ...(v ? { desconto_especial: true, desconto_especial_tipo: tipo, urba_avista: false, desconto_abaixo_min: undefined } : { urba_avista: autoAoDesligar }) });
  return (
    <Field label="Desconto especial">
      <div className="flex min-h-9 flex-wrap items-center gap-2">
        <label className="flex items-center gap-2 text-sm font-semibold" title="Desconto digitado, sujeito à autorização do gerente"><Switch checked={on} onCheckedChange={liga} data-testid="param-desconto-especial" />Aplicar desconto especial</label>
        {on && res?.desconto_especial > 0 && <span className="tabular text-sm font-semibold" data-testid="param-desconto-especial-calc">{`${brl(res.desconto_especial)} (${String(+Number(res.desconto_especial_pct || 0).toFixed(2)).replace(".", ",")}%)`}</span>}
      </div>
      {on && <div className="mt-1 flex gap-1">
        {tipo === "pct" ? <Input type="number" step="any" min="0" value={p.desconto_especial_valor ?? ""} onChange={(e) => set({ ...p, desconto_especial_valor: e.target.value })} placeholder="0" data-testid="param-desconto-especial-valor" />
          : <MoneyInput value={p.desconto_especial_valor ?? ""} onChange={(v) => set({ ...p, desconto_especial_valor: v })} testid="param-desconto-especial-valor" />}
        <select className="rounded-md border px-2 text-sm" value={tipo} onChange={(e) => set({ ...p, desconto_especial_tipo: e.target.value, desconto_especial_valor: converter(p.desconto_especial_valor, tipo, res?.valor_base) })} data-testid="param-desconto-especial-tipo"><option value="valor">R$</option><option value="pct">%</option></select>
      </div>}
      <p className={`mt-1 text-[11px] ${on ? "text-amber-800" : "text-muted-foreground"}`} data-testid="param-desconto-especial-hint">{on ? `${res?.desconto_especial_livre ? "Fora do padrão: você está autorizado(a), fica só o alerta." : "Só com autorização do gerente."} Entra no lugar do desconto automático.` : res?.desconto_especial_livre ? "Para entrada menor ou outra condição. Entra no lugar do automático." : "Para entrada menor ou outra condição, com autorização do gerente. Entra no lugar do automático."}</p>
    </Field>
  );
}

function Params({ motor, regras, p, set, res, simulador }) {
  const uRef = Number(regras?.entrada_urba_pct ?? 3);
  const atoPct = res?.entrada?.urba_pct ?? (p.entrada_tipo !== "valor" ? Number(p.entrada_valor === "" || p.entrada_valor == null ? uRef : p.entrada_valor) : null);
  const podeAvista = atoPct != null && atoPct >= uRef - 1e-9;
  const abDisp = !!res?.entrada?.abater_disponivel;
  const abMax = Math.max(...((regras?.faixas_desconto || [{ entrada: 10 }]).map((f) => Number(f.entrada))));
  useEffect(() => { if (motor === "unique" && p.abater_comissao && res?.entrada && !res.entrada.abater_disponivel) s("abater_comissao")(false); }, [res]); // eslint-disable-line react-hooks/exhaustive-deps
  const prevPode = useRef(null);
  const limCorretor = limiteCorretor(regras); // produto com limite zerado: o corretor não vê o campo de desconto
  const descOff = useRef(false); // corretor desligou o desconto automático: não religa sozinho
  const comDesc = !!p.urba_avista && (podeAvista || !!p.desconto_abaixo_min);
  // entrada abaixo do padrão: o desconto pode ser marcado à mão e o cálculo acusa a crítica (pede autorização)
  const tglDesc = (v) => { descOff.current = !v; set({ ...p, urba_avista: v, desconto_abaixo_min: v && !podeAvista ? true : undefined, ...(v ? SEM_ESP : {}) }); };
  useEffect(() => {
    if (motor !== "unique" || atoPct == null) return;
    if (p.urba_avista && !podeAvista && !p.desconto_abaixo_min) set({ ...p, urba_avista: false });
    else if (podeAvista && p.desconto_abaixo_min) set({ ...p, desconto_abaixo_min: undefined });
    else if (podeAvista && !p.urba_avista && !p.desconto_especial && !descOff.current && (prevPode.current === false || (prevPode.current === null && !/[?&](de|restaurar)=/.test(window.location.search)))) set({ ...p, urba_avista: true });
    prevPode.current = podeAvista;
  }, [atoPct]); // eslint-disable-line
  const dias = (regras?.dias_vencimento || []).map(Number);
  const s = (k) => (v) => set({ ...p, [k]: v, ...(DATA_KEYS.includes(k) ? { data_financiamento: undefined } : {}) }, FIN_KEYS.includes(k));
  const sPrimeiro = (v) => set({ ...p, primeiro_vencimento: v, dia_vencimento: "", data_financiamento: undefined }); // as demais seguem o dia do 1º vencimento
  // Botânico: a entrada é % do valor apurado (já com Black Friday/descontos) = valor_final do cálculo
  const baseEnt = motor === "unique" ? res?.valor_base : motor === "botanico" ? res?.valor_final : res ? res.valor_base - (res.desconto_negociado || 0) : null;
  const trocaTipo = (k, kv, base) => (t) => set({ ...p, [k]: t, [kv]: t === p[k] ? p[kv] : converter(p[kv], p[k] || (k === "desconto_tipo" ? "valor" : "pct"), base) }, true);
  const pctEnt = pctEntradaAtual(motor, p, res);
  // % de entrada cadastrados no produto (Unique: as faixas do Ato Urba); o campo ao lado é o personalizado, em % ou R$
  const atalhos = (regras?.atalhos_entrada?.length ? regras.atalhos_entrada : motor === "unique" ? [...new Set([uRef, ...(regras?.faixas_desconto || []).map((f) => Number(f.entrada))])].sort((x, y) => x - y) : []).map(Number);
  const trocaTipoEnt = (t) => (motor === "botanico" && t === "valor" && p.entrada_tipo !== "valor" && res?.entrada?.total != null && pctEnt != null && Math.abs(pctEnt - (Math.round((res.entrada.pct ?? -1) * 100) / 100)) < 0.005
    ? set({ ...p, entrada_tipo: t, entrada_valor: String(res.entrada.total) }, true) // R$ = exatamente o valor do % marcado
    : trocaTipo("entrada_tipo", "entrada_valor", baseEnt)(t));
  if (simulador && motor === "unique") {
    // Simulador instalado (Unique): Ato Urba com os % do cadastro e o valor editável; Desconto, À vista e Plano Fácil lado a lado; datas no fim
    const maxE = Number(regras?.max_parc_entrada) || 12;
    const nE = Number(p.entrada_parcelas) || 0;
    const forcaParc = atoPct != null && atoPct < uRef - 1e-9;
    const urbaV = p.entrada_tipo === "valor" ? n(p.entrada_valor) : res?.entrada?.urba != null ? String(res.entrada.urba) : "";
    const Tgl = ({ label, on, dis, onClick, testid }) => (
      <button type="button" aria-pressed={!!on} disabled={dis} onClick={onClick} data-testid={testid}
        className={`flex min-h-[64px] flex-col items-center justify-center gap-1.5 rounded-xl border px-1 text-sm font-semibold disabled:opacity-40 ${on ? "border-primary" : ""}`}>
        <span className={`relative h-5 w-9 rounded-full transition-colors ${on ? "bg-primary" : "bg-muted"}`}><span className={`absolute top-0.5 h-4 w-4 rounded-full bg-white shadow transition-all ${on ? "left-[18px]" : "left-0.5"}`} /></span>{label}
      </button>);
    return (
      <div className="space-y-4" data-testid="params-simulador">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Ato Urba</p>
          <p className="mb-2 text-[11px] text-muted-foreground">Percentual sobre o valor do lote sem desconto (mínimo {regras?.ato_min_pct ?? 1}%). Os botões são os percentuais do cadastro do produto.</p>
          <div className="flex flex-wrap gap-1.5" data-testid="atalhos-entrada">{atalhos.map((a) => { const on = p.entrada_tipo !== "valor" && pctEnt != null && Math.abs(pctEnt - Number(a)) < 0.005; const pad = Number(a) === uRef; const fx = (regras?.faixas_desconto || []).find((f) => Number(f.entrada) === Number(a)); return <button key={a} type="button" aria-pressed={on} className={`min-h-[40px] rounded-xl border px-3 text-sm font-semibold leading-tight ${on ? "border-primary bg-primary text-primary-foreground" : "bg-card"}`} onClick={() => set({ ...p, entrada_tipo: "pct", entrada_valor: String(a), abater_comissao: false }, true)} data-testid={`atalho-entrada-${a}`}>{String(a).replace(".", ",")}%<span className="block text-[10px] font-normal opacity-80">{pad ? "padrão" : fx ? `${String(fx.desconto).replace(".", ",")}% desc.` : ""}</span></button>; })}</div>
        </div>
        <Field label="Valor do Ato Urba">
          <MoneyInput value={urbaV} onChange={(v) => set({ ...p, entrada_tipo: "valor", entrada_valor: v, abater_comissao: false }, true)} testid="param-ato-urba-valor" />
          <p className="mt-1 text-[11px] text-muted-foreground" data-testid="param-ato-urba-hint">{atoPct != null ? `${String(+Number(atoPct).toFixed(2)).replace(".", ",")}% do lote${p.entrada_tipo === "valor" ? " (valor digitado)" : ""}. ` : ""}{forcaParc ? `Abaixo de ${uRef}%: a diferença é parcelada na entrada. ` : ""}Pode digitar um valor maior.</p>
        </Field>
        <div>
          <div className="grid grid-cols-3 gap-2" data-testid="simulador-botoes">
            <Tgl label="Desconto" on={comDesc} dis={atoPct == null} onClick={() => tglDesc(!comDesc)} testid="param-urba-avista" />
            <Tgl label="À vista" on={!nE && !forcaParc} dis={forcaParc} onClick={() => s("entrada_parcelas")(nE ? 0 : Math.min(6, maxE))} testid="param-entrada-avista" />
            <Tgl label="Plano Fácil" on={!!p.plano_facil} onClick={() => s("plano_facil")(!p.plano_facil)} testid="param-plano-facil" />
          </div>
          <p className="mt-1.5 text-[11px] text-muted-foreground" data-testid="simulador-botoes-hint">{[comDesc ? (res ? `Desconto Urba de ${brl(res.desconto_automatico ?? res.desconto_total)} (${String(+(res.desconto_faixa_pct || 0).toFixed(2)).replace(".", ",")}%)` : "Com desconto") : p.desconto_especial ? "Desconto especial" : podeAvista ? "Sem desconto" : `Desconto com Ato Urba abaixo de ${uRef}% precisa de autorização do gerente`, nE || forcaParc ? "Entrada parcelada" : "Entrada toda no ato", p.plano_facil ? `Plano Fácil ${regras.pf_qtd} × ${brl(regras.pf_valor)}` : ""].filter(Boolean).join(" · ")}.</p>
        </div>
        <DescontoEspecial p={p} set={set} res={res} autoAoDesligar={podeAvista && !descOff.current} />
        {(nE > 0 || forcaParc) && <div data-testid="simulador-parcelas-entrada">
          <p className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Restante da entrada em</p>
          <div className="flex flex-wrap items-center gap-1.5">
            {[1, 2, 3, 4, 5, 6].filter((k) => k <= maxE).map((k) => <button key={k} type="button" aria-pressed={nE === k} onClick={() => s("entrada_parcelas")(k)} className={`min-h-[38px] min-w-[44px] rounded-xl border px-3 text-sm font-semibold ${nE === k ? "border-primary bg-primary text-primary-foreground" : "bg-card"}`} data-testid={`simulador-parc-${k}`}>{k}×</button>)}
            <Input type="number" min="1" max={maxE} className="w-24" value={nE > 6 ? nE : ""} placeholder="outro" onChange={(e) => s("entrada_parcelas")(e.target.value)} data-testid="param-entrada-parcelas" />
          </div>
          <p className="mt-1 text-[11px] text-muted-foreground">Até {maxE} parcelas{Number(regras?.max_parc_entrada) > 0 ? " (cadastro do produto)" : ""}.</p>
        </div>}
        <TextField label={`Prazo máximo do financiamento (até ${regras.prazo_max} meses)`} type="number" value={p.prazo} onChange={s("prazo")} testid="param-prazo" />
        <div className="grid gap-3 border-t pt-4 sm:grid-cols-2" data-testid="simulador-datas">
          <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground sm:col-span-2">Datas</p>
          <DateField label="1º vencimento (data livre)" value={p.primeiro_vencimento} onChange={sPrimeiro} min={today()} testid="param-primeiro-venc" />
          <NativeSelect label={dias.length ? "Dia dos demais vencimentos" : "Dia dos demais vencimentos (livre)"} value={p.dia_vencimento || ""} onChange={s("dia_vencimento")}
            options={(dias.length ? dias : Array.from({ length: 31 }, (_, i) => i + 1)).map((d) => ({ value: String(d), label: `Dia ${String(d).padStart(2, "0")}` }))} placeholder="Padrão" testid="param-dia-venc" />
          {res?.data_financiamento && <div className="space-y-1.5 sm:col-span-2" data-testid="param-data-financiamento">
            <label className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">1º pagamento do financiamento</label>
            <DateInput value={p.data_financiamento || toISO(res.data_financiamento)} onChange={(v) => v && v !== toISO(res.data_financiamento_sugerida) ? set({ ...p, data_financiamento: v }) : set({ ...p, data_financiamento: undefined })} testid="param-data-financiamento-input" />
            <p className="text-[11px] text-muted-foreground">{p.data_financiamento ? "Data editada." : "Mês seguinte à última parcela da entrada. Pode editar."}</p>
          </div>}
        </div>
      </div>
    );
  }
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      <Field label={motor === "unique" ? "Ato Urba" : motor === "botanico" ? "Entrada" : `Entrada (padrão ${regras?.entrada_padrao_pct ?? "-"}%, mínimo ${regras?.entrada_min_pct ?? "-"}%)`}
        title={motor === "unique" ? `Mínimo ${regras?.ato_min_pct ?? 1}%, padrão ${uRef}% do valor do lote sem desconto` : `Padrão ${regras?.entrada_padrao_pct ?? "-"}%, mínimo ${regras?.entrada_min_pct ?? "-"}%`}>
        <div className="flex gap-1">
          {p.entrada_tipo === "valor" ? <MoneyInput value={n(p.entrada_valor)} onChange={s("entrada_valor")} testid="param-entrada-valor" />
            : <Input type="number" step="any" value={n(p.entrada_valor)} onChange={(e) => s("entrada_valor")(e.target.value)} placeholder="padrão da tabela" data-testid="param-entrada-valor" />}
          <select className="rounded-md border px-2 text-sm" value={p.entrada_tipo} onChange={(e) => trocaTipoEnt(e.target.value)} data-testid="param-entrada-tipo"><option value="pct">%</option><option value="valor">R$</option></select>
        </div>
        {vazio(p.entrada_valor) && <p className="mt-1 text-[11px] font-semibold text-amber-800" data-testid="param-entrada-padrao">Entrada vazia: usando o padrão da tabela ({motor === "unique" ? uRef : res?.entrada_pct_tabela ?? regras?.entrada_padrao_pct ?? "-"}%)</p>}
        {motor === "unique" && res?.entrada?.parcelar_imob_disponivel && (
          <div className="mt-2 rounded-lg border p-2 text-xs" data-testid="param-parcelar-imob">
            <p className="mb-1 font-semibold">Parcelar também a entrada da imobiliária?</p>
            <div className="flex gap-1">{[[true, "SIM"], [false, "NÃO"]].map(([v, l]) => <button key={l} type="button" onClick={() => set({ ...p, parcelar_imob: v, ...(v ? {} : { ato_imob_valor: "" }) })} className={`rounded-full border px-3 py-0.5 font-semibold ${(p.parcelar_imob !== false) === v ? "bg-primary text-white" : ""}`} data-testid={`param-parcelar-imob-${v ? "sim" : "nao"}`}>{l}</button>)}</div>
            {p.parcelar_imob === false && <p className="mt-1 text-muted-foreground" data-testid="param-parcelar-imob-nao-hint">Comissão da imobiliária paga integralmente no ato; as parcelas ficam só com a Urba.</p>}
          </div>
        )}
        {motor === "unique" && (
          <label className="mt-1 flex items-center gap-2 text-[11px]">
            <Switch checked={!!p.abater_comissao && abDisp} disabled={!abDisp} onCheckedChange={s("abater_comissao")} data-testid="param-abater-comissao" />
            <span className={abDisp ? "" : "text-muted-foreground"}>Abater a comissão da imobiliária deste valor</span>
          </label>
        )}
        {motor === "unique" && !abDisp && res?.entrada?.abater_limite != null && <p className="mt-1 text-[11px] text-muted-foreground" data-testid="param-abater-comissao-indisponivel">Disponível quando o Ato Urba (entrada pretendida) for maior que {abMax}% do valor do lote ({brl(res.entrada.abater_limite)})</p>}
        {motor === "unique" && p.abater_comissao && abDisp && <p className="mt-1 text-[11px] text-muted-foreground" data-testid="param-abater-comissao-hint">Valor digitado = total do cliente; Ato Urba efetivo = valor − comissão{res?.entrada?.urba != null ? ` (${brl(res.entrada.urba)})` : ""}</p>}
        {motor === "unique" && atoPct != null && <p className="mt-1 text-[11px] text-muted-foreground" data-testid="param-entrada-equivalente">{atoPct < uRef ? `Diferença até ${uRef}% parcelada na entrada` : ""}</p>}
        {atalhos.length > 0 && <div className="mt-2 flex flex-wrap gap-1.5" data-testid="atalhos-entrada">{atalhos.map((a) => { const on = pctEnt != null && Math.abs(pctEnt - Number(a)) < 0.005; const pad = Number(a) === Number(motor === "unique" ? uRef : regras?.entrada_padrao_pct); return <button key={a} type="button" aria-pressed={on} className={`min-h-[38px] rounded-xl border px-3 text-sm font-semibold leading-tight ${on ? "border-primary bg-primary text-primary-foreground" : "bg-card"}`} onClick={() => { if (p.entrada_tipo === "pct" && String(p.entrada_valor ?? "") === String(a)) return; set({ ...p, entrada_tipo: "pct", entrada_valor: String(a), ...(motor === "unique" ? { abater_comissao: false } : {}) }, true); }} data-testid={`atalho-entrada-${a}`}>{String(a).replace(".", ",")}%{pad && <span className="block text-[10px] font-normal opacity-80">padrão</span>}</button>; })}</div>}
      </Field>
      {motor === "unique" && <AtoImob p={p} set={set} res={res} />}
      {motor === "unique" ? (
        <Field label="Desconto Urba (À VISTA)">
          <div className="flex min-h-9 flex-wrap items-center gap-2">
            <label className="flex items-center gap-2 text-sm font-semibold" title={`Dá o Desconto Urba (a partir de ${uRef}% de Ato Urba)`}><Switch checked={comDesc} disabled={atoPct == null} onCheckedChange={tglDesc} data-testid="param-urba-avista" />Aplicar desconto automático</label>
            {comDesc && <span className="tabular text-sm font-semibold" data-testid="param-desconto-urba">{res ? `${brl(res.desconto_automatico ?? res.desconto_total)} (${String(+(res.desconto_faixa_pct || 0).toFixed(2)).replace(".", ",")}%)` : "—"}</span>}
          </div>
          {p.desconto_especial ? <p className="mt-1 text-[11px] text-muted-foreground" data-testid="param-desconto-hint">Desligado: vale o desconto especial.</p>
            : !podeAvista ? <p className="mt-1 text-[11px] text-amber-800" data-testid="param-urba-avista-hint">{comDesc ? `Ato Urba abaixo de ${uRef}%: desconto da menor faixa, só com autorização do gerente.` : `Ato Urba abaixo de ${uRef}%: sem desconto. Pode ligar e pedir autorização ao gerente.`}</p>
            : !p.urba_avista ? <p className="mt-1 text-[11px] text-muted-foreground" data-testid="param-desconto-hint">Sem desconto nesta simulação. Ligue para aplicar o desconto da faixa do Ato Urba.</p>
            : <p className="mt-1 text-[11px] text-muted-foreground" data-testid="param-desconto-hint">Faixas: {(regras?.faixas_desconto || []).map((f) => `Ato ${f.entrada}% → ${f.desconto}%`).join("; ")}</p>}
        </Field>) : null}
      {motor === "unique" ? <DescontoEspecial p={p} set={set} res={res} autoAoDesligar={podeAvista && !descOff.current} /> : (limCorretor.valor > 0 || Number(p.desconto_valor) > 0) && (
      <Field label="Desconto do corretor">
        <div className="flex gap-1">
          {p.desconto_tipo === "pct" ? <Input type="number" step="any" value={n(p.desconto_valor)} onChange={(e) => s("desconto_valor")(e.target.value)} placeholder="0" data-testid="param-desconto-valor" />
            : <MoneyInput value={n(p.desconto_valor)} onChange={s("desconto_valor")} testid="param-desconto-valor" />}
          <select className="rounded-md border px-2 text-sm" value={p.desconto_tipo} onChange={(e) => trocaTipo("desconto_tipo", "desconto_valor", res?.valor_base)(e.target.value)} data-testid="param-desconto-tipo"><option value="valor">R$</option><option value="pct">%</option></select>
        </div>
        <p className="mt-1 text-[11px] text-muted-foreground" data-testid="param-desconto-hint">{`Limite do corretor: ${limCorretor.tipo === "valor" ? brl(limCorretor.valor) : `${String(limCorretor.valor).replace(".", ",")}%`}${res?.desconto_corretor_max ? ` (${brl(res.desconto_corretor_max)})` : ""}`}
          {res?.desconto_construtora > 0 && ` + desconto da construtora ${brl(res.desconto_construtora)} = até ${brl(res.desconto_cliente_max)} ao cliente`}</p>
        {res?.desconto_construtora > 0 && <p className="text-[11px] font-semibold text-emerald-800" data-testid="param-desconto-total">{`Desconto total ao cliente: ${brl(res.desconto_cliente_total)} (construtora ${brl(res.desconto_construtora)} + corretor ${brl(res.desconto_corretor || 0)})`}</p>}
      </Field>)}
      <DateField label="1º vencimento (data livre)" value={p.primeiro_vencimento} onChange={sPrimeiro} min={today()} testid="param-primeiro-venc" />
      <NativeSelect label={dias.length ? "Dia dos demais vencimentos" : "Dia dos demais vencimentos (livre)"} value={p.dia_vencimento || ""} onChange={s("dia_vencimento")}
        options={(dias.length ? dias : Array.from({ length: 31 }, (_, i) => i + 1)).map((d) => ({ value: String(d), label: `Dia ${String(d).padStart(2, "0")}` }))} placeholder="Padrão" testid="param-dia-venc" />
      {motor === "botanico" && <>
        <NativeSelect label={`Parcelas ${regras.loteadora_sigla} (1 a ${maxParcBot(regras.max_parc_loteadora)})`} value={String(p.parc_loteadora_qtd || 1)} onChange={(v) => s("parc_loteadora_qtd")(Number(v))} allowEmpty={false} options={opcoesParc(maxParcBot(regras.max_parc_loteadora))} testid="param-parc-loteadora" />
        <NativeSelect label="Qtd. de parcelas da intermediação" value={String(p.parc_inter_qtd || 1)} onChange={(v) => s("parc_inter_qtd")(Number(v))} allowEmpty={false} options={opcoesParc(maxParcBot(regras.max_parc_intermediacao))} testid="param-parc-inter" />
        <NativeSelect label="Tipo pgto. loteadora" value={p.tipo_pagamento_loteadora} onChange={s("tipo_pagamento_loteadora")} options={TIPOS} testid="param-tipo-loteadora" />
        <NativeSelect label="Tipo pgto. intermediação" value={p.tipo_pagamento_inter} onChange={s("tipo_pagamento_inter")} options={TIPOS} testid="param-tipo-inter" />
      </>}
      {res?.data_financiamento && <div className="space-y-1.5" data-testid="param-data-financiamento">
        <label className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">1º pagamento do financiamento</label>
        <DateInput value={p.data_financiamento || toISO(res.data_financiamento)} onChange={(v) => v && v !== toISO(res.data_financiamento_sugerida) ? set({ ...p, data_financiamento: v }) : set({ ...p, data_financiamento: undefined })} testid="param-data-financiamento-input" />
        <p className="text-[11px] text-muted-foreground">{p.data_financiamento ? <>Data editada · calculada: {res.data_financiamento_sugerida} <button type="button" className="font-semibold text-primary underline" onClick={() => set({ ...p, data_financiamento: undefined })} data-testid="param-data-financiamento-auto">voltar à calculada</button></> : `Mês seguinte à última parcela da entrada (${res.ultima_entrada}), no mesmo dia. Pode editar.`}</p>
      </div>}
      {motor === "reserva_vale" && <>
        <TextField label={`Parcelas ${regras.gestora_nome}`} type="number" value={p.parc_ideal_qtd} onChange={s("parc_ideal_qtd")} testid="param-parc-ideal" />
        {vazio(p.parc_ideal_qtd) && <p className="-mt-2 text-[11px] font-semibold text-amber-800 sm:col-span-2" data-testid="param-parc-ideal-vazio">Parcelas vazias: o cálculo usa 1 parcela</p>}
        <TextField label={comMarca("Parcelas LUH IMÓVEIS", nomeMarca())} type="number" value={p.parc_luh_qtd} onChange={s("parc_luh_qtd")} testid="param-parc-luh" />
        {vazio(p.parc_luh_qtd) && <p className="-mt-2 text-[11px] font-semibold text-amber-800 sm:col-span-2" data-testid="param-parc-luh-vazio">Parcelas vazias: o cálculo usa 1 parcela</p>}
        <NativeSelect label={`Tipo pgto. ${regras.gestora_nome}`} value={p.tipo_pagamento_ideal} onChange={s("tipo_pagamento_ideal")} options={TIPOS} testid="param-tipo-ideal" />
        <NativeSelect label={comMarca("Tipo pgto. LUH", nomeMarca())} value={p.tipo_pagamento_luh} onChange={s("tipo_pagamento_luh")} options={TIPOS} testid="param-tipo-luh" />
      </>}
      {motor === "casas_vale" && <>
        <NativeSelect label="Modelo da casa" value={p.modelo || regras.modelos?.[0]?.nome} onChange={s("modelo")} options={(regras.modelos || []).map((m) => ({ value: m.nome, label: `${m.nome} · ${m.area_construida} m²` }))} testid="param-modelo" />
        <NativeSelect label="Condição" value={p.condicao || "normal"} onChange={s("condicao")} options={Object.keys(regras.condicoes || { normal: 1 }).map((k) => ({ value: k, label: `${k} (sinal ${regras.condicoes?.[k]?.sinal_pct}%)` }))} testid="param-condicao" />
        <TextField label={`Sinal em até ${regras.sinal_parcelas_max}x`} type="number" value={p.sinal_parcelas} onChange={s("sinal_parcelas")} testid="param-sinal-parcelas" />
        <TextField label="Parcelas da entrada" type="number" value={p.parc_entrada_qtd} onChange={s("parc_entrada_qtd")} testid="param-parc-entrada" />
        <Field label={`Desconto promocional (${regras.desconto_vagas} primeiras casas)`}><div className="flex h-9 items-center"><Switch checked={!!p.desconto_promocional} onCheckedChange={s("desconto_promocional")} data-testid="param-desconto-promo" /></div></Field>
        <Field label="Entrada maior"><div className="flex h-9 items-center gap-2"><Switch checked={!!p.entrada_maior} onCheckedChange={s("entrada_maior")} data-testid="param-entrada-maior" />
          {p.entrada_maior && <Input type="number" placeholder="valor do modelo" value={n(p.entrada_maior_valor)} onChange={(e) => s("entrada_maior_valor")(e.target.value)} data-testid="param-entrada-maior-valor" />}</div></Field>
        <NativeSelect label={`Tipo pgto. ${regras.gestora_nome}`} value={p.tipo_pagamento_ideal} onChange={s("tipo_pagamento_ideal")} options={TIPOS} testid="param-tipo-ideal-casas" />
        <NativeSelect label={comMarca("Tipo pgto. LUH", nomeMarca())} value={p.tipo_pagamento_luh} onChange={s("tipo_pagamento_luh")} options={TIPOS} testid="param-tipo-luh-casas" />
      </>}
      {["botanico", "reserva_vale", "padrao"].includes(motor) && <TextField label={`Outro prazo do plano direto (até ${regras.prazo_max} meses)`} type="number" value={n(p.prazo_direto)} onChange={s("prazo_direto")} testid="param-prazo-direto" />}
      {motor === "unique" && <>
        <TextField label={`Prazo Máximo ${regras.prazo_max}`} type="number" value={p.prazo} onChange={s("prazo")} testid="param-prazo" />
        <TextField label={`Parcelas da entrada (0 = à vista${Number(regras.max_parc_entrada) > 0 ? `, até ${regras.max_parc_entrada}` : ""})`} type="number" value={p.entrada_parcelas} onChange={s("entrada_parcelas")} testid="param-entrada-parcelas" />
        <Field label="Plano Fácil" title={`${regras.pf_qtd} × ${brl(regras.pf_valor)}`}><div className="flex h-9 items-center" title={`${regras.pf_qtd} × ${brl(regras.pf_valor)}`}><Switch checked={!!p.plano_facil} onCheckedChange={s("plano_facil")} data-testid="param-plano-facil" /></div></Field>
        <div className="sm:col-span-2">
          <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Intermediárias — valor total abatido do saldo; parcelas pela Price (máx. {regras.inter_max_pct}% do valor)</p>
          {(p.intermediarias || []).map((it, i) => (
            <div key={i} className="mb-1 flex gap-1">
              <Input type="number" placeholder="qtd" value={it.qtd} onChange={(e) => set({ ...p, intermediarias: p.intermediarias.map((x, j) => (j === i ? { ...x, qtd: e.target.value } : x)) })} data-testid={`param-inter-${i}-qtd`} />
              <select className="rounded-md border px-2 text-sm" value={it.periodicidade} onChange={(e) => set({ ...p, intermediarias: p.intermediarias.map((x, j) => (j === i ? { ...x, periodicidade: e.target.value } : x)) })}><option value="anual">anual</option><option value="semestral">semestral</option></select>
              <Input type="number" placeholder="total (R$)" value={it.total} onChange={(e) => set({ ...p, intermediarias: p.intermediarias.map((x, j) => (j === i ? { ...x, total: e.target.value } : x)) })} data-testid={`param-inter-${i}-total`} />
              <button onClick={() => set({ ...p, intermediarias: p.intermediarias.filter((_, j) => j !== i) })}><X className="h-4 w-4" /></button>
            </div>
          ))}
          <Button size="sm" variant="outline" onClick={() => set({ ...p, intermediarias: [...(p.intermediarias || []), { qtd: 1, periodicidade: "anual", total: "" }] })} data-testid="param-inter-add"><Plus className="h-3 w-3" /> intermediária</Button>
        </div>
      </>}
    </div>
  );
}

export const DescTabela = ({ on, set }) => (
  <label className="flex w-fit items-center gap-2 rounded-full border bg-card px-3 py-1.5 text-sm font-semibold" data-testid="aplicar-desconto-tabela">
    <Switch checked={on} onCheckedChange={set} data-testid="aplicar-desconto-tabela-switch" />Aplicar desconto de tabela
  </label>
);

// máscara R$: digita só números, os 2 últimos são centavos (19999000 → 199.990,00)
const mascaraBRL = (v) => {
  const d = String(v).replace(/\D/g, "").replace(/^0+/, "");
  if (!d) return "";
  const n = (Number(d) / 100).toFixed(2).split(".");
  return `${n[0].replace(/\B(?=(\d{3})+(?!\d))/g, ".")},${n[1]}`;
};
const NEW = () => ({ nome: "", plano_id: null, params: { entrada_tipo: "pct", desconto_tipo: "valor", parc_loteadora_qtd: 1, parc_inter_qtd: 1, parc_ideal_qtd: 1, parc_luh_qtd: 1, prazo: 180, entrada_parcelas: 0 }, res: null });

export default function Orcamento({ simulador = false }) {
  const [sp] = useSearchParams();
  const nav = useNavigate();
  const { user } = useAuth();
  const { leaves, options } = useLeaves();
  const [lid, setLid] = useState(sp.get("l") || "");
  const [loteId, setLoteId] = useState(sp.get("lote") || "");
  const [cli, setCli] = useState(sp.get("cli") || "");
  const resp = useCorretorResp();
  const [corretor, setCorretor] = useState(simulador ? user.id : "");
  const [clientes, setClientes] = useState([]);
  const contato = useContato(sp.get("sol") ? "" : cli);
  const [leads, setLeads] = useState([]);
  const [lots, setLots] = useState([]);
  const [lotsOk, setLotsOk] = useState(false);
  const [valorSim, setValorSim] = useState("");
  const [modo, setModo] = useState(simulador || (sp.get("modo") === "valor" && !sp.get("lote") && !sp.get("sol")) ? "valor" : "lote");
  const vDig = Number(String(valorSim).replace(/\./g, "").replace(",", ".")) || 0;
  const vSim = loteId ? 0 : vDig; // simulação por valor, sem lote
  const vCalc = loteId ? vDig : 0; // com lote: valor informado no lugar do valor do lote (base de toda a conta)
  const [campoVazio, setCampoVazio] = useState(false); // apagou o valor para digitar outro: o campo não volta sozinho ao valor do lote
  const pronto = !!loteId || vSim > 0;
  const [cens, setCens] = useState([NEW()]);
  const [tab, setTab] = useState(0);
  const [sol, setSol] = useState(null);
  const semLotes = !!lid && lotsOk && !sol && lots.length === 0;
  const solId = sp.get("sol");
  const editId = sp.get("de");
  const [editNum, setEditNum] = useState(null);
  const [prod, setProd] = useState(null);
  const lot = prod && prod.id === lid ? { ...leaves.find((l) => l.id === lid), ...prod } : null;
  const calcSeq = useRef(0);
  const censRef = useRef(cens);
  censRef.current = cens;
  const running = useRef(false);
  const pending = useRef(false);
  const [calculando, setCalculando] = useState(false);
  const [calcErro, setCalcErro] = useState("");
  const [validade, setValidade] = useState("");
  const diasVal = Number(lot?.regras?.validade_orcamento_dias || 7);
  const maxVal = new Date(Date.now() + diasVal * 864e5).toISOString().slice(0, 10);
  useEffect(() => { if (lot) setValidade(maxVal); }, [lot?.id]); // eslint-disable-line
  useEffect(() => {
    let alive = true;
    setProd(null);
    lid && api.get(`/loteamentos/${lid}`).then((r) => alive && setProd(r.data)).catch((e) => toast.error(errMsg(e)));
    return () => { alive = false; };
  }, [lid]);
  const reiniciar = () => { calcSeq.current += 1; setCens((cs) => (sol ? [{ ...NEW(), params: { ...cs[0].params, ...NEW().params, entrada_valor: cs[0].params.entrada_valor } }] : [NEW()])); setTab(0); };
  const preenchido = () => !!loteId || !!valorSim || cens.some((x) => x.res || JSON.stringify(x.params) !== JSON.stringify(NEW().params));
  const trocarProduto = (v) => {
    if (v === lid) return;
    if (sol || simulador) { // simulador instalado: sem espelho, troca aqui mesmo
      if (preenchido() && !window.confirm(AVISO_TROCA)) return;
      setLid(v); setLoteId(""); setLots([]); if (sol) setValorSim(""); reiniciar();
      return;
    }
    if (modo === "valor") {
      // por valor informado: fica nesta tela, libera o valor e carrega as regras do novo empreendimento
      if (lid && preenchido() && !window.confirm("Trocar o empreendimento reinicia os campos financeiros e recalcula com as regras do novo empreendimento. Continuar?")) return;
      setLid(v); setLoteId(""); reiniciar();
      return;
    }
    if (!lid && vSim > 0) { setLid(v); setLoteId(""); return; } // valor digitado antes do empreendimento: fica aqui e calcula
    if (preenchido() && !window.confirm(AVISO_ESPELHO)) return;
    irAoEspelho(nav, v, "orcamento", cli, { lid, loteId, valorSim: loteId ? valorSim : "", cli, corretor, cens: cens.map((x) => ({ ...x, res: null })), tab });
  };
  useEffect(() => {
    const d = sp.get("restaurar") && lerRascunho("orcamento");
    if (d) { setLid(d.lid); setLoteId(d.loteId); setValorSim(d.valorSim || ""); setCli(d.cli); setCorretor(d.corretor || ""); setCens(d.cens); setTab(d.tab || 0); }
    const de = sp.get("de");
    de && api.get(`/orcamentos/${de}`).then(({ data: o }) => {
      setEditNum(o.numero); contato.carregar(o); setCorretor(o.corretor_id || "");
      setLid(o.loteamento_id); setLoteId(o.lote_id || ""); setCli(o.cliente_id || (o.lead_id ? `lead:${o.lead_id}` : "")); if (o.simulacao) { setModo("valor"); setValorSim(mascaraBRL(String(Math.round(o.valor_simulacao * 100)))); }
      else setValorSim(mascaraBRL(String(Math.round((Number(o.cenarios[0]?.params?.valor_calculo) || 0) * 100))));
      setCens(o.cenarios.map((c) => ({ ...NEW(), nome: c.nome, auto: !!c.params._nome_auto, params: { ...NEW().params, ...c.params, valor_calculo: undefined }, plano_id: c.plano_id, want: String(c.params.prazo), res: null })));
    }).catch((e) => toast.error(errMsg(e)));
  }, []); // eslint-disable-line
  const trocarLote = (v) => {
    if (v === loteId) return;
    // Por valor informado: o lote entra só com o endereço (quadra e lote); o valor digitado e as condições continuam
    if (modo === "valor" && vDig > 0) { setLoteId(v); setCampoVazio(false); calcSeq.current += 1; return; }
    setLoteId(v); setValorSim(""); setCampoVazio(false); calcSeq.current += 1; // o campo de valor passa a mostrar o valor do lote
    // Lote escolhido aqui: mesma rotina do "Simular" do espelho (começa do zero, com a entrada da tabela do lote)
    if (v && !sol && !editId) { setCens([NEW()]); setTab(0); setSel(null); return; }
    setCens((cs) => cs.map((x) => ({ ...x, res: null, plano_id: null, params: { ...x.params, intermediarias: [], aplicar_desconto_tabela: undefined, parcelas_imob: undefined, parcelas_lot: undefined, ...(x.params.entrada_tipo === "valor" ? { entrada_valor: "" } : {}), ...(x.params.desconto_tipo === "valor" ? { desconto_valor: "" } : {}), ...((x.params.desconto_especial_tipo || "valor") === "valor" ? { desconto_especial_valor: undefined } : {}) } })));
  };
  useEffect(() => {
    solId && api.get(`/solicitacoes/${solId}`).then(({ data }) => {
      setSol(data); setLid(data.loteamento_id); setLoteId((x) => x || data.lote_ids[0]);
      const ent = parseFloat(String(data.condicao.entrada).replace(",", "."));
      const pz = parseInt(data.condicao.prazo, 10);
      setCens([{ ...NEW(), params: { ...NEW().params, ...(ent ? { entrada_valor: ent, entrada_tipo: "pct" } : {}), ...(pz ? { prazo: pz } : {}) } }]);
    }).catch((e) => toast.error(errMsg(e)));
  }, [solId]);
  useEffect(() => { api.get("/people", { params: { tipo: "cliente" } }).then((r) => setClientes(r.data)); api.get("/orcamento-leads").then((r) => setLeads(r.data)).catch(() => {}); }, []);
  useEffect(() => {
    let alive = true;
    setLots([]); setLotsOk(false);
    lid && api.get("/lots", { params: { loteamento_id: lid } }).then((r) => alive && (setLotsOk(true), setLots(r.data.filter((x) => (sol ? sol.lote_ids.includes(x.id) : x.status === "disponivel" || (x.status === "reservado" && [user.id, corretor].includes(x.reserva?.corretor_id)))))));
    return () => { alive = false; };
  }, [lid, user.id, sol, corretor]);
  const uniq = lot?.motor === "unique";
  const paramsKey = JSON.stringify(cens.map((c) => (uniq ? { ...c.params, plano_id: c.plano_id } : c.params)));
  const rodarRef = useRef(null);
  const rodar = async (seq) => {
    if (!lid || !pronto || !lot) return;
    if (running.current) { pending.current = true; return; }
    running.current = true; pending.current = false;
    setCalculando(true);
    const snap = censRef.current;
    let out = null;
    try {
      out = await Promise.all(snap.map((c) => api.post("/calc", { loteamento_id: lid, lote_id: loteId || null, valor_simulacao: vSim > 0 ? vSim : null, params: { ...c.params, valor_calculo: vCalc || undefined, ...(uniq && c.plano_id ? { plano_id: c.plano_id } : {}), cliente_nascimento: clientes.find((x) => x.id === cli)?.data_nascimento } }).then((r) => r.data)));
      setCalcErro("");
    } catch (e) { setCalcErro(`Não foi possível recalcular: ${errMsg(e)}. Valores anteriores mantidos.`); }
    running.current = false;
    if (pending.current) { setCalculando(false); rodarRef.current(calcSeq.current); return; }
    setCalculando(false);
    if (!out || seq !== calcSeq.current) return;
    setCens((cs) => cs.map((c, i) => {
        if (!out[i]) return c;
        const pre = !editId && !sol && !c.prefill && (c.params.entrada_valor === "" || c.params.entrada_valor == null) && out[i].entrada_pct_tabela != null;
        if (pre) return { ...c, prefill: true, params: { ...c.params, entrada_tipo: "pct", entrada_valor: String(out[i].entrada_pct_tabela) } };
        const pl = out[i]?.planos || [];
        const want = lot?.motor === "unique" ? String(c.params.prazo) : null;
        const mudou = want && want !== c.want;
        const keep = pl.some((x) => x.id === c.plano_id) && !mudou ? c.plano_id : null;
        return { ...c, prefill: true, res: out[i], want, plano_id: keep || pl.find((x) => x.id === want)?.id || pl.find((x) => x.id === String(c.params.prazo))?.id || pl[0]?.id };
      }));
  };
  rodarRef.current = rodar;
  useEffect(() => {
    if (!lid || !pronto || !lot) return;
    const seq = ++calcSeq.current;
    const t = setTimeout(() => rodar(seq), 350);
    return () => clearTimeout(t);
  }, [lid, loteId, vSim, vCalc, paramsKey, cli, !!lot]); // eslint-disable-line
  const mudarModo = (m) => {
    if (m === modo) return;
    setModo(m);
    if (m === "valor" && loteId) return; // lote já escolhido: o endereço fica, é só digitar o valor
    if (m === "valor") { setLoteId(""); } else { setValorSim(""); }
    reiniciar();
  };
  const mudarValor = (v) => {
    const limpo = mascaraBRL(v);
    setCampoVazio(!limpo);
    if (limpo === valorSim) return;
    setValorSim(limpo); calcSeq.current += 1;
    setCens((cs) => cs.map((x) => ({ ...x, res: null, plano_id: null, params: { ...x.params, intermediarias: [], aplicar_desconto_tabela: undefined, parcelas_imob: undefined, parcelas_lot: undefined, ...(x.params.entrada_tipo === "valor" ? { entrada_valor: "" } : {}), ...(x.params.desconto_tipo === "valor" ? { desconto_valor: "" } : {}), ...((x.params.desconto_especial_tipo || "valor") === "valor" ? { desconto_especial_valor: undefined } : {}) } })));
  };
  const imprimir = async () => {
    try {
      const r = await api.post("/imprimir/orcamento", corpo(true), { responseType: "blob" }); // mesmo arquivo do IMPRIMIR (com rodapé); só baixa
      const a = document.createElement("a"); a.href = URL.createObjectURL(r.data); a.download = nomeArquivo(r, "Orcamento.pdf"); a.click();
    } catch (e) { toast.error(e.response?.data instanceof Blob ? JSON.parse(await e.response.data.text()).detail : errMsg(e)); }
  };
  const gradeRef = useRef(null);
  const [largParams, setLargParams] = useState(() => Number(localStorage.getItem("orc_larg_params")) || LARG_PADRAO);
  const mudarLarg = (w) => { const max = Math.max(LARG_MIN, (gradeRef.current?.clientWidth || 1200) - 360); const v = Math.round(Math.min(max, Math.max(LARG_MIN, w))); setLargParams(v); localStorage.setItem("orc_larg_params", String(v)); };
  const arrastarDivisor = (e) => {
    e.preventDefault();
    const x0 = e.clientX, w0 = largParams;
    const mover = (ev) => mudarLarg(w0 + ev.clientX - x0);
    const soltar = () => { window.removeEventListener("pointermove", mover); window.removeEventListener("pointerup", soltar); document.body.style.cursor = ""; };
    document.body.style.cursor = "col-resize";
    window.addEventListener("pointermove", mover); window.addEventListener("pointerup", soltar);
  };
  const upd = (i, patch) => setCens((cs) => cs.map((c, j) => (j === i ? { ...c, ...patch } : c)));
  const loteSel = lots.find((x) => x.id === loteId);
  const valorLote = Number(cens[tab]?.res?.valor_lote ?? (lot?.motor === "casas_vale" ? 0 : loteSel?.valor_final)) || 0;
  const difValor = vCalc > 0 && valorLote > 0 ? Math.round((vCalc - valorLote) * 100) / 100 : 0;
  const campoValor = valorSim || (loteId && !campoVazio && valorLote > 0 ? mascaraBRL(String(Math.round(valorLote * 100))) : "");
  const nomeC = (x) => (x.auto === false ? x.nome : nomeAuto({ lot, lote: loteSel, valorSim: vSim, p: x.params, res: x.res, planoId: x.plano_id }) || x.nome);
  const chaves = cens.map(chaveCen);
  const repetido = (i) => chaves.indexOf(chaves[i]) !== i;
  const [sel, setSel] = useState(null);
  const marcados = cens.map((_, i) => !sel || sel[i] !== false);
  const corpo = (soMarcados) => ({ cliente_id: sol || cli.startsWith("lead:") ? null : cli, lead_id: !sol && cli.startsWith("lead:") ? cli.slice(5) : null, solicitacao_id: sol?.id || null, corretor_id: sol ? null : corretor || null, loteamento_id: lid, lote_id: loteId || null, valor_simulacao: vSim > 0 ? vSim : null, validade: validade || null, ...contato.corpo(), cenarios: cens.map((c, i) => ({ nome: nomeC(c) || `Cenário ${i + 1}`, params: { ...c.params, valor_calculo: vCalc || undefined, _nome_auto: c.auto !== false }, plano_id: c.plano_id })).filter((_, i) => !soMarcados || marcados[i]) });
  // Salva e devolve a simulação gravada; extra sobrepõe campos (envio no WhatsApp liga ao lead recém-cadastrado).
  const salvarBase = async (extra = {}) => {
    const body = { ...corpo(), atualizar_cadastro: await contato.salvar(), ...extra };
    const { data } = editId ? await api.put(`/orcamentos/${editId}`, body) : await api.post("/orcamentos", body);
    const ir = () => (simulador ? null : nav(sol ? `/solicitacoes?abrir=${sol.id}` : `/orcamentos/${data.id}`));
    return { ...data, ir };
  };
  const [salvando, setSalvando] = useState(false);
  const avisoPedido = (data) => `Pedido de autorização enviado ao gerente (simulação #${data.numero}). ${simulador ? "Depois de aprovada, baixe o PDF em Simulações, no sistema." : "Você recebe um aviso quando ele decidir."}`;
  const save = async () => {
    if (salvando) return;
    setSalvando(true);
    try {
      const data = await salvarBase();
      toast.success(data.status === "aguardando_desconto" ? avisoPedido(data) : editId ? `Simulação #${data.numero} atualizada` : simulador ? `Simulação #${data.numero} salva no sistema` : "Simulação salva");
      data.ir();
    } catch (e) { toast.error(errMsg(e)); } finally { setSalvando(false); }
  };
  // simulador instalado: salva no sistema e baixa o PDF (sem WhatsApp)
  const salvarPdf = async () => {
    try {
      const data = await salvarBase();
      if (data.status !== "valido") { toast.success(avisoPedido(data)); return; }
      toast.success(`Simulação #${data.numero} salva no sistema`);
      await imprimir();
    } catch (e) { toast.error(errMsg(e)); }
  };
  const salvarEnvio = async (extra) => {
    const data = await salvarBase(extra);
    if (data.status !== "valido") { toast.success(avisoPedido(data)); data.ir(); return null; }
    return data;
  };
  const clienteEnvio = (() => {
    if (!cli || sol) return null;
    const x = cli.startsWith("lead:") ? leads.find((l) => l.id === cli.slice(5)) : clientes.find((l) => l.id === cli);
    return { id: cli, nome: x?.nome || "", telefone: contato.c.whatsapp || x?.telefone || x?.whatsapp || "" };
  })();
  const localEnvio = vSim > 0 || !loteSel ? "" : `${lot?.organizacao || "Quadra"} ${loteSel.quadra} · Lote ${loteSel.lote}`;
  const bloqueioSalvar = (resp.obrigatorio && !sol && !corretor) || !lid || !pronto || cens.some((x, k) => x.res?.erros?.length || repetido(k));
  const pedeAprov = cens.some((x) => x.res?.desconto_requer_aprovacao); // crítica ou desconto acima do limite: só segue com a autorização do gerente
  const c = cens[tab];
  return (
    <div data-testid="orcamento-page">
      <PageHead title={simulador ? "Simulador" : editId ? `Editar simulação${editNum ? ` #${editNum}` : ""}` : "Nova simulação"} sub={simulador ? "Simule pelo valor do lote. O que salvar fica no sistema." : "Entrada em R$ ou %, desconto, parcelas e até 4 cenários comparados."}>
        {!simulador && <Button variant="outline" className="rounded-full" onClick={() => window.open("/simulador", "_blank")} data-testid="orcamento-instalar-simulador"><Download className="mr-1 h-4 w-4" />Instalar simulador</Button>}
        {editId && <Button variant="outline" className="rounded-full" onClick={() => nav(`/orcamentos/${editId}`)} data-testid="orcamento-cancelar-edicao">Cancelar</Button>}
        {!simulador && <ImprimirBtn path="/imprimir/orcamento" body={() => corpo(true)} disabled={pedeAprov || !lid || !pronto || !marcados.some(Boolean) || cens.some((x) => !x.res || x.res.erros?.length)} testid="orcamento-imprimir-btn" nomePdf="Orcamento.pdf" />}
        <Button variant="outline" className="rounded-full" onClick={simulador ? salvarPdf : imprimir} disabled={pedeAprov || !lid || !pronto || !marcados.some(Boolean) || cens.some((x) => !x.res || x.res.erros?.length)} data-testid="orcamento-baixar-pdf-btn">{simulador ? "Salvar em PDF" : "Baixar PDF"}</Button>
        <Button className="rounded-full" onClick={save} disabled={(resp.obrigatorio && !sol && !corretor) || !lid || !pronto || cens.some((x, i) => x.res?.erros?.length || repetido(i))} data-testid="orcamento-save-btn">{pedeAprov ? PEDIR : "Salvar simulação"}</Button>
      </PageHead>
      <Card className={`mb-6 grid gap-4 ${simulador ? "md:grid-cols-2" : "md:grid-cols-3"}`}>
        {simulador ? null : sol ? <div data-testid="orc-solicitacao-info"><p className="text-xs uppercase text-muted-foreground">Solicitação #{sol.numero} · {sol.corretor_nome}</p><p className="font-semibold">{sol.cliente_nome}</p>
          <p className="text-xs text-muted-foreground">{[sol.condicao.entrada && `entrada ${sol.condicao.entrada}`, sol.condicao.prazo && `prazo ${sol.condicao.prazo}`, sol.condicao.observacoes].filter(Boolean).join(" · ")}</p></div>
          : <div className="space-y-3"><CorretorResp dados={resp} value={corretor} onChange={setCorretor} testid="orc-corretor-select" /><ClienteSelect value={cli} onChange={setCli} clientes={clientes} leads={leads} label="Lead ou cliente (opcional)" testid="orc-cliente-select" />{cli ? <button type="button" className="text-[11px] text-muted-foreground underline" onClick={() => setCli("")} data-testid="orc-cliente-limpar">Simular sem cliente</button> : <p className="text-[11px] text-muted-foreground" data-testid="orc-sem-cliente-hint">Sem cliente: a simulação sai sem nome. Pode escolher depois, ao editar.</p>}{cli && <ContatoCampos k={contato} />}</div>}
        <div className="space-y-3">
          {!sol && !editId && !simulador && <div className="flex flex-wrap gap-2" data-testid="orc-modo">
            {[["lote", simulador ? "Por lote" : "Por lote (espelho)"], ["valor", "Por valor informado"]].map(([k, l]) => (
              <button key={k} type="button" onClick={() => mudarModo(k)} data-testid={`orc-modo-${k}`} className={`rounded-full border px-3 py-1 text-xs font-semibold transition-colors ${modo === k ? "bg-primary text-white" : "bg-card"}`}>{l}</button>))}
          </div>}
          <NativeSelect label={simulador ? "Empreendimento" : modo === "valor" ? "Empreendimento (obrigatório)" : "Loteamento / subdivisão"} value={lid} onChange={trocarProduto} options={options} testid="orc-loteamento-select" />
          {(!sol || loteId) && <Field label={modo === "valor" ? "Valor do lote (R$)" : "Valor para cálculo (R$)"}>
            <Input inputMode="numeric" value={campoValor ? `R$ ${campoValor}` : ""} onChange={(e) => mudarValor(e.target.value)} onBlur={() => setCampoVazio(false)} placeholder="R$ 0,00" data-testid="orc-valor-simulacao" />
            {!lid && vSim > 0 && <p className="mt-1 text-[11px] text-muted-foreground" data-testid="orc-valor-simulacao-bloqueado">Escolha o empreendimento para calcular</p>}
            {difValor !== 0 ? <div className="mt-1 text-[11px]" data-testid="orc-valor-diferenca">
              <p>Valor do lote: <b className="tabular">{brl(valorLote)}</b></p>
              <p className={difValor < 0 ? "font-semibold text-red-700" : "font-semibold text-emerald-800"}>{`Diferença: ${brl(Math.abs(difValor))} ${difValor < 0 ? "a menos" : "a mais"} (${(Math.abs(difValor) / valorLote * 100).toLocaleString("pt-BR", { maximumFractionDigits: 2 })}%)`}</p>
              <p className="text-muted-foreground">Toda a conta usa o valor informado. <button type="button" className="font-semibold text-primary underline" onClick={() => { mudarValor(""); setCampoVazio(false); }} data-testid="orc-valor-voltar">Voltar ao valor do lote</button></p>
            </div> : loteId && <p className="mt-1 text-[11px] text-muted-foreground" data-testid="orc-valor-do-lote">Valor do lote. Digite outro valor para calcular por ele.</p>}
          </Field>}
        </div>
        {lot && pronto && <p className="text-sm font-semibold" data-testid="orc-validade">Válido até {(() => { const d = new Date(); return new Date(d.getFullYear(), d.getMonth() + 1, 0).toLocaleDateString("pt-BR"); })()} (último dia do mês da emissão)</p>}
        {!simulador && <div>
        <NativeSelect label={modo === "valor" ? "Lote (opcional)" : "Lote"} value={loteId} onChange={trocarLote} disabled={semLotes} options={lots.map((x) => ({ value: x.id, label: `${lot?.organizacao || ""} ${x.quadra} · Lote ${x.lote}${tamLote(x.area)} — ${brl(x.valor_final)}${x.status === "reservado" ? " (reservado por você)" : ""}` }))} testid="orc-lote-select" />
          {semLotes && <p className="mt-1 text-[11px] text-amber-800" data-testid="orc-sem-lotes">Sem lotes disponíveis no espelho – informe o valor para calcular</p>}
          {modo === "valor" ? !loteId && <p className="mt-1 text-[11px] text-muted-foreground" data-testid="orc-lote-bloqueado">Sem lote, a simulação sai sem o endereço. Escolha o lote para mostrar quadra e lote, mantendo o valor informado.</p>
            : vSim > 0 && !semLotes && <p className="mt-1 text-[11px] text-muted-foreground" data-testid="orc-lote-bloqueado">Ao escolher um lote, o valor passa a ser o do lote</p>}
        </div>}
      </Card>
      {vSim > 0 && !simulador && <div className="mb-4 rounded-lg border-2 border-dashed border-amber-400 bg-amber-50 px-4 py-2 text-sm font-semibold text-amber-900" data-testid="orc-simulacao-banner">POR VALOR INFORMADO – sem lote · {lot?.nome || options.find((o) => o.value === lid)?.label || ""} · {brl(vSim)}. Pode ser salva e enviada; para proposta ou reserva, escolha o lote.</div>}
      {lot && !pronto && !sol && !semLotes && (modo === "valor" || !loteId) && (
        <Card className="mb-4 space-y-3" data-testid="orc-sem-valor">
          <p className="text-sm font-semibold text-amber-900" data-testid="orc-informe-valor">{simulador ? "Informe o valor do lote para calcular" : modo === "valor" ? "Informe o valor para calcular" : "Escolha o lote ou informe o valor para calcular"}</p>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">{["Valor base", "Valor final", "Entrada / ato", "Saldo / financiamento"].map((k) => <div key={k} className="rounded-lg bg-secondary p-3"><p className="text-[10px] uppercase text-muted-foreground">{k}</p><p className="font-mono text-lg" data-testid={`orc-vazio-${k.split(" ")[0].toLowerCase()}`}>—</p></div>)}</div>
          {!simulador && <p className="text-xs text-muted-foreground" data-testid="orc-bloqueio-msg">Salvar, imprimir e gerar proposta ficam bloqueados até informar o valor.</p>}
        </Card>)}
      {lot && pronto && (
        <>
          <div className="mb-4 flex flex-wrap items-center gap-2">
            {cens.map((x, i) => (
              <span key={i} className="flex items-center gap-1">
                {cens.length > 1 && <input type="checkbox" checked={marcados[i]} onChange={(e) => setSel(cens.map((_, j) => (j === i ? e.target.checked : marcados[j])))} title="Incluir na impressão" data-testid={`cenario-imprimir-${i}`} />}
                <button onClick={() => setTab(i)} data-testid={`cenario-tab-${i}`} className={`rounded-full border px-4 py-1.5 text-sm font-semibold ${tab === i ? "bg-primary text-white" : "bg-card"} ${repetido(i) ? "border-red-500" : ""}`}>Cenário {i + 1} – {nomeC(x) || "…"}</button>
              </span>
            ))}
            <Button size="sm" variant="outline" className="rounded-full" disabled={cens.length >= 4} title={cens.length >= 4 ? "Limite de 4 cenários por simulação" : ""} onClick={() => { setCens([...cens, { ...NEW(), params: { ...NEW().params, urba_avista: c.params.urba_avista || !!c.params.desconto_especial } }]); setSel(null); setTab(cens.length); }} data-testid="cenario-add-btn"><Plus className="h-3 w-3" /> Novo cenário</Button>
            <Button size="sm" variant="outline" className="rounded-full" disabled={cens.length >= 4} onClick={() => { setCens([...cens, { ...c, auto: true, res: null, prefill: true }]); setSel(null); setTab(cens.length); }} data-testid="cenario-duplicar-btn">Duplicar cenário</Button>
            {cens.length > 1 && <Button size="sm" variant="ghost" className="text-destructive" onClick={() => { setCens(cens.filter((_, j) => j !== tab)); setSel(null); setTab(0); }} data-testid="cenario-excluir-btn">Excluir cenário</Button>}
            {cens.length >= 4 && <span className="text-xs text-muted-foreground" data-testid="cenario-limite">Limite de 4 cenários por simulação</span>}
          </div>
          {repetido(tab) && <p className="mb-3 rounded-lg bg-red-50 p-2 text-sm font-semibold text-red-800" data-testid="cenario-repetido">Este cenário já existe — altere a condição ou exclua-o.</p>}
          <div ref={gradeRef} className="grid grid-cols-1 gap-6 xl:grid-cols-[var(--col-params)_16px_minmax(0,1fr)] xl:gap-0" style={{ "--col-params": `${largParams}px` }}>
            <Card className="h-fit min-w-0 space-y-4">
              <TextField label="Nome da simulação / cenário" value={nomeC(c)} onChange={(v) => upd(tab, { nome: v, auto: false })} testid="cenario-nome-input" />
              {c.auto === false && <button type="button" className="-mt-3 text-xs font-semibold text-primary underline" onClick={() => upd(tab, { auto: true })} data-testid="cenario-nome-restaurar">Restaurar nome automático</button>}
              <Params simulador={simulador} key={!sol && !editId ? loteId || "sem-lote" : "fixo"} motor={lot.motor} regras={lot.regras} p={c.params} res={c.res} set={(params, reset) => {
                if (JSON.stringify(params) === JSON.stringify(c.params)) return;
                if (reset && FIN_KEYS.every((k) => String(params[k] ?? "") === String(c.params[k] ?? ""))) reset = false;
                if (reset) {
                  const keep = lot.motor === "unique" ? { plano_facil: params.plano_facil, entrada_parcelas: params.entrada_parcelas, urba_avista: params.urba_avista, intermediarias: params.intermediarias, prazo: params.prazo } : {};
                  upd(tab, { params: { ...params, ...DEFAULTS, prazo: lot.regras?.prazo_max || 180, ...keep, parcelas_imob: undefined, parcelas_lot: undefined, data_financiamento: undefined } }); // nova entrada/desconto muda o valor de cada parte: o parcelamento manual antigo não vale mais
                  toast.info("Condições recalculadas com a nova entrada/desconto", { id: "recalc", duration: 2500 });
                } else {
                  const soPrazo = Object.keys({ ...params, ...c.params }).every((k) => ["prazo", "intermediarias", "parcelas_imob", "parcelas_lot", "data_financiamento"].includes(k) || JSON.stringify(params[k]) === JSON.stringify(c.params[k]));
                  upd(tab, { params: soPrazo ? params : { ...params, parcelas_imob: undefined, parcelas_lot: undefined } });
                }
              }} />
            </Card>
            <div role="separator" aria-orientation="vertical" title="Arraste para alargar ou estreitar as colunas (duplo clique volta ao padrão)" onPointerDown={arrastarDivisor} onDoubleClick={() => mudarLarg(LARG_PADRAO)} className="group hidden cursor-col-resize touch-none select-none justify-center xl:flex" data-testid="divisor-colunas"><span className="mt-6 h-16 w-1.5 rounded-full bg-border transition-colors group-hover:bg-primary" /></div>
            <div className="min-w-0 space-y-4">
              {calculando && <p className="flex items-center gap-2 text-xs text-muted-foreground" data-testid="calc-calculando"><span className="h-2 w-2 animate-pulse rounded-full bg-primary" />calculando…</p>}
              {calcErro && <p className="rounded-lg bg-amber-50 p-2 text-xs text-amber-900" data-testid="calc-erro-rede">{calcErro}</p>}
              <PedirAprovacao cens={cens} nome={nomeC} onPedir={save} busy={salvando} disabled={bloqueioSalvar || calculando} />
              {c.res?.descontos_tabela?.length > 0 && <DescTabela on={c.params.aplicar_desconto_tabela !== false} set={(v) => upd(tab, { params: { ...c.params, aplicar_desconto_tabela: v, parcelas_imob: undefined, parcelas_lot: undefined } })} />}
              <div className={calculando ? "opacity-70 transition-opacity" : "transition-opacity"}><CalcResult novo r={c.res} plano={c.plano_id} enxuto={lot?.motor === "unique"} onPlano={(id) => id !== c.plano_id && upd(tab, { plano_id: id })} /></div>
              {c.res && <EntradaDestaque r={c.res} />}
              {c.res && !c.res.erros?.filter((e) => !(c.res.erros_parcelas || []).includes(e)).length && <PlanoEscolhido r={c.res} plano={c.plano_id} ordem={ordemPlano} onPlano={(id) => id !== c.plano_id && upd(tab, { plano_id: id })} />}
              {simulador && c.res && !c.res.erros?.length && <Card className="space-y-2 p-4" data-testid="simulador-pdf"><h4 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">PDF da simulação</h4><Button className="min-h-[46px] w-full rounded-xl" onClick={salvarPdf} disabled={pedeAprov || bloqueioSalvar || calculando} data-testid="simulador-salvar-pdf">Salvar em PDF</Button><p className="text-[11px] text-muted-foreground">Salva a simulação no sistema e baixa o PDF para enviar ao cliente.</p></Card>}
              {!simulador && c.res && !c.res.erros?.length && <EnviarSimulacao r={c.res} p={c.res.planos?.find((x) => x.id === c.plano_id) || c.res.planos?.[0]} produto={lot?.nome || ""} local={localEnvio} lid={lid} cliente={clienteEnvio} bloqueado={pedeAprov} podeSalvar={!bloqueioSalvar && !calculando} salvar={salvarEnvio} baixarPdf={imprimir} />}
              {c.res && <ParcelasImob pedeAutorizacao res={c.res} regras={lot?.regras} value={c.params.parcelas_imob} onChange={(v) => upd(tab, { params: { ...c.params, parcelas_imob: v, data_financiamento: undefined } })} />}
              {c.res && <ParcelasImob pedeAutorizacao tipo="lot" res={c.res} regras={lot?.regras} value={c.params.parcelas_lot} onChange={(v) => upd(tab, { params: { ...c.params, parcelas_lot: v, data_financiamento: undefined } })} />}
              {c.res && !c.res.erros?.length && <EvolucaoParcela p={c.res.planos?.find((x) => x.id === c.plano_id) || c.res.planos?.[0]} />}
              <BarraParcela rotulo={pedeAprov ? "Pedir autorização" : "Salvar"} semMenu={simulador} r={c.res} plano={c.plano_id} calculando={calculando} onSalvar={save} salvarDisabled={(resp.obrigatorio && !sol && !corretor) || !lid || !pronto || cens.some((x, k) => x.res?.erros?.length || repetido(k))} />
              {c.res?.planos?.length > 0 && <div className="h-20 xl:hidden" aria-hidden="true" />}
            </div>
          </div>
          {c.res && !c.res.erros?.length && <Card className="mt-6 hidden p-5 xl:block"><LinhaDoTempo horizontal r={c.res} p={c.res.planos?.find((x) => x.id === c.plano_id) || c.res.planos?.[0]} /></Card>}
          {c.res && <div className="mt-4 hidden justify-end xl:flex"><Button className="rounded-full px-8" onClick={save} disabled={bloqueioSalvar} data-testid="orcamento-save-btn-fim">{pedeAprov ? PEDIR : "Salvar simulação"}</Button></div>}
          {cens.length > 1 && (
            <Card className="mt-6 overflow-x-auto" data-testid="cenarios-comparacao">
              <h3 className="mb-3 font-display text-lg font-semibold">Comparação de cenários</h3>
              <table className="w-full text-sm">
                <thead className="text-left text-xs uppercase text-muted-foreground"><tr><th></th>{cens.map((x, i) => <th key={i} className="px-3">{nomeC(x) || `Cenário ${i + 1}`}</th>)}</tr></thead>
                <tbody className="tabular">
                  {[["Valor final", (r) => brl(r?.valor_final)], ["Entrada", (r) => brl(r?.entrada?.total)], ["Ato Urba", atoUrba], ["Saldo", (r) => brl(r?.saldo)]].map(([k, f]) => (
                    <tr key={k} className="border-t" data-testid={`cmp-linha-${k}`}><td className="py-2 font-medium">{k}</td>{cens.map((x, i) => { const v = f(x.res); return <td key={i} className={`px-3 ${new Set(cens.map((y) => f(y.res))).size > 1 && v !== "—" ? "font-bold" : ""}`}>{v}</td>; })}</tr>
                  ))}
                  <tr className="border-t align-top" data-testid="cmp-linha-parcelas-entrada"><td className="py-2 font-medium">Parcelas da entrada</td>{cens.map((x, i) => { const e = linhasEntrada(x.res?.entrada?.quadro); return <td key={i} className="px-3 py-2" data-testid={`cmp-parcelas-entrada-${i}`}>{e ? <>{e.lin.map((l) => <p key={l.k} className="text-xs">{l.rot} – <b>{l.total}</b> <span className="text-[11px] text-muted-foreground">{l.comp}</span></p>)}<p className="mt-1 text-xs font-bold">TOTAL DA ENTRADA – {e.total} <span className="text-[11px] font-normal text-muted-foreground">{e.comp}</span></p></> : "—"}</td>; })}</tr>
                  <tr className="border-t"><td className="py-2 font-medium">Plano escolhido</td>{cens.map((x, i) => { const p = x.res?.planos?.find((y) => y.id === x.plano_id); return <td key={i} className="px-3">{p ? `${p.nome}: ${p.series.map((s) => `${s.qtd}×${brl(s.valor)}`).join(" + ")}` : "-"}</td>; })}</tr>
                </tbody>
              </table>
            </Card>
          )}
        </>
      )}
    </div>
  );
}
