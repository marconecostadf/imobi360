import { useState } from "react";
import { Pressable, Text, View } from "react-native";
import { api } from "@/src/api";
import { useLoad } from "@/src/hooks";
import { brl, fmtDateTime } from "@/src/format";
import { Card, DateInput, Empty, H, Loading, P, Screen, Select, Sheet, s } from "@/src/ui";
import { Contato, ParcelaImob } from "@/src/components/financeiro/ParcelaImob";
import { LimparFiltros } from "@/src/components/LimparFiltros";
import { C } from "@/src/theme";
import { dBR, fs } from "@/src/components/financeiro/consts";

const SIT: Record<string, string> = { "em dia": "#047857", vencida: C.error, paga: "#0369A1" };
const STATUS = [{ value: "emitida", label: "Venda – proposta emitida" }, { value: "assinada", label: "Assinada" }, { value: "aprovada", label: "Aprovada pela loteadora" }, { value: "cancelada", label: "Cancelada" }];

function Detalhe({ id, onClose }: { id: string; onClose: () => void }) {
  const [v, load] = useLoad(() => api.get(`/vendas/${id}`), [id]);
  const c = v?.cliente;
  const grupo = (g: string) => (v?.parcelas || []).filter((p: any) => p.grupo === g);
  const hist = v ? [...(v.historico || []), ...v.parcelas.flatMap((p: any) => (p.historico || []).map((h: any) => ({ ...h, acao: `Parcela ${p.n} (${p.parte}): ${h.acao}` })))].sort((a, b) => (a.data < b.data ? -1 : 1)) : [];
  return (
    <Sheet visible onClose={onClose} title={v ? `Venda #${v.numero}` : "Venda"} testID="mv-detalhe">
      {!v ? <Loading /> : <View style={{ gap: 10 }}>
        <P muted>{v.loteamento.nome} · {v.loteamento.organizacao} {v.lote.quadra} · Lote {v.lote.lote}</P>
        <View style={s.between}><Text style={[s.bold, s.flex]} testID="mv-detalhe-cliente">{c.nome}</Text><Contato c={c} tid="mv-cliente" /></View>
        <P muted>{c.doc_numero} · {c.email} · vendida em {dBR(v.venda_em)} · {brl(v.lote.valor_final)}</P>
        <Text style={fs.sec}>Parcelas da imobiliária</Text>
        <View testID="mv-imobiliaria">{grupo("imobiliaria").map((p: any) => <ParcelaImob key={p.id} p={p} cliente={c} reload={load} />)}</View>
        <Text style={fs.sec}>Parcelas da loteadora (consulta)</Text>
        <View testID="mv-loteadora">{grupo("loteadora").map((p: any) => <View key={p.id} style={fs.linha}><View style={s.between}><Text style={s.p}>{p.parte} {p.n}/{p.qtd}</Text><Text style={s.p}>{brl(p.valor)}</Text></View><Text style={[s.p, s.muted]}>{dBR(p.vencimento)}</Text></View>)}</View>
        <Text style={fs.sec}>Plano de pagamento</Text>
        {grupo("plano").map((p: any) => <Text key={p.id} style={s.p}>{p.qtd} × {brl(p.valor)} ({p.parte}, início {dBR(p.vencimento)})</Text>)}
        <Text style={fs.sec}>Documentos</Text>
        <Text style={s.p}>{(v.documentos || []).map((d: any) => d.nome).join(" · ") || "—"}</Text>
        <Text style={fs.sec}>Histórico</Text>
        {hist.map((h: any, i: number) => <Text key={i} style={[s.p, s.muted, { fontSize: 12 }]}>{fmtDateTime(h.data)} · {h.acao} · {h.usuario}</Text>)}
      </View>}
    </Sheet>
  );
}

export default function MinhasVendas() {
  const [f, setF] = useState<any>({});
  const [gs, load] = useLoad(() => api.get("/minhas-vendas", f), [JSON.stringify(f)]);
  const [aberta, setAberta] = useState<string | null>(null);
  return (
    <Screen back title="Minhas Vendas" sub="Propostas aprovadas/emitidas, agrupadas por produto. Boletos, Pix e envio ao cliente das parcelas da imobiliária." onRefresh={load} testID="minhas-vendas-page">
      <Card>
        <View style={fs.grid}>
          <View style={fs.full}><DateInput label="De" value={f.de || ""} onChange={(v) => setF({ ...f, de: v })} testID="mv-filtro-de" /></View>
          <View style={fs.full}><DateInput label="Até" value={f.ate || ""} onChange={(v) => setF({ ...f, ate: v })} testID="mv-filtro-ate" /></View>
          <View style={fs.full}><Select label="Status" value={f.status || ""} placeholder="Todos" options={STATUS} onChange={(v) => setF({ ...f, status: v })} testID="mv-filtro-status" /></View>
        </View>
        <LimparFiltros testID="mv-limpar-filtros" ativo={Object.values(f).some(Boolean)} onPress={() => setF({})} />
      </Card>
      {!gs ? <Loading /> : !gs.length ? <Empty testID="mv-vazio">Nenhuma venda.</Empty> : gs.map((g: any) => (
        <Card key={g.produto} testID={`mv-produto-${g.produto}`}>
          <H>{g.produto}</H>
          <Text style={[s.p, s.muted]} testID={`mv-total-${g.produto}`}>{g.qtd} venda(s) · {brl(g.valor)}</Text>
          {g.vendas.map((v: any) => (
            <View key={v.id} style={fs.linha} testID={`mv-venda-${v.numero}`}>
              <View style={s.between}>
                <Pressable style={s.flex} onPress={() => setAberta(v.id)} testID={`mv-abrir-${v.numero}`}><Text style={[s.bold, { color: C.brandPrimary }]}>#{v.numero} · {v.cliente.nome}</Text></Pressable>
                <Contato c={v.cliente} tid={`mv-cli-${v.numero}`} />
              </View>
              <Text style={[s.p, s.muted]}>Q{v.lote.quadra} L{v.lote.lote} · {dBR(v.venda_em)} · {brl(v.lote.valor_final)}</Text>
              <Text style={[s.p, { color: SIT[v.situacao] || C.muted, fontWeight: "700" }]} testID={`mv-situacao-venda-${v.numero}`}>Parcelas da imobiliária: {v.situacao}</Text>
            </View>
          ))}
        </Card>
      ))}
      {!!aberta && <Detalhe id={aberta} onClose={() => { setAberta(null); load(); }} />}
    </Screen>
  );
}
