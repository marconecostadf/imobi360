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
import { erroEscala } from "@/src/components/escala/ErroEscala";

const br = (d?: string) => (d ? d.split("-").reverse().join("/") : "");

/** Espelha frontend/src/components/escala/Regras.jsx. */
// Quebra de regra (pede_motivo): motivo obrigatório, registrado no histórico. pedirMotivo vem de useMotivo() (Vagas.tsx); sem ele usa um motivo padrão.
export async function comConfirmacao(fn: (x: any) => Promise<any>, pedirMotivo?: (t: string) => Promise<string | null>) {
  const ask = async (d: any) => {
    if (!(await confirm("Confirmar", d.message))) return null;
    if (!d.pede_motivo) return {};
    const m = pedirMotivo ? await pedirMotivo(d.message) : "Confirmado pelo gestor no app";
    return m ? { motivo: m } : null;
  };
  try { return await fn({}); } catch (e: any) {
    const d = e?.detail;
    const m1 = e?.status === 409 && d?.code ? await ask(d) : null;
    if (m1) {
      try { return await fn(d.code === "confirmar_extra" ? { confirmar_extra: true } : { confirmar: true, ...m1 }); } catch (e2: any) {
        const d2 = e2?.detail;
        const m2 = e2?.status === 409 && d2?.code ? await ask(d2) : null;
        if (m2) return fn({ confirmar: true, confirmar_extra: true, ...m1, ...m2 });
        throw e2;
      }
    }
    throw e;
  }
}

