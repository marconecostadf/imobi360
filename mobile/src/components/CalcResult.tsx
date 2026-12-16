import { Fragment } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import { AlertTriangle, XCircle, CheckCircle2, Circle } from "lucide-react-native";
import { C, F } from "@/src/theme";
import { brl } from "@/src/format";
import { useAuth } from "@/src/auth";
import { Card } from "@/src/ui";

function Lado({ b, tid, interno }: { b: any; tid: string; interno: boolean }) {
  return (
    <View style={st.lado} testID={tid}>
      <Text style={st.ladoNome}>{b.nome}</Text>
      {b.itens.map((x: any, i: number) => (
        <View key={i} style={st.item}>
          <View style={st.between}><Text style={[st.small, st.flex, { color: C.onSurface }]}>{x.descricao}</Text><Text style={[st.boldSm, { flexShrink: 1, textAlign: "right" }]}>{x.qtd} × {brl(x.valor)}{x.ultima != null ? ` (última ${brl(x.ultima)})` : ""}</Text></View>
          {x.datas?.length > 1 ? (
            <View style={st.between}><Text style={[st.small, st.flex]} testID={`${tid}-datas`}>Vencimentos: {x.datas.join(" · ")}</Text><Text style={st.small}>{brl(x.total)}</Text></View>
          ) : (
            <View style={st.between}><Text style={[st.small, st.flex]}>{x.qtd > 1 ? "1º venc." : "Venc."} {x.vencimento}{x.periodicidade && x.qtd > 1 ? ` · ${x.periodicidade}` : ""}</Text><Text style={st.small}>{brl(x.total)}</Text></View>
          )}
          {interno && x.divisao && <Text style={[st.small, { color: C.success }]} testID={`${tid}-divisao`}>Divisão interna: {Object.entries(x.divisao).map(([k, v]) => `${k} ${brl(v)}`).join(" · ")}</Text>}
        </View>
      ))}
      <View style={st.between}><Text style={[st.bold, st.flex]}>Subtotal</Text><Text style={st.bold} testID={`${tid}-subtotal`}>{brl(b.subtotal)}</Text></View>
    </View>
  );
}

/** Quadro "Composição dos pagamentos": loteadora/construtora × imobiliária. Divisão interna só para perfis internos. */
// Coordenação (Vale do Sol): cobrada à parte, fora do saldo e do total geral.
function Coordenacao({ k, tid }: { k: any; tid: string }) {
  if (!k) return null;
  return (
    <View style={[st.between, st.coord]} testID={tid}>
      <View style={st.flex}><Text style={st.bold}>Coordenação {String(k.pct).replace(".", ",")}%</Text><Text style={st.small}>cobrada à parte, não reduz o saldo</Text></View>
      <Text style={st.bold} testID={`${tid}-valor`}>{brl(k.valor)}</Text>
    </View>
  );
}

export function Composicao({ c, interno = true, coord }: { c: any; interno?: boolean; coord?: any }) {
  if (!c) return null;
  return (
    <Card testID="composicao-card">
      <Text style={st.sec}>Composição dos pagamentos</Text>
      <Lado b={c.loteadora} tid="composicao-loteadora" interno={interno} />
      <Lado b={c.imobiliaria} tid="composicao-imobiliaria" interno={interno} />
      <View style={[st.between, st.total]}><Text style={[st.bold, st.flex]}>Total geral</Text><Text style={st.bold} testID="composicao-total">{brl(c.total)}</Text></View>
      <Coordenacao k={coord} tid="composicao-coordenacao" />
    </Card>
  );
}

/** Indicador discreto de recálculo + erro de rede (valores anteriores continuam na tela). */
export function CalcStatus({ calculando, erro, tid }: { calculando: boolean; erro?: string; tid: string }) {
  if (!calculando && !erro) return null;
  return (
    <View style={{ gap: 6 }}>
      {calculando && <View style={st.line} testID={`${tid}-calculando`}><ActivityIndicator size="small" color={C.brandPrimary} /><Text style={st.small}>calculando…</Text></View>}
      {!!erro && <View style={[st.box, st.warn]} testID={`${tid}-erro-rede`}><View style={st.line}><AlertTriangle size={14} color={C.warning} /><Text style={[st.txt, { color: C.warning }]}>{erro}</Text></View></View>}
    </View>
  );
}

