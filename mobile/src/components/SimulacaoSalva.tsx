import { Fragment, ReactNode, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { AlertTriangle, ChevronDown, ChevronUp, XCircle } from "lucide-react-native";
import { C, F } from "@/src/theme";
import { brl } from "@/src/format";
import { useAuth } from "@/src/auth";
import { Card } from "@/src/ui";
import { Composicao } from "@/src/components/CalcResult";

// Tela da simulação salva, enxuta (mesmo modelo da web): cada valor aparece uma vez.
// Resumo (lote, entrada, parcela), a entrada (de onde vem e quando paga), o plano escolhido e, recolhidos, os detalhes.

const PASSO: Record<string, number> = { mensal: 1, semestral: 6, anual: 12 };
const parseBR = (s?: string) => { const m = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(s || ""); return m ? new Date(+m[3], +m[2] - 1, +m[1]) : null; };
const dataBR = (d: Date) => `${String(d.getDate()).padStart(2, "0")}/${String(d.getMonth() + 1).padStart(2, "0")}/${d.getFullYear()}`;
const pctBR = (v: number) => `${String(+Number(v).toFixed(2)).replace(".", ",")}%`;
const nomeCurto = (n: string) => String(n || "").replace(/\s*\([^)]*\)\s*/g, " ").replace(/\s+/g, " ").trim();
const ehMensal = (s: any) => (s.periodicidade || "mensal") === "mensal" && Number(s.qtd) > 1;
const parcelaPrincipal = (p: any) => { const s = p?.series?.find(ehMensal) || p?.series?.[0]; return s ? { qtd: Number(s.qtd), valor: Number(s.valor), inicio: s.inicio } : null; };
const totalEntrada = (r: any) => (r?.entrada?.quadro?.total?.valor != null ? Number(r.entrada.quadro.total.valor) : Number(r?.entrada?.total || 0));
/** Data da última parcela da série (a partir da 1ª e da periodicidade). */
const ultima = (s: any) => {
  const d0 = parseBR(s.inicio);
  if (!d0) return "";
  const d = new Date(d0.getFullYear(), d0.getMonth() + (Number(s.qtd) - 1) * (PASSO[s.periodicidade || "mensal"] || 1), 1);
  d.setDate(Math.min(d0.getDate(), new Date(d.getFullYear(), d.getMonth() + 1, 0).getDate()));
  return dataBR(d);
};

/** Parcelas da entrada com data (ato + lista do quadro, ou as partes), somadas por dia. */
function parcelasEntrada(r: any) {
  const q = r?.entrada?.quadro?.parcelas;
  const it: { d: Date | null; v: number }[] = [];
  if (q?.lista?.length || q?.ato) {
    if (q.ato) it.push({ d: parseBR(q.ato.vencimento), v: Number(q.ato.total) });
    (q.lista || []).forEach((x: any) => it.push({ d: parseBR(x.vencimento), v: Number(x.total) }));
  } else (r?.entrada?.partes || []).forEach((p: any) => (p.parcelas || []).forEach((x: any) => it.push({ d: parseBR(x.vencimento), v: Number(x.valor) })));
  const by = new Map<string, { d: Date; v: number }>();
  it.forEach((x) => { if (!x.d) return; const k = x.d.toISOString().slice(0, 10); by.set(k, { d: x.d, v: (by.get(k)?.v || 0) + x.v }); });
  return [...by.values()].sort((a, b) => +a.d - +b.d);
}

/** De onde vem a entrada: os itens do quadro ou as partes (loteadora / imobiliária), sem repetir o total. */
function itensEntrada(r: any) {
  const q = r.entrada?.quadro;
  if (q?.itens?.length) return q.itens.map((x: any) => ({ rot: x.rotulo, det: x.detalhe, v: x.valor }));
  if (q) {
    const lin: any[] = [];
    ["loteadora", "imobiliaria"].forEach((k) => {
      const b = q[k];
      if (!b?.valor) return;
      if (b.partes?.length > 1) b.partes.forEach((p: any) => lin.push({ rot: p.nome, v: p.valor }));
      else { const n = b.partes?.[0]?.nome || String(b.rotulo || "").replace(/^Entrada da /, "").replace(/^loteadora \((.+)\)$/, "$1"); lin.push({ rot: n.charAt(0).toUpperCase() + n.slice(1), v: b.valor, div: b.divisao_interna }); }
    });
    return lin;
  }
  return (r.entrada?.partes || []).map((p: any) => ({ rot: p.nome, v: p.valor, div: p.divisao }));
}

