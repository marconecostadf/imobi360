import { useCallback, useEffect, useState } from "react";
import { Text, View } from "react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { DIAS } from "@/src/escala";
import { C } from "@/src/theme";
import { Btn, Card, Chip, DateInput, H, Input, P, Select, Toggle, confirm, s } from "@/src/ui";
import { toast } from "@/src/toast";
import { erroEscala } from "@/src/components/escala/ErroEscala";

// Preferência de turno, quantidade por dia e exceções — espelha frontend/src/components/escala/Turnos.jsx
const br = (d?: string) => (d ? d.split("-").reverse().join("/") : "");
export const turnoDe = (p: any) => p.turno || (p.inicio < "12:00" && p.fim <= "14:00" ? "manha" : p.inicio >= "12:00" && p.inicio < "18:00" && p.fim <= "19:00" ? "tarde" : "outro");
const ATALHOS: [string, number][] = [["Sem preferência", 50], ["Só manhã", 100], ["Só tarde", 0]];
const clamp = (v: string) => Math.max(0, Math.min(100, Number(v) || 0));

export function Preferencias() {
  const { can } = useAuth();
  const ger = can("escala.gerenciar");
  const [items, setItems] = useState<any[]>([]);
  const [cors, setCors] = useState<any[]>([]);
  const [locais, setLocais] = useState<any[]>([]);
  const F0 = { corretor_id: "", local_id: "", manha: 50, obrigatoria: false, validade_ate: "", obs: "", motivo: "" };
  const [f, setF] = useState<any>(F0);
  const sv = (k: string) => (v: any) => setF((x: any) => ({ ...x, [k]: v }));
  const load = useCallback(() => { api.get("/escala/preferencias").then(setItems).catch(() => {}); }, []);
  useEffect(() => { load(); api.get("/plantao-locais").then(setLocais).catch(() => {}); if (ger) api.get("/escala/corretores").then(setCors).catch(() => {}); }, [load, ger]);
  const salvar = async () => { try { await api.post("/escala/preferencias", { ...f, local_id: f.local_id || null, validade_ate: f.validade_ate || null }); toast.success(ger ? "Preferência salva" : "Solicitação enviada ao gerente"); setF(F0); load(); } catch (e) { erroEscala(e); } };
  const decidir = async (id: string, aprovar: boolean) => { try { await api.post(`/escala/preferencias/${id}/decidir`, { aprovar }); load(); } catch (e) { erroEscala(e); } };
  const rem = async (id: string) => { try { await api.del(`/escala/preferencias/${id}`); load(); } catch (e) { erroEscala(e); } };
  return (
    <View style={{ gap: 12 }} testID="escala-preferencias">
      <Card>
        <H>{ger ? "Preferências cadastradas" : "Minha preferência de turno"}</H>
        <P muted>Sem cadastro = sem preferência (50% manhã / 50% tarde).</P>
        {items.map((x) => (
          <View key={x.id} style={{ borderTopWidth: 1, borderTopColor: C.divider, paddingTop: 6, gap: 4 }} testID={`pref-${x.id}`}>
            <Text style={s.p}><Text style={s.bold}>{x.corretor_nome}</Text> · Manhã {x.manha}% / Tarde {x.tarde}% · {x.local_nome || "todas as escalas"}{x.obrigatoria ? " · OBRIGATÓRIA" : ""}{x.validade_ate ? ` · até ${br(x.validade_ate)}` : ""} · {x.status}</Text>
            {!!x.motivo && <P muted>Motivo: {x.motivo}</P>}
            <View style={s.row}>
              {ger && x.status === "pendente" && <><Btn small label="Aprovar" onPress={() => decidir(x.id, true)} testID={`pref-aprovar-${x.id}`} /><Btn small variant="outline" label="Recusar" onPress={() => decidir(x.id, false)} testID={`pref-recusar-${x.id}`} /></>}
              {(ger || x.status === "pendente") && <Btn small variant="ghost" label="Excluir" onPress={() => rem(x.id)} testID={`pref-remover-${x.id}`} />}
            </View>
          </View>
        ))}
        {!items.length && <P muted testID="pref-vazio">Nenhuma preferência cadastrada.</P>}
      </Card>
      <Card testID="pref-form">
        <H>{ger ? "Preferência de turno" : "Solicitar alteração"}</H>
        {ger && <Select label="Corretor" value={f.corretor_id} onChange={sv("corretor_id")} options={cors.map((c) => ({ value: c.id, label: c.name }))} testID="pref-corretor" />}
        <Select label="Escala" value={f.local_id} onChange={sv("local_id")} options={locais.filter((l) => l.ativo !== false).map((l) => ({ value: l.id, label: l.nome }))} placeholder="Todas (padrão)" testID="pref-local" />
        <View style={s.grid2}>
          <Input style={s.half} label="Manhã (%)" keyboardType="number-pad" value={String(f.manha)} onChange={(v) => sv("manha")(clamp(v))} testID="pref-manha" />
          <Input style={s.half} label="Tarde (%)" keyboardType="number-pad" value={String(100 - f.manha)} onChange={(v) => sv("manha")(100 - clamp(v))} testID="pref-tarde" />
        </View>
        <View style={[s.row, { flexWrap: "wrap" }]}>{ATALHOS.map(([l, m]) => <Chip key={l} label={l} active={f.manha === m} onPress={() => setF((x: any) => ({ ...x, manha: m, obrigatoria: m === 50 ? false : x.obrigatoria }))} testID={`pref-atalho-${m}`} />)}</View>
        <DateInput label="Válida até (opcional)" value={f.validade_ate} onChange={sv("validade_ate")} testID="pref-validade" />
        <Input label="Observação" value={f.obs} onChange={sv("obs")} testID="pref-obs" />
        {!ger && <Input label="Motivo" value={f.motivo} onChange={sv("motivo")} testID="pref-motivo" />}
        {ger && [0, 100].includes(f.manha) && <Toggle label="Obrigatória (nunca no outro turno)" value={f.obrigatoria} onChange={sv("obrigatoria")} testID="pref-obrigatoria" />}
        <Btn label={ger ? "Salvar preferência" : "Enviar solicitação"} onPress={salvar} testID="pref-salvar" />
      </Card>
    </View>
  );
}