/** Quadro de entrada: só as 3 linhas (total, loteadora, imobiliária) no mesmo padrão das demais linhas. */
const QLINHAS: [string, string][] = [["total", "quadro-entrada-total"], ["loteadora", "quadro-entrada-loteadora"], ["imobiliaria", "quadro-entrada-imobiliaria"]];
// Forma de pagamento só quando a entrada é parcelada ("R$ x no ato + 3 × R$ y a partir de …"); à vista não mostra nada.
const formaParcelada = (f?: string[]) => (f && (f.length > 1 || (f.length === 1 && !f[0].endsWith("à vista no ato"))) ? f.map((x) => x.replace(" à vista no ato", " no ato")).join(" + ") : null);
const Comp = ({ d }: { d: any }) => (d.loteadora > 0 && d.imobiliaria > 0 ? <Text style={[st.small, { color: C.muted }]}>Loteadora {brl(d.loteadora)} + Imobiliária {brl(d.imobiliaria)}</Text> : null);

/** Nome curto da loteadora para a composição ("Urba", "GRUPOCAP"...). */
export const nomeLot = (q: any) => { const m = q?.loteadora?.rotulo?.match(/\(([^)]+)\)\s*$/)?.[1]; return m === "URBA" ? "Urba" : m || "Loteadora"; };
/** Linhas da entrada parcelada: Ato, Parcela 1, 2... com total (loteadora + imob) e a composição; null se não houver parcelamento. */
export const linhasEntrada = (q: any) => {
  const p = q?.parcelas;
  if (!p?.lista?.length) return null;
  const L = nomeLot(q);
  const comp = (d: any) => `(${L} ${brl(d.loteadora)} + Imob ${brl(d.imobiliaria)})`;
  const lin = [...(p.ato ? [{ k: "ato", rot: `Ato – ${p.ato.vencimento}`, d: p.ato }] : []), ...p.lista.map((d: any) => ({ k: d.n, rot: `Parcela ${d.n} – ${d.vencimento}`, d }))].map((x: any) => ({ ...x, total: `TOTAL ${brl(x.d.total)}`, comp: comp(x.d) }));
  const lot = lin.reduce((s: number, x: any) => s + x.d.loteadora, 0), imob = lin.reduce((s: number, x: any) => s + x.d.imobiliaria, 0);
  return { lin, total: brl(p.total_entrada), comp: comp({ loteadora: Math.round(lot * 100) / 100, imobiliaria: Math.round(imob * 100) / 100 }) };
};

