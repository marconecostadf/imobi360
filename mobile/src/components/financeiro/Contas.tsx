import { useEffect, useState } from "react";
import { Pressable, Text, View } from "react-native";
import { CheckSquare, Square } from "lucide-react-native";
import { api, errMsg, openFile } from "@/src/api";
import { useAuth } from "@/src/auth";
import { useLoad } from "@/src/hooks";
import { brl } from "@/src/format";
import { C } from "@/src/theme";
import { toast } from "@/src/toast";
import { Banner, Btn, Card, DateInput, Empty, Input, Loading, P, Select, Toggle, s, confirm } from "@/src/ui";
import { FUNC, ST_COM, dBR, fs, opts } from "./consts";

const qs = (o: any) => Object.entries(o).filter(([, v]) => v).map(([k, v]) => `${k}=${encodeURIComponent(String(v))}`).join("&");
const Totais = ({ t, labels, testID }: { t: any; labels?: Record<string, string>; testID: string }) => (
  <View style={fs.tot} testID={testID}>{Object.entries(t || {}).map(([k, v]) => <Text key={k} style={fs.totItem}>{(labels && labels[k]) || k || "—"}: <Text style={s.bold}>{brl(v)}</Text></Text>)}</View>
);
const Check = ({ on, onPress, testID }: { on: boolean; onPress: () => void; testID: string }) => (
  <Pressable onPress={onPress} hitSlop={8} style={{ width: 40, height: 40, alignItems: "center", justifyContent: "center" }} accessibilityRole="checkbox" accessibilityState={{ checked: on }} testID={testID}>
    {on ? <CheckSquare size={20} color={C.brandPrimary} /> : <Square size={20} color={C.borderStrong} />}
  </Pressable>
);

export function Lancamentos() {
  const [f, setF] = useState<any>({});
  const [d] = useLoad(() => api.get("/comissoes", f), [JSON.stringify(f)]);
  const [o, setO] = useState<{ produtos: any[]; pessoas: any[] }>({ produtos: [], pessoas: [] });
  useEffect(() => {
    api.get("/loteamentos").then((r: any[]) => setO((x) => ({ ...x, produtos: r.map((l) => ({ value: l.id, label: l.nome })) }))).catch(() => {});
    api.get("/users/options").then((r: any[]) => setO((x) => ({ ...x, pessoas: r.map((u) => ({ value: u.id, label: u.name })) }))).catch(() => {});
  }, []);
  const set = (k: string) => (v: string) => setF({ ...f, [k]: v });
  return <>
    <Card>
      <View style={fs.grid}>
        <View style={fs.cell}><Select label="Função" value={f.funcao || ""} placeholder="Todas" options={opts(FUNC)} onChange={set("funcao")} testID="cp-filtro-funcao" /></View>
        <View style={fs.cell}><Select label="Status" value={f.status || ""} placeholder="Todos" options={opts(ST_COM)} onChange={set("status")} testID="cp-filtro-status" /></View>
        <View style={fs.cell}><Select label="Pessoa" value={f.pessoa_id || ""} placeholder="Todas" options={o.pessoas} onChange={set("pessoa_id")} testID="cp-filtro-pessoa" /></View>
        <View style={fs.cell}><Select label="Produto" value={f.produto || ""} placeholder="Todos" options={o.produtos} onChange={set("produto")} testID="cp-filtro-produto" /></View>
        <View style={fs.full}><Input label="Venda nº" keyboardType="numeric" value={f.venda || ""} onChange={set("venda")} testID="cp-filtro-venda" /></View>
        <View style={fs.full}><DateInput label="De" value={f.de || ""} onChange={set("de")} testID="cp-filtro-de" /></View>
        <View style={fs.full}><DateInput label="Até" value={f.ate || ""} onChange={set("ate")} testID="cp-filtro-ate" /></View>
      </View>
    </Card>
    {!d ? <Loading /> : <>
      <Card>
        <Text style={fs.sec}>Por status</Text><Totais t={d.por_status} labels={ST_COM} testID="cp-totais-status" />
        <Text style={fs.sec}>Por função</Text><Totais t={d.por_funcao} labels={FUNC} testID="cp-totais-funcao" />
        <Text style={fs.sec}>Por pessoa</Text><Totais t={d.por_pessoa} testID="cp-totais-pessoa" />
        <View style={s.row}>{["xlsx", "pdf"].map((fm) => <Btn key={fm} small style={s.flex} variant="outline" label={fm === "xlsx" ? "Excel" : "PDF"} onPress={() => openFile(`/comissoes/exportar?${qs({ ...f, formato: fm })}`).catch((e) => toast.error(errMsg(e)))} testID={`cp-exportar-${fm}`} />)}</View>
      </Card>
      {!d.items.length ? <Empty testID="cp-vazio">Nenhum lançamento.</Empty> : <Card testID="cp-lista">{d.items.map((c: any) => (
        <View key={c.id} style={fs.linha} testID={`cp-row-${c.id}`}>
          <View style={s.between}><Text style={[s.bold, s.flex]}>{c.pessoa_nome} · {FUNC[c.funcao]}{c.tipo === "debito" ? " (débito)" : ""}</Text><Text style={fs.valor}>{brl(c.valor)}</Text></View>
          <Text style={[s.p, s.muted]}>Venda #{c.venda_numero} · {c.produto} · {c.cliente_nome} · parcela {c.parcela_n}/{c.parcela_qtd || ""}</Text>
          <View style={s.between}><Text style={fs.pill}>{ST_COM[c.status]}{c.lote_numero ? ` (lote #${c.lote_numero})` : ""}</Text><Text style={[s.p, s.muted]}>{c.data_prevista ? `previsto ${dBR(c.data_prevista)}` : "aguarda o boleto"}</Text></View>
        </View>
      ))}</Card>}
    </>}
  </>;
}