/** Bloco recolhido: o título abre e fecha o conteúdo. */
export function Recolhido({ titulo, children, testID }: { titulo: string; children: ReactNode; testID?: string }) {
  const [on, setOn] = useState(false);
  return (
    <View style={st.rec} testID={testID}>
      <Pressable onPress={() => setOn(!on)} style={st.recHead} testID={`${testID}-btn`} accessibilityRole="button" accessibilityState={{ expanded: on }}>
        <Text style={[st.bold, st.flex]}>{titulo}</Text>
        {on ? <ChevronUp size={18} color={C.muted} /> : <ChevronDown size={18} color={C.muted} />}
      </Pressable>
      {on && <View style={st.recBody}>{children}</View>}
    </View>
  );
}

const Linha = ({ k, v, sub, cor, testID }: { k: string; v: string; sub?: ReactNode; cor?: string; testID?: string }) => (
  <View style={st.linha} testID={testID}>
    <View style={st.between}><Text style={[st.txt, st.flex]}>{k}</Text><Text style={[st.bold, cor ? { color: cor } : null]}>{v}</Text></View>
    {sub}
  </View>
);

export function SimulacaoSalva({ r, plano, titulo }: { r: any; plano?: string | null; titulo?: string }) {
  const { can } = useAuth();
  const [outros, setOutros] = useState(false);
  if (!r) return null;
  const errosBloq = (r.erros || []).filter((e: string) => !(r.erros_parcelas || []).includes(e));
  if (errosBloq.length) return <View style={[st.box, st.err]} testID="calc-erros">{errosBloq.map((e: string) => <View key={e} style={st.line}><XCircle size={16} color={C.error} /><Text style={[st.txt, st.flex, { color: C.error }]}>{e}</Text></View>)}</View>;
  const interno = can("comissao.ver");
  const p = r.planos?.find((x: any) => x.id === plano) || r.planos?.[0];
  const pp = parcelaPrincipal(p);
  const ent = totalEntrada(r);
  const ps = parcelasEntrada(r);
  const parcelada = ps.length > 1;
  const desconto = [...(r.entrada?.quadro?.descontos || []).filter((d: any) => d.aplicado !== false), ...(r.desconto_corretor > 0 ? [{ rotulo: "Desconto do corretor", valor: r.desconto_corretor }] : [])];
  const descTotal = desconto.reduce((a: number, d: any) => a + Number(d.valor || 0), 0) || Number(r.desconto_total || 0);
  const itens = itensEntrada(r);
  const temOutras = (p?.series || []).some((s: any) => !(pp && Number(s.qtd) === pp.qtd && Number(s.valor) === pp.valor));
  const tiles: [string, number | undefined, string | null, string][] = [
    ["Valor do lote", r.valor_final, descTotal > 0 ? `${r.valor_calculo ? "Informado" : "Tabela"} ${brl(r.valor_base)} − desconto ${brl(descTotal)}` : null, "calc-valor-final"],
    ["Entrada", ent, ps.length ? (parcelada ? `Ato ${brl(ps[0].v)} + ${ps.length - 1} parcela${ps.length > 2 ? "s" : ""}` : `No ato, ${dataBR(ps[0].d)}`) : null, "calc-entrada-total"],
    ["Parcela", pp?.valor, pp ? `${pp.qtd} parcelas${pp.inicio ? `, a 1ª em ${pp.inicio}` : ""}${temOutras ? " + outras (ver plano)" : ""}` : null, "calc-parcela"],
  ];
  return (
    <View style={st.wrap} testID="simulacao-salva">
      {r.alertas?.length > 0 && <View style={[st.box, st.warn]} testID="calc-alertas">{r.alertas.map((e: string) => <View key={e} style={st.line}><AlertTriangle size={16} color={C.warning} /><Text style={[st.txt, st.flex, { color: C.warning }]}>{e}</Text></View>)}</View>}
      <Card testID="simulacao-resumo">
        {!!titulo && <Text style={st.titulo} testID="simulacao-cenario-nome">{titulo}</Text>}
        {tiles.map(([k, v, sub, tid], i) => (
          <View key={k} style={[st.tile, i === 2 && st.tileDest]}>
            <Text style={[st.tileK, i === 2 && st.onBrand]}>{k}</Text>
            <Text style={[st.tileV, i === 2 && st.onBrand]} testID={tid}>{v == null ? "—" : brl(v)}</Text>
            {!!sub && <Text style={[st.small, i === 2 && st.onBrand]}>{sub}</Text>}
          </View>
        ))}
        {r.valor_calculo > 0 && <Text style={st.small} testID="simulacao-valor-informado">Calculada pelo valor informado de <Text style={st.boldSm}>{brl(r.valor_calculo)}</Text>. Valor do lote: {brl(r.valor_lote)} ({brl(Math.abs(r.diferenca_valor))} {r.diferenca_valor < 0 ? "a menos" : "a mais"}).</Text>}
        <Text style={st.small} testID="calc-saldo">Saldo financiado: <Text style={st.boldSm}>{brl(r.saldo)}</Text>{r.valor_final ? ` · entrada de ${pctBR((ent / r.valor_final) * 100)}` : ""}</Text>
      </Card>

      <Card testID="simulacao-entrada">
        <Text style={st.sec}>Entrada</Text>
        {desconto.map((d: any, i: number) => <Linha key={`d${i}`} k={String(d.rotulo).replace(/\s*[–-]\s*R\$.*$/, "")} v={`− ${brl(d.valor)}`} cor={C.success} testID={`quadro-desconto-${i}`} />)}
        {itens.map((x: any, i: number) => (
          <Linha key={i} k={x.rot} v={brl(x.v)} testID={`entrada-item-${i}`} sub={<>
            {!!x.det && <Text style={st.small}>{x.det}</Text>}
            {interno && x.div && <Text style={[st.small, { color: C.success }]}>Divisão interna: {Object.entries(x.div).map(([k, v]) => `${k} ${brl(v)}`).join(" · ")}</Text>}
          </>} />
        ))}
        {parcelada && (
          <View testID="entrada-parcelas">
            <Text style={[st.small, st.boldSm, { color: C.muted }]}>Quando paga</Text>
            {ps.map((x, i) => <View key={i} style={[st.between, { paddingVertical: 2 }]} testID={`entrada-parcela-${i}`}><Text style={st.txt}>{i === 0 ? "Ato" : `${i}ª parcela`} · {dataBR(x.d)}</Text><Text style={st.txt}>{brl(x.v)}</Text></View>)}
          </View>
        )}
        <View style={[st.between, st.totalLin]}><Text style={st.bold}>Total da entrada</Text><Text style={st.bold}>{brl(ent)}</Text></View>
        {r.coordenacao && <Text style={st.small} testID="calc-coordenacao">Coordenação {pctBR(r.coordenacao.pct)}: <Text style={st.boldSm}>{brl(r.coordenacao.valor)}</Text> (cobrada à parte, não reduz o saldo)</Text>}
        {!!r.entrada?.quadro?.aviso && <Text style={[st.small, { color: C.warning }]}>{r.entrada.quadro.aviso}</Text>}
      </Card>

      {p && (
        <Card testID="simulacao-plano">
          <Text style={st.sec}>Plano de pagamento · {nomeCurto(p.nome)}</Text>
          {!!p.subtitulo && <Text style={[st.small, { color: C.brandPrimary, fontFamily: F.bodyBold }]}>{p.subtitulo}</Text>}
          {p.series.map((s: any, i: number) => (
            <Fragment key={i}>
              <Linha k={s.descricao} v={`${s.qtd} × ${brl(s.valor)}`} testID={`plano-serie-${i}`} sub={s.inicio ? <Text style={st.small}>{Number(s.qtd) > 1 ? `de ${s.inicio} a ${ultima(s)}` : `em ${s.inicio}`}</Text> : null} />
            </Fragment>
          ))}
          <View style={st.between}><Text style={st.bold}>Total do plano</Text><Text style={st.bold}>{brl(p.total)}</Text></View>
          {p.projecao && <Text style={st.small}>Com {p.projecao.indice} estimado, a última parcela ficaria perto de {brl(p.projecao.ultima_parcela_estimada)} (só informativo).</Text>}
          {r.planos.length > 1 && (
            <>
              <Pressable onPress={() => setOutros(!outros)} testID="outros-planos-btn"><Text style={st.link}>{outros ? "Esconder os outros planos" : `Ver os outros planos (${r.planos.length - 1})`}</Text></Pressable>
              {outros && (
                <View style={st.outros} testID="outros-planos">
                  {r.planos.filter((x: any) => x.id !== p.id).map((x: any) => { const q = parcelaPrincipal(x); return <View key={x.id} style={[st.between, st.outro]}><Text style={[st.txt, st.flex]}>{nomeCurto(x.nome)}</Text><Text style={st.txt}>{q ? `${q.qtd} × ${brl(q.valor)}` : ""}<Text style={st.small}> · total {brl(x.total)}</Text></Text></View>; })}
                </View>
              )}
            </>
          )}
        </Card>
      )}

      <Recolhido titulo="Composição dos pagamentos (loteadora e imobiliária)" testID="simulacao-composicao">
        <Composicao interno={interno} c={r.composicoes?.[p?.id] || (r.planos?.[0] && r.composicoes?.[r.planos[0].id])} />
      </Recolhido>
    </View>
  );
}

