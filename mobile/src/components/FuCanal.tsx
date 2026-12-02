import { useEffect, useState } from "react";
import { Text, View } from "react-native";
import { api, errMsg, openFile } from "@/src/api";
import { useAuth } from "@/src/auth";
import { fmtDateTime } from "@/src/format";
import { C } from "@/src/theme";
import { Btn, Card, DateInput, Empty, H, Input, P, Select, Toggle, s } from "@/src/ui";
import { toast } from "@/src/toast";

/** Espelha frontend/src/components/FuCanal.jsx */
let CACHE: any = null;
export const useFuCfg = () => {
  const [c, setC] = useState<any>(CACHE);
  useEffect(() => { if (!CACHE) api.get("/config/fu-canais").then((r: any) => { CACHE = r; setC(r); }).catch(() => {}); }, []);
  return c;
};

export function CanalResultado({ canal, setCanal, resultado, setResultado, prefix }: { canal: string; setCanal: (v: string) => void; resultado: string; setResultado: (v: string) => void; prefix: string }) {
  const c = useFuCfg();
  if (!c) return null;
  return (
    <View style={{ gap: 6 }} testID={`${prefix}-canal-resultado`}>
      <Select label="CANAL UTILIZADO *" value={canal} onChange={setCanal} placeholder="Escolha o canal…" options={c.canais.map((x: any) => ({ value: x.id, label: x.nome }))} testID={`${prefix}-canal`} />
      <Select label="RESULTADO DO CONTATO *" value={resultado} onChange={setResultado} placeholder="Escolha o resultado…" options={c.resultados.map((x: any) => ({ value: x.id, label: x.nome }))} testID={`${prefix}-resultado`} />
    </View>
  );
}

export function ContatosLead({ lid, rev }: { lid: string; rev: number }) {
  const c = useFuCfg();
  const [l, setL] = useState<any[]>([]);
  const [ed, setEd] = useState<any>(null);
  const load = () => api.get(`/crm/leads/${lid}/fu-contatos`).then(setL).catch(() => {});
  useEffect(() => { load(); }, [lid, rev]); // eslint-disable-line
  if (!l.length || !c) return null;
  const salvar = () => api.put(`/fu-contatos/${ed.id}/resultado`, { resultado: ed.resultado, texto: ed.texto || "" }).then(() => { toast.success("Resultado atualizado"); setEd(null); load(); }).catch((e) => toast.error(errMsg(e)));
  return (
    <Card testID="fu-contatos-lead">
      <H>Contatos registrados</H>
      {l.map((x) => (
        <View key={x.id} style={{ borderBottomWidth: 1, borderColor: C.border, paddingVertical: 4 }} testID={`fu-contato-${x.id}`}>
          <Text style={s.p}>{fmtDateTime(x.em)} · {x.por} · {x.canal_nome} · <Text style={s.bold}>{x.resultado_nome}</Text>{x.texto ? ` · ${x.texto}` : ""}</Text>
          {(x.atualizacoes || []).map((u: any, i: number) => <P key={i} muted>Atualizado em {fmtDateTime(u.em)} por {u.por}: {u.de} → {u.para}</P>)}
          {x.canal === "whatsapp" && (ed?.id === x.id ? <>
            <Select label="Novo resultado" value={ed.resultado} allowEmpty={false} onChange={(v) => setEd({ ...ed, resultado: v })} options={c.resultados.map((r: any) => ({ value: r.id, label: r.nome }))} testID={`fu-contato-novo-${x.id}`} />
            <Input label="Anotação" value={ed.texto || ""} onChange={(v) => setEd({ ...ed, texto: v })} testID={`fu-contato-nota-${x.id}`} />
            <Btn small label="Salvar" onPress={salvar} testID={`fu-contato-salvar-${x.id}`} /></>
            : <Btn small variant="ghost" label="Atualizar resultado" onPress={() => setEd({ id: x.id, resultado: x.resultado })} testID={`fu-contato-atualizar-${x.id}`} />)}
        </View>
      ))}
    </Card>
  );
}

