import { Fragment } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import { AlertTriangle, XCircle, CheckCircle2, Circle } from "lucide-react-native";
import { C, F } from "@/src/theme";
import { brl } from "@/src/format";
import { useAuth } from "@/src/auth";
import { Card } from "@/src/ui";

// Memória do Unique já vem numerada passo a passo (1 a 7) pelo backend; as demais são numeradas aqui.
const STEP = /^\d+[a-z]?\.\s/;

function Lado({ b, tid, interno }: { b: any; tid: string; interno: boolean }) {
  return (
    <View style={st.lado} testID={tid}>
      <Text style={st.ladoNome}>{b.nome}</Text>
      {b.itens.map((x: any, i: number) => (
        <View key={i} style={st.item}>
          <View style={st.between}><Text style={[st.small, st.flex, { color: C.onSurface }]}>{x.descricao}</Text><Text style={[st.boldSm, { flexShrink: 1, textAlign: "right" }]}>{x.qtd} × {brl(x.valor)}{x.ultima != null ? ` (última ${brl(x.ultima)})` : ""}</Text></View>
          <View style={st.between}><Text style={[st.small, st.flex]}>{x.qtd > 1 ? "1º venc." : "Venc."} {x.vencimento}{x.periodicidade && x.qtd > 1 ? ` · ${x.periodicidade}` : ""}</Text><Text style={st.small}>{brl(x.total)}</Text></View>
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

/** Parcelas da mesma série (ex.: diferença até 3%) viram um grupo só: "3 × R$ 666,63 (última R$ 666,64) a partir de …". */
function grupoParcelas(ps: any[]): string[] {
  const gs: { serie?: string; itens: any[] }[] = [];
  ps.forEach((x) => { const g = x.serie && gs.find((y) => y.serie === x.serie); if (g) g.itens.push(x); else gs.push({ serie: x.serie, itens: [x] }); });
  return gs.map(({ itens: [a, ...rest] }) => {
    if (!rest.length) return `${a.n}ª ${brl(a.valor)} em ${a.vencimento} (${a.tipo})`;
    const ult = rest[rest.length - 1];
    return `${rest.length + 1} × ${brl(a.valor)}${ult.valor !== a.valor ? ` (última ${brl(ult.valor)})` : ""} a partir de ${a.vencimento} (${a.tipo})`;
  });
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
export function QuadroEntrada({ q }: { q: any }) {
  if (!q) return null;
  return (
    <View style={st.quadro} testID="quadro-entrada">
      {/* Descontos da tabela com o nome da campanha (ex.: "Desconto Black Friday – R$ 35.000,00"); sem desconto, sem linha. */}
      {q.descontos?.map((d: any, i: number) => (
        <View key={`d${i}`} style={[st.qLinha, i > 0 && st.qSep, st.between]} testID={`quadro-desconto-${i}`}>
          <Text style={[st.bold, st.flex]}>{d.rotulo}</Text>
          <Text style={[st.bold, { flexShrink: 0, color: C.success }]} testID={`quadro-desconto-${i}-valor`}>− {brl(d.valor)}</Text>
        </View>
      ))}
      {/* Unique: itens do Ato Urba (ato, diferença até 3%, entrada parcelada, Desconto Urba, comissão) acima das 3 linhas. */}
      {q.itens?.filter((it: any) => it.rotulo !== "Entrada total equivalente").map((it: any, i: number) => (
        <View key={i} style={[st.qLinha, (i > 0 || q.descontos?.length > 0) && st.qSep, st.between, { alignItems: "flex-start" }]} testID={`quadro-item-${i}`}>
          <View style={st.flex}>
            <Text style={st.bold} testID={`quadro-item-${i}-rotulo`}>{it.rotulo}</Text>
            {!!it.detalhe && <Text style={st.small} testID={`quadro-item-${i}-detalhe`}>{it.detalhe}</Text>}
          </View>
          {it.valor != null && <Text style={[st.bold, { flexShrink: 0 }]} testID={`quadro-item-${i}-valor`}>{brl(it.valor)}</Text>}
        </View>
      ))}
      {QLINHAS.map(([k, tid], i) => {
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
      {!!q.aviso && <View style={[st.qLinha, st.qSep, st.line]} testID="quadro-entrada-aviso"><AlertTriangle size={14} color={C.warning} /><Text style={[st.txt, st.boldSm, { color: C.warning }]}>{q.aviso}</Text></View>}
    </View>
  );
}

export function CalcResult({ r, plano, onPlano, compact }: { r: any; plano?: string | null; onPlano?: (id: string) => void; compact?: boolean }) {
  const { can } = useAuth(); // divisão interna da comissão só com comissao.ver (SDR não vê)
  if (!r) return null;
  // Cálculo fora da política (ou recusado): mostra só a mensagem de erro, sem planos/composição parciais.
  if (r.erros?.length) return <View style={[st.box, st.err]} testID="calc-erros">{r.erros.map((e: string) => <View key={e} style={st.line}><XCircle size={16} color={C.error} /><Text style={[st.txt, { color: C.error }]}>{e}</Text></View>)}</View>;
  const pSel = r.planos?.find((x: any) => x.id === plano) || r.planos?.[0];
  // Linhas próprias do plano escolhido (capitalização/Price) que ainda não estão na memória geral.
  const memPlano: string[] = (pSel?.memoria || []).filter((m: string) => !(r.memoria || []).includes(m));
  const steps = r.memoria?.some((m: string) => STEP.test(m));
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
          <QuadroEntrada q={r.entrada.quadro} />
          {/* Blocos das partes só para orçamentos antigos sem quadro (o quadro de 3 linhas já os substitui). */}
          {!r.entrada.quadro && (r.entrada.partes || []).map((p: any) => (
            <View key={p.nome} style={st.parte} testID={`entrada-parte-${p.nome}`}>
              <View style={st.between}><Text style={[st.bold, st.flex]}>{p.nome}</Text><Text style={st.bold}>{brl(p.valor)}</Text></View>
              {!!p.extenso && <Text style={st.ext}>{p.extenso}</Text>}
              <Text style={st.small}>{grupoParcelas(p.parcelas || []).join(" · ")}</Text>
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
            <View style={st.between}>
              <View style={st.line}>{sel ? <CheckCircle2 size={18} color={C.brandPrimary} /> : <Circle size={18} color={C.borderStrong} />}<Text style={st.planoNome}>{p.nome}</Text></View>
              <Text style={[st.small, { flexShrink: 0 }]}>Total {brl(p.total)}</Text>
            </View>
            <Text style={st.series}>
              {p.series.map((x: any, i: number) => <Fragment key={i}>{i > 0 && " + "}<Text testID={`plano-${p.id}-serie-${i}`} style={st.bold}>{x.qtd} × {brl(x.valor)}</Text><Text style={st.small}> ({x.descricao}{x.inicio ? `, 1ª ${x.inicio}` : ""})</Text></Fragment>)}
            </Text>
            {/* Sem taxa de juros nas telas de orçamento (taxas só em Configurações). */}
            {p.capitalizacao?.meses > 0 && <Text style={st.small} testID={`plano-${p.id}-capitalizacao`}>Capitalização: {p.capitalizacao.meses} meses → saldo capitalizado {brl(p.capitalizacao.saldo_capitalizado)}</Text>}
            {p.projecao && <Text style={st.small}>Projeção {p.projecao.indice} {p.projecao.taxa_estimada_am != null ? `${fmtPct(p.projecao.taxa_estimada_am)}% a.m.` : `${p.projecao.taxa_estimada_aa}% a.a.`}: última ≈ {brl(p.projecao.ultima_parcela_estimada)} (informativo)</Text>}
          </Pressable>
        );
      })}
      <Coordenacao k={r.coordenacao} tid="calc-coordenacao" />
      <Composicao interno={interno} coord={r.coordenacao} c={r.composicoes?.[plano as string] || (r.planos?.[0] && r.composicoes?.[r.planos[0].id])} />
      {!compact && (
        <Card testID="calc-memoria">
          <Text style={st.sec}>Memória de cálculo · Correção: {r.indice}</Text>
          {r.memoria?.map((m: string, i: number) => <Text key={i} style={st.mono} testID={`calc-memoria-${i}`}>{steps ? (STEP.test(m) ? m : `   ${m}`) : `${i + 1}. ${m}`}</Text>)}
          {memPlano.length > 0 && <View style={{ gap: 2, marginTop: 6 }} testID="calc-memoria-plano">
            <Text style={st.bold}>Plano escolhido — {pSel.nome}:</Text>
            {memPlano.map((m: string, i: number) => <Text key={i} style={st.mono} testID={`calc-memoria-plano-${i}`}>{m}</Text>)}
            {pSel.saldo_capitalizado != null && <Text style={st.mono} testID="calc-saldo-capitalizado">Saldo capitalizado: {brl(pSel.saldo_capitalizado)}</Text>}
          </View>}
          {r.cri?.length > 0 && <View style={{ gap: 4 }}><Text style={st.bold}>Operações CRI (informativo):</Text>{r.cri.map((c: any, i: number) => <Text key={i} style={st.small}>{c.descricao} — parcelamento máx. {c.parcelamento_max}, mín. {c.pct_min_escrituracao}% p/ escrituração</Text>)}</View>}
        </Card>
      )}
    </View>
  );
}

const fmtPct = (v: number) => Number(v).toLocaleString("pt-BR", { maximumFractionDigits: 4 });

const st = StyleSheet.create({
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
  mono: { fontFamily: "monospace", fontSize: 11.5, color: C.onSurfaceSecondary, lineHeight: 17 },
  flex: { flex: 1 },
  lado: { borderRadius: 12, borderWidth: 1, borderColor: C.border, padding: 12, gap: 6 },
  ladoNome: { fontFamily: F.bodyBold, fontSize: 11, letterSpacing: 0.6, textTransform: "uppercase", color: C.onSurface },
  item: { borderBottomWidth: 1, borderBottomColor: C.divider, paddingBottom: 6, gap: 2 },
  boldSm: { fontFamily: F.bodyBold, fontSize: 12, color: C.onSurface },
  total: { backgroundColor: C.surfaceTertiary, borderRadius: 10, paddingHorizontal: 12, paddingVertical: 10 },
});
