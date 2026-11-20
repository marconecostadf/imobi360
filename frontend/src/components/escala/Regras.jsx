import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { Plus, RefreshCw } from "lucide-react";
import { TIPOS, TURNOS, descIndisp, situacao } from "@/lib/indisp";
import { Calendar } from "@/components/ui/calendar";
import { ptBR } from "date-fns/locale";

const isoLocal = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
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
          <p><b>{br(c.data)}</b> · {c.corretor_nome} · <span className={c.situacao.startsWith("Pendente") || c.situacao.startsWith("Restri") || c.tipo === "restricao" ? "font-semibold text-red-700" : "text-emerald-700"}>{c.situacao}</span></p>
          <p className="text-xs text-muted-foreground">{c.escalas.map((e) => `${e.local_nome} (prioridade ${e.prioridade})`).join(" × ")}{c.sugestao ? ` · substituto sugerido: ${c.sugestao.nome}` : ""}</p>
          {c.tipo === "duas_escalas" && c.situacao.startsWith("Pendente") && <div className="mt-1 flex flex-wrap gap-1">{c.escalas.map((e) => <Button key={e.plantao_id} size="sm" variant="outline" onClick={() => resolver(c, e.plantao_id)} data-testid={`conflito-manter-${e.plantao_id}`}>Resolver: manter {e.local_nome}</Button>)}</div>}
          <a className="text-xs font-semibold text-primary underline" href="/escala?aba=montar" data-testid={`conflito-ver-${c.id}`}>Ver escala</a>
        </div>
      ))}
    </Card>
  );
}

const F0 = { corretor_id: "", tipo: "semana", dias: [], datas: [], turno: "dia", locais: [], inicio: "", fim: "", obs: "", motivo: "" };

