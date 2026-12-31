import { comMarca } from "@/src/marca";
import { useEffect, useRef, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useLocalSearchParams } from "expo-router";
import { Plus, X } from "lucide-react-native";
import { brl } from "@/src/format";
import { C, F } from "@/src/theme";
import { Btn, Chip, DateInput, Input, Select, Toggle, s, todayISO } from "@/src/ui";
import { MoneyInput, converter } from "@/src/components/RodadaCrm";
import { limiteCorretor } from "@/src/desconto";

/** Botânico: parcelas da entrada (GRUPOCAP e imobiliária) só de 1 a 6. */
const maxParcBot = (m: any) => Math.max(1, Math.min(6, Number(m) || 6));
const opcoesParc = (n: number) => Array.from({ length: n }, (_, i) => ({ value: String(i + 1), label: String(i + 1) }));
const TIPOS = ["Boleto", "Pix", "Transferência", "Cartão", "Cheque"];
const n = (v: any) => (v === "" || v == null ? "" : String(v));
const FIN_KEYS = ["entrada_valor", "entrada_tipo", "desconto_valor", "desconto_tipo"];
export { FIN_KEYS };
export const FIN_DEFAULTS = { parc_loteadora_qtd: 1, parc_inter_qtd: 1, parc_ideal_qtd: 1, parc_luh_qtd: 1, entrada_parcelas: 0, intermediarias: [], plano_facil: false, sinal_parcelas: "", parc_entrada_qtd: "", entrada_maior: false, entrada_maior_valor: "" };

function Seg({ value, onChange, opts, testID, disabled }: { value: string; onChange: (v: string) => void; opts: [string, string][]; testID: string; disabled?: boolean }) {
  return <View style={[st.seg, disabled && { opacity: 0.5 }]}>{opts.map(([v, l]) => <Pressable key={v} disabled={disabled} onPress={() => onChange(v)} testID={`${testID}-${v}`} style={[st.segBtn, value === v && st.segOn]}><Text style={[st.segTxt, value === v && st.segTxtOn]}>{l}</Text></Pressable>)}</View>;
}

const pctTxt = (v: number) => String(+Number(v).toFixed(2)).replace(".", ",");

function AtoImob({ p, set, res }: { p: any; set: (x: any, reset?: boolean) => void; res?: any }) {
  const e = res?.entrada;
  const [erro, setErro] = useState("");
  useEffect(() => { if (e?.ato_imob_ajustado && e.ato_imob_max != null) set({ ...p, ato_imob_tipo: "valor", ato_imob_valor: String(e.ato_imob_max) }); }, [e?.ato_imob_ajustado, e?.ato_imob_max]); // eslint-disable-line
  if (!e?.ato_imob_visivel) return null;
  const tipo = p.ato_imob_tipo || "pct";
  const base = Number(e.ato_imob_base || 0);
  const max = Number(e.ato_imob_max || 0);
  const mudar = (v0: string) => {
    const v = v0.replace(",", ".");
    const x = Number(v);
    const val = v === "" ? null : tipo === "pct" ? (base * x) / 100 : x;
    if (val != null && (Number.isNaN(x) || x < 0 || val > max + 0.005)) { setErro(`O Ato Imob não pode ser maior que a comissão da imobiliária (${brl(max)})`); return; }
    setErro(""); set({ ...p, ato_imob_valor: v });
  };
  return (
    <View style={{ gap: 4 }} testID="param-ato-imob-box">
      <View style={s.row}>
        {tipo === "valor" ? <MoneyInput style={s.flex} label="ATO IMOB" editable={!e.ato_imob_travado} value={p.ato_imob_valor ?? ""} onChange={mudar} testID="param-ato-imob" />
          : <Input style={s.flex} label="ATO IMOB" keyboardType="numeric" editable={!e.ato_imob_travado} value={p.ato_imob_valor ?? ""} placeholder={String(e.ato_imob_pct ?? "")} onChange={mudar} testID="param-ato-imob" />}
        <View style={{ paddingTop: 20 }}><Seg value={tipo} onChange={(t: string) => { setErro(""); set({ ...p, ato_imob_tipo: t, ato_imob_valor: t === tipo ? p.ato_imob_valor : converter(p.ato_imob_valor, tipo, base) }); }} opts={[["pct", "%"], ["valor", "R$"]]} testID="param-ato-imob-tipo" /></View>
      </View>
      {erro ? <Text style={[s.p, { color: C.error }]} testID="param-ato-imob-erro">{erro}</Text>
        : <Text style={[s.p, s.muted]} testID="param-ato-imob-calc">{e.ato_imob_travado ? "Sem parcelamento da entrada da Urba: comissão da imobiliária paga integralmente no ato" : `${brl(e.ato_imob)} · ${String(e.ato_imob_pct ?? 0).replace(".", ",")}% · máx. ${brl(max)}${e.comissao_parcelas?.length ? ` · restante ${e.comissao_parcelas.length} × ${brl(e.comissao_parcelas[0])}` : ""}${e.ato_imob_ajustado ? " (ajustado para o máximo)" : ""}`}</Text>}
    </View>
  );
}