const st = StyleSheet.create({
  wrap: { gap: 12, minWidth: 0, maxWidth: "100%" },
  box: { borderRadius: 12, padding: 12, gap: 6 },
  err: { backgroundColor: C.errorSoft },
  warn: { backgroundColor: C.warningSoft },
  line: { flexDirection: "row", gap: 8, alignItems: "flex-start" },
  flex: { flex: 1 },
  between: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", gap: 8 },
  titulo: { fontFamily: F.display, fontSize: 18, color: C.onSurface },
  tile: { backgroundColor: C.surfaceTertiary, borderRadius: 14, padding: 12, gap: 2 },
  tileDest: { backgroundColor: C.brandPrimary },
  tileK: { fontFamily: F.bodyBold, fontSize: 10, letterSpacing: 0.6, textTransform: "uppercase", color: C.muted },
  tileV: { fontFamily: F.display, fontSize: 24, color: C.onSurface },
  onBrand: { color: C.onBrandPrimary },
  sec: { fontFamily: F.bodyBold, fontSize: 11, letterSpacing: 0.8, textTransform: "uppercase", color: C.muted },
  linha: { borderBottomWidth: 1, borderBottomColor: C.divider, paddingVertical: 6, gap: 2 },
  totalLin: { borderTopWidth: 1, borderTopColor: C.divider, paddingTop: 8 },
  txt: { fontFamily: F.body, fontSize: 14, color: C.onSurface },
  bold: { fontFamily: F.bodyBold, fontSize: 14, color: C.onSurface },
  boldSm: { fontFamily: F.bodyBold, fontSize: 12, color: C.onSurface },
  small: { fontFamily: F.body, fontSize: 12, color: C.muted },
  link: { fontFamily: F.bodyBold, fontSize: 13, color: C.brandPrimary, textDecorationLine: "underline", paddingVertical: 4 },
  outros: { borderWidth: 1, borderColor: C.border, borderRadius: 12 },
  outro: { paddingHorizontal: 12, paddingVertical: 8, borderBottomWidth: 1, borderBottomColor: C.divider },
  rec: { backgroundColor: C.surfaceSecondary, borderRadius: 18, borderWidth: 1, borderColor: C.border },
  recHead: { minHeight: 48, flexDirection: "row", alignItems: "center", gap: 8, paddingHorizontal: 16 },
  recBody: { borderTopWidth: 1, borderTopColor: C.divider, padding: 10, gap: 8 },
});