export function QtdGrid({ f, setF }: { f: any; setF: (fn: any) => void }) {
  const set = (dias: number[], pid: string, val: string) => setF((x: any) => { const q = { ...(x.qtd || {}) }; dias.filter((d) => x.dias.includes(d)).forEach((d) => { q[d] = { ...(q[d] || {}), [pid]: val }; }); return { ...x, qtd: q }; });
  if (!f.periodos.every((p: any) => p.id)) return <P muted>Salve o local uma vez para definir a quantidade por dia.</P>;
  const abaixo = f.periodos.flatMap((p: any) => f.dias.filter((d: number) => { const x = f.qtd?.[d]?.[p.id]; return x !== undefined && x !== "" && x !== "TODOS" && Number(x) < Number(p.vagas || 1); }).map((d: number) => `${DIAS[d]} ${p.nome}: ${f.qtd[d][p.id]} (período: ${p.vagas})`));
  return (
    <View style={{ gap: 6 }} testID="qtd-grid">
      <P muted>Quantidade de corretores por plantão (número ou TODOS). Célula vazia = usa as vagas do período</P>
      {abaixo.length > 0 && <View style={{ borderWidth: 1, borderColor: C.error, borderRadius: 8, padding: 8, gap: 6 }} testID="qtd-grade-abaixo">
        <Text style={[s.p, { color: C.error }]}><Text style={s.bold}>Grade abaixo das vagas do período</Text> – o gerador usa o valor da grade: {abaixo.join("; ")}.</Text>
        <Btn small variant="outline" label="Limpar grade / usar vagas do período" onPress={async () => { if (await confirm("Limpar grade", "Os dias passam a usar as vagas do período. Depois toque em Salvar.")) setF((x: any) => ({ ...x, qtd: {} })); }} testID="qtd-limpar-grade" />
      </View>}
      {DIAS.map((dn, d) => (
        <View key={d} style={[s.row, { alignItems: "center" }]}>
          <Text style={[s.p, s.bold, { width: 44 }]}>{dn}</Text>
          {f.dias.includes(d) ? f.periodos.map((p: any, i: number) => (
            <Input key={p.id} style={s.flex} label={p.nome} autoCapitalize="characters" value={String(f.qtd?.[d]?.[p.id] ?? "")} placeholder="vazio" onChange={(v) => set([d], p.id, v.toUpperCase())} testID={`qtd-${d}-${i}`} />
          )) : <P muted>Sem plantão</P>}
        </View>
      ))}
      <View style={[s.row, { flexWrap: "wrap" }]}>
        {([["Seg a Sex", [1, 2, 3, 4, 5]], ["Fim de semana", [0, 6]], ["Todos os dias", [0, 1, 2, 3, 4, 5, 6]]] as [string, number[]][]).map(([l, ds]) => (
          <Chip key={l} label={`Aplicar 1º dia a ${l}`} onPress={() => { const d0 = ds.find((d) => f.dias.includes(d)); if (d0 == null) return; f.periodos.forEach((p: any) => set(ds, p.id, String(f.qtd?.[d0]?.[p.id] ?? ""))); }} testID={`qtd-atalho-${ds.length}`} />
        ))}
      </View>
    </View>
  );
}

