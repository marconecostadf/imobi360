import { useCallback, useEffect, useState } from "react";
import { Text, View } from "react-native";
import { useRouter } from "expo-router";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { DIAS } from "@/src/escala";
import { TIPOS, TURNOS, descIndisp, situacao } from "@/src/indisp";
import { C } from "@/src/theme";
import { Btn, Card, Chip, DateInput, H, Input, P, Select, confirm, s } from "@/src/ui";
import { toast } from "@/src/toast";

const br = (d?: string) => (d ? d.split("-").reverse().join("/") : "");

/** Espelha frontend/src/components/escala/Regras.jsx. */
export async function comConfirmacao(fn: (x: any) => Promise<any>) {
  try { return await fn({}); } catch (e: any) {
    const d = e?.detail;
    if (e?.status === 409 && d?.code && await confirm("Confirmar", d.message)) {
      try { return await fn(d.code === "confirmar_extra" ? { confirmar_extra: true } : { confirmar: true }); } catch (e2: any) {
        const d2 = e2?.detail;
        if (e2?.status === 409 && d2?.code && await confirm("Confirmar", d2.message)) return fn({ confirmar: true, confirmar_extra: true });
        throw e2;
      }
    }
    throw e;
  }
}

export function Conflitos() {
  const router = useRouter();
  const [l, setL] = useState<any[]>([]);
  const load = useCallback(() => api.get("/escala/conflitos").then(setL).catch((e) => toast.error(errMsg(e))), []);
  useEffect(() => { load(); }, [load]);
  const [previa, setPrevia] = useState<any[] | null>(null);
  const verificar = async (confirmar = false) => { try { const d = await api.post("/escala/conflitos/verificar", { confirmar }); setPrevia(d.precisa_confirmar ? d.previa : null); toast.success(confirmar ? "Alterações aplicadas nas escalas publicadas" : `${d.encontrados} conflito(s) encontrado(s)`); load(); } catch (e) { toast.error(errMsg(e)); } };
  const resolver = async (c: any, pid: string) => { try { await api.post(`/escala/conflitos/${c.id}/resolver`, { manter_plantao_id: pid }); toast.success("Conflito resolvido"); load(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card testID="escala-conflitos">
      <H>Conflitos de escala</H>
      <Btn label="Verificar conflitos" onPress={() => verificar(false)} testID="conflitos-verificar" />
      {previa && <View testID="conflitos-previa" style={{ borderWidth: 1, borderColor: "#f59e0b", backgroundColor: "#fffbeb", borderRadius: 8, padding: 10, marginVertical: 6 }}>
        <P>Alterações em escalas PUBLICADAS — confirme antes de aplicar (rascunhos já foram ajustados):</P>
        {previa.map((x) => <P key={x.plantao_id} muted>• {x.corretor_nome} — {x.data.split("-").reverse().join("/")}: sai de {x.sai_de} (fica em {x.fica_em})</P>)}
        <View style={s.row}><Btn small label="Confirmar alterações" onPress={() => verificar(true)} testID="conflitos-previa-confirmar" /><Btn small variant="outline" label="Cancelar" onPress={() => setPrevia(null)} testID="conflitos-previa-cancelar" /></View>
      </View>}
      {!l.length && <P muted testID="conflitos-vazio">Nenhum conflito.</P>}
      {l.map((c) => (
        <View key={c.id} style={{ borderWidth: 1, borderColor: C.divider, borderRadius: 10, padding: 8, gap: 4 }} testID={`conflito-${c.id}`}>
          <Text style={s.bold}>{br(c.data)} · {c.corretor_nome}</Text>
          <Text style={[s.p, { color: c.situacao.startsWith("Resolvido") ? C.success : C.error }]}>{c.situacao}</Text>
          <P muted>{c.escalas.map((e: any) => `${e.local_nome} (prioridade ${e.prioridade})`).join(" × ")}{c.sugestao ? ` · substituto sugerido: ${c.sugestao.nome}` : ""}</P>
          {c.tipo === "duas_escalas" && c.situacao.startsWith("Pendente") && c.escalas.map((e: any) => <Btn key={e.plantao_id} small variant="outline" label={`Resolver: manter ${e.local_nome}`} onPress={() => resolver(c, e.plantao_id)} testID={`conflito-manter-${e.plantao_id}`} />)}
          <Btn small variant="ghost" label="Ver escala" onPress={() => router.push("/escala?aba=montar" as any)} testID={`conflito-ver-${c.id}`} />
        </View>
      ))}
    </Card>
  );
}

const F0: any = { corretor_id: "", tipo: "semana", dias: [], datas: [], turno: "dia", locais: [], inicio: "", fim: "", obs: "", motivo: "" };

// Indisponibilidades (espelho de frontend/src/components/escala/Regras.jsx)
export function Restricoes({ corretorId = "" }: { corretorId?: string } = {}) {
  const { can } = useAuth();
  const ger = can("escala.gerenciar") || can("escala.indisponibilidades");
  const [l, setL] = useState<any[]>([]);
  const [cors, setCors] = useState<any[]>([]);
  const [locais, setLocais] = useState<any[]>([]);
  const [f, setF] = useState<any>({ ...F0, corretor_id: corretorId });
  const [edit, setEdit] = useState<string | null>(null);
  const [aberto, setAberto] = useState(false);
  const [filtro, setFiltro] = useState("vigentes");
  const [novaData, setNovaData] = useState("");
  const load = useCallback(() => api.get(`/escala/restricoes${corretorId ? `?corretor_id=${corretorId}` : ""}`).then(setL).catch(() => {}), [corretorId]);
  useEffect(() => { load(); api.get("/plantao-locais").then(setLocais).catch(() => {}); if (ger) api.get("/escala/corretores").then(setCors).catch(() => {}); }, [load, ger]);
  const tg = (k: string, v: any) => setF({ ...f, [k]: f[k].includes(v) ? f[k].filter((x: any) => x !== v) : [...f[k], v] });
  const imp = (r: any) => { if (r?.impacto?.length) toast.info(`Atenção: o corretor está escalado em ${r.impacto.length} plantão(ões) publicado(s) nessas datas. O gerente foi avisado.`); };
  const salvar = async () => {
    try {
      const d = edit ? await api.put(`/escala/restricoes/${edit}`, f) : await api.post("/escala/restricoes", f);
      toast.success(edit ? "Indisponibilidade alterada" : ger ? "Indisponibilidade cadastrada" : "Solicitação enviada ao gerente"); imp(d);
      setF({ ...F0, corretor_id: corretorId || f.corretor_id }); setEdit(null); setAberto(false); load();
    } catch (e) { toast.error(errMsg(e)); }
  };
  const run = async (fn: () => Promise<any>, ok: string) => { try { imp(await fn()); toast.success(ok); load(); } catch (e) { toast.error(errMsg(e)); } };
  const _d = new Date(); const hj = `${_d.getFullYear()}-${String(_d.getMonth() + 1).padStart(2, "0")}-${String(_d.getDate()).padStart(2, "0")}`;
  const lista = l.filter((r) => situacao(r, hj) === filtro);
  const pode = f.tipo === "semana" ? f.dias.length : f.tipo === "periodo" ? f.inicio && f.fim : f.datas.length;
  return (
    <Card testID="escala-restricoes">
      <H>INDISPONIBILIDADES</H>
      <P muted>Regra obrigatória: o corretor nunca é escalado em dia/turno indisponível (só o gerente confirma exceção).</P>
      {!aberto && <Btn small label="Nova indisponibilidade" onPress={() => { setF({ ...F0, corretor_id: corretorId }); setEdit(null); setAberto(true); }} testID="indisp-nova" />}
      {aberto && <View style={{ gap: 8 }} testID="indisp-form">
        {ger && !corretorId && <Select label="Corretor" value={f.corretor_id} onChange={(v) => setF({ ...f, corretor_id: v })} options={cors.map((c) => ({ value: c.id, label: c.name }))} testID="restr-corretor" />}
        <View style={[s.row, { flexWrap: "wrap" }]}>{Object.entries(TIPOS).map(([k, v]) => <Chip key={k} label={v} active={f.tipo === k} onPress={() => setF({ ...f, tipo: k })} testID={`indisp-tipo-${k}`} />)}</View>
        <View style={[s.row, { flexWrap: "wrap" }]}>{Object.entries(TURNOS).map(([k, v]) => <Chip key={k} label={v} active={f.turno === k} onPress={() => setF({ ...f, turno: k })} testID={`indisp-turno-${k}`} />)}</View>
        {f.tipo === "semana" && <View style={[s.row, { flexWrap: "wrap" }]}>{DIAS.map((d, i) => <Chip key={d} label={d} active={f.dias.includes(i)} onPress={() => tg("dias", i)} testID={`restr-dia-${i}`} />)}</View>}
        {f.tipo !== "datas" && <>
          <DateInput label={f.tipo === "periodo" ? "Data inicial" : "Válida de (opcional)"} value={f.inicio} onChange={(v: string) => setF({ ...f, inicio: v })} testID="restr-inicio" />
          <DateInput label={f.tipo === "periodo" ? "Data final" : "até (opcional)"} value={f.fim} onChange={(v: string) => setF({ ...f, fim: v })} testID="restr-fim" />
        </>}
        {f.tipo === "datas" && <>
          <DateInput label="Escolha a data" value={novaData} onChange={(v: string) => { if (v && !f.datas.includes(v)) setF({ ...f, datas: [...f.datas, v].sort() }); setNovaData(""); }} testID="indisp-data" />
          <View style={[s.row, { flexWrap: "wrap" }]}>{f.datas.map((d: string) => <Chip key={d} label={`${br(d)} ×`} active onPress={() => tg("datas", d)} testID={`indisp-data-${d}`} />)}</View>
        </>}
        <P muted>Escalas (nenhuma = todas):</P>
        <View style={[s.row, { flexWrap: "wrap" }]}>{locais.filter((x) => x.ativo !== false).map((x) => <Chip key={x.id} label={x.nome} active={f.locais.includes(x.id)} onPress={() => tg("locais", x.id)} testID={`restr-local-${x.id}`} />)}</View>
        <Input label={ger ? "Motivo (opcional)" : "Motivo (obrigatório)"} value={f.motivo} onChange={(v) => setF({ ...f, motivo: v })} testID="indisp-motivo" />
        <Input label="Observação" value={f.obs} onChange={(v) => setF({ ...f, obs: v })} testID="restr-obs" />
        <Btn label={edit ? "Salvar alteração" : ger ? "Cadastrar indisponibilidade" : "Solicitar indisponibilidade"} disabled={!pode || (ger && !f.corretor_id && !edit)} onPress={salvar} testID="restr-salvar" />
        <Btn variant="ghost" label="Cancelar" onPress={() => { setAberto(false); setEdit(null); }} testID="indisp-cancelar" />
      </View>}
      <View style={[s.row, { flexWrap: "wrap" }]}>{["vigentes", "futuras", "encerradas"].map((x) => <Chip key={x} label={`${x} (${l.filter((r) => situacao(r, hj) === x).length})`} active={filtro === x} onPress={() => setFiltro(x)} testID={`indisp-filtro-${x}`} />)}</View>
      {!lista.length && <P muted testID="indisp-vazio">Nenhuma indisponibilidade {filtro.slice(0, -1)}.</P>}
      {lista.map((r) => (
        <View key={r.id} style={{ borderTopWidth: 1, borderTopColor: C.divider, paddingTop: 6, gap: 4 }} testID={`restr-${r.id}`}>
          <Text style={s.p}><Text style={s.bold}>{r.corretor_nome}</Text> · {descIndisp(r)} · {r.locais?.length ? r.locais.map((id: string) => locais.find((x) => x.id === id)?.nome || "?").join(", ") : "todas as escalas"} · {r.status === "pendente" ? "Pendente de aprovação" : r.status}{r.motivo ? ` · ${r.motivo}` : ""}</Text>
          {!!r.historico?.length && <Text style={[s.p, s.muted, { fontSize: 11 }]}>{r.historico.map((h: any) => `${h.evento} por ${h.por}`).join(" · ")}</Text>}
          <View style={[s.row, { flexWrap: "wrap" }]}>
            {ger && r.status === "pendente" && <Btn small label="Aprovar" onPress={() => run(() => api.post(`/escala/restricoes/${r.id}/decidir`, { aprovar: true }), "Aprovada")} testID={`restr-aprovar-${r.id}`} />}
            {ger && r.status === "pendente" && <Btn small variant="outline" label="Recusar" onPress={() => run(() => api.post(`/escala/restricoes/${r.id}/decidir`, { aprovar: false }), "Recusada")} testID={`restr-recusar-${r.id}`} />}
            {(ger || r.status === "pendente") && <Btn small variant="outline" label="Editar" onPress={() => { setF({ ...F0, ...r, inicio: r.inicio || "", fim: r.fim || "", datas: r.datas || [], dias: r.dias || [], turno: r.turno || "dia", tipo: r.tipo || "semana" }); setEdit(r.id); setAberto(true); }} testID={`restr-editar-${r.id}`} />}
            {(ger || r.status === "pendente") && <Btn small variant="ghost" label="Excluir" onPress={async () => { if (await confirm("Excluir", "Excluir esta indisponibilidade?")) run(() => api.del(`/escala/restricoes/${r.id}`), "Excluída"); }} testID={`restr-remover-${r.id}`} />}
          </View>
        </View>
      ))}
    </Card>
  );
}
