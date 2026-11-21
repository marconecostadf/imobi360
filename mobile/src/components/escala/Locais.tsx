import { useEffect, useState } from "react";
import { QtdGrid, turnoDe } from "@/src/components/escala/Turnos";
import { Text, View } from "react-native";
import { Pencil, Plus, Trash2 } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { useProdutos } from "@/src/leads";
import { DIAS, opts } from "@/src/escala";
import { C } from "@/src/theme";
import { Btn, Card, Chip, Empty, H, Input, Label, Loading, P, Select, TimeInput, Toggle, confirm, s } from "@/src/ui";
import { toast } from "@/src/toast";
import { useAuth } from "@/src/auth";
import { Exclusoes } from "@/src/components/escala/Exclusoes";
import { erroEscala } from "@/src/components/escala/ErroEscala";

const NOVO = { tipo: "empreendimento", empreendimento_id: "", nome: "", dias: [1, 2, 3, 4, 5, 6], ativo: true,
  periodos: [{ nome: "Manhã", inicio: "08:00", fim: "13:00", vagas: 1 }, { nome: "Tarde", inicio: "13:00", fim: "18:00", vagas: 1 }] };

function Editor({ inicial, onSaved, onCancel }: { inicial: any; onSaved: () => void; onCancel: () => void }) {
  const produtos = useProdutos().filter((p) => p.id !== "imoveis");
  const [f, setF] = useState<any>(inicial);
  const sv = (k: string) => (v: any) => setF((x: any) => ({ ...x, [k]: v }));
  const per = (i: number, k: string, v: any) => setF((x: any) => ({ ...x, periodos: x.periodos.map((p: any, j: number) => (j === i ? { ...p, [k]: k === "vagas" ? Number(v) || 1 : v } : p)) }));
  const salvar = async () => {
    try { if (f.id) await api.put(`/plantao-locais/${f.id}`, f); else await api.post("/plantao-locais", f); toast.success("Local salvo"); onSaved(); } catch (e) { erroEscala(e); }
  };
  return (
    <Card testID="local-editor">
      <Select label="Tipo" value={f.tipo} onChange={sv("tipo")} allowEmpty={false} options={[{ value: "empreendimento", label: "Empreendimento" }, { value: "avulso", label: "Local avulso (stand, escritório)" }]} testID="local-tipo" />
      {f.tipo === "empreendimento" && <Select label="Empreendimento" value={f.empreendimento_id} onChange={sv("empreendimento_id")} options={opts(produtos)} testID="local-emp" />}
      <Input label={f.tipo === "empreendimento" ? "Nome (opcional)" : "Nome do local"} value={f.nome} onChange={sv("nome")} testID="local-nome" />
      <Input label="Prioridade (1 = maior)" keyboardType="number-pad" value={f.prioridade == null ? "" : String(f.prioridade)} onChange={(v) => sv("prioridade")(Number(v) || null)} testID="local-prioridade" />
      <Label>Dias da semana em que a escala funciona</Label>
      <View style={[s.row, { flexWrap: "wrap" }]}>{([["Todos", [0, 1, 2, 3, 4, 5, 6]], ["Seg a Sex", [1, 2, 3, 4, 5]], ["Fim de semana", [0, 6]]] as [string, number[]][]).map(([l, d]) => <Chip key={l} label={l} active={false} onPress={() => sv("dias")(d)} testID={`local-dias-${l}`} />)}</View>
      <View style={[s.row, { flexWrap: "wrap" }]}>{DIAS.map((d, i) => <Chip key={d} label={d} active={f.dias.includes(i)} onPress={() => sv("dias")(f.dias.includes(i) ? f.dias.filter((x: number) => x !== i) : [...f.dias, i])} testID={`local-dia-${i}`} />)}</View>
      <Label>Períodos (1 ou 2)</Label>
      {f.periodos.map((p: any, i: number) => (
        <View key={i} style={{ gap: 6, borderTopWidth: 1, borderTopColor: C.divider, paddingTop: 8 }}>
          <View style={s.grid2}><Input style={s.half} label="Nome" value={p.nome} onChange={(v) => per(i, "nome", v)} testID={`local-per-nome-${i}`} /><Input style={s.half} label="Vagas" keyboardType="number-pad" value={String(p.vagas)} onChange={(v) => per(i, "vagas", v)} testID={`local-per-vagas-${i}`} /></View>
          <View style={s.grid2}><TimeInput style={s.half} label="Início" value={p.inicio} onChange={(v) => per(i, "inicio", v)} testID={`local-per-ini-${i}`} /><TimeInput style={s.half} label="Fim" value={p.fim} onChange={(v) => per(i, "fim", v)} testID={`local-per-fim-${i}`} /></View>
          <View style={[s.row, { flexWrap: "wrap" }]}>{[["manha", "Manhã"], ["tarde", "Tarde"], ["outro", "Integral/noite"]].map(([k, l]) => <Chip key={k} label={l} active={(p.turno || turnoDe(p)) === k} onPress={() => per(i, "turno", k)} testID={`local-per-turno-${i}-${k}`} />)}</View>
          {f.periodos.length > 1 && <Btn small variant="ghost" label="Remover período" icon={<Trash2 size={14} color={C.error} />} onPress={() => sv("periodos")(f.periodos.filter((_: any, j: number) => j !== i))} testID={`local-per-rem-${i}`} />}
        </View>
      ))}
      {f.periodos.length < 2 && <Btn small variant="outline" label="+ período" onPress={() => sv("periodos")([...f.periodos, { nome: "Tarde", inicio: "13:00", fim: "18:00", vagas: 1 }])} testID="local-per-add" />}
      <QtdGrid f={f} setF={setF} />
      <Toggle label="Ativo" value={f.ativo} onChange={sv("ativo")} testID="local-ativo" />
      <View style={s.row}><Btn style={s.flex} label="Salvar local" onPress={salvar} testID="local-salvar" /><Btn variant="ghost" label="Cancelar" onPress={onCancel} testID="local-cancelar" /></View>
    </Card>
  );
}

