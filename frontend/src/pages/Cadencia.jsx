// Cadência: Programação do dia (corretor), plano da equipe e placar (gestor), scripts de atendimento e configuração dos 14 dias.
import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { ChevronRight, Bell, RotateCcw } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { PageHead, Card, Empty } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Switch } from "@/components/ui/switch";
import LeadDetail from "@/components/LeadDetail";
import { Roteiro } from "@/components/CadenciaLead";

const TAG = { novo: "bg-amber-100 text-amber-800", visita: "bg-amber-100 text-amber-800", agenda: "bg-emerald-50 text-emerald-800", cadencia: "bg-secondary text-foreground", reativacao: "bg-sky-100 text-sky-800", followup: "bg-violet-50 text-violet-800" };
const NIV = ["Silêncio", "Resposta mínima", "Interesse", "Qualificada", "Ação"];

// ---------- Programação do dia (também usada no Painel) ----------
export function ProgramacaoDia({ compacto = false, corretorId = null }) {
  const [p, setP] = useState(null);
  const [lead, setLead] = useState(null);
  const [verFeitos, setVerFeitos] = useState(false);
  const load = () => api.get("/cadencia/hoje", { params: corretorId ? { corretor_id: corretorId } : {} }).then((r) => setP(r.data)).catch(() => setP(false));
  useEffect(() => { load(); const t = setInterval(load, 120000); return () => clearInterval(t); }, [corretorId]); // eslint-disable-line
  if (p === false || (compacto && p && !p.total)) return null;
  const pct = p && p.total ? Math.round((p.feitos.length / p.total) * 100) : 0;
  const Item = ({ i, feito }) => (
    <button type="button" onClick={() => setLead(i.lead_id)} className={`flex w-full items-center gap-3 border-t py-3 text-left first:border-t-0 ${feito ? "opacity-70" : ""}`} data-testid={`prog-${i.lead_id}`}>
      <div className="min-w-0 flex-1">
        <p className={`truncate font-semibold ${feito ? "" : "text-primary underline decoration-primary/40 underline-offset-4"}`}>{i.nome}</p>
        <p className="mt-0.5 flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
          <span className={`rounded-full px-2 py-0.5 font-semibold ${TAG[i.tag] || TAG.cadencia}`}>{i.motivo}</span>
          <span>{i.acao}</span>{!feito && <span>· nível {i.nivel} · {NIV[i.nivel]}</span>}
          {i.atrasado && !feito && <span className="rounded-full bg-red-100 px-2 py-0.5 font-semibold text-red-700">atrasado</span>}
        </p>
      </div>
      <ChevronRight className="h-4 w-4 shrink-0 text-muted-foreground" />
    </button>
  );
  return (
    <Card className={compacto ? "mb-6" : ""} data-testid="programacao-dia">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="font-display text-lg font-semibold">Programação do dia</h3>
        {p && <span className="text-xs text-muted-foreground">{p.feitos.length} de {p.total} feitos · toque no nome para seguir</span>}
      </div>
      {!p ? <p className="mt-2 text-sm text-muted-foreground">Carregando…</p> : (
        <>
          <div className="mt-2 h-1.5 overflow-hidden rounded bg-secondary"><div className="h-full bg-primary transition-all" style={{ width: `${pct}%` }} /></div>
          <div className="mt-2">
            {p.pendentes.length ? (compacto ? p.pendentes.slice(0, 8) : p.pendentes).map((i) => <Item key={`${i.lead_id}-${i.agenda_id || ""}`} i={i} />)
              : <p className="py-3 text-sm font-semibold text-primary">{p.total ? "Programação de hoje concluída." : "Nada programado para hoje."}</p>}
            {compacto && p.pendentes.length > 8 && <a href="/cadencia" className="block pt-2 text-sm font-semibold text-primary">Ver os outros {p.pendentes.length - 8}</a>}
          </div>
          {p.feitos.length > 0 && (
            <div className="mt-1 border-t pt-2">
              <button type="button" className="text-sm font-semibold text-primary" onClick={() => setVerFeitos(!verFeitos)}>{verFeitos ? "Esconder" : "Ver"} feitos hoje ({p.feitos.length})</button>
              {verFeitos && p.feitos.map((i) => <Item key={`f-${i.lead_id}-${i.agenda_id || ""}`} i={i} feito />)}
            </div>
          )}
        </>
      )}
      <LeadDetail id={lead} onClose={() => setLead(null)} onChange={load} />
    </Card>
  );
}