export function Conflitos() {
  const router = useRouter();
  const [l, setL] = useState<any[]>([]);
  const load = useCallback(() => api.get("/escala/conflitos").then(setL).catch((e) => erroEscala(e)), []);
  useEffect(() => { load(); }, [load]);
  const [previa, setPrevia] = useState<any[] | null>(null);
  const verificar = async (confirmar = false) => { try { const d = await api.post("/escala/conflitos/verificar", { confirmar }); setPrevia(d.precisa_confirmar ? d.previa : null); toast.success(confirmar ? "Alterações aplicadas nas escalas publicadas" : `${d.encontrados} conflito(s) encontrado(s)`); load(); } catch (e) { erroEscala(e); } };
  const resolver = async (c: any, pid: string) => { try { await api.post(`/escala/conflitos/${c.id}/resolver`, { manter_plantao_id: pid }); toast.success("Conflito resolvido"); load(); } catch (e) { erroEscala(e); } };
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
// escopo (tela da escala): { escala_id, local_ids, onRetirado } — padrão "SOMENTE ESTA ESCALA/LOCAL"; mesma base (escala_restricoes)
export function Restricoes({ corretorId = "", escopo = null, onChange }: { corretorId?: string; escopo?: any; onChange?: () => void } = {}) {
  const { can } = useAuth();
  const ger = can("escala.gerenciar") || can("escala.indisponibilidades") || (!!escopo?.escala_id && can("escala.indisp_escala"));
  const semEscala = !!escopo && !ger;
  const F1 = { ...F0, corretor_id: corretorId, locais: escopo?.local_ids || [] };
  const [l, setL] = useState<any[]>([]);
  const [cors, setCors] = useState<any[]>([]);
  const [locais, setLocais] = useState<any[]>([]);
  const [f, setF] = useState<any>(F1);
  const [edit, setEdit] = useState<string | null>(null);
  const [aberto, setAberto] = useState(false);
  const [filtro, setFiltro] = useState(escopo ? "todas" : "vigentes");
  const [novaData, setNovaData] = useState("");
  const load = useCallback(() => api.get(`/escala/restricoes${corretorId ? `?corretor_id=${corretorId}` : ""}`).then((x: any) => { setL(x); onChange?.(); }).catch(() => {}), [corretorId]);
  useEffect(() => { load(); api.get("/plantao-locais").then(setLocais).catch(() => {}); if (ger) api.get("/escala/corretores").then(setCors).catch(() => {}); }, [load, ger]);
  const tg = (k: string, v: any) => setF({ ...f, [k]: f[k].includes(v) ? f[k].filter((x: any) => x !== v) : [...f[k], v] });
  const imp = (r: any) => { if (r?.impacto?.length) toast.info(`Atenção: o corretor está escalado em ${r.impacto.length} plantão(ões) publicado(s) nessas datas. O gerente foi avisado.`); };
  const naEscala = async (r: any) => {
    const im = r?.impacto_escala || [];
    if (!im.length || !(await confirm("Corretor já escalado", `${r.corretor_nome} está escalado em ${[...new Set(im.map((x: any) => br(x.data)))].join(", ")} – retirar e sugerir substituto?`))) return;
    try {
      const d = await api.post(`/escalas/${escopo.escala_id}/retirar-indisponivel`, { restricao_id: r.id });
      await confirm("Plantões liberados", `${d.retirados} plantão(ões) liberado(s). Sugestões:\n• ${d.sugestoes.map((x: any) => `${br(x.data)} ${x.local_nome || ""} ${x.periodo_nome || ""} → ${x.sugestao || "sem substituto disponível"}`).join("\n• ")}`);
      escopo.onRetirado?.();
    } catch (e) { erroEscala(e); }
  };
  const salvar = async () => {
    try {
      const body = { ...f, escala_id: escopo?.escala_id || null };
      const d = edit ? await api.put(`/escala/restricoes/${edit}`, body) : await api.post("/escala/restricoes", body);
      toast.success(edit ? "Indisponibilidade alterada" : ger ? "Indisponibilidade cadastrada" : "Solicitação enviada ao gerente"); imp(d);
      setF({ ...F1, corretor_id: corretorId || f.corretor_id }); setEdit(null); setAberto(false); load(); naEscala(d);
    } catch (e) { erroEscala(e); }
  };
  const run = async (fn: () => Promise<any>, ok: string) => { try { imp(await fn()); toast.success(ok); load(); } catch (e) { erroEscala(e); } };
  const _d = new Date(); const hj = `${_d.getFullYear()}-${String(_d.getMonth() + 1).padStart(2, "0")}-${String(_d.getDate()).padStart(2, "0")}`;
  const lista = l.filter((r) => filtro === "todas" || situacao(r, hj) === filtro);
  const soEsta = escopo && escopo.local_ids?.length && f.locais.length === escopo.local_ids.length && escopo.local_ids.every((x: string) => f.locais.includes(x));
  const pode = f.tipo === "semana" ? f.dias.length : f.tipo === "periodo" ? f.inicio && f.fim : f.datas.length;
  return (
    <Card testID="escala-restricoes">
      {escopo ? <Text style={[s.p, s.bold]}>INDISPONIBILIDADES</Text> : <H>INDISPONIBILIDADES</H>}
      <P muted>Regra obrigatória: o corretor nunca é escalado em dia/turno indisponível (só o gerente confirma exceção).</P>
      {semEscala && <P muted testID="indisp-salvar-escala-antes">Gere ou salve a escala para incluir indisponibilidade.</P>}
      {!aberto && !semEscala && <Btn small label={escopo ? "+ Indisponibilidade" : "Nova indisponibilidade"} onPress={() => { setF(F1); setEdit(null); setAberto(true); }} testID="indisp-nova" />}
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
        {escopo ? <View style={[s.row, { flexWrap: "wrap" }]} testID="indisp-abrangencia">
          {!!escopo.local_ids?.length && <Chip label="SOMENTE ESTA ESCALA/LOCAL" active={!!soEsta} onPress={() => setF({ ...f, locais: escopo.local_ids })} testID="indisp-abr-escala" />}
          <Chip label="TODAS AS ESCALAS" active={!f.locais.length} onPress={() => setF({ ...f, locais: [] })} testID="indisp-abr-todas" />
          {f.locais.length > 0 && !soEsta && <P muted testID="indisp-abr-outras">Escalas específicas: {f.locais.map((id: string) => locais.find((x) => x.id === id)?.nome || "?").join(", ")}</P>}
        </View> : <>
        <P muted>Escalas (nenhuma = todas):</P>
        <View style={[s.row, { flexWrap: "wrap" }]}>{locais.filter((x) => x.ativo !== false).map((x) => <Chip key={x.id} label={x.nome} active={f.locais.includes(x.id)} onPress={() => tg("locais", x.id)} testID={`restr-local-${x.id}`} />)}</View></>}
        <Input label={ger ? "Motivo (opcional)" : "Motivo (obrigatório)"} value={f.motivo} onChange={(v) => setF({ ...f, motivo: v })} testID="indisp-motivo" />
        <Input label="Observação" value={f.obs} onChange={(v) => setF({ ...f, obs: v })} testID="restr-obs" />
        <Btn label={edit ? "Salvar alteração" : ger ? "Cadastrar indisponibilidade" : "Solicitar indisponibilidade"} disabled={!pode || (ger && !f.corretor_id && !edit)} onPress={salvar} testID="restr-salvar" />
        <Btn variant="ghost" label="Cancelar" onPress={() => { setAberto(false); setEdit(null); }} testID="indisp-cancelar" />
      </View>}
      <View style={[s.row, { flexWrap: "wrap" }]}>{[...(escopo ? ["todas"] : []), "vigentes", "futuras", "encerradas"].map((x) => <Chip key={x} label={`${x} (${l.filter((r) => x === "todas" || situacao(r, hj) === x).length})`} active={filtro === x} onPress={() => setFiltro(x)} testID={`indisp-filtro-${x}`} />)}</View>
      {!lista.length && <P muted testID="indisp-vazio">Nenhuma indisponibilidade{filtro === "todas" ? "" : ` ${filtro.slice(0, -1)}`}.</P>}
      {lista.map((r) => (
        <View key={r.id} style={{ borderTopWidth: 1, borderTopColor: C.divider, paddingTop: 6, gap: 4 }} testID={`restr-${r.id}`}>
          <Text style={s.p}><Text style={s.bold}>{r.corretor_nome}</Text> · {descIndisp(r)} · {r.locais?.length ? r.locais.map((id: string) => locais.find((x) => x.id === id)?.nome || "?").join(", ") : "todas as escalas"} · {r.status === "pendente" ? "Pendente de aprovação" : r.status}{r.motivo ? ` · ${r.motivo}` : ""}</Text>
          {!!r.historico?.length && <Text style={[s.p, s.muted, { fontSize: 11 }]}>{r.historico.map((h: any) => `${h.evento} por ${h.por}`).join(" · ")}</Text>}
          <View style={[s.row, { flexWrap: "wrap" }]}>
            {ger && r.status === "pendente" && <Btn small label="Aprovar" onPress={() => run(() => api.post(`/escala/restricoes/${r.id}/decidir`, { aprovar: true }), "Aprovada")} testID={`restr-aprovar-${r.id}`} />}
            {ger && r.status === "pendente" && <Btn small variant="outline" label="Recusar" onPress={() => run(() => api.post(`/escala/restricoes/${r.id}/decidir`, { aprovar: false }), "Recusada")} testID={`restr-recusar-${r.id}`} />}
            {(ger || r.status === "pendente") && <Btn small variant="outline" label="Editar" onPress={() => { setF({ ...F0, ...r, inicio: r.inicio || "", fim: r.fim || "", datas: r.datas || [], dias: r.dias || [], turno: r.turno || "dia", tipo: r.tipo || "semana" }); setEdit(r.id); setAberto(true); }} testID={`restr-editar-${r.id}`} />}
            {(ger || r.status === "pendente") && <Btn small variant="ghost" label="Excluir" onPress={async () => { if (await confirm("Excluir", "Excluir esta indisponibilidade?")) run(() => api.del(`/escala/restricoes/${r.id}${escopo?.escala_id ? `?escala_id=${escopo.escala_id}` : ""}`), "Excluída"); }} testID={`restr-remover-${r.id}`} />}
          </View>
        </View>
      ))}
    </Card>
  );
}
