import { useEffect, useState } from "react";
import { Linking, Platform, Pressable, Text, View } from "react-native";
import { CheckSquare, Square } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { useLoad } from "@/src/hooks";
import { brl } from "@/src/format";
import { C } from "@/src/theme";
import { toast } from "@/src/toast";
import { Btn, Card, DateInput, Empty, Input, Loading, P, Screen, Select, Sheet, s } from "@/src/ui";
import { ST_PARC, dBR, fs } from "@/src/components/financeiro/consts";

const SITS = ["aguardando_boleto", "solicitado", "aprovado", "erro", "boleto_gerado", "vencido"].map((k) => ({ value: k, label: ST_PARC[k] }));
const abrir = (u: string) => (Platform.OS === "web" ? window.open(u, "_blank") : Linking.openURL(u));

function useOpts() {
  const [o, setO] = useState<{ produtos: any[]; corretores: any[] }>({ produtos: [], corretores: [] });
  useEffect(() => {
    api.get("/loteamentos").then((r: any[]) => setO((x) => ({ ...x, produtos: r.map((l) => ({ value: l.id, label: l.nome })) }))).catch(() => {});
    api.get("/users/options").then((r: any[]) => setO((x) => ({ ...x, corretores: r.map((u) => ({ value: u.id, label: u.name })) }))).catch(() => {});
  }, []);
  return o;
}