export function LoteDia({ onCriado }: { onCriado: () => void }) {
  const [data, setData] = useState("");
  const [pv, setPv] = useState<any>(null);
  const [sel, setSel] = useState<string[]>([]);
  const [rev, setRev] = useState(false);
  useEffect(() => {
    api.get("/lotes/preview", data ? { data } : {}).then((r: any) => { setPv(r); setSel(r.pessoas.flatMap((p: any) => p.itens.map((i: any) => i.id))); setRev(false); }).catch((e) => toast.error(errMsg(e)));
  }, [data]);
  if (!pv) return <Loading />;
  const pend = pv.pendencias;
  const fechar = async () => { try { const d = await api.post("/lotes", { data: pv.data, comissao_ids: sel, revisado: rev }); toast.success(`Lote #${d.numero} montado`); onCriado(); } catch (e) { toast.error(errMsg(e)); } };
  return <>
    <DateInput label="Dia de pagamento" value={data || pv.data} onChange={setData} testID="lote-data" />
    <P muted>{pv.dia}; carência {pv.cfg.carencia_dias} dias; nota {pv.cfg.pct_nota}%</P>
    {(pend.qtd > 0 || pend.sem_pix.length > 0) && (
      <Banner testID="lote-pendencias">
        <Text style={s.bold}>Pendências de semanas anteriores</Text>
        <Text style={s.p}>{pend.qtd} comissão(ões) em atraso, total {brl(pend.total)}{pend.pessoas.length ? ` — ${pend.pessoas.join(", ")}` : ""}. {pend.erros ? `${pend.erros} pagamento(s) com erro.` : ""}</Text>
        {pend.sem_pix.length > 0 && <Text style={[s.p, fs.red, s.bold]}>Sem chave Pix (complete o cadastro): {pend.sem_pix.join(", ")}</Text>}
        {pend.acumuladas.length > 0 && <Text style={s.p}>Abaixo do mínimo acumuladas há várias semanas: {pend.acumuladas.join(", ")}</Text>}
        {pend.qtd > 0 && <Toggle label="Revisei as pendências" value={rev} onChange={setRev} testID="lote-revisado" />}
      </Banner>
    )}
    {!pv.pessoas.length ? <Empty testID="lote-vazio">Nenhuma comissão liberada para este dia.</Empty> : pv.pessoas.map((p: any) => (
      <Card key={p.pessoa_id} testID={`lote-pessoa-${p.pessoa_id}`}>
        <Text style={s.bold}>{p.pessoa_nome} <Text style={s.muted}>({p.funcoes.map((x: string) => FUNC[x]).join(", ")})</Text></Text>
        <Text style={s.p}>Pix: {p.pix || <Text style={fs.red}>sem chave</Text>}</Text>
        <Text style={s.p}>bruto {brl(p.credito)} − nota {brl(p.desconto_nota)} − retenções {brl(p.retencao)}{p.debitos ? ` + débitos ${brl(p.debitos)}` : ""} = <Text style={s.bold}>{brl(p.liquido)}</Text>{p.abaixo_minimo ? " (abaixo do mínimo — acumula)" : ""}</Text>
        {p.itens.map((i: any) => (
          <View key={i.id} style={s.row}>
            <Check on={sel.includes(i.id)} onPress={() => setSel(sel.includes(i.id) ? sel.filter((x) => x !== i.id) : [...sel, i.id])} testID={`lote-item-${i.id}`} />
            <Text style={[s.p, s.flex, { fontSize: 12 }]}>Venda #{i.venda_numero} · {i.cliente_nome} · parcela {i.parcela_n} · {FUNC[i.funcao]} · {brl(i.valor)} · liberada {dBR(i.liberada_em)}{i.atrasada ? "  " : ""}{i.atrasada && <Text style={[fs.red, s.bold]}>Atrasada</Text>}</Text>
          </View>
        ))}
      </Card>
    ))}
    {pv.pessoas.length > 0 && <Btn label="Fechar lote" disabled={pend.qtd > 0 && !rev} onPress={fechar} testID="lote-fechar" />}
  </>;
}