/** Parcelas da entrada juntas: cada vencimento com o TOTAL (loteadora + imob) em negrito e a composição menor. */
export function ParcelasEntrada({ p, q }: { p: any; q?: any }) {
  const e = linhasEntrada(q);
  if (e) return (
    <View style={[st.qLinha, st.qSep]} testID="entrada-parcelas-somadas">
      <Text style={st.bold}>Parcelas da entrada</Text>
      {e.lin.map((x: any) => (
        <View key={x.k} style={{ paddingVertical: 2 }} testID={`entrada-parcela-${x.k}`}>
          <Text style={st.small}>{x.rot} – <Text style={st.bold} testID={`entrada-parcela-${x.k}-total`}>{x.total}</Text></Text>
          <Text style={[st.small, { color: C.muted, fontSize: 11 }]} testID={`entrada-parcela-${x.k}-comp`}>{x.comp}</Text>
        </View>
      ))}
      <View style={{ borderTopWidth: 1, borderTopColor: C.divider, paddingTop: 4 }} testID="entrada-total-entrada">
        <Text style={st.bold}>TOTAL DA ENTRADA – {e.total}</Text>
        <Text style={[st.small, { color: C.muted, fontSize: 11 }]} testID="entrada-total-entrada-comp">{e.comp}</Text>
      </View>
    </View>
  );
  if (!p) return null;
  return (
    <View style={[st.qLinha, st.qSep]} testID="entrada-parcelas-somadas">
      <Text style={st.bold}>Parcelas da entrada parcelada{p.resumo ? <Text testID="entrada-parcelas-resumo">  {p.resumo}</Text> : null}</Text>
      {!!p.ato && <View style={st.between} testID="entrada-parcela-ato"><View style={st.flex}><Text style={st.small}>Ato (sinal à vista) · {p.ato.vencimento}</Text><Comp d={p.ato} /></View><Text style={st.bold}>{brl(p.ato.total)}</Text></View>}
      {p.lista.map((d: any) => (
        <View key={d.vencimento} style={st.between} testID={`entrada-parcela-${d.n}`}><View style={st.flex}><Text style={st.small}>{d.n}ª · {d.vencimento}</Text><Comp d={d} /></View><Text style={st.bold}>{brl(d.total)}</Text></View>
      ))}
      <View style={[st.between, { borderTopWidth: 1, borderTopColor: C.divider, paddingTop: 4 }]} testID="entrada-total-entrada"><Text style={st.bold}>Total da entrada</Text><Text style={st.bold}>{brl(p.total_entrada)}</Text></View>
    </View>
  );
}

export function QuadroEntrada({ q, enxuto }: { q: any; enxuto?: boolean }) {
  if (!q) return null;
  return (
    <View style={st.quadro} testID="quadro-entrada">
      {/* Descontos da tabela com o nome da campanha (ex.: "Desconto Black Friday – R$ 35.000,00"); sem desconto, sem linha. */}
      {q.descontos?.map((d: any, i: number) => (
        <View key={`d${i}`} style={[st.qLinha, i > 0 && st.qSep, st.between, d.aplicado === false && { opacity: 0.6 }]} testID={`quadro-desconto-${i}`}>
          <Text style={[st.bold, st.flex, d.aplicado === false && st.riscado]}>{d.rotulo}{d.aplicado === false && <Text style={st.naoAplic} testID={`quadro-desconto-${i}-nao-aplicado`}>  não aplicado</Text>}</Text>
          <Text style={[st.bold, { flexShrink: 0, color: d.aplicado === false ? C.muted : C.success }, d.aplicado === false && st.riscado]} testID={`quadro-desconto-${i}-valor`}>− {brl(d.valor)}</Text>
        </View>
      ))}
      {/* Unique: itens do Ato Urba (ato, diferença até 3%, entrada parcelada, Desconto Urba, comissão) acima das 3 linhas. */}
      {q.itens?.filter((it: any) => it.rotulo !== "Entrada total equivalente").map((it: any, i: number) => (
        <View key={i} style={[st.qLinha, (i > 0 || q.descontos?.length > 0) && st.qSep, st.between, { alignItems: "flex-start" }]} testID={`quadro-item-${i}`}>
          <View style={st.flex}>
            <Text style={st.bold} testID={`quadro-item-${i}-rotulo`}>{it.rotulo}</Text>
            {!!it.detalhe && <Text style={st.small} testID={`quadro-item-${i}-detalhe`}>{it.detalhe}</Text>}
            {!!it.nota && <Text style={[st.small, { fontStyle: "italic", color: C.muted }]} testID={`quadro-item-${i}-nota`}>{it.nota}</Text>}
          </View>
          {it.valor != null && <Text style={[st.bold, { flexShrink: 0 }]} testID={`quadro-item-${i}-valor`}>{brl(it.valor)}</Text>}
        </View>
      ))}
      {QLINHAS.filter(([k]) => k === "total").map(([k, tid], i) => {
        const ln = q[k];
        if (!ln) return null;
        const forma = formaParcelada(ln.forma);
        return (
          <View key={k} style={[st.qLinha, (i > 0 || q.itens?.length > 0 || q.descontos?.length > 0) && st.qSep]} testID={tid}>
            <View style={st.between}><Text style={[st.bold, st.flex]}>{ln.rotulo}</Text><Text style={[st.bold, { flexShrink: 0 }]} testID={`${tid}-valor`}>{ln.valor == null ? "—" : brl(ln.valor)}</Text></View>
            {!!forma && <Text style={st.small} testID={`${tid}-forma`}>{forma}</Text>}
            {k === "imobiliaria" && ln.partes?.length > 1 && <Text style={st.small} testID={`${tid}-partes`}>{ln.partes.map((x: any) => `${x.nome} ${brl(x.valor)}`).join(" · ")}</Text>}
          </View>
        );
      })}
      <ParcelasEntrada p={q.parcelas} q={q} />
      {!!q.aviso && <View style={[st.qLinha, st.qSep, st.line]} testID="quadro-entrada-aviso"><AlertTriangle size={14} color={C.warning} /><Text style={[st.txt, st.boldSm, { color: C.warning }]}>{q.aviso}</Text></View>}
    </View>
  );
}