const SEM_ESP = { desconto_especial: undefined, desconto_especial_valor: undefined, desconto_especial_tipo: undefined };
/** Unique: desconto digitado à mão, no mesmo formato do automático; entra no lugar dele (entrada menor ou outra condição) e depende da autorização do gerente, menos para quem tem a função. */
function DescontoEspecial({ p, set, res, autoAoDesligar }: { autoAoDesligar: boolean; p: any; set: (x: any, reset?: boolean) => void; res?: any }) {
  const on = !!p.desconto_especial, tipo = p.desconto_especial_tipo || "valor";
  const val = (v: string) => set({ ...p, desconto_especial_valor: v.replace(",", ".") });
  return (
    <View style={st.ro} testID="param-desconto-especial-box">
      <Text style={s.label}>Desconto especial</Text>
      <Toggle label="Aplicar desconto especial" value={on} onChange={(v: boolean) => set({ ...p, ...SEM_ESP, ...(v ? { desconto_especial: true, desconto_especial_tipo: tipo, urba_avista: false, desconto_abaixo_min: undefined } : { urba_avista: autoAoDesligar }) })} testID="param-desconto-especial" />
      {on && <View style={s.row}>
        {tipo === "pct" ? <Input style={s.flex} label="Desconto" keyboardType="numeric" value={n(p.desconto_especial_valor)} onChange={val} placeholder="0" testID="param-desconto-especial-valor" />
          : <MoneyInput style={s.flex} label="Desconto" value={n(p.desconto_especial_valor)} onChange={(v: string) => set({ ...p, desconto_especial_valor: v })} testID="param-desconto-especial-valor" />}
        <View style={{ paddingTop: 20 }}><Seg value={tipo} onChange={(t: string) => { if (t !== tipo) set({ ...p, desconto_especial_tipo: t, desconto_especial_valor: converter(p.desconto_especial_valor, tipo, res?.valor_base) }); }} opts={[["valor", "R$"], ["pct", "%"]]} testID="param-desconto-especial-tipo" /></View>
      </View>}
      {on && res?.desconto_especial > 0 && <Text style={[s.p, s.bold]} testID="param-desconto-especial-calc">{`${brl(res.desconto_especial)} (${pctTxt(res.desconto_especial_pct || 0)}%)`}</Text>}
      <Text style={[s.p, on ? { color: C.warning } : s.muted]} testID="param-desconto-especial-hint">{on ? `${res?.desconto_especial_livre ? "Fora do padrão: você está autorizado(a), fica só o alerta." : "Só com autorização do gerente."} Entra no lugar do desconto automático.` : res?.desconto_especial_livre ? "Para entrada menor ou outra condição. Entra no lugar do automático." : "Para entrada menor ou outra condição, com autorização do gerente. Entra no lugar do automático."}</Text>
    </View>
  );
}