export function Lotes() {
  const { can } = useAuth();
  const [ls, load] = useLoad(() => api.get("/lotes"), []);
  const act = async (fn: () => Promise<any>, msg: string) => { try { await fn(); toast.success(msg); load(); } catch (e) { toast.error(errMsg(e)); } };
  if (!ls) return <Loading />;
  if (!ls.length) return <Empty testID="lotes-vazio">Nenhum lote.</Empty>;
  return <>
    <P muted>Pagamento do lote (comprovantes e Pix via Asaas) é feito na versão web.</P>
    {ls.map((l: any) => (
      <Card key={l.id} testID={`lote-${l.numero}`}>
        <View style={s.between}><Text style={s.bold}>Lote #{l.numero} · {dBR(l.data)}</Text><Text style={fs.pill} testID={`lote-status-${l.numero}`}>{l.status}</Text></View>
        <P muted>{l.pessoas.length} pessoa(s) · {brl(l.total)} · montado por {l.montado_por}{l.aprovado_por ? ` · aprovado por ${l.aprovado_por}` : ""}</P>
        <View style={[s.row, { flexWrap: "wrap" }]}>
          {["xlsx", "pdf"].map((fm) => <Btn key={fm} small variant="outline" label={fm === "xlsx" ? "Excel" : "PDF"} onPress={() => openFile(`/lotes/${l.id}/exportar?formato=${fm}`).catch((e) => toast.error(errMsg(e)))} testID={`lote-exp-${fm}-${l.numero}`} />)}
          {l.status === "montado" && can("lotes.aprovar") && <Btn small label="Aprovar" onPress={() => act(() => api.post(`/lotes/${l.id}/aprovar`), "Lote aprovado")} testID={`lote-aprovar-${l.numero}`} />}
          {l.pessoas.every((p: any) => p.status === "pendente") && <Btn small variant="ghost" label="Desfazer" onPress={async () => { if (await confirm("Desfazer lote", `Desfazer o lote #${l.numero}? As comissões voltam para Liberada.`)) act(() => api.del(`/lotes/${l.id}`), "Lote desfeito"); }} testID={`lote-desfazer-${l.numero}`} />}
        </View>
        {l.pessoas.map((p: any) => (
          <View key={p.pessoa_id} style={fs.linha}>
            <View style={s.between}><Text style={[s.p, s.flex]}>{p.pessoa_nome} · {p.funcoes.map((x: string) => FUNC[x]).join(", ")}</Text><Text style={s.bold}>{brl(p.liquido)}</Text></View>
            <Text style={[s.p, s.muted]}>{p.pix || "sem Pix"} · {p.status}{p.erro && p.status !== "pago" ? ` — ${p.erro}` : ""}</Text>
          </View>
        ))}
      </Card>
    ))}
  </>;
}

export function Atrasadas() {
  const [f, setF] = useState<any>({ dias: 0 });
  const [it] = useLoad(() => api.get("/comissoes/atrasadas", f), [JSON.stringify(f)]);
  return <>
    <View style={fs.grid}>
      <View style={fs.cell}><Select label="Função" value={f.funcao || ""} placeholder="Todas" options={opts(FUNC)} onChange={(v) => setF({ ...f, funcao: v })} testID="atr-filtro-funcao" /></View>
      <View style={fs.cell}><Input label="Atraso mínimo (dias)" keyboardType="numeric" value={String(f.dias)} onChange={(v) => setF({ ...f, dias: Number(v) || 0 })} testID="atr-filtro-dias" /></View>
    </View>
    {!it ? <Loading /> : !it.length ? <Empty testID="atr-vazio">Nenhuma comissão em atraso.</Empty> : <Card testID="atr-lista">{it.map((c: any) => (
      <View key={c.id} style={fs.linha}>
        <View style={s.between}><Text style={[s.bold, s.flex]}>{c.pessoa_nome} · {FUNC[c.funcao]}</Text><Text style={fs.valor}>{brl(c.valor)}</Text></View>
        <Text style={s.p}>Venda #{c.venda_numero} · previsto {dBR(c.data_prevista)} · <Text style={[fs.red, s.bold]}>{c.dias_atraso} dias</Text></Text>
      </View>
    ))}</Card>}
  </>;
}