// Proposta: sem as palavras de correção/índice e "Price" (só rótulos; valores iguais).
export const semCorrecao = (s: any) => (typeof s !== "string" ? s : s.replace(/\s*\(\s*(?:Price|IPCA|INCC|IGP-?M|IGP|INPC)\s*\)/gi, "").replace(/\s*\+\s*(?:IPCA|INCC|IGP-?M|IGP|INPC)\b/gi, "").replace(/\s*[-–]?\s*\bPrice\b/g, "").trim());
const limpa = (v: any, k?: string): any => (Array.isArray(v) ? v.map((x) => limpa(x)) : v && typeof v === "object" ? Object.fromEntries(Object.entries(v).filter(([kk]) => kk !== "projecao").map(([kk, x]) => [kk, limpa(x, kk)])) : ["descricao", "nome"].includes(k || "") ? semCorrecao(v) : v);

export function CalcResult({ r: r0, plano, onPlano, compact, enxuto, cliente }: { r: any; plano?: string | null; onPlano?: (id: string) => void; compact?: boolean; enxuto?: boolean; cliente?: boolean }) {
  const { can } = useAuth(); // divisão interna da comissão só com comissao.ver (SDR não vê)
  const r = cliente && r0 ? limpa(r0) : r0;
  if (!r) return null;
  // Cálculo fora da política (ou recusado): mostra só a mensagem de erro, sem planos/composição parciais.
  // Erros só das parcelas editadas não escondem os planos (aparecem no editor e bloqueiam salvar/enviar).
  const errosBloq = (r.erros || []).filter((e: string) => !(r.erros_parcelas || []).includes(e));
  if (errosBloq.length) return <View style={[st.box, st.err]} testID="calc-erros">{errosBloq.map((e: string) => <View key={e} style={st.line}><XCircle size={16} color={C.error} /><Text style={[st.txt, { color: C.error }]}>{e}</Text></View>)}</View>;
  const interno = can("comissao.ver");
  return (
    <View style={st.wrap} testID="calc-result">
      {r.alertas?.length > 0 && <View style={[st.box, st.warn]} testID="calc-alertas">{r.alertas.map((e: string) => <View key={e} style={st.line}><AlertTriangle size={16} color={C.warning} /><Text style={[st.txt, { color: C.warning }]}>{e}</Text></View>)}</View>}
      <View style={st.stats}>
        {[["Valor base", r.valor_base, "calc-valor-base"], ["Valor final", r.valor_final, "calc-valor-final"], ["Entrada / ato", r.entrada?.quadro ? r.entrada.quadro.total?.valor ?? r.entrada.total : r.entrada?.total, "calc-entrada-total"], ["Saldo / financ.", r.saldo, "calc-saldo"]].map(([k, v, t]) => (
          <View key={k} style={st.stat}><Text style={st.statK}>{k}</Text><Text style={st.statV} testID={t}>{brl(v)}</Text></View>
        ))}
      </View>
      {r.entrada?.urba_pct != null && !r.entrada?.quadro?.itens && (
        <View style={st.uniq} testID="calc-unique-info">
          <Text style={st.small}>Ato Urba: <Text style={st.bold} testID="calc-urba-pct">{fmtPct(r.entrada.urba_pct)}%</Text> = {brl(r.entrada.urba)}</Text>
          {r.desconto_max_pct != null && <Text style={st.small}>Desconto máximo pela faixa: <Text style={st.bold} testID="calc-desconto-max">{fmtPct(r.desconto_max_pct)}%</Text></Text>}
          {r.entrada.comissao != null && <Text style={st.small}>Comissão {brl(r.entrada.comissao)} · Ato {brl(r.entrada.ato)}</Text>}
        </View>
      )}
      {(r.entrada?.partes?.length > 0 || r.entrada?.quadro) && (
        <Card testID="entrada-card">
          <Text style={st.sec}>Entrada — composição e parcelas</Text>
          <QuadroEntrada q={r.entrada.quadro} enxuto={enxuto} />
          {/* Blocos das partes só para simulações antigas sem quadro (o quadro de 3 linhas já os substitui). */}
          {!r.entrada.quadro && (r.entrada.partes || []).map((p: any) => (
            <View key={p.nome} style={st.parte} testID={`entrada-parte-${p.nome}`}>
              <View style={st.between}><Text style={[st.bold, st.flex]}>{p.nome}</Text><Text style={st.bold}>{brl(p.valor)}</Text></View>
              {!!p.extenso && <Text style={st.ext}>{p.extenso}</Text>}
              <Text style={st.small}>{(p.parcelas || []).map((x: any) => `${x.n}ª ${brl(x.valor)} em ${x.vencimento}${x.tipo ? ` (${x.tipo})` : ""}`).join(" · ")}</Text>
              {interno && p.divisao && <Text style={[st.small, { color: C.success }]}>Divisão: {Object.entries(p.divisao).map(([k, v]) => `${k} ${brl(v)}`).join(" · ")}</Text>}
            </View>
          ))}
        </Card>
      )}
      <Text style={st.sec}>Planos {onPlano ? "— toque para escolher" : ""}</Text>
      {r.planos?.map((p: any) => {
        const sel = plano === p.id;
        return (
          <Pressable key={p.id} disabled={!onPlano} onPress={() => onPlano?.(p.id)} testID={`plano-row-${p.id}`} style={[st.plano, sel && st.planoSel]}>
            {/* Mobile: sem o valor total do financiamento no quadro de parcelas (pedido do usuário). */}
            <View style={st.line}>{sel ? <CheckCircle2 size={18} color={C.brandPrimary} /> : <Circle size={18} color={C.borderStrong} />}<View><Text style={st.planoNome} testID={`plano-${p.id}-titulo`}>{p.nome}</Text>{!!p.subtitulo && <Text style={[st.small, { color: C.brandPrimary, fontWeight: "700" }]} testID={`plano-${p.id}-subtitulo`}>{p.subtitulo}</Text>}</View></View>
            <Text style={st.series}>
              {p.series.map((x: any, i: number) => <Fragment key={i}>{i > 0 && " + "}<Text testID={`plano-${p.id}-serie-${i}`} style={st.bold}>{x.qtd} × {brl(x.valor)}</Text><Text style={st.small}> ({x.descricao}{x.inicio ? `, 1ª ${x.inicio}` : ""})</Text></Fragment>)}
            </Text>
            {/* Sem taxa de juros nas telas de simulação (taxas só em Configurações). */}
            {!enxuto && p.capitalizacao?.meses > 0 && <Text style={st.small} testID={`plano-${p.id}-capitalizacao`}>Capitalização: {p.capitalizacao.meses} meses → saldo capitalizado {brl(p.capitalizacao.saldo_capitalizado)}</Text>}
            {p.projecao && <Text style={st.small}>Projeção {p.projecao.indice} {p.projecao.taxa_estimada_am != null ? `${fmtPct(p.projecao.taxa_estimada_am)}% a.m.` : `${p.projecao.taxa_estimada_aa}% a.a.`}: última ≈ {brl(p.projecao.ultima_parcela_estimada)} (informativo)</Text>}
          </Pressable>
        );
      })}
      <Coordenacao k={r.coordenacao} tid="calc-coordenacao" />
      {!enxuto && <Composicao interno={interno} coord={r.coordenacao} c={r.composicoes?.[plano as string] || (r.planos?.[0] && r.composicoes?.[r.planos[0].id])} />}
    </View>
  );
}