export function FuCanaisCfg() {
  const { can } = useAuth();
  const [c, setC] = useState<any>(null);
  useEffect(() => { api.get("/config/fu-canais").then(setC).catch(() => {}); }, []);
  if (!c) return null;
  const pode = can("followup.canais_config");
  const salvar = () => api.put("/config/fu-canais", c).then((r: any) => { CACHE = r; setC(r); toast.success("Listas salvas"); }).catch((e) => toast.error(errMsg(e)));
  const Lista = ({ k, titulo, efetivo }: { k: string; titulo: string; efetivo?: boolean }) => (
    <View style={{ gap: 4 }} testID={`fu-cfg-${k}`}><Text style={s.bold}>{titulo}</Text>
      {c[k].map((x: any, i: number) => (
        <View key={x.id || i} style={{ gap: 2 }}>
          <Input value={x.nome} editable={pode} onChange={(v) => setC({ ...c, [k]: c[k].map((y: any, j: number) => (j === i ? { ...y, nome: v } : y)) })} testID={`fu-cfg-${k}-${i}`} />
          {efetivo && x.id !== "nao_atendeu" && <Toggle label="Conta como contato efetivo" value={!!x.efetivo} disabled={!pode} onChange={(v: boolean) => setC({ ...c, [k]: c[k].map((y: any, j: number) => (j === i ? { ...y, efetivo: v } : y)) })} testID={`fu-cfg-${k}-ef-${i}`} />}
          {pode && !["ligacao", "whatsapp", "nao_atendeu", "conversou"].includes(x.id) && <Btn small variant="ghost" label="Remover" onPress={() => setC({ ...c, [k]: c[k].filter((_: any, j: number) => j !== i) })} testID={`fu-cfg-${k}-rm-${i}`} />}
        </View>))}
      {pode && <Btn small variant="outline" label="Incluir" onPress={() => setC({ ...c, [k]: [...c[k], { nome: "", efetivo: true }] })} testID={`fu-cfg-${k}-add`} />}
    </View>
  );
  return (
    <Card testID="fu-canais-cfg">
      <H>Canais e resultados do follow-up</H>
      {Lista({ k: "canais", titulo: "Canais utilizados" })}
      {Lista({ k: "resultados", titulo: "Resultados do contato", efetivo: true })}
      <Input label="Conversão nos X dias seguintes" keyboardType="number-pad" editable={pode} value={String(c.dias_conversao)} onChange={(v) => setC({ ...c, dias_conversao: Number(v) || 30 })} testID="fu-cfg-dias" />
      {pode && <Btn label="Salvar listas" onPress={salvar} testID="fu-cfg-salvar" />}
    </Card>
  );
}

const Barra = ({ v, max, cor }: { v: number; max: number; cor: string }) => <View style={{ height: 8, borderRadius: 4, backgroundColor: cor, width: `${max ? Math.max(3, (100 * v) / max) : 0}%` }} />;
const CORES = ["#0f766e", "#16a34a", "#f59e0b", "#6366f1"];

