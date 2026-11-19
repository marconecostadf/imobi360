import { useEffect, useState } from "react";
import { Text, View } from "react-native";
import { api, errMsg, postPdf } from "@/src/api";
import { fmtDateTime } from "@/src/format";
import { toast } from "@/src/toast";
import { C } from "@/src/theme";
import { Btn, Card, Chip, H, Input, P, s } from "@/src/ui";

// Modelos de documentos no app: texto com campos [[campo]] (blocos que não podem ser apagados letra a letra), versões, restaurar e pré-visualizar.
const toks = (t: string) => (t.match(/\[\[[a-z_/]+\]\]/g) || []).join("|");
const paraTexto = (h: string) => h.replace(/<\/(p|li)>/g, "\n\n").replace(/<br\s*\/?>/g, "\n").replace(/<(\/?)(b|i|u)>/g, "<$1$2>").replace(/<(?!\/?(b|i|u)>)[^>]+>/g, "").replace(/\n{3,}/g, "\n\n").trim();
const paraHtml = (t: string) => t.split(/\n{2,}/).map((x) => `<p>${x.replace(/\n/g, "<br>")}</p>`).join("");

function Secao({ rot, valor, campos, onChange, testID }: any) {
  const [t, setT] = useState(paraTexto(valor));
  useEffect(() => { setT(paraTexto(valor)); }, [valor]);
  const mudar = (v: string) => {
    const a = toks(t).split("|").filter(Boolean), b = toks(v).split("|").filter(Boolean);
    const quebrado = (v.match(/\[\[|\]\]/g) || []).length !== b.length * 2;
    if (quebrado || (b.length < a.length && !a.every((x, i) => b.includes(x) || a.indexOf(x) !== i))) { toast.error("Campos automáticos só podem ser removidos inteiros (use o botão ×)"); return; }
    setT(v); onChange(paraHtml(v));
  };
  const usados = [...new Set((t.match(/\[\[([a-z_/]+)\]\]/g) || []))];
  return (
    <View style={{ gap: 6 }}>
      <Text style={[s.p, s.bold]}>{rot}</Text>
      <Input multiline value={t} onChange={mudar} testID={testID} style={{ minHeight: 160 }} />
      <View style={[s.row, { flexWrap: "wrap" }]}>{usados.map((k) => <Chip key={k} label={`× ${campos[k.slice(2, -2)] || k}`} onPress={() => { const v = t.split(k).join(""); setT(v); onChange(paraHtml(v)); }} testID={`${testID}-remover-${k.slice(2, -2)}`} />)}</View>
      <View style={[s.row, { flexWrap: "wrap" }]}>{Object.entries(campos).slice(0, 40).map(([k, l]: any) => <Chip key={k} label={`+ ${l}`} onPress={() => { const v = `${t} [[${k}]]`; setT(v); onChange(paraHtml(v)); }} testID={`${testID}-campo-${k}`} />)}</View>
    </View>
  );
}

function Modelo({ m, campos, reload }: any) {
  const [sec, setSec] = useState<any>(m.secoes);
  useEffect(() => { setSec(m.secoes); }, [m.versao]); // eslint-disable-line react-hooks/exhaustive-deps
  const salvar = async () => { try { const r: any = await api.put(`/modelos-doc/${m.id}`, { secoes: sec }); toast.success(`Modelo salvo (versão ${r.versao})`); reload(); } catch (e) { toast.error(errMsg(e)); } };
  const restaurar = async (v: number) => { try { await api.post(`/modelos-doc/${m.id}/restaurar/${v}`); toast.success("Versão restaurada"); reload(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card testID={`modelo-${m.id}`}>
      <H>{m.nome}</H>
      <P muted>Versão atual: {m.versao}. Negrito/itálico/sublinhado: use &lt;b&gt;, &lt;i&gt;, &lt;u&gt;. Assinaturas e testemunhas são automáticas.</P>
      {Object.keys(m.secoes).map((k) => <Secao key={k} rot={m.rotulos[k]} valor={m.secoes[k]} campos={campos} onChange={(h: string) => setSec((x: any) => ({ ...x, [k]: h }))} testID={`modelo-${m.id}-${k}`} />)}
      <Btn label="Salvar" onPress={salvar} testID={`modelo-${m.id}-salvar`} />
      <Btn variant="outline" label="Pré-visualizar (PDF)" onPress={() => postPdf(`/modelos-doc/${m.id}/preview`, { secoes: sec }, `${m.id}.pdf`).catch((e) => toast.error(errMsg(e)))} testID={`modelo-${m.id}-preview`} />
      <Text style={[s.p, s.bold]}>Histórico de versões</Text>
      {m.historico.map((h: any) => (
        <View key={h.versao} style={[s.row, { justifyContent: "space-between" }]}>
          <Text style={[s.p, { flex: 1, color: C.onSurfaceSecondary }]}>Versão {h.versao} · {h.por} · {fmtDateTime(h.em)}</Text>
          {h.versao !== m.versao && <Btn small variant="ghost" label="Restaurar" onPress={() => restaurar(h.versao)} testID={`modelo-${m.id}-restaurar-${h.versao}`} />}
        </View>
      ))}
    </Card>
  );
}

export function ModelosDoc() {
  const [d, setD] = useState<any>(null);
  const load = () => api.get("/modelos-doc").then(setD).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { load(); }, []);
  if (!d) return null;
  return <View style={{ gap: 12 }} testID="modelos-doc">{d.modelos.map((m: any) => <Modelo key={m.id} m={m} campos={d.campos} reload={load} />)}</View>;
}