// ---------- equipe (gestor) ----------
function Equipe() {
  const [e, setE] = useState(null);
  const [ver, setVer] = useState(null);
  const load = () => api.get("/cadencia/equipe").then((r) => setE(r.data)).catch((x) => toast.error(errMsg(x)));
  useEffect(() => { load(); }, []);
  const lembrar = async (c) => { try { const r = (await api.post("/cadencia/lembrar", { corretor_id: c.corretor_id })).data; toast.success(`Aviso enviado para ${c.corretor_nome} (${r.pendentes} contato(s) pendente(s))`); } catch (x) { toast.error(errMsg(x)); } };
  if (!e) return <p className="text-sm text-muted-foreground">Carregando…</p>;
  return (
    <div className="space-y-6">
      <Card>
        <h3 className="font-display text-lg font-semibold">Plano de contatos de hoje</h3>
        <p className="text-sm text-muted-foreground">Cadência, retornos, visitas, reativações e follow-ups de cada corretor. Cada um recebe a própria lista no resumo das 8h.</p>
        {!e.corretores.length ? <Empty>Nenhum contato programado na equipe.</Empty> : (
          <div className="mt-3 overflow-x-auto">
            <table className="w-full text-sm">
              <thead><tr className="text-left text-xs text-muted-foreground"><th className="py-2">Corretor</th><th className="text-right">Para hoje</th><th className="text-right">Feitos</th><th className="text-right">Atrasados</th>{e.niveis.map((n, i) => <th key={i} className="text-right" title={n}>Nível {i}</th>)}<th /></tr></thead>
              <tbody>{e.corretores.map((c) => (
                <tr key={c.corretor_id} className="border-t">
                  <td className="py-2"><button type="button" className="font-semibold text-primary hover:underline" onClick={() => setVer(ver === c.corretor_id ? null : c.corretor_id)}>{c.corretor_nome}</button></td>
                  <td className="text-right tabular">{c.para_hoje}</td><td className="text-right tabular">{c.feitos}</td>
                  <td className="text-right">{c.atrasados ? <span className="rounded-full bg-red-100 px-2 font-semibold text-red-700">{c.atrasados}</span> : 0}</td>
                  {c.niveis.map((n, i) => <td key={i} className="text-right tabular">{n}</td>)}
                  <td className="pl-2 text-right"><Button size="sm" variant="ghost" onClick={() => lembrar(c)} data-testid={`eq-lembrar-${c.corretor_id}`}><Bell className="mr-1 h-3.5 w-3.5" />Lembrar</Button></td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        )}
      </Card>
      {ver && <ProgramacaoDia corretorId={ver} />}
      {e.fila.length > 0 && (
        <Card>
          <h3 className="font-display text-lg font-semibold">Primeiros da fila da equipe</h3>
          <div className="mt-2 divide-y text-sm">{e.fila.map((i, k) => (
            <div key={k} className="flex flex-wrap items-center gap-2 py-2">
              <b className="min-w-40">{i.nome}</b><span className="text-muted-foreground">{i.corretor_nome}</span>
              <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${TAG[i.tag] || TAG.cadencia}`}>{i.motivo}</span><span>{i.acao}</span>
              <span className="text-xs text-muted-foreground">nível {i.nivel} · {NIV[i.nivel]}</span>{i.atrasado && <span className="rounded-full bg-red-100 px-2 text-xs font-semibold text-red-700">atrasado</span>}
            </div>
          ))}</div>
        </Card>
      )}
    </div>
  );
}

// ---------- placar ----------
function Placar() {
  const [de, setDe] = useState("");
  const [ate, setAte] = useState("");
  const [p, setP] = useState(null);
  const load = () => api.get("/cadencia/placar", { params: { ...(de ? { de } : {}), ...(ate ? { ate } : {}) } }).then((r) => setP(r.data)).catch((x) => toast.error(errMsg(x)));
  useEffect(() => { load(); }, []); // eslint-disable-line
  if (!p) return <p className="text-sm text-muted-foreground">Carregando…</p>;
  const t = p.totais, mx = Math.max(1, ...p.por_dia);
  const pct = (a) => (t.iniciados ? ` (${Math.round((a / t.iniciados) * 100)}%)` : "");
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end gap-2">
        <label className="text-xs font-semibold text-muted-foreground">De<Input type="date" className="mt-1 w-40" value={de || p.de} onChange={(e) => setDe(e.target.value)} /></label>
        <label className="text-xs font-semibold text-muted-foreground">Até<Input type="date" className="mt-1 w-40" value={ate || p.ate} onChange={(e) => setAte(e.target.value)} /></label>
        <Button onClick={load}>Atualizar</Button>
      </div>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-7">
        {[["Leads iniciados", t.iniciados], ["Responderam", `${t.responderam}${pct(t.responderam)}`], ["Conversas qualificadas", t.qualificadas], ["Chegaram à ação", t.acao], ["Em cadência agora", t.em_cadencia], ["Congelados", t.congelados], ["Reativados que responderam", t.reativados]].map(([l, v]) => (
          <Card key={l} className="p-4"><p className="font-display text-2xl font-bold tabular">{v}</p><p className="text-xs text-muted-foreground">{l}</p></Card>
        ))}
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <h3 className="font-display text-lg font-semibold">Dia da primeira resposta</h3>
          <p className="mb-2 text-sm text-muted-foreground">Em que dia da cadência cada lead respondeu.</p>
          {p.por_dia.map((v, i) => (
            <div key={i} className="grid grid-cols-[56px_1fr_32px] items-center gap-2 py-0.5 text-sm"><span>Dia {i + 1}</span><div className="h-4 rounded bg-secondary"><div className={`h-4 rounded ${v === mx && v ? "bg-amber-500" : "bg-primary"}`} style={{ width: `${(v / mx) * 100}%` }} /></div><span className="text-right tabular">{v}</span></div>
          ))}
          {p.reativacao > 0 && <p className="mt-2 text-sm">Na reativação: <b>{p.reativacao}</b></p>}
        </Card>
        <Card>
          <h3 className="font-display text-lg font-semibold">Por corretor</h3>
          {!p.corretores.length ? <Empty>Sem leads no período.</Empty> : (
            <div className="overflow-x-auto"><table className="mt-2 w-full text-sm"><thead><tr className="text-left text-xs text-muted-foreground"><th className="py-1">Corretor</th><th className="text-right">Iniciados</th><th className="text-right">Responderam</th><th className="text-right">Qualificadas</th><th className="text-right">Ação</th><th className="text-right">Congelados</th></tr></thead>
              <tbody>{p.corretores.map((c, i) => <tr key={i} className="border-t"><td className="py-1.5">{c.corretor_nome}</td>{["iniciados", "responderam", "qualificadas", "acao", "congelados"].map((k) => <td key={k} className="text-right tabular">{c[k]}</td>)}</tr>)}</tbody></table></div>
          )}
        </Card>
        <Card>
          <h3 className="font-display text-lg font-semibold">Objeções mais ouvidas</h3>
          {!p.objecoes.length ? <Empty>Nenhuma objeção registrada no período.</Empty> : p.objecoes.map((o) => <div key={o.objecao} className="flex justify-between border-b py-1.5 text-sm last:border-0"><span>“{o.objecao}”</span><b className="tabular">{o.n}</b></div>)}
        </Card>
        <Card>
          <h3 className="font-display text-lg font-semibold">Visitas</h3>
          <p className="text-sm">Visitas realizadas: <b>{p.visitas.visitas}</b></p>
          <p className="text-sm">Com dúvida real ou próximo passo na folha: <b>{p.visitas.com_folha}</b></p>
          <p className="text-sm">Com pós-visita enviada: <b>{p.visitas.pos_enviada}</b>{p.visitas.visitas > p.visitas.pos_enviada && <span className="ml-1 text-red-700">({p.visitas.visitas - p.visitas.pos_enviada} sem pós-visita)</span>}</p>
        </Card>
      </div>
    </div>
  );
}

// ---------- scripts (consulta) ----------
function Scripts() {
  const [s, setS] = useState(null);
  const [aba, setAba] = useState("cad");
  const [o, setO] = useState(0);
  useEffect(() => { api.get("/scripts-atendimento").then((r) => setS(r.data)).catch((x) => toast.error(errMsg(x))); }, []);
  if (!s) return <p className="text-sm text-muted-foreground">Carregando…</p>;
  const Passo = ({ n, t, children }) => <div className="grid grid-cols-[32px_1fr] gap-3 border-t py-3 first:border-t-0"><span className="grid h-8 w-8 place-items-center rounded-full bg-secondary text-sm font-bold text-primary">{n}</span><div><p className="font-semibold">{t}</p>{children}</div></div>;
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2">{[["cad", "Cadência de 14 dias"], ["conv", "Mapa da conversa"], ["obj", "Objeções"], ["vis", "Mapa da visita"]].map(([k, l]) => <Button key={k} size="sm" variant={aba === k ? "default" : "outline"} className="rounded-full" onClick={() => setAba(k)}>{l}</Button>)}</div>
      {aba === "cad" && <Card>{s.dias.map((d, i) => <Passo key={i} n={i + 1} t={d.titulo}><p className="text-sm text-muted-foreground">{d.porque}</p><details className="mt-1 text-sm"><summary className="cursor-pointer font-medium text-primary">Ver roteiros</summary><p className="mt-2 text-xs font-bold uppercase text-muted-foreground">Ligação</p><Roteiro texto={d.ligacao} /><p className="mt-2 text-xs font-bold uppercase text-muted-foreground">WhatsApp</p><Roteiro texto={d.whatsapp} /></details></Passo>)}</Card>}
      {aba === "conv" && <Card>{s.conversa.map((c, i) => <Passo key={i} n={i + 1} t={c.titulo}><p className="text-sm text-muted-foreground">{c.objetivo}</p><p className="mt-1 text-sm">“{c.pergunta}”</p>{c.portoes.length > 0 && <p className="mt-1 text-xs font-semibold text-primary">Portão: {c.portoes.map((x) => x[1]).join(" · ")}</p>}</Passo>)}</Card>}
      {aba === "vis" && <Card>{s.visita.map((c, i) => <Passo key={i} n={i + 1} t={`${c.titulo} (${c.quando.toLowerCase()})`}><p className="text-sm text-muted-foreground">{c.objetivo}</p>{c.script && <Roteiro texto={c.script} className="mt-1" />}<p className="mt-1 text-xs font-semibold text-primary">Só avance quando: {c.portao}</p></Passo>)}</Card>}
      {aba === "obj" && (
        <div className="grid gap-4 lg:grid-cols-[260px_1fr]">
          <Card className="p-2">{s.objecoes.map((x, i) => <button key={i} type="button" onClick={() => setO(i)} className={`block w-full rounded-lg px-3 py-2 text-left text-sm ${o === i ? "bg-primary text-primary-foreground" : "hover:bg-secondary"}`}>“{x.nome}”</button>)}</Card>
          <Card><h3 className="font-display text-xl font-semibold">“{s.objecoes[o].nome}”</h3>
            <div className="mt-2 grid gap-2 md:grid-cols-2">{s.objecoes[o].leituras.map((le, i) => <div key={i} className="rounded-xl border p-3"><p className="text-xs font-bold uppercase text-primary">{le.motivo}</p><Roteiro texto={le.script} className="mt-1 bg-transparent p-0" /><p className="mt-1 text-sm font-semibold text-amber-700">Compromisso: {le.micro}</p></div>)}</div>
            {s.objecoes[o].risco && <p className="mt-3 rounded-lg bg-red-50 p-2 text-sm text-red-800"><b>Se não fizer nada:</b> {s.objecoes[o].risco}</p>}
          </Card>
        </div>
      )}
    </div>
  );
}

// ---------- textos de objeções, conversa e visita ----------
const ACAO_OBJ = { retorno: "Agendar retorno", simulador: "Abrir simulação", visita: "Agendar visita", comparativo: "Enviar comparativo" };
const lbl = "text-xs font-semibold text-muted-foreground";
function ScriptsConfig() {
  const [s, setS] = useState(null);
  const [parte, setParte] = useState("objecoes");
  const [oi, setOi] = useState(0);
  const load = () => api.get("/scripts-atendimento").then((r) => setS(r.data)).catch((x) => toast.error(errMsg(x)));
  useEffect(() => { load(); }, []);
  if (!s) return <p className="text-sm text-muted-foreground">Carregando…</p>;
  const setLista = (k, i, campo, v) => setS({ ...s, [k]: s[k].map((x, j) => (j === i ? { ...x, [campo]: v } : x)) });
  const o = s.objecoes[Math.min(oi, s.objecoes.length - 1)];
  const setObj = (campo, v) => setLista("objecoes", oi, campo, v);
  const setLeit = (li, campo, v) => setObj("leituras", o.leituras.map((l, j) => (j === li ? { ...l, [campo]: v } : l)));
  const salvar = async () => { try { await api.put("/scripts-atendimento", { [parte]: s[parte] }); toast.success("Textos salvos"); load(); } catch (x) { toast.error(errMsg(x)); } };
  const restaurar = async () => { if (!window.confirm("Voltar os textos de objeções, conversa e visita ao padrão?")) return; try { await api.post("/scripts-atendimento/restaurar"); toast.success("Textos restaurados"); load(); } catch (x) { toast.error(errMsg(x)); } };
  return (
    <Card className="space-y-4" data-testid="cfg-scripts">
      <div>
        <h3 className="font-display text-lg font-semibold">Textos de atendimento</h3>
        <p className="text-sm text-muted-foreground">O que o corretor vê no botão Objeção, na trilha da conversa e na folha de visita.</p>
      </div>
      <div className="flex flex-wrap gap-1">{[["objecoes", "Objeções"], ["conversa", "Conversa (6 etapas)"], ["visita", "Visita (7 momentos)"]].map(([k, n]) => <Button key={k} size="sm" variant={parte === k ? "default" : "outline"} onClick={() => setParte(k)} data-testid={`cfg-scripts-${k}`}>{n}</Button>)}</div>
      {parte === "objecoes" && o && (
        <div className="space-y-3">
          <div className="flex flex-wrap gap-1">{s.objecoes.map((x, i) => <button key={i} type="button" onClick={() => setOi(i)} className={`rounded-full border px-2 py-1 text-xs ${i === oi ? "border-primary bg-primary text-primary-foreground" : ""}`}>{x.nome || "(sem nome)"}</button>)}</div>
          <div className="grid gap-2 md:grid-cols-[1fr_220px]">
            <label className={lbl}>Objeção (o que o cliente diz)<Input className="mt-1" value={o.nome} onChange={(e) => setObj("nome", e.target.value)} data-testid="cfg-obj-nome" /></label>
            <label className={lbl}>Ação sugerida<select className="mt-1 h-9 w-full rounded-md border px-2 text-sm" value={o.acao} onChange={(e) => setObj("acao", e.target.value)}>{Object.entries(s.acoes_objecao || ACAO_OBJ).map(([a, n]) => <option key={a} value={a}>{n}</option>)}</select></label>
          </div>
          <label className={lbl}>Risco se não tratar<Input className="mt-1" value={o.risco} onChange={(e) => setObj("risco", e.target.value)} /></label>
          {o.leituras.map((l, li) => (
            <div key={li} className="grid gap-2 rounded-lg border p-3">
              <label className={lbl}>Leitura {li + 1} (o que pode estar por trás)<Input className="mt-1" value={l.motivo} onChange={(e) => setLeit(li, "motivo", e.target.value)} /></label>
              <label className={lbl}>Fala do corretor<Textarea className="mt-1" value={l.script} onChange={(e) => setLeit(li, "script", e.target.value)} data-testid={`cfg-obj-script-${li}`} /></label>
              <label className={lbl}>Micro-compromisso<Input className="mt-1" value={l.micro} onChange={(e) => setLeit(li, "micro", e.target.value)} /></label>
            </div>
          ))}
        </div>
      )}
      {parte === "conversa" && s.conversa.map((c, i) => (
        <details key={i} className="rounded-lg border p-3" open={i === 0}>
          <summary className="cursor-pointer font-medium">Etapa {i + 1} · {c.titulo}</summary>
          <div className="mt-2 grid gap-2">
            <label className={lbl}>Nome da etapa<Input className="mt-1" value={c.titulo} onChange={(e) => setLista("conversa", i, "titulo", e.target.value)} /></label>
            <label className={lbl}>Objetivo<Input className="mt-1" value={c.objetivo} onChange={(e) => setLista("conversa", i, "objetivo", e.target.value)} /></label>
            <label className={lbl}>Pergunta-chave<Input className="mt-1" value={c.pergunta} onChange={(e) => setLista("conversa", i, "pergunta", e.target.value)} /></label>
            <label className={lbl}>Script<Textarea className="mt-1 min-h-[90px]" value={c.script} onChange={(e) => setLista("conversa", i, "script", e.target.value)} /></label>
            <label className={lbl}>Erro comum<Input className="mt-1" value={c.erro} onChange={(e) => setLista("conversa", i, "erro", e.target.value)} /></label>
          </div>
        </details>
      ))}
      {parte === "visita" && s.visita.map((v, i) => (
        <details key={i} className="rounded-lg border p-3" open={i === 0}>
          <summary className="cursor-pointer font-medium">{i + 1}. {v.titulo} <span className="text-xs text-muted-foreground">· {v.quando}</span></summary>
          <div className="mt-2 grid gap-2">
            <label className={lbl}>Nome do momento<Input className="mt-1" value={v.titulo} onChange={(e) => setLista("visita", i, "titulo", e.target.value)} /></label>
            <label className={lbl}>Objetivo<Input className="mt-1" value={v.objetivo} onChange={(e) => setLista("visita", i, "objetivo", e.target.value)} /></label>
            <label className={lbl}>Script<Textarea className="mt-1 min-h-[90px]" value={v.script} onChange={(e) => setLista("visita", i, "script", e.target.value)} /></label>
            <label className={lbl}>Portão (para avançar)<Input className="mt-1" value={v.portao} onChange={(e) => setLista("visita", i, "portao", e.target.value)} /></label>
          </div>
        </details>
      ))}
      <div className="flex flex-wrap justify-between gap-2">
        <Button variant="outline" onClick={restaurar}><RotateCcw className="mr-1 h-4 w-4" />Restaurar padrão</Button>
        <Button onClick={salvar} data-testid="cfg-scripts-salvar">Salvar {parte === "objecoes" ? "objeções" : parte === "conversa" ? "conversa" : "visita"}</Button>
      </div>
    </Card>
  );
}

// ---------- configurar ----------
function Configurar() {
  const [c, setC] = useState(null);
  const [dia, setDia] = useState(0);
  const load = () => api.get("/config/cadencia").then((r) => setC(r.data)).catch((x) => toast.error(errMsg(x)));
  useEffect(() => { load(); }, []);
  if (!c) return <p className="text-sm text-muted-foreground">Carregando…</p>;
  const setD = (k, v) => setC({ ...c, dias: c.dias.map((d, i) => (i === dia ? { ...d, [k]: v } : d)) });
  const setR = (key, k, v) => setC({ ...c, respostas: { ...c.respostas, [key]: { ...c.respostas[key], [k]: v } } });
  const salvar = async () => { try { await api.put("/config/cadencia", c); toast.success("Cadência salva"); load(); } catch (x) { toast.error(errMsg(x)); } };
  const restaurar = async () => { if (!window.confirm("Voltar todos os textos da cadência ao padrão?")) return; try { await api.post("/config/cadencia/restaurar"); toast.success("Textos restaurados"); load(); } catch (x) { toast.error(errMsg(x)); } };
  const d = c.dias[dia];
  return (
    <div className="space-y-6">
      <Card className="space-y-3">
        <label className="flex items-center justify-between gap-3"><span><b>Cadência ligada</b><br /><span className="text-sm text-muted-foreground">Desligada, nenhum lead entra ou avança.</span></span><Switch checked={c.ativo} onCheckedChange={(v) => setC({ ...c, ativo: v })} data-testid="cfg-cad-ativo" /></label>
        <label className="flex items-center justify-between gap-3"><span><b>Entrada automática</b><br /><span className="text-sm text-muted-foreground">Lead novo atribuído a um corretor entra no Dia 1 sozinho. O corretor também pode colocar pelo lead.</span></span><Switch checked={c.auto_iniciar} onCheckedChange={(v) => setC({ ...c, auto_iniciar: v })} /></label>
        <label className="flex items-center justify-between gap-3"><span><b>Pular domingo</b><br /><span className="text-sm text-muted-foreground">O dia seguinte da cadência não cai no domingo.</span></span><Switch checked={c.pular_domingo} onCheckedChange={(v) => setC({ ...c, pular_domingo: v })} /></label>
        <label className="flex items-center justify-between gap-3"><span><b>Horas até o WhatsApp</b><br /><span className="text-sm text-muted-foreground">Depois da ligação sem resposta.</span></span><Input type="number" min="0.25" step="0.25" className="w-24" value={c.horas_whats} onChange={(e) => setC({ ...c, horas_whats: e.target.value })} /></label>
        <p className="text-xs text-muted-foreground">Campos que o sistema preenche: {c.campos.join(", ")}. Outros trechos entre colchetes ficam destacados para o corretor completar.</p>
      </Card>
      <Card>
        <div className="flex flex-wrap gap-1">{c.dias.map((x, i) => <Button key={i} size="sm" variant={i === dia ? "default" : "outline"} onClick={() => setDia(i)} title={x.titulo}>Dia {i + 1}</Button>)}</div>
        <div className="mt-4 grid gap-3">
          <label className="text-xs font-semibold text-muted-foreground">Objetivo<Input className="mt-1" value={d.titulo} onChange={(e) => setD("titulo", e.target.value)} data-testid="cfg-dia-titulo" /></label>
          <label className="text-xs font-semibold text-muted-foreground">Por que funciona<Input className="mt-1" value={d.porque} onChange={(e) => setD("porque", e.target.value)} /></label>
          <label className="text-xs font-semibold text-muted-foreground">Roteiro da ligação<Textarea className="mt-1 min-h-[90px]" value={d.ligacao} onChange={(e) => setD("ligacao", e.target.value)} /></label>
          <label className="text-xs font-semibold text-muted-foreground">Mensagem do WhatsApp<Textarea className="mt-1 min-h-[90px]" value={d.whatsapp} onChange={(e) => setD("whatsapp", e.target.value)} /></label>
          <label className="text-xs font-semibold text-muted-foreground">Dica para o corretor<Input className="mt-1" value={d.dica} onChange={(e) => setD("dica", e.target.value)} /></label>
          <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={d.canal === "ligar_video"} onChange={(e) => setD("canal", e.target.checked ? "ligar_video" : "ligar_whats")} />Neste dia o passo 2 é um vídeo curto</label>
          <div><p className="text-xs font-semibold text-muted-foreground">Respostas mais comuns neste dia</p>
            <div className="mt-1 flex flex-wrap gap-1">{Object.entries(c.respostas).map(([k, r]) => { const on = d.respostas.includes(k); return <button key={k} type="button" onClick={() => setD("respostas", on ? d.respostas.filter((x) => x !== k) : [...d.respostas, k])} className={`rounded-full border px-2 py-1 text-xs ${on ? "border-primary bg-primary text-primary-foreground" : ""}`}>{r.cliente}</button>; })}</div></div>
        </div>
      </Card>
      <Card>
        <h3 className="font-display text-lg font-semibold">Respostas do cliente</h3>
        <p className="text-sm text-muted-foreground">O que o corretor responde e o que o sistema faz em cada caso.</p>
        <div className="mt-3 space-y-3">{Object.entries(c.respostas).map(([k, r]) => (
          <details key={k} className="rounded-lg border p-3">
            <summary className="cursor-pointer font-medium">“{r.cliente}” <span className="text-xs text-muted-foreground">· {c.acoes[r.acao]} · nível {r.nivel}{c.geral.includes(k) ? " · aparece todo dia" : ""}</span></summary>
            <div className="mt-2 grid gap-2">
              <Input value={r.cliente} onChange={(e) => setR(k, "cliente", e.target.value)} />
              <Textarea value={r.resposta} onChange={(e) => setR(k, "resposta", e.target.value)} />
              <Input value={r.orientacao} onChange={(e) => setR(k, "orientacao", e.target.value)} placeholder="Orientação para o corretor" />
              <div className="flex flex-wrap gap-2">
                <select className="h-9 rounded-md border px-2 text-sm" value={r.acao} onChange={(e) => setR(k, "acao", e.target.value)}>{Object.entries(c.acoes).map(([a, n]) => <option key={a} value={a}>{n}</option>)}</select>
                <select className="h-9 rounded-md border px-2 text-sm" value={r.nivel} onChange={(e) => setR(k, "nivel", +e.target.value)}>{c.niveis.map((n, i) => <option key={i} value={i}>Nível {i} · {n}</option>)}</select>
                <label className="flex items-center gap-1 text-sm"><input type="checkbox" checked={c.geral.includes(k)} onChange={(e) => setC({ ...c, geral: e.target.checked ? [...c.geral, k] : c.geral.filter((x) => x !== k) })} />Aparece todo dia</label>
              </div>
            </div>
          </details>
        ))}</div>
      </Card>
      <div className="flex flex-wrap justify-between gap-2">
        <Button variant="outline" onClick={restaurar}><RotateCcw className="mr-1 h-4 w-4" />Restaurar textos padrão</Button>
        <Button onClick={salvar} data-testid="cfg-cad-salvar">Salvar cadência</Button>
      </div>
      <ScriptsConfig />
    </div>
  );
}

export default function Cadencia() {
  const { can } = useAuth();
  const [sp, setSp] = useSearchParams();
  const abas = [["hoje", "Programação do dia", true], ["equipe", "Equipe", can("followup.equipe")], ["placar", "Placar", can("followup.equipe")], ["scripts", "Scripts", true], ["configurar", "Configurar", can("followup.config")]].filter((x) => x[2]);
  const aba = abas.some((x) => x[0] === sp.get("aba")) ? sp.get("aba") : "hoje";
  return (
    <div data-testid="cadencia-page">
      <PageHead title="Cadência" sub="Quem contatar hoje, o que falar e o que fazer com cada resposta." />
      <div className="mb-5 flex flex-wrap gap-2">{abas.map(([k, l]) => <Button key={k} variant={aba === k ? "default" : "outline"} className="rounded-full" onClick={() => setSp({ aba: k })} data-testid={`cad-aba-${k}`}>{l}</Button>)}</div>
      {aba === "hoje" && <div className="max-w-2xl"><ProgramacaoDia /></div>}
      {aba === "equipe" && <Equipe />}
      {aba === "placar" && <Placar />}
      {aba === "scripts" && <Scripts />}
      {aba === "configurar" && <Configurar />}
    </div>
  );
}