/** Boletos a Gerar: solicitar (financeiro/gerente), aprovar e gerar no Asaas, recusar com motivo, editar parcela. */
export default function BoletosAGerar() {
  const { can } = useAuth();
  const [f, setF] = useState<any>({ status: "aguardando_boleto" });
  const [items, load] = useLoad(() => api.get("/boletos-a-gerar", f), [JSON.stringify(f)]);
  const [sel, setSel] = useState<string[]>([]);
  const [recusa, setRecusa] = useState(false);
  const [motivo, setMotivo] = useState("");
  const [edit, setEdit] = useState<any>(null);
  const o = useOpts();
  useEffect(() => { setSel([]); }, [items]);
  const act = async (fn: () => Promise<any>, msg: (d: any) => string) => { try { toast.success(msg(await fn())); load(); } catch (e) { toast.error(errMsg(e)); } };
  const toggle = (id: string) => setSel(sel.includes(id) ? sel.filter((x) => x !== id) : [...sel, id]);
  const vendas: Record<string, any> = (items || []).reduce((acc: any, i: any) => { (acc[i.venda_id] ||= { ...i, parcelas: [] }).parcelas.push(i); return acc; }, {});
  const set = (k: string) => (v: string) => setF({ ...f, [k]: v });
  return (
    <Screen back title="Boletos a Gerar" sub="Solicite (financeiro/gerente), aprove e gere no Asaas os boletos da parte da imobiliária. O corretor não solicita boletos." onRefresh={load} testID="boletos-page"
      footer={<View style={[s.row, { flexWrap: "wrap" }]}>
        {can("boletos.solicitar") && <Btn style={s.flex} small label={`Solicitar (${sel.length})`} disabled={!sel.length} onPress={() => act(() => api.post("/boletos/solicitar", { parcela_ids: sel }), (d) => `${d.solicitados} boleto(s) solicitados`)} testID="bol-solicitar" />}
        {can("boletos.aprovar") && <Btn style={s.flex} small variant="outline" label="Aprovar e gerar" disabled={!sel.length} onPress={() => act(() => api.post("/boletos/decidir", { parcela_ids: sel, acao: "aprovar" }), (d) => `${d.processados} aprovados, ${d.gerados} gerados no Asaas`)} testID="bol-aprovar" />}
        {can("boletos.aprovar") && <Btn style={s.flex} small variant="danger" label="Recusar" disabled={!sel.length} onPress={() => setRecusa(true)} testID="bol-recusar" />}
      </View>}>
      <Card>
        <View style={fs.grid}>
          <View style={fs.cell}><Select label="Situação" value={f.status || ""} placeholder="Todas" options={SITS} onChange={set("status")} testID="bol-filtro-status" /></View>
          <View style={fs.cell}><Select label="Produto" value={f.produto || ""} placeholder="Todos" options={o.produtos} onChange={set("produto")} testID="bol-filtro-produto" /></View>
          <View style={fs.full}><Select label="Corretor" value={f.corretor_id || ""} placeholder="Todos" options={o.corretores} onChange={set("corretor_id")} testID="bol-filtro-corretor" /></View>
          <View style={fs.full}><DateInput label="Venda de" value={f.venda_de || ""} onChange={set("venda_de")} testID="bol-filtro-venda-de" /></View>
          <View style={fs.full}><DateInput label="Vencimento de" value={f.venc_de || ""} onChange={set("venc_de")} testID="bol-filtro-venc-de" /></View>
          <View style={fs.full}><DateInput label="Vencimento até" value={f.venc_ate || ""} onChange={set("venc_ate")} testID="bol-filtro-venc-ate" /></View>
        </View>
      </Card>
      {!items ? <Loading /> : !items.length ? <Empty testID="bol-vazio">Nenhuma parcela nesta situação.</Empty> : Object.values(vendas).map((v: any) => (
        <Card key={v.venda_id} testID={`bol-venda-${v.venda_numero}`}>
          <Text style={s.bold}>Venda #{v.venda_numero} · {v.cliente_nome}</Text>
          <P muted>{v.loteamento_nome} Q{v.quadra} L{v.lote} · {v.corretor_nome} · vendida em {dBR(v.venda_em)}</P>
          <Btn small variant="ghost" label="Selecionar todas" onPress={() => setSel([...new Set([...sel, ...v.parcelas.map((p: any) => p.id)])])} testID={`bol-sel-venda-${v.venda_numero}`} style={{ alignSelf: "flex-start" }} />
          {v.parcelas.map((p: any) => (
            <View key={p.id} style={[fs.linha, s.row]}>
              <Pressable onPress={() => toggle(p.id)} hitSlop={8} style={{ width: 44, height: 44, alignItems: "center", justifyContent: "center" }} accessibilityRole="checkbox" accessibilityState={{ checked: sel.includes(p.id) }} testID={`bol-check-${p.id}`}>
                {sel.includes(p.id) ? <CheckSquare size={22} color={C.brandPrimary} /> : <Square size={22} color={C.borderStrong} />}
              </Pressable>
              <View style={s.flex}>
                <View style={s.between}><Text style={s.p}>{p.parte} {p.n}/{p.qtd}</Text><Text style={fs.valor}>{brl(p.valor)}</Text></View>
                <Text style={[s.p, s.muted]}>Vence {dBR(p.vencimento)}</Text>
                <Text style={fs.pill} testID={`bol-status-${p.id}`}>{ST_PARC[p.status]}</Text>
                {!!p.erro && <Text style={[s.p, fs.red]}>{p.erro}</Text>}
                {!!p.historico?.length && <Text style={[s.p, s.muted, { fontSize: 11 }]}>{p.historico.slice(-1)[0].acao} {p.historico.slice(-1)[0].usuario}</Text>}
                <View style={s.row}>
                  {can("boletos.aprovar") && ["aguardando_boleto", "solicitado", "aprovado", "erro"].includes(p.status) && <Btn small variant="ghost" label="Editar" onPress={() => setEdit({ ...p })} testID={`bol-editar-${p.id}`} />}
                  {!!p.invoice_url && <Btn small variant="ghost" label="Boleto" onPress={() => abrir(p.invoice_url)} testID={`bol-boleto-${p.id}`} />}
                </View>
              </View>
            </View>
          ))}
        </Card>
      ))}
      <Sheet visible={recusa} onClose={() => setRecusa(false)} title="Recusar boletos" testID="bol-recusa-sheet">
        <Input label="Motivo" value={motivo} onChange={setMotivo} testID="bol-recusa-motivo" />
        <Btn label="Confirmar" disabled={!motivo.trim()} onPress={() => { setRecusa(false); act(() => api.post("/boletos/decidir", { parcela_ids: sel, acao: "recusar", motivo }), () => "Recusados"); setMotivo(""); }} testID="bol-recusa-confirmar" />
      </Sheet>
      <Sheet visible={!!edit} onClose={() => setEdit(null)} title="Editar parcela" testID="bol-edit-sheet">
        {!!edit && <>
          <Input label="Valor" keyboardType="decimal-pad" value={String(edit.valor)} onChange={(v) => setEdit({ ...edit, valor: v.replace(",", ".") })} testID="bol-edit-valor" />
          <DateInput label="Vencimento" value={edit.vencimento} onChange={(v) => setEdit({ ...edit, vencimento: v })} testID="bol-edit-venc" />
          <P muted>Parcela aprovada que for editada volta para "Aguardando aprovação".</P>
          <Btn label="Salvar" onPress={() => { const e = edit; setEdit(null); act(() => api.put(`/parcelas/${e.id}`, { valor: Number(e.valor), vencimento: e.vencimento }), () => "Parcela atualizada"); }} testID="bol-edit-salvar" />
        </>}
      </Sheet>
    </Screen>
  );
}