export function Excecoes() {
  const [items, setItems] = useState<any[]>([]);
  const [locais, setLocais] = useState<any[]>([]);
  const F0 = { local_id: "", inicio: "", fim: "", dias: [] as number[], turnos: "ambos", qtd: "", motivo: "" };
  const [f, setF] = useState<any>(F0);
  const [edit, setEdit] = useState<string | null>(null);
  const sv = (k: string) => (v: any) => setF((x: any) => ({ ...x, [k]: v }));
  const load = useCallback(() => { api.get("/escala/qtd-excecoes").then(setItems).catch(() => {}); }, []);
  useEffect(() => { load(); api.get("/plantao-locais").then((r: any[]) => setLocais(r.filter((l) => l.ativo !== false))).catch(() => {}); }, [load]);
  const salvar = async () => {
    try {
      const d = edit ? await api.put(`/escala/qtd-excecoes/${edit}`, f) : await api.post("/escala/qtd-excecoes", f);
      toast.success("Exceção salva"); setF(F0); setEdit(null); load();
      if (d.escalas_afetadas && await confirm("Regerar os dias afetados agora?", "Completa sem retirar os já escalados e avisa os incluídos.")) {
        const r = await api.post(`/escala/qtd-excecoes/${d.id}/regerar`, {}); toast.success(`${r.incluidos} vaga(s) incluída(s)`);
      }
    } catch (e) { erroEscala(e); }
  };
  const rem = async (id: string) => { if (!(await confirm("Excluir exceção", "Excluir esta exceção?"))) return; await api.del(`/escala/qtd-excecoes/${id}`); load(); };
  return (
    <View style={{ gap: 12 }} testID="escala-excecoes">
      <Card>
        <H>Exceções de quantidade</H>
        <P muted>Prevalecem sobre a quantidade padrão; sobrepostas, vale a maior ("TODOS" é a maior).</P>
        {items.map((x) => (
          <View key={x.id} style={{ borderTopWidth: 1, borderTopColor: C.divider, paddingTop: 6 }} testID={`exc-${x.id}`}>
            <Text style={s.p}><Text style={s.bold}>{x.local_nome}</Text> · {br(x.inicio)}{x.fim !== x.inicio ? ` a ${br(x.fim)}` : ""} · {x.dias?.length ? x.dias.map((d: number) => DIAS[d]).join(", ") : "todos os dias"} · {x.turnos === "ambos" ? "Manhã e Tarde" : x.turnos === "manha" ? "Manhã" : "Tarde"} · {x.qtd === "TODOS" ? "TODOS" : `${x.qtd} corretor(es)`}</Text>
            <P muted>{x.motivo}</P>
            <View style={s.row}><Btn small variant="outline" label="Editar" onPress={() => { setEdit(x.id); setF({ local_id: x.local_id, inicio: x.inicio, fim: x.fim, dias: x.dias || [], turnos: x.turnos, qtd: String(x.qtd), motivo: x.motivo }); }} testID={`exc-editar-${x.id}`} />
              <Btn small variant="ghost" label="Excluir" onPress={() => rem(x.id)} testID={`exc-remover-${x.id}`} /></View>
          </View>
        ))}
        {!items.length && <P muted>Nenhuma exceção cadastrada.</P>}
      </Card>
      <Card testID="exc-form">
        <H>{edit ? "Editar exceção" : "+ Exceção de quantidade"}</H>
        <Select label="Escala" value={f.local_id} onChange={sv("local_id")} options={locais.map((l) => ({ value: l.id, label: l.nome }))} testID="exc-local" />
        <DateInput label="Data inicial" value={f.inicio} onChange={(v) => setF((x: any) => ({ ...x, inicio: v, fim: x.fim || v }))} testID="exc-inicio" />
        <DateInput label="Data final" value={f.fim} onChange={sv("fim")} testID="exc-fim" />
        <P muted>Dias (nenhum = todos):</P>
        <View style={[s.row, { flexWrap: "wrap" }]}>{DIAS.map((d, i) => <Chip key={d} label={d} active={f.dias.includes(i)} onPress={() => sv("dias")(f.dias.includes(i) ? f.dias.filter((x: number) => x !== i) : [...f.dias, i])} testID={`exc-dia-${i}`} />)}</View>
        <View style={[s.row, { flexWrap: "wrap" }]}>{[["ambos", "Manhã e Tarde"], ["manha", "Manhã"], ["tarde", "Tarde"]].map(([k, l]) => <Chip key={k} label={l} active={f.turnos === k} onPress={() => sv("turnos")(k)} testID={`exc-turno-${k}`} />)}</View>
        <View style={[s.row, { alignItems: "flex-end" }]}><Input style={s.flex} label="Quantidade" autoCapitalize="characters" value={f.qtd} onChange={(v) => sv("qtd")(v.toUpperCase())} testID="exc-qtd" /><Btn variant={f.qtd === "TODOS" ? "primary" : "outline"} label="TODOS" onPress={() => sv("qtd")("TODOS")} testID="exc-todos" /></View>
        <Input label="Motivo" value={f.motivo} onChange={sv("motivo")} testID="exc-motivo" />
        <Btn label="Salvar exceção" onPress={salvar} testID="exc-salvar" />
        {!!edit && <Btn variant="ghost" label="Cancelar" onPress={() => { setEdit(null); setF(F0); }} testID="exc-cancelar" />}
      </Card>
    </View>
  );
}