/** set(params, reset): reset = true quando entrada/desconto mudam (reinicia os demais campos financeiros). res = último cálculo (Unique: % efetivo do Ato Urba e Desconto Urba). */
export function Params({ motor, regras, p, set, res }: { motor: string; regras: any; p: any; set: (x: any, reset?: boolean) => void; res?: any }) {
  const uni = motor === "unique";
  const uRef = Number(regras?.entrada_urba_pct ?? 3);
  // % do Ato Urba: do cálculo; antes dele, do campo (vazio = padrão); em R$ sem cálculo ainda = desconhecido.
  const atoPct: number | null = res?.entrada?.urba_pct ?? (p.entrada_tipo !== "valor" ? Number(p.entrada_valor === "" || p.entrada_valor == null ? uRef : p.entrada_valor) : null);
  const podeAvista = atoPct != null && atoPct >= uRef - 1e-9;
  const abDisp = !!res?.entrada?.abater_disponivel;
  const abMax = Math.max(...((regras?.faixas_desconto || [{ entrada: 10 }]).map((f: any) => Number(f.entrada))));
  useEffect(() => { if (uni && p.abater_comissao && res?.entrada && !res.entrada.abater_disponivel) set({ ...p, abater_comissao: false }); }, [res]); // eslint-disable-line react-hooks/exhaustive-deps
  // Unique: Ato Urba abaixo do % mínimo → À VISTA desliga (e fica bloqueado); voltou a ≥ mínimo (ou simulação nova já ≥ mínimo) → liga sozinho, o corretor pode desligar.
  // Ao duplicar/restaurar uma simulação, respeita o À VISTA salvo na primeira leitura.
  const sp = useLocalSearchParams<{ de?: string; restaurar?: string }>();
  const prevPode = useRef<boolean | null>(null);
  const limCorretor = limiteCorretor(regras); // produto com limite zerado: o corretor não vê o campo de desconto
  const descOff = useRef(false); // corretor desligou o desconto automático: não religa sozinho
  const comDesc = !!p.urba_avista && (podeAvista || !!p.desconto_abaixo_min);
  // entrada abaixo do padrão: o desconto pode ser marcado à mão e o cálculo acusa a crítica (pede autorização)
  const tglDesc = (v: boolean) => { descOff.current = !v; set({ ...p, urba_avista: v, desconto_abaixo_min: v && !podeAvista ? true : undefined, ...(v ? SEM_ESP : {}) }); };
  useEffect(() => {
    if (!uni || atoPct == null) return;
    if (p.urba_avista && !podeAvista && !p.desconto_abaixo_min) set({ ...p, urba_avista: false });
    else if (podeAvista && p.desconto_abaixo_min) set({ ...p, desconto_abaixo_min: undefined });
    else if (podeAvista && !p.urba_avista && !p.desconto_especial && !descOff.current && (prevPode.current === false || (prevPode.current === null && !sp.de && !sp.restaurar))) set({ ...p, urba_avista: true });
    prevPode.current = podeAvista;
  }, [atoPct]); // eslint-disable-line react-hooks/exhaustive-deps
  const [foco, setFoco] = useState(false);
  // Padrão/mínimo só como dica ao tocar no campo (Unique e Botânico); demais loteamentos mantêm o rótulo completo.
  const dicaEntrada = uni ? `Mínimo ${regras?.ato_min_pct ?? 1}%, padrão ${pctTxt(uRef)}% do valor do lote sem desconto` : `Padrão ${regras?.entrada_padrao_pct ?? "-"}%, mínimo ${regras?.entrada_min_pct ?? "-"}%`;
  const rotEntrada = uni ? "Ato Urba" : motor === "botanico" ? "Entrada" : `Entrada (${dicaEntrada.charAt(0).toLowerCase()}${dicaEntrada.slice(1)})`;
  const dias: number[] = (regras?.dias_vencimento || []).map(Number);
  const sv = (k: string) => (v: any) => set({ ...p, [k]: v }, FIN_KEYS.includes(k));
  const nv = (k: string) => (v: string) => set({ ...p, [k]: v.replace(",", ".") }, FIN_KEYS.includes(k));
  // Botânico: a entrada é % do valor apurado (já com Black Friday/descontos) = valor_final do cálculo
  const baseEnt = uni ? res?.valor_base : motor === "botanico" ? res?.valor_final : res ? res.valor_base - (res.desconto_negociado || 0) : undefined;
  const trocaTipo = (k: string, kv: string, base?: number) => (t: string) => set({ ...p, [k]: t, [kv]: t === p[k] ? p[kv] : converter(p[kv], p[k] || (k === "desconto_tipo" ? "valor" : "pct"), base) }, true);
  const vz = (v: any) => v === "" || v == null;
  const pctEnt = uni ? null : p.entrada_tipo !== "valor" && !vz(p.entrada_valor) ? Number(String(p.entrada_valor).replace(",", ".")) : res?.entrada?.pct != null ? Math.round(res.entrada.pct * 100) / 100 : null;
  const trocaTipoEnt = (t: string) => (motor === "botanico" && t === "valor" && p.entrada_tipo !== "valor" && res?.entrada?.total != null && pctEnt != null && Math.abs(pctEnt - (Math.round((res.entrada.pct ?? -1) * 100) / 100)) < 0.005
    ? set({ ...p, entrada_tipo: t, entrada_valor: String(res.entrada.total) }, true) // R$ = exatamente o valor do % marcado
    : trocaTipo("entrada_tipo", "entrada_valor", baseEnt)(t));
  const I = (k: string, label: string, testID: string) => <View style={s.half}><Input label={label} keyboardType="numeric" value={n(p[k])} onChange={nv(k)} testID={testID} />{["parc_loteadora_qtd", "parc_ideal_qtd", "parc_luh_qtd"].includes(k) && (p[k] === "" || p[k] == null) && <Text style={[s.p, { color: C.warning }]} testID={`${testID}-vazio`}>Parcelas vazias: o cálculo usa 1 parcela</Text>}</View>;
  const inter = p.intermediarias || [];
  const setInter = (i: number, patch: any) => set({ ...p, intermediarias: inter.map((x: any, j: number) => (j === i ? { ...x, ...patch } : x)) });
  return (
    <View style={{ gap: 12 }}>
      <View style={s.row}>
        {p.entrada_tipo === "valor" ? <MoneyInput style={s.flex} label={rotEntrada} value={n(p.entrada_valor)} onChange={sv("entrada_valor")} testID="param-entrada-valor" />
          : <Input style={s.flex} label={rotEntrada} keyboardType="numeric" value={n(p.entrada_valor)} onChange={nv("entrada_valor")} placeholder="padrão da tabela" testID="param-entrada-valor" onFocus={() => setFoco(true)} onBlur={() => setFoco(false)} />}
        <View style={{ paddingTop: 20 }}><Seg value={p.entrada_tipo} onChange={trocaTipoEnt} opts={[["pct", "%"], ["valor", "R$"]]} testID="param-entrada-tipo" /></View>
      </View>
      {(p.entrada_valor === "" || p.entrada_valor == null) && <Text style={[s.p, { color: C.warning }]} testID="param-entrada-padrao">Entrada vazia: usando o padrão da tabela ({uni ? pctTxt(uRef) : res?.entrada_pct_tabela ?? regras?.entrada_padrao_pct ?? "-"}%)</Text>}
      {uni && res?.entrada?.parcelar_imob_disponivel && (
        <View style={st.ro} testID="param-parcelar-imob">
          <Text style={s.label}>Parcelar também a entrada da imobiliária?</Text>
          <Seg value={p.parcelar_imob === false ? "nao" : "sim"} onChange={(v: string) => set({ ...p, parcelar_imob: v === "sim", ...(v === "sim" ? {} : { ato_imob_valor: "" }) })} opts={[["sim", "SIM"], ["nao", "NÃO"]]} testID="param-parcelar-imob" />
          {p.parcelar_imob === false && <Text style={[s.p, s.muted]} testID="param-parcelar-imob-nao-hint">Comissão da imobiliária paga integralmente no ato; as parcelas ficam só com a Urba.</Text>}
        </View>
      )}
      {uni && <Toggle label="Abater a comissão da imobiliária deste valor" value={!!p.abater_comissao && abDisp} disabled={!abDisp} onChange={sv("abater_comissao")} testID="param-abater-comissao" />}
      {uni && !abDisp && res?.entrada?.abater_limite != null && <Text style={[s.p, s.muted]} testID="param-abater-comissao-indisponivel">Disponível quando o Ato Urba (entrada pretendida) for maior que {abMax}% do valor do lote ({brl(res.entrada.abater_limite)})</Text>}
      {uni && !!p.abater_comissao && abDisp && <Text style={[s.p, s.muted]} testID="param-abater-comissao-hint">Valor digitado = total do cliente; Ato Urba efetivo = valor − comissão{res?.entrada?.urba != null ? ` (${brl(res.entrada.urba)}${res.entrada.urba_pct != null ? ` · ${pctTxt(res.entrada.urba_pct)}%` : ""})` : ""}</Text>}
      {foco && (uni || motor === "botanico") && <Text style={[s.p, s.muted]} testID="param-entrada-dica">{dicaEntrada}</Text>}
      {uni && atoPct != null && atoPct < uRef && <Text style={[s.p, s.muted]} testID="param-entrada-equivalente">Diferença até {pctTxt(uRef)}% parcelada na entrada</Text>}
      {uni && <AtoImob p={p} set={set} res={res} />}
      {regras?.atalhos_entrada && <View style={s.row}>{regras.atalhos_entrada.map((a: number) => <Chip key={a} label={`${a}%`} active={pctEnt != null && Math.abs(pctEnt - Number(a)) < 0.005} onPress={() => { if (p.entrada_tipo === "pct" && String(p.entrada_valor ?? "") === String(a)) return; set({ ...p, entrada_tipo: "pct", entrada_valor: String(a) }, true); }} testID={`atalho-entrada-${a}`} />)}</View>}
      {uni ? (
        <View style={st.ro} testID="param-desconto-urba-box">
          <Text style={s.label}>Desconto Urba (À VISTA)</Text>
          <Toggle label="Aplicar desconto automático" hint={`Dá o Desconto Urba (a partir de ${pctTxt(uRef)}% de Ato Urba)`} value={comDesc} disabled={atoPct == null} onChange={tglDesc} testID="param-urba-avista" />
          {p.desconto_especial ? <Text style={[s.p, s.muted]} testID="param-desconto-hint">Desligado: vale o desconto especial.</Text>
            : !podeAvista ? <Text style={[s.p, { color: C.warning }]} testID="param-urba-avista-hint">{comDesc ? `${res ? `${brl(res.desconto_automatico ?? res.desconto_total)}. ` : ""}Ato Urba abaixo de ${pctTxt(uRef)}%: desconto da menor faixa, só com autorização do gerente.` : `Ato Urba abaixo de ${pctTxt(uRef)}%: sem desconto. Pode ligar e pedir autorização ao gerente.`}</Text>
            : !p.urba_avista ? <Text style={[s.p, s.muted]} testID="param-desconto-hint">Sem desconto nesta simulação. Ligue para aplicar o desconto da faixa do Ato Urba.</Text>
            : <>
              <Text style={[s.p, s.bold]} testID="param-desconto-urba">{res ? `${brl(res.desconto_automatico ?? res.desconto_total)} (${pctTxt(res.desconto_faixa_pct || 0)}%)` : "—"}</Text>
              <Text style={[s.p, s.muted]} testID="param-desconto-hint">Faixas: {(regras?.faixas_desconto || []).map((f: any) => `Ato ${f.entrada}% → ${f.desconto}%`).join("; ")}</Text>
            </>}
        </View>
      ) : null}
      {uni ? <DescontoEspecial p={p} set={set} res={res} autoAoDesligar={podeAvista && !descOff.current} /> : (limCorretor.valor > 0 || Number(p.desconto_valor) > 0) && (
        <>
          <View style={s.row}>
            {p.desconto_tipo === "pct" ? <Input style={s.flex} label="Desconto do corretor" keyboardType="numeric" value={n(p.desconto_valor)} onChange={nv("desconto_valor")} placeholder="0" testID="param-desconto-valor" />
              : <MoneyInput style={s.flex} label="Desconto do corretor" value={n(p.desconto_valor)} onChange={sv("desconto_valor")} testID="param-desconto-valor" />}
            <View style={{ paddingTop: 20 }}><Seg value={p.desconto_tipo} onChange={trocaTipo("desconto_tipo", "desconto_valor", res?.valor_base)} opts={[["valor", "R$"], ["pct", "%"]]} testID="param-desconto-tipo" /></View>
          </View>
          <Text style={[s.p, s.muted]} testID="param-desconto-hint">{`Limite do corretor: ${limCorretor.tipo === "valor" ? brl(limCorretor.valor) : `${pctTxt(limCorretor.valor)}%`}`}</Text>
        </>
      )}
      <DateInput label="1º vencimento (data livre)" value={p.primeiro_vencimento} onChange={(v) => set({ ...p, primeiro_vencimento: v, dia_vencimento: "" })} min={todayISO()} testID="param-primeiro-venc" />
      <Select label={dias.length ? "Dia dos demais vencimentos" : "Dia dos demais vencimentos (livre)"} value={p.dia_vencimento ? String(p.dia_vencimento) : ""} onChange={sv("dia_vencimento")}
        options={(dias.length ? dias : Array.from({ length: 31 }, (_, i) => i + 1)).map((d) => ({ value: String(d), label: `Dia ${String(d).padStart(2, "0")}` }))} placeholder="Padrão" testID="param-dia-venc" />
      {motor === "botanico" && <View style={s.grid2}>
        <Select style={s.half} label={`Parcelas ${regras.loteadora_sigla} (1 a ${maxParcBot(regras.max_parc_loteadora)})`} value={String(p.parc_loteadora_qtd || 1)} onChange={(v) => sv("parc_loteadora_qtd")(Number(v || 1))} allowEmpty={false}
          options={opcoesParc(maxParcBot(regras.max_parc_loteadora))} testID="param-parc-loteadora" />
        <Select style={s.half} label="Qtd. parcelas intermediação" value={String(p.parc_inter_qtd || 1)} onChange={(v) => sv("parc_inter_qtd")(Number(v || 1))} allowEmpty={false}
          options={opcoesParc(maxParcBot(regras.max_parc_intermediacao))} testID="param-parc-inter" />
        <Select style={s.half} label="Pgto. loteadora" value={p.tipo_pagamento_loteadora} onChange={sv("tipo_pagamento_loteadora")} options={TIPOS} testID="param-tipo-loteadora" />
        <Select style={s.half} label="Pgto. intermediação" value={p.tipo_pagamento_inter} onChange={sv("tipo_pagamento_inter")} options={TIPOS} testID="param-tipo-inter" />
      </View>}
      {motor === "reserva_vale" && <View style={s.grid2}>
        {I("parc_ideal_qtd", `Parcelas ${regras.gestora_nome}`, "param-parc-ideal")}
        {I("parc_luh_qtd", comMarca("Parcelas LUH IMÓVEIS"), "param-parc-luh")}
        <Select style={s.half} label={`Pgto. ${regras.gestora_nome}`} value={p.tipo_pagamento_ideal} onChange={sv("tipo_pagamento_ideal")} options={TIPOS} testID="param-tipo-ideal" />
        <Select style={s.half} label={comMarca("Pgto. LUH")} value={p.tipo_pagamento_luh} onChange={sv("tipo_pagamento_luh")} options={TIPOS} testID="param-tipo-luh" />
      </View>}
      {motor === "casas_vale" && <View style={{ gap: 12 }}>
        <Select label="Modelo da casa" value={p.modelo || regras.modelos?.[0]?.nome} onChange={sv("modelo")} options={(regras.modelos || []).map((m: any) => ({ value: m.nome, label: `${m.nome} · ${m.area_construida} m²` }))} testID="param-modelo" />
        <Select label="Condição" value={p.condicao || "normal"} onChange={sv("condicao")} options={Object.keys(regras.condicoes || { normal: 1 }).map((k) => ({ value: k, label: `${k} (sinal ${regras.condicoes?.[k]?.sinal_pct}%)` }))} testID="param-condicao" />
        <View style={s.grid2}>{I("sinal_parcelas", `Sinal em até ${regras.sinal_parcelas_max}x`, "param-sinal-parcelas")}{I("parc_entrada_qtd", "Parcelas da entrada", "param-parc-entrada")}</View>
        <Toggle label={`Desconto promocional (${regras.desconto_vagas} primeiras casas)`} value={!!p.desconto_promocional} onChange={sv("desconto_promocional")} testID="param-desconto-promo" />
        <Toggle label="Entrada maior" value={!!p.entrada_maior} onChange={sv("entrada_maior")} testID="param-entrada-maior" />
        {p.entrada_maior && <Input label="Valor da entrada maior" keyboardType="numeric" placeholder="valor do modelo" value={n(p.entrada_maior_valor)} onChange={nv("entrada_maior_valor")} testID="param-entrada-maior-valor" />}
        <View style={s.grid2}>
          <Select style={s.half} label={`Pgto. ${regras.gestora_nome}`} value={p.tipo_pagamento_ideal} onChange={sv("tipo_pagamento_ideal")} options={TIPOS} testID="param-tipo-ideal-casas" />
          <Select style={s.half} label={comMarca("Pgto. LUH")} value={p.tipo_pagamento_luh} onChange={sv("tipo_pagamento_luh")} options={TIPOS} testID="param-tipo-luh-casas" />
        </View>
      </View>}
      {["botanico", "reserva_vale", "padrao"].includes(motor) && <Input label={`Outro prazo do plano direto (até ${regras.prazo_max} meses)`} keyboardType="numeric" value={n(p.prazo_direto)} onChange={nv("prazo_direto")} testID="param-prazo-direto" />}
      {motor === "unique" && <View style={{ gap: 12 }}>
        <View style={s.grid2}>
          {I("prazo", `Prazo Máximo ${regras.prazo_max}`, "param-prazo")}
          {I("entrada_parcelas", "Parc. entrada (0 = à vista)", "param-entrada-parcelas")}
        </View>
        <Toggle label="Plano Fácil" hint={`${regras.pf_qtd} × ${brl(regras.pf_valor)}`} value={!!p.plano_facil} onChange={sv("plano_facil")} testID="param-plano-facil" />
        <Text style={s.label}>Intermediárias — valor total abatido do saldo; parcelas pela Price (máx. {regras.inter_max_pct}% do valor)</Text>
        {inter.map((it: any, i: number) => (
          <View key={i} style={[s.row, { alignItems: "flex-end" }]}>
            <Input style={{ width: 70 }} label="Qtd" keyboardType="numeric" value={n(it.qtd)} onChange={(v) => setInter(i, { qtd: v })} testID={`param-inter-${i}-qtd`} />
            <Select style={s.flex} label="Período" value={it.periodicidade} onChange={(v) => setInter(i, { periodicidade: v })} options={["anual", "semestral"]} allowEmpty={false} testID={`param-inter-${i}-per`} />
            <Input style={s.flex} label="Total (R$)" keyboardType="numeric" value={n(it.total)} onChange={(v) => setInter(i, { total: v.replace(",", ".") })} testID={`param-inter-${i}-total`} />
            <Pressable style={st.x} onPress={() => set({ ...p, intermediarias: inter.filter((_: any, j: number) => j !== i) })} testID={`param-inter-${i}-remove`}><X size={18} color={C.muted} /></Pressable>
          </View>
        ))}
        <Btn small variant="outline" label="Intermediária" icon={<Plus size={14} color={C.onSurface} />} onPress={() => set({ ...p, intermediarias: [...inter, { qtd: 1, periodicidade: "anual", total: "" }] })} testID="param-inter-add" />
      </View>}
    </View>
  );
}

const st = StyleSheet.create({
  seg: { flexDirection: "row", borderRadius: 12, borderWidth: 1, borderColor: C.border, overflow: "hidden", height: 48 },
  segBtn: { minWidth: 48, paddingHorizontal: 12, alignItems: "center", justifyContent: "center", backgroundColor: C.surfaceSecondary },
  segOn: { backgroundColor: C.brandPrimary },
  segTxt: { fontFamily: F.bodyBold, fontSize: 14, color: C.onSurfaceSecondary },
  segTxtOn: { color: C.onBrandPrimary },
  x: { width: 44, height: 48, alignItems: "center", justifyContent: "center" },
  ro: { gap: 4, backgroundColor: C.surfaceSecondary, borderWidth: 1, borderColor: C.border, borderRadius: 12, padding: 12 },
});
