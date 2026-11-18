import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { RefreshCw } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { br, DIAS } from "@/lib/escala";
import { useAuth } from "@/context/Auth";
import { Card, NativeSelect, TextField } from "@/components/Kit";
import { Button } from "@/components/ui/button";

// Conflitos de escala (mesmo corretor em duas escalas no mesmo dia; restrições) — espelhado em mobile/src/components/escala/Regras.tsx
export function Conflitos() {
  const [l, setL] = useState([]);
  const load = useCallback(() => api.get("/escala/conflitos").then((r) => setL(r.data)).catch((e) => toast.error(errMsg(e))), []);
  useEffect(() => { load(); }, [load]);
  const [previa, setPrevia] = useState(null);
  const verificar = async (confirmar = false) => { try { const { data } = await api.post("/escala/conflitos/verificar", { confirmar }); setPrevia(data.precisa_confirmar ? data.previa : null); toast.success(confirmar ? "Alterações aplicadas nas escalas publicadas" : `${data.encontrados} conflito(s) encontrado(s)`); load(); } catch (e) { toast.error(errMsg(e)); } };
  const resolver = async (c, pid) => { try { await api.post(`/escala/conflitos/${c.id}/resolver`, { manter_plantao_id: pid }); toast.success("Conflito resolvido"); load(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card className="space-y-3" data-testid="escala-conflitos">
      <div className="flex items-center justify-between"><h3 className="font-display text-lg font-semibold">Conflitos de escala</h3>
        <Button size="sm" onClick={() => verificar(false)} data-testid="conflitos-verificar"><RefreshCw className="mr-1 h-4 w-4" />Verificar conflitos</Button></div>
      {previa && <div className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm" data-testid="conflitos-previa">
        <p className="font-semibold">Alterações em escalas PUBLICADAS — confirme antes de aplicar (rascunhos já foram ajustados):</p>
        <ul className="my-2 list-disc pl-5">{previa.map((x) => <li key={x.plantao_id} data-testid={`previa-${x.plantao_id}`}>{x.corretor_nome} — {x.data.split("-").reverse().join("/")}: sai de {x.sai_de} (fica em {x.fica_em})</li>)}</ul>
        <div className="flex gap-2"><Button size="sm" onClick={() => verificar(true)} data-testid="conflitos-previa-confirmar">Confirmar alterações</Button><Button size="sm" variant="outline" onClick={() => setPrevia(null)} data-testid="conflitos-previa-cancelar">Cancelar</Button></div>
      </div>}
      <p className="text-xs text-muted-foreground">Verificado ao gerar/publicar e todo dia de madrugada (próximos 60 dias). A escala de maior prioridade (1 = maior) prevalece.</p>
      {!l.length && <p className="text-sm text-muted-foreground" data-testid="conflitos-vazio">Nenhum conflito.</p>}
      {l.map((c) => (
        <div key={c.id} className="rounded-lg border p-3 text-sm" data-testid={`conflito-${c.id}`}>
          <p><b>{br(c.data)}</b> · {c.corretor_nome} · <span className={c.situacao.startsWith("Pendente") || c.situacao.startsWith("Restri") ? "font-semibold text-red-700" : "text-emerald-700"}>{c.situacao}</span></p>
          <p className="text-xs text-muted-foreground">{c.escalas.map((e) => `${e.local_nome} (prioridade ${e.prioridade})`).join(" × ")}{c.sugestao ? ` · substituto sugerido: ${c.sugestao.nome}` : ""}</p>
          {c.tipo === "duas_escalas" && c.situacao.startsWith("Pendente") && <div className="mt-1 flex flex-wrap gap-1">{c.escalas.map((e) => <Button key={e.plantao_id} size="sm" variant="outline" onClick={() => resolver(c, e.plantao_id)} data-testid={`conflito-manter-${e.plantao_id}`}>Resolver: manter {e.local_nome}</Button>)}</div>}
          <a className="text-xs font-semibold text-primary underline" href="/escala?aba=montar" data-testid={`conflito-ver-${c.id}`}>Ver escala</a>
        </div>
      ))}
    </Card>
  );
}

export function Restricoes() {
  const { can } = useAuth();
  const ger = can("escala.gerenciar");
  const [l, setL] = useState([]);
  const [cors, setCors] = useState([]);
  const [locais, setLocais] = useState([]);
  const [f, setF] = useState({ corretor_id: "", dias: [], locais: [], inicio: "", fim: "", obs: "", motivo: "" });
  const load = useCallback(() => api.get("/escala/restricoes").then((r) => setL(r.data)).catch(() => {}), []);
  useEffect(() => { load(); api.get("/plantao-locais").then((r) => setLocais(r.data)); ger && api.get("/escala/corretores").then((r) => setCors(r.data)); }, [load, ger]);
  const tg = (k, v) => setF({ ...f, [k]: f[k].includes(v) ? f[k].filter((x) => x !== v) : [...f[k], v] });
  const salvar = async () => { try { await api.post("/escala/restricoes", f); toast.success(ger ? "Restrição cadastrada" : "Solicitação enviada ao gerente"); setF({ ...f, dias: [], locais: [], obs: "", motivo: "" }); load(); } catch (e) { toast.error(errMsg(e)); } };
  const run = async (fn, ok) => { try { await fn(); toast.success(ok); load(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card className="space-y-3" data-testid="escala-restricoes">
      <h3 className="font-display text-lg font-semibold">Dias em que NÃO pode ser escalado</h3>
      <p className="text-xs text-muted-foreground">Restrição (não preferência): o gerador nunca escala nesses dias. {ger ? "" : "Sua solicitação fica pendente até o gerente aprovar."}</p>
      <div className="grid gap-2 sm:grid-cols-3">
        {ger && <NativeSelect label="Corretor" value={f.corretor_id} onChange={(v) => setF({ ...f, corretor_id: v })} options={cors.map((c) => ({ value: c.id, label: c.name }))} testid="restr-corretor" />}
        <TextField label="Válida de (opcional)" type="date" value={f.inicio} onChange={(v) => setF({ ...f, inicio: v })} testid="restr-inicio" />
        <TextField label="até (opcional)" type="date" value={f.fim} onChange={(v) => setF({ ...f, fim: v })} testid="restr-fim" />
      </div>
      <div className="flex flex-wrap gap-1">{DIAS.map((d, i) => <button key={d} type="button" onClick={() => tg("dias", i)} className={`rounded-full border px-3 py-1 text-xs font-semibold ${f.dias.includes(i) ? "bg-primary text-white" : ""}`} data-testid={`restr-dia-${i}`}>{d}</button>)}</div>
      <div className="flex flex-wrap gap-1"><span className="text-xs text-muted-foreground">Escalas (nenhuma = todas):</span>{locais.filter((x) => x.ativo !== false).map((x) => <button key={x.id} type="button" onClick={() => tg("locais", x.id)} className={`rounded-full border px-2 py-0.5 text-xs ${f.locais.includes(x.id) ? "bg-primary text-white" : ""}`} data-testid={`restr-local-${x.id}`}>{x.nome}</button>)}</div>
      <TextField label={ger ? "Observação" : "Motivo (obrigatório)"} value={ger ? f.obs : f.motivo} onChange={(v) => setF({ ...f, [ger ? "obs" : "motivo"]: v })} testid="restr-obs" />
      <Button onClick={salvar} disabled={!f.dias.length || (ger && !f.corretor_id)} data-testid="restr-salvar">{ger ? "Cadastrar restrição" : "Solicitar restrição"}</Button>
      {l.map((r) => (
        <div key={r.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border p-2 text-sm" data-testid={`restr-${r.id}`}>
          <span><b>{r.corretor_nome}</b> · {r.dias.map((d) => DIAS[d]).join(", ")} · {r.locais.length ? r.locais.map((id) => locais.find((x) => x.id === id)?.nome || "?").join(", ") : "todas as escalas"}
            {(r.inicio || r.fim) && ` · ${r.inicio ? br(r.inicio) : "…"} a ${r.fim ? br(r.fim) : "…"}`} · <i>{r.status}</i>{r.motivo && ` · ${r.motivo}`}{r.obs && ` · ${r.obs}`}</span>
          <span className="flex gap-1">
            {ger && r.status === "pendente" && <><Button size="sm" onClick={() => run(() => api.post(`/escala/restricoes/${r.id}/decidir`, { aprovar: true }), "Aprovada")} data-testid={`restr-aprovar-${r.id}`}>Aprovar</Button>
              <Button size="sm" variant="outline" onClick={() => run(() => api.post(`/escala/restricoes/${r.id}/decidir`, { aprovar: false }), "Recusada")} data-testid={`restr-recusar-${r.id}`}>Recusar</Button></>}
            {(ger || r.status === "pendente") && <Button size="sm" variant="ghost" onClick={() => run(() => api.delete(`/escala/restricoes/${r.id}`), "Removida")} data-testid={`restr-remover-${r.id}`}>Remover</Button>}
          </span>
        </div>
      ))}
    </Card>
  );
}

// Alterações manuais: avisos das regras (dupla repetida, dias consecutivos, prioridade, restrição, plantão extra) pedem confirmação do gerente.
export async function comConfirmacao(fn) {
  try { return await fn({}); } catch (e) {
    const d = e.response?.data?.detail;
    if (e.response?.status === 409 && d?.code && window.confirm(d.message)) return fn(d.code === "confirmar_extra" ? { confirmar_extra: true } : { confirmar: true }).catch(async (e2) => {
      const d2 = e2.response?.data?.detail;
      if (e2.response?.status === 409 && d2?.code && window.confirm(d2.message)) return fn({ confirmar: true, confirmar_extra: true });
      throw e2;
    });
    throw e;
  }
}