export function Efetividade() {
  const [f, setF] = useState<any>({ de: "", ate: "", corretor_id: "", canal: "", produto_id: "" });
  const [d, setD] = useState<any>(null);
  useEffect(() => { api.get("/followups/efetividade", Object.fromEntries(Object.entries(f).filter(([, v]) => v))).then(setD).catch((e) => toast.error(errMsg(e))); }, [f]);
  if (!d) return null;
  const ks = Object.keys(d.por_canal);
  const qs = Object.entries(f).filter(([, v]) => v).map(([k, v]) => `${k}=${v}`).join("&");
  return (
    <View style={{ gap: 10 }} testID="efetividade">
      <H>Efetividade do follow-up</H>
      <P muted testID="efe-escopo">{d.escopo === "proprio" ? "Seus números" : "Equipe/empresa"} · conversão em {d.dias_conversao} dias</P>
      <View style={s.row}><View style={{ flex: 1 }}><DateInput label="De" value={f.de} onChange={(v) => setF({ ...f, de: v })} testID="efe-f-de" /></View><View style={{ flex: 1 }}><DateInput label="Até" value={f.ate} onChange={(v) => setF({ ...f, ate: v })} testID="efe-f-ate" /></View></View>
      <Select label="Canal" value={f.canal} onChange={(v) => setF({ ...f, canal: v })} placeholder="Todos" options={Object.entries(d.canais).map(([value, label]: any) => ({ value, label }))} testID="efe-f-canal" />
      {d.escopo === "equipe" && <Select label="Corretor" value={f.corretor_id} onChange={(v) => setF({ ...f, corretor_id: v })} placeholder="Todos" searchable options={d.opcoes.corretores.map(([value, label]: any) => ({ value, label }))} testID="efe-f-corretor" />}
      <Select label="Produto" value={f.produto_id} onChange={(v) => setF({ ...f, produto_id: v })} placeholder="Todos" options={d.opcoes.produtos.map(([value, label]: any) => ({ value, label }))} testID="efe-f-produto" />
      <View style={s.row}><Btn small variant="outline" label="Excel" onPress={() => openFile(`/followups/efetividade/exportar?formato=xlsx&${qs}`)} testID="efe-excel" />
        <Btn small variant="outline" label="PDF" onPress={() => openFile(`/followups/efetividade/exportar?formato=pdf&${qs}`)} testID="efe-pdf" /></View>
      {d.total === 0 ? <Empty>Nenhum contato registrado no período.</Empty> : <>
        {ks.map((k) => { const v = d.por_canal[k]; return (
          <Card key={k} testID={`efe-canal-${k}`}>
            <Text style={s.bold}>{d.canais[k]} · {v.total} contatos · {v.pct_uso}% de uso</Text>
            <P>Contato efetivo: {v.taxa_efetivo}% ({v.efetivos}/{v.total})</P>
            <P>Conversão: visitas {v.visitas} · simulações {v.orcamentos} · vendas {v.vendas} · {v.taxa_conversao}%</P>
            <P muted>No prazo {v.no_prazo} × atrasados {v.atrasados} · termômetro subiu {v.termo_subiu} / desceu {v.termo_desceu}</P>
          </Card>); })}
        <Card testID="efe-graf">
          <Text style={s.bold}>Taxa de contato efetivo por corretor (ligação × WhatsApp)</Text>
          {d.por_corretor.map((r: any) => <View key={r.corretor_id} style={{ gap: 2, marginTop: 4 }}><P>{r.corretor_nome}</P>
            {ks.map((k, i) => <View key={k} style={[s.row, { alignItems: "center" }]}><Text style={[s.p, { width: 80, fontSize: 11 }]}>{d.canais[k]}</Text><View style={{ flex: 1 }}><Barra v={r.canais[k]?.taxa_efetivo || 0} max={100} cor={CORES[i % 4]} /></View><Text style={[s.p, { width: 44, fontSize: 11 }]}>{r.canais[k]?.taxa_efetivo ?? 0}%</Text></View>)}</View>)}
        </Card>
        <Card testID="efe-ranking"><Text style={s.bold}>Ranking por canal</Text>
          {ks.map((k) => <View key={k}><P>{d.canais[k]} – contato efetivo: {d.ranking[k].efetivo.map((r: any, i: number) => `${i + 1}. ${r.corretor_nome} ${r.valor}%`).join(" · ")}</P>
            <P muted>Conversão: {d.ranking[k].conversao.map((r: any, i: number) => `${i + 1}. ${r.corretor_nome} ${r.valor}%`).join(" · ")}</P></View>)}</Card>
      </>}
    </View>
  );
}