// "Não permitir o mesmo corretor nos dois plantões do mesmo dia" — por local, salvo no próprio local (mesma rota/regras)
function UmPlantaoPorDia({ locais, onSaved }: { locais: any[]; onSaved: () => void }) {
  const { can } = useAuth();
  const alternar = async (l: any, v: boolean) => {
    try {
      const r: any = await api.put(`/plantao-locais/${l.id}`, { ...l, um_plantao_por_dia: v });
      toast.success(`${l.nome}: ${v ? "Ligado" : "Desligado"}`);
      const cf = r?.conflitos_dois;
      if (cf) await confirm("Parâmetro ligado", cf.length ? `Escalas publicadas com corretor nos dois plantões do dia (nada foi alterado):\n• ${cf.map((x: any) => x.texto).join("\n• ")}` : "Nenhum corretor está nos dois plantões do mesmo dia nas escalas publicadas.");
      onSaved();
    } catch (e) { erroEscala(e); }
  };
  return (
    <View style={{ gap: 6, borderTopWidth: 1, borderTopColor: C.divider, paddingTop: 8 }} testID="param-um-plantao">
      <Label>Não permitir o mesmo corretor nos dois plantões do mesmo dia</Label>
      {locais.map((l) => <Toggle key={l.id} label={`${l.nome} (${l.um_plantao_por_dia ? "Ligado" : "Desligado"})`} hint="Vale somente nos dias com mais de um plantão no local." value={!!l.um_plantao_por_dia} disabled={!can("escala.local_um_plantao")} onChange={(v) => alternar(l, v)} testID={`param-um-plantao-${l.id}`} />)}
      {!locais.length && <P muted>Cadastre um local primeiro.</P>}
    </View>
  );
}