export function TurnoStats({ plantoes }: { plantoes: any[] }) {
  const [prefs, setPrefs] = useState<any[]>([]);
  useEffect(() => { api.get("/escala/preferencias").then((r: any[]) => setPrefs(r.filter((x) => x.status === "aprovada"))).catch(() => {}); }, []);
  const por: Record<string, { nome: string; m: number; t: number }> = {};
  plantoes.filter((p) => p.corretor_id && !p.todos && ["manha", "tarde"].includes(p.turno)).forEach((p) => { const x = (por[p.corretor_id] ||= { nome: p.corretor_nome, m: 0, t: 0 }); if (p.turno === "manha") x.m += 1; else x.t += 1; });
  const linhas = Object.entries(por).sort((a, b) => a[1].nome.localeCompare(b[1].nome));
  if (!linhas.length) return null;
  return (
    <View style={{ gap: 4 }} testID="turno-stats">
      {linhas.map(([id, x]) => {
        const tot = x.m + x.t, pm = Math.round((100 * x.m) / tot), des = (prefs.find((p) => p.corretor_id === id && !p.local_id) || prefs.find((p) => p.corretor_id === id))?.manha ?? 50;
        const ok = Math.abs(pm - des) <= 10;
        return <Text key={id} style={[s.p, { color: ok ? C.success : C.warning }]} testID={`turno-stat-${id}`}><Text style={s.bold}>{x.nome}</Text>: Manhã {x.m} ({pm}%) | Tarde {x.t} ({100 - pm}%) · desejado {des}/{100 - des}</Text>;
      })}
    </View>
  );
}

export function indicador(ps: any[]) {
  if (!ps.length || ps[0].necessario == null) return null;
  const nec = ps[0].necessario, ok = ps.filter((p) => p.corretor_id).length;
  const cor = nec === "TODOS" ? C.brandPrimary : ok >= nec ? C.success : ok > 0 ? C.warning : C.error;
  return { txt: nec === "TODOS" ? `TODOS (${ok})` : `${ok}/${nec}`, cor, motivo: ps.find((p) => p.excecao_motivo)?.excecao_motivo };
}
