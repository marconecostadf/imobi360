import { useCallback, useEffect, useState } from "react";
import { Text, View } from "react-native";
import { useRouter } from "expo-router";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { DIAS } from "@/src/escala";
import { C } from "@/src/theme";
import { Btn, Card, Chip, H, Input, P, Select, confirm, s } from "@/src/ui";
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

export function Restricoes() {
  const { can } = useAuth();
  const ger = can("escala.gerenciar");
  const [l, setL] = useState<any[]>([]);
  const [cors, setCors] = useState<any[]>([]);
  const [locais, setLocais] = useState<any[]>([]);
  const [f, setF] = useState<any>({ corretor_id: "", dias: [], locais: [], inicio: "", fim: "", obs: "", motivo: "" });
  const load = useCallback(() => api.get("/escala/restricoes").then(setL).catch(() => {}), []);
  useEffect(() => { load(); api.get("/plantao-locais").then(setLocais).catch(() => {}); if (ger) api.get("/escala/corretores").then(setCors).catch(() => {}); }, [load, ger]);
  const tg = (k: string, v: any) => setF({ ...f, [k]: f[k].includes(v) ? f[k].filter((x: any) => x !== v) : [...f[k], v] });
  const salvar = async () => { try { await api.post("/escala/restricoes", f); toast.success(ger ? "Restrição cadastrada" : "Solicitação enviada ao gerente"); setF({ ...f, dias: [], locais: [], obs: "", motivo: "" }); load(); } catch (e) { toast.error(errMsg(e)); } };
  const run = async (fn: () => Promise<any>, ok: string) => { try { await fn(); toast.success(ok); load(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card testID="escala-restricoes">
      <H>Dias em que NÃO pode ser escalado</H>
      {ger && <Select label="Corretor" value={f.corretor_id} onChange={(v) => setF({ ...f, corretor_id: v })} options={cors.map((c) => ({ value: c.id, label: c.name }))} testID="restr-corretor" />}
      <View style={[s.row, { flexWrap: "wrap" }]}>{DIAS.map((d, i) => <Chip key={d} label={d} active={f.dias.includes(i)} onPress={() => tg("dias", i)} testID={`restr-dia-${i}`} />)}</View>
      <P muted>Escalas (nenhuma = todas):</P>
      <View style={[s.row, { flexWrap: "wrap" }]}>{locais.filter((x) => x.ativo !== false).map((x) => <Chip key={x.id} label={x.nome} active={f.locais.includes(x.id)} onPress={() => tg("locais", x.id)} testID={`restr-local-${x.id}`} />)}</View>
      <Input label="Válida de (AAAA-MM-DD, opcional)" value={f.inicio} onChange={(v) => setF({ ...f, inicio: v })} testID="restr-inicio" />
      <Input label="até (AAAA-MM-DD, opcional)" value={f.fim} onChange={(v) => setF({ ...f, fim: v })} testID="restr-fim" />
      <Input label={ger ? "Observação" : "Motivo (obrigatório)"} value={ger ? f.obs : f.motivo} onChange={(v) => setF({ ...f, [ger ? "obs" : "motivo"]: v })} testID="restr-obs" />
      <Btn label={ger ? "Cadastrar restrição" : "Solicitar restrição"} disabled={!f.dias.length || (ger && !f.corretor_id)} onPress={salvar} testID="restr-salvar" />
      {l.map((r) => (
        <View key={r.id} style={{ borderTopWidth: 1, borderTopColor: C.divider, paddingTop: 6, gap: 4 }} testID={`restr-${r.id}`}>
          <Text style={s.p}><Text style={s.bold}>{r.corretor_nome}</Text> · {r.dias.map((d: number) => DIAS[d]).join(", ")} · {r.locais.length ? r.locais.map((id: string) => locais.find((x) => x.id === id)?.nome || "?").join(", ") : "todas as escalas"} · {r.status}{r.motivo ? ` · ${r.motivo}` : ""}</Text>
          <View style={s.row}>
            {ger && r.status === "pendente" && <Btn small label="Aprovar" onPress={() => run(() => api.post(`/escala/restricoes/${r.id}/decidir`, { aprovar: true }), "Aprovada")} testID={`restr-aprovar-${r.id}`} />}
            {ger && r.status === "pendente" && <Btn small variant="outline" label="Recusar" onPress={() => run(() => api.post(`/escala/restricoes/${r.id}/decidir`, { aprovar: false }), "Recusada")} testID={`restr-recusar-${r.id}`} />}
            {(ger || r.status === "pendente") && <Btn small variant="ghost" label="Remover" onPress={() => run(() => api.del(`/escala/restricoes/${r.id}`), "Removida")} testID={`restr-remover-${r.id}`} />}
          </View>
        </View>
      ))}
    </Card>
  );
}