// Indisponibilidades (antes "Dias em que NÃO pode ser escalado"; as restrições antigas viraram tipo "Dias da semana")
// escopo (tela da escala): { escala_id, local_ids, nome } — padrão "SOMENTE ESTA ESCALA/LOCAL"; mesma base (escala_restricoes)
export function Restricoes({ corretorId = "", escopo = null, onChange }) {
  const { can } = useAuth();
  const ger = can("escala.gerenciar") || can("escala.indisponibilidades") || (!!escopo?.escala_id && can("escala.indisp_escala"));
  const semEscala = !!escopo && !ger;
  const F1 = { ...F0, corretor_id: corretorId, locais: escopo?.local_ids || [] };
  const [l, setL] = useState([]);
  const [cors, setCors] = useState([]);
  const [locais, setLocais] = useState([]);
  const [f, setF] = useState(F1);
  const [edit, setEdit] = useState(null);
  const [aberto, setAberto] = useState(false);
  const [filtro, setFiltro] = useState(escopo ? "todas" : "vigentes");
  const load = useCallback(() => api.get("/escala/restricoes", { params: corretorId ? { corretor_id: corretorId } : {} }).then((r) => { setL(r.data); onChange?.(); }).catch(() => {}), [corretorId]); // eslint-disable-line
  useEffect(() => { load(); api.get("/plantao-locais").then((r) => setLocais(r.data)); ger && api.get("/escala/corretores").then((r) => setCors(r.data)); }, [load, ger]);
  const tg = (k, v) => setF({ ...f, [k]: f[k].includes(v) ? f[k].filter((x) => x !== v) : [...f[k], v] });
  const mostrarImpacto = (r) => { if (r?.impacto?.length) toast.warning(`Atenção: o corretor está escalado em ${r.impacto.length} plantão(ões) publicado(s) nessas datas. O gerente foi avisado (com sugestão de substituto).`, { duration: 9000 }); };
  const naEscala = async (r) => {
    const im = r?.impacto_escala || [];
    if (!im.length || !window.confirm(`${r.corretor_nome} está escalado em ${[...new Set(im.map((x) => br(x.data)))].join(", ")} – retirar e sugerir substituto?`)) return;
    try {
      const { data } = await api.post(`/escalas/${escopo.escala_id}/retirar-indisponivel`, { restricao_id: r.id });
      window.alert(`${data.retirados} plantão(ões) liberado(s). Sugestões de substituto:\n• ${data.sugestoes.map((x) => `${br(x.data)} ${x.local_nome || ""} ${x.periodo_nome || ""} → ${x.sugestao || "sem substituto disponível"}`).join("\n• ")}`);
      escopo.onRetirado?.();
    } catch (e) { toast.error(errMsg(e)); }
  };
  const salvar = async () => {
    try {
      const body = { ...f, escala_id: escopo?.escala_id || null };
      const { data } = edit ? await api.put(`/escala/restricoes/${edit}`, body) : await api.post("/escala/restricoes", body);
      toast.success(edit ? "Indisponibilidade alterada" : ger ? "Indisponibilidade cadastrada" : "Solicitação enviada ao gerente (pendente de aprovação)");
      mostrarImpacto(data); setF({ ...F1, corretor_id: corretorId || f.corretor_id }); setEdit(null); setAberto(false); load(); naEscala(data);
    } catch (e) { toast.error(errMsg(e)); }
  };
  const run = async (fn, ok) => { try { const { data } = await fn(); toast.success(ok); mostrarImpacto(data); load(); } catch (e) { toast.error(errMsg(e)); } };
  const editar = (r) => { setF({ ...F0, ...r, inicio: r.inicio || "", fim: r.fim || "", datas: r.datas || [], dias: r.dias || [], turno: r.turno || "dia", tipo: r.tipo || "semana" }); setEdit(r.id); setAberto(true); };
  const hj = isoLocal(new Date());
  const lista = l.filter((r) => filtro === "todas" || situacao(r, hj) === filtro);
  const soEsta = escopo && escopo.local_ids?.length && f.locais.length === escopo.local_ids.length && escopo.local_ids.every((x) => f.locais.includes(x));
  const pode = f.tipo === "semana" ? f.dias.length : f.tipo === "periodo" ? f.inicio && f.fim : f.datas.length;
  return (
    <Card className="space-y-3" data-testid="escala-restricoes">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className={escopo ? "text-sm font-bold" : "font-display text-lg font-semibold"}>INDISPONIBILIDADES</h3>
        {semEscala && <span className="text-xs text-amber-700" data-testid="indisp-salvar-escala-antes">Gere ou salve a escala para incluir indisponibilidade.</span>}
        {!aberto && !semEscala && <Button size="sm" onClick={() => { setF(F1); setEdit(null); setAberto(true); }} data-testid="indisp-nova"><Plus className="mr-1 h-4 w-4" />{escopo ? "Indisponibilidade" : "Nova indisponibilidade"}</Button>}
      </div>
      <p className="text-xs text-muted-foreground">Regra obrigatória: o corretor nunca é escalado em dia/turno indisponível (só o gerente pode confirmar exceção). {ger ? "" : "Sua solicitação fica pendente até o gerente aprovar."}</p>
      {aberto && <div className="space-y-3 rounded-lg border bg-secondary/30 p-3" data-testid="indisp-form">
        <div className="grid gap-2 sm:grid-cols-3">
          {ger && !corretorId && <NativeSelect label="Corretor" value={f.corretor_id} onChange={(v) => setF({ ...f, corretor_id: v })} options={cors.map((c) => ({ value: c.id, label: c.name }))} testid="restr-corretor" />}
          <NativeSelect label="Tipo" value={f.tipo} onChange={(v) => setF({ ...f, tipo: v })} options={Object.entries(TIPOS).map(([value, label]) => ({ value, label }))} testid="indisp-tipo" placeholder="" />
          <NativeSelect label="Turno" value={f.turno} onChange={(v) => setF({ ...f, turno: v })} options={Object.entries(TURNOS).map(([value, label]) => ({ value, label }))} testid="indisp-turno" placeholder="" />
        </div>
        {f.tipo === "semana" && <div className="flex flex-wrap gap-1">{DIAS.map((d, i) => <button key={d} type="button" onClick={() => tg("dias", i)} className={`rounded-full border px-3 py-1 text-xs font-semibold ${f.dias.includes(i) ? "bg-primary text-white" : ""}`} data-testid={`restr-dia-${i}`}>{d}</button>)}</div>}
        {f.tipo !== "datas" && <div className="grid gap-2 sm:grid-cols-2">
          <TextField label={f.tipo === "periodo" ? "Data inicial" : "Válida de (opcional)"} type="date" value={f.inicio} onChange={(v) => setF({ ...f, inicio: v })} testid="restr-inicio" />
          <TextField label={f.tipo === "periodo" ? "Data final" : "até (opcional; vazio = até ser removida)"} type="date" value={f.fim} onChange={(v) => setF({ ...f, fim: v })} testid="restr-fim" />
        </div>}
        {f.tipo === "datas" && <div className="space-y-2">
          <p className="text-xs text-muted-foreground">Clique nas datas no calendário (várias):</p>
          <div className="inline-block rounded-lg border bg-background" data-testid="indisp-calendario"><Calendar mode="multiple" selected={f.datas.map((d) => new Date(`${d}T12:00:00`))} onSelect={(ds) => setF({ ...f, datas: (ds || []).map(isoLocal).sort() })} locale={ptBR} defaultMonth={f.datas[0] ? new Date(`${f.datas[0]}T12:00:00`) : undefined} /></div>
          <div className="flex flex-wrap gap-1">{f.datas.map((d) => <button key={d} type="button" onClick={() => tg("datas", d)} className="rounded-full bg-primary px-2 py-0.5 text-xs text-white" data-testid={`indisp-data-${d}`}>{br(d)} ×</button>)}</div>
        </div>}
        {escopo ? <div className="flex flex-wrap gap-3 text-xs" data-testid="indisp-abrangencia">
          <label className="flex items-center gap-1"><input type="radio" disabled={!escopo.local_ids?.length} checked={!!soEsta} onChange={() => setF({ ...f, locais: escopo.local_ids })} data-testid="indisp-abr-escala" />SOMENTE ESTA ESCALA/LOCAL</label>
          <label className="flex items-center gap-1"><input type="radio" checked={!f.locais.length} onChange={() => setF({ ...f, locais: [] })} data-testid="indisp-abr-todas" />TODAS AS ESCALAS</label>
          {f.locais.length > 0 && !soEsta && <span className="text-muted-foreground" data-testid="indisp-abr-outras">Escalas específicas: {f.locais.map((id) => locais.find((x) => x.id === id)?.nome || "?").join(", ")}</span>}
        </div> : <div className="flex flex-wrap gap-1"><span className="text-xs text-muted-foreground">Escalas (nenhuma = todas as escalas):</span>{locais.filter((x) => x.ativo !== false).map((x) => <button key={x.id} type="button" onClick={() => tg("locais", x.id)} className={`rounded-full border px-2 py-0.5 text-xs ${f.locais.includes(x.id) ? "bg-primary text-white" : ""}`} data-testid={`restr-local-${x.id}`}>{x.nome}</button>)}</div>}
        <div className="grid gap-2 sm:grid-cols-2">
          <TextField label={ger ? "Motivo (opcional)" : "Motivo (obrigatório)"} value={f.motivo} onChange={(v) => setF({ ...f, motivo: v })} placeholder="Faculdade, Viagem, Consulta médica" testid="indisp-motivo" />
          <TextField label="Observação" value={f.obs} onChange={(v) => setF({ ...f, obs: v })} testid="restr-obs" />
        </div>
        <div className="flex gap-2">
          <Button onClick={salvar} disabled={!pode || (ger && !f.corretor_id && !edit)} data-testid="restr-salvar">{edit ? "Salvar alteração" : ger ? "Cadastrar indisponibilidade" : "Solicitar indisponibilidade"}</Button>
          <Button variant="ghost" onClick={() => { setAberto(false); setEdit(null); }} data-testid="indisp-cancelar">Cancelar</Button>
        </div>
      </div>}
      <div className="inline-flex rounded-full border p-0.5 text-xs" data-testid="indisp-filtro">
        {[...(escopo ? ["todas"] : []), "vigentes", "futuras", "encerradas"].map((x) => <button key={x} type="button" onClick={() => setFiltro(x)} className={`rounded-full px-3 py-1 capitalize ${filtro === x ? "bg-primary text-primary-foreground" : ""}`} data-testid={`indisp-filtro-${x}`}>{x} ({l.filter((r) => x === "todas" || situacao(r, hj) === x).length})</button>)}
      </div>
      {!lista.length && <p className="text-sm text-muted-foreground" data-testid="indisp-vazio">Nenhuma indisponibilidade{filtro === "todas" ? "" : ` ${filtro.slice(0, -1)}`}.</p>}
      {lista.map((r) => (
        <div key={r.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border p-2 text-sm" data-testid={`restr-${r.id}`}>
          <span><b>{r.corretor_nome}</b> · {descIndisp(r)} · {r.locais?.length ? r.locais.map((id) => locais.find((x) => x.id === id)?.nome || "?").join(", ") : "todas as escalas"}
            {" · "}<i className={r.status === "pendente" ? "font-semibold text-amber-700" : r.status === "recusada" ? "text-red-700" : ""}>{r.status === "pendente" ? "Pendente de aprovação" : r.status}</i>{r.motivo && ` · ${r.motivo}`}{r.obs && ` · ${r.obs}`}
            {r.historico?.length > 0 && <span className="block text-[11px] text-muted-foreground" data-testid={`restr-hist-${r.id}`}>{r.historico.map((h) => `${h.evento} por ${h.por} em ${new Date(h.em).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })}`).join(" · ")}</span>}</span>
          <span className="flex gap-1">
            {ger && r.status === "pendente" && <><Button size="sm" onClick={() => run(() => api.post(`/escala/restricoes/${r.id}/decidir`, { aprovar: true }), "Aprovada")} data-testid={`restr-aprovar-${r.id}`}>Aprovar</Button>
              <Button size="sm" variant="outline" onClick={() => run(() => api.post(`/escala/restricoes/${r.id}/decidir`, { aprovar: false }), "Recusada")} data-testid={`restr-recusar-${r.id}`}>Recusar</Button></>}
            {(ger || r.status === "pendente") && <Button size="sm" variant="outline" onClick={() => editar(r)} data-testid={`restr-editar-${r.id}`}>Editar</Button>}
            {(ger || r.status === "pendente") && <Button size="sm" variant="ghost" onClick={() => window.confirm("Excluir esta indisponibilidade?") && run(() => api.delete(`/escala/restricoes/${r.id}`, { params: escopo?.escala_id ? { escala_id: escopo.escala_id } : {} }), "Excluída")} data-testid={`restr-remover-${r.id}`}>Excluir</Button>}
          </span>
        </div>
      ))}
    </Card>
  );
}

// Alterações manuais: avisos das regras (dupla repetida, dias consecutivos, prioridade, restrição, plantão extra) pedem confirmação do gerente.
// Quebra de regra pede o MOTIVO (obrigatório), registrado no histórico.
const motivoDe = (d) => { if (!d.pede_motivo) return {}; const m = window.prompt(`${d.message}\n\nMotivo da quebra de regra (obrigatório) — ex.: Falta de corretores disponíveis · Pedido do corretor · Cobertura de urgência`); return m && m.trim() ? { motivo: m.trim() } : null; };
export async function comConfirmacao(fn) {
  try { return await fn({}); } catch (e) {
    const d = e.response?.data?.detail;
    const m1 = e.response?.status === 409 && d?.code && (d.pede_motivo ? motivoDe(d) : window.confirm(d.message) ? {} : null);
    if (m1) return fn(d.code === "confirmar_extra" ? { confirmar_extra: true } : { confirmar: true, ...m1 }).catch(async (e2) => {
      const d2 = e2.response?.data?.detail;
      const m2 = e2.response?.status === 409 && d2?.code && (d2.pede_motivo ? motivoDe(d2) : window.confirm(d2.message) ? {} : null);
      if (m2) return fn({ confirmar: true, confirmar_extra: true, ...m1, ...m2 });
      throw e2;
    });
    throw e;
  }
}