function Parametros({ locais, onSaved }: { locais: any[]; onSaved: () => void }) {
  const [c, setC] = useState<any>(null);
  useEffect(() => { api.get("/escala/config").then(setC).catch(() => {}); }, []);
  if (!c) return <Loading />;
  const salvar = async () => { try { setC(await api.put("/escala/config", c)); toast.success("Parâmetros salvos"); } catch (e) { erroEscala(e); } };
  return (
    <Card testID="escala-parametros">
      <H>Parâmetros da escala</H>
      <TimeInput label="Horário do lembrete (dia anterior)" value={c.lembrete_hora} onChange={(v) => setC({ ...c, lembrete_hora: v })} testID="param-lembrete" />
      <Input label="Aviso antecipado de ausência (horas)" keyboardType="number-pad" value={String(c.aviso_antecipado_h ?? "")} onChange={(v) => setC({ ...c, aviso_antecipado_h: Number(v.replace(/\D/g, "")) })} testID="param-antecedencia" />
      <Toggle label="Trocas e cessões exigem aprovação do gerente (padrão: só notificar a cadeia acima)" value={!!c.trocas_aprovacao} onChange={(v) => setC({ ...c, trocas_aprovacao: v })} testID="param-aprovacao" />
      <Toggle label="Evitar a MESMA DUPLA em plantões consecutivos do local" value={c.regra_dupla !== false} onChange={(v) => setC({ ...c, regra_dupla: v })} testID="param-regra-dupla" />
      <Toggle label="Evitar o MESMO CORRETOR em dias consecutivos" value={c.regra_consecutivo !== false} onChange={(v) => setC({ ...c, regra_consecutivo: v })} testID="param-regra-consecutivo" />
      <Toggle label="Oferecer plantões vagos (ausência) aos colegas elegíveis" value={!!c.oferecer_vaga} onChange={(v) => setC({ ...c, oferecer_vaga: v })} testID="param-oferecer" />
      <Btn label="Salvar parâmetros" onPress={salvar} testID="param-salvar" />
      <UmPlantaoPorDia locais={locais} onSaved={onSaved} />
      <Exclusoes locais={locais} />
    </Card>
  );
}

export function Locais() {
  const [items, setItems] = useState<any[]>([]);
  const [ed, setEd] = useState<any>(null);
  const produtos = useProdutos();
  const load = () => api.get("/plantao-locais").then(setItems).catch(() => {});
  useEffect(() => { load(); }, []);
  const rem = async (l: any) => { if (!(await confirm("Remover local", `Remover ${l.nome}?`))) return; try { const r = await api.del(`/plantao-locais/${l.id}`); toast.success(r?.desativado ? "Local tem plantões: foi desativado" : "Local removido"); load(); } catch (e) { erroEscala(e); } };
  return (
    <View style={{ gap: 12 }} testID="escala-locais">
      <Btn label="Novo local" icon={<Plus size={16} color={C.onBrandPrimary} />} onPress={() => setEd(NOVO)} testID="local-novo" />
      {ed && <Editor inicial={ed} onSaved={() => { setEd(null); load(); }} onCancel={() => setEd(null)} />}
      {items.map((l) => (
        <Card key={l.id} style={!l.ativo ? { opacity: 0.6 } : undefined} testID={`local-${l.id}`}>
          <View style={s.between}>
            <Text style={[s.p, s.bold, s.flex]}>{l.nome}{!l.ativo ? " (inativo)" : ""}</Text>
            <Btn small variant="ghost" label="" icon={<Pencil size={16} color={C.onSurface} />} onPress={() => setEd(l)} testID={`local-editar-${l.id}`} />
            <Btn small variant="ghost" label="" icon={<Trash2 size={16} color={C.error} />} onPress={() => rem(l)} testID={`local-remover-${l.id}`} />
          </View>
          <P muted>Prioridade {l.prioridade ?? "—"}</P>
          {l.um_plantao_por_dia && <P testID={`local-um-plantao-${l.id}`}>Mesmo corretor nos dois plantões do dia: não permitido</P>}
          <P muted>{l.tipo === "avulso" ? "Local avulso" : `Empreendimento: ${produtos.find((p) => p.id === l.empreendimento_id)?.nome || "-"}`} · {l.dias.map((d: number) => DIAS[d]).join(", ")}</P>
          <P>{l.periodos.map((p: any) => (p && typeof p === "object" ? `${p.nome} ${p.inicio}–${p.fim} (${p.vagas} vaga${p.vagas > 1 ? "s" : ""})` : "turno inválido – corrigir")).join(" · ")}</P>
        </Card>
      ))}
      {!items.length && !ed && <Empty testID="locais-vazio">Nenhum local cadastrado.</Empty>}
      <Parametros locais={items} onSaved={load} />
    </View>
  );
}
