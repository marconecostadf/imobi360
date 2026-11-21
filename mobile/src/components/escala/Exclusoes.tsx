import { useEffect, useState } from "react";
import { Alert, Pressable, Text, View } from "react-native";
import { Pencil, Plus, Trash2 } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { DIAS, br, hoje } from "@/src/escala";
import { C } from "@/src/theme";
import { Btn, Chip, DateInput, Input, Label, P, Select, confirm, s } from "@/src/ui";
import { toast } from "@/src/toast";
import { useAuth } from "@/src/auth";
import { turnoDe } from "@/src/components/escala/Turnos";
import { erroEscala } from "@/src/components/escala/ErroEscala";

export const XTXT = "-x-x-x-x-x-x-x-";

/** Dia/turno excluído (sem plantão): -x-x-x- em cinza; toque mostra o motivo. */
export function XCel({ c, testID }: { c: any; testID?: string }) {
  return (
    <Pressable onPress={() => Alert.alert("Sem plantão", c.motivo)} style={{ flex: 1, backgroundColor: "#E5E7EB", borderRadius: 6, paddingVertical: 4, paddingHorizontal: 6 }} testID={testID || `xcel-${c.local_id}-${c.periodo_id}-${c.data}`}>
      <Text numberOfLines={1} style={{ color: "#6B7280", fontSize: 12, textAlign: "center", fontFamily: "monospace" }}>{XTXT}</Text>
    </Pressable>
  );
}

const VAZIO = { modo: "data", datas: [] as string[], inicio: "", fim: "", dias: [] as number[], turno: "dia", motivo: "" };
const st = (x: any) => (x.fim < hoje() ? "encerradas" : x.inicio > hoje() ? "futuras" : "vigentes");

function Form({ local, inicial, onSaved, onCancel }: any) {
  const [f, setF] = useState<any>(inicial);
  const [nova, setNova] = useState("");
  const sv = (k: string) => (v: any) => setF((x: any) => ({ ...x, [k]: v }));
  const turnos = [...new Set((local.periodos || []).map((p: any) => p.turno || turnoDe(p)))];
  const salvar = async (confirmar = false): Promise<void> => {
    const body = { ...f, datas: f.modo === "data" ? [f.inicio] : f.datas, confirmar };
    try {
      const d: any = f.id ? await api.put(`/local-exclusoes/${f.id}`, body) : await api.post(`/plantao-locais/${local.id}/exclusoes`, body);
      toast.success(d.retirados ? `Exclusão salva – ${d.retirados} corretor(es) retirado(s) e avisado(s)` : "Exclusão salva");
      onSaved(d);
    } catch (e: any) {
      const d = e?.detail || e?.response?.data?.detail;
      if (d?.code === "exclusao_com_corretores") { if (await confirm("Corretores escalados", d.message)) return salvar(true); } else erroEscala(e);
    }
  };
  return (
    <View style={{ gap: 8, borderWidth: 1, borderColor: C.border, borderRadius: 12, padding: 10 }} testID="exclusao-form">
      <View style={[s.row, { flexWrap: "wrap" }]}>{[["data", "Uma data"], ["periodo", "Período"], ["datas", "Várias datas"]].map(([k, l]) => <Chip key={k} label={l} active={f.modo === k} onPress={() => sv("modo")(k)} testID={`exclusao-modo-${k}`} />)}</View>
      {f.modo === "data" && <DateInput label="Data" value={f.inicio} onChange={sv("inicio")} testID="exclusao-data" />}
      {f.modo === "periodo" && <>
        <DateInput label="Data inicial" value={f.inicio} onChange={sv("inicio")} testID="exclusao-inicio" />
        <DateInput label="Data final" value={f.fim} onChange={sv("fim")} testID="exclusao-fim" />
        <Label>Dias da semana (opcional – nenhum = todos)</Label>
        <View style={[s.row, { flexWrap: "wrap" }]}>{DIAS.map((d, i) => <Chip key={d} label={d} active={f.dias.includes(i)} onPress={() => sv("dias")(f.dias.includes(i) ? f.dias.filter((x: number) => x !== i) : [...f.dias, i])} testID={`exclusao-dia-${i}`} />)}</View>
      </>}
      {f.modo === "datas" && <>
        <DateInput label="Adicionar data" value={nova} onChange={(v: string) => { setNova(""); if (v) sv("datas")([...new Set([...f.datas, v])].sort()); }} testID="exclusao-datas-add" />
        <View style={[s.row, { flexWrap: "wrap" }]} testID="exclusao-datas-sel">{f.datas.map((d: string) => <Chip key={d} label={`${br(d).slice(0, 5)} ✕`} active onPress={() => sv("datas")(f.datas.filter((x: string) => x !== d))} testID={`exclusao-data-${d}`} />)}</View>
      </>}
      <Select label="Turno excluído" value={f.turno} allowEmpty={false} onChange={sv("turno")} testID="exclusao-turno"
        options={[{ value: "dia", label: "Dia todo" }, ...(turnos.includes("manha") ? [{ value: "manha", label: "Somente manhã" }] : []), ...(turnos.includes("tarde") ? [{ value: "tarde", label: "Somente tarde" }] : [])]} />
      <Input label="Motivo (opcional)" value={f.motivo} onChange={sv("motivo")} placeholder="Feriado, Stand fechado, Evento…" testID="exclusao-motivo" />
      <View style={s.row}><Btn style={s.flex} small label="Salvar exclusão" onPress={() => salvar()} testID="exclusao-salvar" /><Btn small variant="ghost" label="Cancelar" onPress={onCancel} testID="exclusao-cancelar" /></View>
    </View>
  );
}