const fmtPct = (v: number) => Number(v).toLocaleString("pt-BR", { maximumFractionDigits: 4 });

const st = StyleSheet.create({
  riscado: { textDecorationLine: "line-through", color: C.muted },
  naoAplic: { fontSize: 11, color: C.onSurface, textDecorationLine: "none", backgroundColor: C.surfaceTertiary },
  wrap: { gap: 12, minWidth: 0, maxWidth: "100%" },
  quadro: { paddingBottom: 2 },
  qLinha: { paddingVertical: 8, gap: 2 },
  qSep: { borderTopWidth: 1, borderTopColor: C.divider },
  coord: { gap: 10, alignItems: "center", backgroundColor: C.surfaceSecondary, borderWidth: 1, borderColor: C.border, borderRadius: 12, padding: 10 },
  uniq: { gap: 2, backgroundColor: C.surfaceSecondary, borderWidth: 1, borderColor: C.border, borderRadius: 12, padding: 10 },
  box: { borderRadius: 12, padding: 12, gap: 6 },
  err: { backgroundColor: C.errorSoft },
  warn: { backgroundColor: C.warningSoft },
  line: { flexDirection: "row", gap: 8, alignItems: "flex-start", flexShrink: 1 },
  txt: { fontFamily: F.body, fontSize: 13, flex: 1 },
  stats: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  stat: { flexBasis: "47%", flexGrow: 1, backgroundColor: C.surfaceTertiary, borderRadius: 14, padding: 12 },
  statK: { fontFamily: F.bodyBold, fontSize: 10, letterSpacing: 0.6, textTransform: "uppercase", color: C.muted },
  statV: { fontFamily: F.display, fontSize: 17, color: C.onSurface, marginTop: 2 },
  sec: { fontFamily: F.bodyBold, fontSize: 11, letterSpacing: 0.8, textTransform: "uppercase", color: C.muted },
  parte: { borderTopWidth: 1, borderTopColor: C.divider, paddingTop: 8, gap: 2 },
  between: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", gap: 8 },
  bold: { fontFamily: F.bodyBold, fontSize: 14, color: C.onSurface },
  ext: { fontFamily: F.body, fontStyle: "italic", fontSize: 12, color: C.muted },
  small: { fontFamily: F.body, fontSize: 12, color: C.muted },
  plano: { borderRadius: 16, borderWidth: 1, borderColor: C.border, backgroundColor: C.surfaceSecondary, padding: 14, gap: 6 },
  planoSel: { borderColor: C.brandPrimary, backgroundColor: C.brandTertiary, borderWidth: 1.5 },
  planoNome: { fontFamily: F.bodyBold, fontSize: 15, color: C.onSurface, flexShrink: 1 },
  series: { fontFamily: F.body, fontSize: 14, color: C.onSurface, lineHeight: 21 },
  flex: { flex: 1 },
  lado: { borderRadius: 12, borderWidth: 1, borderColor: C.border, padding: 12, gap: 6 },
  ladoNome: { fontFamily: F.bodyBold, fontSize: 11, letterSpacing: 0.6, textTransform: "uppercase", color: C.onSurface },
  item: { borderBottomWidth: 1, borderBottomColor: C.divider, paddingBottom: 6, gap: 2 },
  boldSm: { fontFamily: F.bodyBold, fontSize: 12, color: C.onSurface },
  total: { backgroundColor: C.surfaceTertiary, borderRadius: 10, paddingHorizontal: 12, paddingVertical: 10 },
});