export function Exclusoes({ locais }: { locais: any[] }) {
  const { can } = useAuth();
  const ger = can("escala.local_exclusoes");
  const [lid, setLid] = useState("");
  const [xs, setXs] = useState<any[]>([]);
  const [filtro, setFiltro] = useState("vigentes");
  const [ed, setEd] = useState<any>(null);
  const local = locais.find((l) => l.id === lid);
  const load = () => { if (lid) api.get(`/plantao-locais/${lid}/exclusoes`).then(setXs).catch(() => {}); };
  useEffect(() => { if (!lid && locais.length) setLid(locais[0].id); }, [locais, lid]);
  useEffect(() => { setEd(null); load(); }, [lid]); // eslint-disable-line
  const rem = async (x: any) => {
    if (!(await confirm("Remover exclusão", `Remover ${x.descricao}? O dia/turno volta a ter plantão (vaga em aberto).`))) return;
    try { const d: any = await api.del(`/local-exclusoes/${x.id}`); toast.success(`Exclusão removida – ${d.vagas} vaga(s) em aberto`); load(); } catch (e) { erroEscala(e); }
  };
  const lista = xs.filter((x) => filtro === "todas" || st(x) === filtro);
  return (
    <View style={{ gap: 8, borderTopWidth: 1, borderTopColor: C.divider, paddingTop: 8 }} testID="exclusoes">
      <Label>Datas e períodos de exclusão (sem plantão)</Label>
      <Select label="Local" value={lid} allowEmpty={false} onChange={setLid} options={locais.map((l) => ({ value: l.id, label: l.nome }))} testID="exclusoes-local" />
      <View style={[s.row, { flexWrap: "wrap" }]}>{["vigentes", "futuras", "encerradas", "todas"].map((k) => <Chip key={k} label={k} active={filtro === k} onPress={() => setFiltro(k)} testID={`exclusoes-filtro-${k}`} />)}</View>
      {ger && local && !ed && <Btn small variant="outline" label="Incluir exclusão" icon={<Plus size={14} color={C.onSurface} />} onPress={() => setEd(VAZIO)} testID="exclusao-incluir" style={{ alignSelf: "flex-start" }} />}
      {ed && local && <Form local={local} inicial={ed} onSaved={(x: any) => { setEd(null); if (x && filtro !== "todas") setFiltro(st(x)); load(); }} onCancel={() => setEd(null)} />}
      {lista.map((x) => (
        <View key={x.id} style={[s.between, { borderWidth: 1, borderColor: C.border, borderRadius: 10, padding: 8 }]} testID={`exclusao-${x.id}`}>
          <View style={s.flex}><Text style={[s.p, s.bold]} testID={`exclusao-desc-${x.id}`}>{x.descricao}</Text><P muted>por {x.updated_by || x.created_by}</P></View>
          {ger && <>
            <Btn small variant="ghost" label="" icon={<Pencil size={16} color={C.onSurface} />} onPress={() => setEd(x)} testID={`exclusao-editar-${x.id}`} />
            <Btn small variant="ghost" label="" icon={<Trash2 size={16} color={C.error} />} onPress={() => rem(x)} testID={`exclusao-remover-${x.id}`} />
          </>}
        </View>
      ))}
      {!lista.length && <P muted testID="exclusoes-vazia">Nenhuma exclusão{filtro === "todas" ? "" : ` ${filtro.slice(0, -1)}`}.</P>}
    </View>
  );
}
