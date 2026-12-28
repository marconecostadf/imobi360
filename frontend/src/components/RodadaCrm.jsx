import { TesteTag } from "@/pages/DadosTeste";
import { TermoSelo } from "@/components/Termometro";
import { useEffect, useState } from "react";
import { CanalResultado } from "@/components/FuCanal";
import { toast } from "sonner";
import { ArrowRightLeft, Copy, MessageCircle, Phone, Plus, Trash2 } from "lucide-react";
import { api, errMsg, fmtDateTime, brl, waNum, localParaIso } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { Card, TextField, NativeSelect, Empty } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { avisarContato } from "@/lib/contatoLead";
import { DistribuirBtn } from "@/components/Distribuir";

/* ---------- Campo de moeda R$ (dígitos entram pela direita; guarda o número normalizado, ex. "149963.48") ---------- */
const fmtBR = (v) => (v === "" || v == null || Number.isNaN(Number(v)) ? "" : Number(v).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }));
export function MoneyInput({ value, onChange, testid, placeholder = "R$ 0,00", disabled }) {
  const muda = (txt) => { const d = txt.replace(/\D/g, "").replace(/^0+(?=\d)/, ""); onChange(d ? String(Number(d) / 100) : ""); };
  return <Input inputMode="decimal" disabled={disabled} value={value === "" || value == null ? "" : `R$ ${fmtBR(value)}`} placeholder={placeholder} onChange={(e) => muda(e.target.value)} onPaste={(e) => { e.preventDefault(); const t = e.clipboardData.getData("text"); const n = Number(t.replace(/[^\d,.-]/g, "").replace(/\.(?=\d{3}(\D|$))/g, "").replace(",", ".")); onChange(Number.isNaN(n) ? "" : String(Math.round(n * 100) / 100)); }} data-testid={testid} />;
}
/** % ↔ R$ mantendo a mesma entrada: base = valor de referência do cálculo. */
export const converter = (v, de, base) => {
  const x = Number(String(v ?? "").replace(",", "."));
  if (v === "" || v == null || Number.isNaN(x) || !base) return "";
  return de === "pct" ? String(Math.round(base * x) / 100) : String(Math.round((x / base) * 1000000) / 10000);
};

/* ---------- Transferir lead (cadeia superior) ---------- */
export function TransferirBtn({ ids, leads = [], onDone, size = "default", testid = "transferir-lead-btn" }) {
  const { can, user } = useAuth();
  const [open, setOpen] = useState(false);
  const [dest, setDest] = useState([]);
  const [q, setQ] = useState("");
  const [f, setF] = useState({ corretor_id: "", motivo: "", levar_agenda: true });
  if (!can("leads.transferir") || !["SUPERVISOR", "GERENTE", "GERENTE_ADM", "DIRETOR", "ADMIN"].includes(user?.role)) return null;
  const abrir = () => { setOpen(true); api.get("/leads-transferir/destinos").then((r) => setDest(r.data)).catch((e) => toast.error(errMsg(e))); };
  const c = dest.find((x) => x.id === f.corretor_id);
  const prods = [...new Set(leads.map((l) => l.produto?.id).filter(Boolean))];
  const naoVende = c && c.produto?.modo === "focado" && prods.some((p) => !(c.produto.itens || []).includes(p));
  const origemG = [...new Set(leads.map((l) => dest.find((x) => x.id === l.corretor_id)?.gerente_id).filter(Boolean))];
  const mesma = c && origemG.length === 1 && origemG[0] === c.gerente_id && leads.every((l) => l.corretor_id);
  const ir = async () => {
    try { const { data } = await api.post("/leads/transferir", { lead_ids: ids, ...f }); toast.success(`${data.transferidos} lead(s) transferido(s)`); setOpen(false); onDone?.(); } catch (e) { toast.error(errMsg(e)); }
  };
  return (<>
    <Button size={size} variant="outline" disabled={!ids.length} onClick={abrir} data-testid={testid}><ArrowRightLeft className="mr-1 h-4 w-4" />Transferir lead</Button>
    <Dialog open={open} onOpenChange={setOpen}><DialogContent data-testid="transferir-dialog">
      <DialogHeader><DialogTitle>Transferir {ids.length} lead(s)</DialogTitle></DialogHeader>
      <Input placeholder="Buscar corretor…" value={q} onChange={(e) => setQ(e.target.value)} data-testid="transferir-busca" />
      <div className="max-h-56 space-y-1 overflow-y-auto">{dest.filter((x) => !q || x.name.toLowerCase().includes(q.toLowerCase())).map((x) => (
        <button key={x.id} onClick={() => setF({ ...f, corretor_id: x.id })} className={`block w-full rounded-lg border px-3 py-2 text-left text-sm ${f.corretor_id === x.id ? "border-primary bg-emerald-50" : ""}`} data-testid={`transferir-destino-${x.id}`}>
          <b>{x.name}</b><span className="block text-xs text-muted-foreground">{x.produtos}</span></button>))}</div>
      {naoVende && <p className="text-sm font-semibold text-amber-800" data-testid="transferir-aviso-produto">Este corretor não vende o produto de interesse do lead.</p>}
      {c && <p className="text-sm text-muted-foreground" data-testid="transferir-equipe">{mesma ? "Mesma equipe – o corretor de destino não saberá a origem" : "Equipes diferentes – os corretores de origem e destino serão avisados"}</p>}
      <TextField label="Motivo (opcional)" value={f.motivo} onChange={(v) => setF({ ...f, motivo: v })} testid="transferir-motivo" />
      <label className="flex items-center gap-2 text-sm"><Checkbox checked={f.levar_agenda} onCheckedChange={(v) => setF({ ...f, levar_agenda: !!v })} data-testid="transferir-levar-agenda" />Transferir também os agendamentos e follow-ups futuros</label>
      <DialogFooter><Button disabled={!f.corretor_id} onClick={ir} data-testid="transferir-confirmar">Transferir {ids.length} lead(s) para {c?.name || "…"}</Button></DialogFooter>
    </DialogContent></Dialog>
  </>);
}

/* ---------- Meu CRM: coluna TODOS ---------- */
export function ColunaTodos({ cfg, corretores, onOpen, reload, mover, rev, termo = "", passa = () => true }) {
  const [itens, setItens] = useState(null);
  const [f, setF] = useState({ corr: [], st: [], q: "" });
  const [sel, setSel] = useState([]);
  const load = () => api.get("/crm/todos").then((r) => setItens(r.data)).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { load(); }, [rev]); // eslint-disable-line
  if (!itens) return null;
  const dg = (s) => s.replace(/\D/g, "");
  const vis = itens.filter((l) => passa(l) && (!termo || (l.termometro?.valor || "nao_avaliado") === termo) && (!f.corr.length || f.corr.includes(l.corretor_id || "_sem")) && (!f.st.length || f.st.includes(l.crm_etapa)) &&
    (!f.q || l.nome.toLowerCase().includes(f.q.toLowerCase()) || (dg(f.q) && dg(l.telefone || "").includes(dg(f.q)))));
  const tg = (k, v) => setF({ ...f, [k]: f[k].includes(v) ? f[k].filter((x) => x !== v) : [...f[k], v] });
  const fim = () => { setSel([]); load(); reload?.(); };
  return (
    <div onDragOver={(e) => e.preventDefault()} className="w-72 shrink-0 rounded-2xl border-2 border-primary/30 bg-card p-2" data-testid="crm-coluna-todos">
      <p className="mb-2 px-1 text-xs font-bold uppercase tracking-wide" data-testid="crm-todos-titulo">TODOS ({vis.length})</p>
      <Input className="mb-1 h-8 text-xs" placeholder="Nome ou telefone" value={f.q} onChange={(e) => setF({ ...f, q: e.target.value })} data-testid="crm-todos-busca" />
      <details className="mb-1 text-xs"><summary className="cursor-pointer font-semibold" data-testid="crm-todos-filtro-corretor">Corretor ({f.corr.length || "todos"})</summary>
        {[{ id: "_sem", name: "Sem corretor/Aguardando distribuição" }, ...corretores].map((c) => <label key={c.id} className="flex items-center gap-1 py-0.5"><Checkbox checked={f.corr.includes(c.id)} onCheckedChange={() => tg("corr", c.id)} data-testid={`crm-todos-corr-${c.id}`} />{c.name}</label>)}</details>
      <details className="mb-1 text-xs"><summary className="cursor-pointer font-semibold" data-testid="crm-todos-filtro-status">Status/etapa ({f.st.length || "todos"})</summary>
        {cfg.colunas.map((c) => <label key={c.id} className="flex items-center gap-1 py-0.5"><Checkbox checked={f.st.includes(c.id)} onCheckedChange={() => tg("st", c.id)} data-testid={`crm-todos-st-${c.id}`} />{c.nome}</label>)}</details>
      <div className="mb-2 flex flex-wrap gap-1">
        <button className="rounded-full border px-2 text-[11px]" onClick={() => setF({ corr: [], st: [], q: "" })} data-testid="crm-todos-limpar">Limpar filtros</button>
        <button className="rounded-full border px-2 text-[11px]" onClick={() => setSel(vis.map((l) => l.id))} data-testid="crm-todos-sel-todos">Selecionar todos os filtrados</button>
        {sel.length > 0 && <button className="rounded-full border px-2 text-[11px]" onClick={() => setSel([])} data-testid="crm-todos-sel-limpar">Limpar seleção</button>}
      </div>
      {sel.length > 0 && <div className="mb-2 space-y-1 rounded-lg bg-secondary p-2" data-testid="crm-todos-acoes"><p className="text-xs font-semibold">{sel.length} selecionado(s)</p>
        <DistribuirBtn ids={sel} onDone={fim} size="sm" testid="crm-todos-atribuir" />
        <TransferirBtn ids={sel} leads={itens.filter((l) => sel.includes(l.id))} onDone={fim} size="sm" testid="crm-todos-transferir" /></div>}
      <div className="max-h-[70vh] space-y-2 overflow-y-auto">{vis.map((l) => (
        <div key={l.id} draggable={!!l.corretor_id} onDragStart={(e) => e.dataTransfer.setData("lead", l.id)} className={`flex gap-2 rounded-xl border p-2 text-xs ${l.corretor_id ? "cursor-grab" : ""}`} data-testid={`crm-todos-card-${l.id}`}>
          <Checkbox checked={sel.includes(l.id)} onCheckedChange={() => setSel(sel.includes(l.id) ? sel.filter((x) => x !== l.id) : [...sel, l.id])} data-testid={`crm-todos-check-${l.id}`} />
          <button className="flex-1 text-left" onClick={() => (l.corretor_id ? onOpen(l) : toast.info("Lead aguardando distribuição"))}><b>{l.nome}</b><TesteTag r={l} />
            <span className="block text-muted-foreground">{l.corretor_nome || "Sem corretor"} · {cfg.colunas.find((c) => c.id === l.crm_etapa)?.nome}</span></button>
          {l.corretor_id && <TermoSelo ld={l} onChange={load} testid={`crm-todos-termo-${l.id}`} />}
          {l.corretor_id && <select className="h-6 rounded border text-[10px]" value={l.crm_etapa} onChange={(e) => mover(l.id, e.target.value)} data-testid={`crm-todos-etapa-${l.id}`}>{cfg.colunas.map((c) => <option key={c.id} value={c.id}>{c.nome}</option>)}</select>}
        </div>))}</div>
    </div>
  );
}

/* ---------- Follow-up padrão no lead ---------- */
export function FuPadraoBox({ ld, reload }) {
  const [d, setD] = useState(null);
  const [txt, setTxt] = useState("");
  const [nova, setNova] = useState("");
  const [canal, setCanal] = useState("");
  const [res, setRes] = useState("");
  const load = () => api.get(`/crm/leads/${ld.id}/fu-padrao`).then((r) => { setD(r.data); setTxt(r.data.texto || ""); }).catch(() => {});
  useEffect(() => { load(); }, [ld.id]); // eslint-disable-line
  if (!d?.ativo) return null;
  const contatar = (tipo) => { setCanal(tipo); avisarContato(ld.id, tipo, reload); };
  const acao = async (acao, extra = {}) => {
    if (acao !== "reagendar" && !canal) return toast.error("Informe o CANAL UTILIZADO");
    if (acao === "concluido" && !res) return toast.error("Informe o RESULTADO DO CONTATO");
    try { const { data } = await api.post(`/crm/leads/${ld.id}/fu-padrao`, { acao, texto: txt, canal, resultado: res, ...extra }); toast.success(data.proximo ? `Próximo follow-up: ${fmtDateTime(data.proximo)}` : "Registrado"); setCanal(""); setRes(""); load(); reload?.(); } catch (e) { toast.error(errMsg(e)); }
    return undefined;
  };
  return (
    <Card className={`space-y-2 p-4 ${d.atrasado ? "border-2 border-red-500" : "border-primary/40"}`} data-testid="fu-padrao-box">
      <h4 className="font-semibold">Follow-up padrão – etapa {d.etapa_n} · {d.canal_nome} {d.atrasado && <span className="ml-1 rounded bg-red-600 px-1.5 text-[11px] text-white" data-testid="fu-padrao-atrasado">Follow-up atrasado</span>}</h4>
      <p className="text-xs text-muted-foreground">Previsto para {fmtDateTime(d.previsto)} · {d.sequencia}</p>
      <textarea className="min-h-[90px] w-full rounded-md border p-2 text-sm" value={txt} onChange={(e) => setTxt(e.target.value)} data-testid="fu-padrao-texto" />
      <div className="flex flex-wrap gap-2">
        <Button size="sm" asChild><a href={`https://wa.me/${waNum(d.telefone)}?text=${encodeURIComponent(txt)}`} target="_blank" rel="noreferrer" onClick={() => contatar("whatsapp")} data-testid="fu-padrao-whatsapp"><MessageCircle className="mr-1 h-4 w-4" />Enviar pelo WhatsApp</a></Button>
        <Button size="sm" variant="outline" asChild><a href={`tel:${d.telefone}`} onClick={() => contatar("ligacao")} data-testid="fu-padrao-ligar"><Phone className="mr-1 h-4 w-4" />Ligar</a></Button>
        <Button size="sm" variant="outline" onClick={() => navigator.clipboard.writeText(txt).then(() => toast.success("Texto copiado"))} data-testid="fu-padrao-copiar"><Copy className="mr-1 h-4 w-4" />Copiar texto</Button>
      </div>
      <CanalResultado canal={canal} setCanal={setCanal} resultado={res} setResultado={setRes} prefix="fu-padrao" />
      <div className="flex flex-wrap gap-2">
        <Button size="sm" variant="outline" onClick={() => acao("concluido")} data-testid="fu-padrao-concluido">Concluído</Button>
        <Button size="sm" variant="outline" onClick={() => acao("sem_contato")} data-testid="fu-padrao-sem-contato">Não consegui contato</Button>
      </div>
      <div className="flex items-end gap-2"><TextField className="flex-1" label="Reagendar" type="datetime-local" value={nova} onChange={setNova} testid="fu-padrao-nova-data" />
        <Button size="sm" variant="outline" disabled={!nova} onClick={() => acao("reagendar", { data: localParaIso(nova) })} data-testid="fu-padrao-reagendar">Reagendar</Button></div>
    </Card>
  );
}

/* ---------- Configurações: Follow-up padrão ---------- */
export function FollowupPadraoCfg() {
  const { can } = useAuth();
  const [d, setD] = useState(null);
  const [prods, setProds] = useState([]);
  const [cols, setCols] = useState([]);
  useEffect(() => { api.get("/config/followup-padrao").then((r) => setD(r.data)); api.get("/produtos").then((r) => setProds(r.data)); api.get("/crm/config").then((r) => setCols(r.data.colunas)); }, []);
  if (!d) return null;
  const pode = can("followup.config");
  const seqs = d.sequencias;
  const setS = (i, patch) => setD({ ...d, sequencias: seqs.map((s, j) => (j === i ? { ...s, ...patch } : s)) });
  const setE = (i, k, patch) => setS(i, { etapas: seqs[i].etapas.map((e, j) => (j === k ? { ...e, ...patch } : e)) });
  const mov = (i, k, dz) => { const es = [...seqs[i].etapas]; const t = k + dz; if (t < 0 || t >= es.length) return; [es[k], es[t]] = [es[t], es[k]]; setS(i, { etapas: es }); };
  const salvar = async () => { try { await api.put("/config/followup-padrao", { sequencias: seqs }); toast.success("Follow-up padrão salvo"); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <div className="space-y-4" data-testid="fu-padrao-cfg">
      <p className="text-sm text-muted-foreground">Prazos contados a partir do dia em que o lead entra em follow-up. Campos automáticos: {d.campos.join(", ")}. Sem sequência específica do produto/etapa, vale a sequência geral.</p>
      {seqs.map((s, i) => (
        <Card key={s.id || i} className="space-y-2" data-testid={`fu-seq-${i}`}>
          <div className="flex flex-wrap items-end gap-2">
            <TextField className="w-56" label="Nome" value={s.nome} onChange={(v) => setS(i, { nome: v })} testid={`fu-seq-${i}-nome`} />
            <NativeSelect className="w-56" label="Produto" value={s.produto_id || ""} onChange={(v) => setS(i, { produto_id: v || null })} options={prods.map((p) => ({ value: p.id, label: p.nome }))} placeholder="Todos (geral)" testid={`fu-seq-${i}-produto`} />
            <NativeSelect className="w-48" label="Etapa do kanban" value={s.etapa || ""} onChange={(v) => setS(i, { etapa: v || null })} options={cols.map((c) => ({ value: c.id, label: c.nome }))} placeholder="Todas" testid={`fu-seq-${i}-etapa`} />
            <label className="flex items-center gap-1 pb-2 text-sm"><Checkbox checked={s.ativo} onCheckedChange={(v) => setS(i, { ativo: !!v })} data-testid={`fu-seq-${i}-ativo`} />Ativa</label>
            {(s.produto_id || s.etapa) && pode && <Button size="sm" variant="ghost" onClick={() => setD({ ...d, sequencias: seqs.filter((_, j) => j !== i) })} data-testid={`fu-seq-${i}-excluir`}><Trash2 className="h-4 w-4" /></Button>}
          </div>
          {s.etapas.map((e, k) => (
            <div key={e.id || k} className="grid gap-2 rounded-lg border p-2 md:grid-cols-[3rem_5rem_6rem_8rem_1fr_auto]" data-testid={`fu-seq-${i}-etapa-${k}`}>
              <span className="pt-2 text-sm font-bold">{k + 1})</span>
              <Input type="number" min="0" value={e.dias} onChange={(x) => setE(i, k, { dias: x.target.value })} data-testid={`fu-e-${i}-${k}-dias`} title="Prazo (dias)" />
              <Input type="time" value={e.hora} onChange={(x) => setE(i, k, { hora: x.target.value })} data-testid={`fu-e-${i}-${k}-hora`} />
              <select className="rounded-md border px-2 text-sm" value={e.canal} onChange={(x) => setE(i, k, { canal: x.target.value })} data-testid={`fu-e-${i}-${k}-canal`}>{Object.entries(d.canais).map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
              <textarea className="min-h-[60px] rounded-md border p-2 text-sm" value={e.texto} onChange={(x) => setE(i, k, { texto: x.target.value })} data-testid={`fu-e-${i}-${k}-texto`} />
              <div className="flex flex-col gap-1 text-xs">
                <label className="flex items-center gap-1"><Checkbox checked={e.ativo} onCheckedChange={(v) => setE(i, k, { ativo: !!v })} data-testid={`fu-e-${i}-${k}-ativo`} />Ativa</label>
                <button onClick={() => mov(i, k, -1)} data-testid={`fu-e-${i}-${k}-subir`}>↑ subir</button><button onClick={() => mov(i, k, 1)} data-testid={`fu-e-${i}-${k}-descer`}>↓ descer</button>
                <button className="text-red-700" onClick={() => setS(i, { etapas: s.etapas.filter((_, j) => j !== k) })} data-testid={`fu-e-${i}-${k}-excluir`}>excluir</button>
              </div>
            </div>
          ))}
          {pode && <Button size="sm" variant="outline" onClick={() => setS(i, { etapas: [...s.etapas, { dias: 1, hora: "09:00", canal: "whatsapp", texto: "", ativo: true }] })} data-testid={`fu-seq-${i}-add-etapa`}><Plus className="mr-1 h-4 w-4" />Incluir etapa</Button>}
        </Card>
      ))}
      {pode && <div className="flex gap-2">
        <Button variant="outline" onClick={() => setD({ ...d, sequencias: [...seqs, { nome: "Nova sequência", produto_id: prods[0]?.id || null, etapa: null, ativo: true, etapas: [{ dias: 1, hora: "09:00", canal: "whatsapp", texto: "", ativo: true }] }] })} data-testid="fu-seq-add">Nova sequência (produto/etapa)</Button>
        <Button onClick={salvar} data-testid="fu-padrao-salvar">Salvar</Button></div>}
    </div>
  );
}

/* ---------- Follow-ups: relatório e atrasados ---------- */
export function FollowupsPainel({ abrir }) {
  const [p, setP] = useState({ de: "", ate: "" });
  const [rel, setRel] = useState(null);
  const [atr, setAtr] = useState([]);
  useEffect(() => { api.get("/followups/relatorio", { params: Object.fromEntries(Object.entries(p).filter(([, v]) => v)) }).then((r) => setRel(r.data)); }, [p]);
  useEffect(() => { api.get("/followups/atrasados").then((r) => setAtr(r.data)); }, []);
  const K = [["previstos", "Previstos"], ["realizados", "Realizados"], ["atrasados", "Atrasados"], ["reagendados", "Reagendados"], ["sem_contato", "Sem contato"], ["realizados_padrao", "Do padrão"], ["realizados_corretor", "Do corretor"]];
  return (
    <div className="space-y-4" data-testid="followups-painel">
      <Card className="overflow-x-auto">
        <div className="mb-3 flex flex-wrap items-end gap-2"><h3 className="mr-4 font-display font-semibold">Relatório de Follow-ups</h3>
          <TextField label="De" type="date" value={p.de} onChange={(v) => setP({ ...p, de: v })} testid="fu-rel-de" /><TextField label="Até" type="date" value={p.ate} onChange={(v) => setP({ ...p, ate: v })} testid="fu-rel-ate" /></div>
        <table className="w-full text-sm" data-testid="fu-relatorio"><thead className="text-left text-xs uppercase text-muted-foreground"><tr><th>Corretor</th>{K.map(([, l]) => <th key={l} className="px-2">{l}</th>)}</tr></thead>
          <tbody>{(rel?.linhas || []).map((r) => <tr key={r.corretor_id} className="border-t" data-testid={`fu-rel-${r.corretor_id}`}><td className="py-1">{r.corretor_nome}</td>{K.map(([k]) => <td key={k} className="px-2">{r[k]}</td>)}</tr>)}
            {rel && <tr className="border-t font-bold"><td className="py-1">Total</td>{K.map(([k]) => <td key={k} className="px-2" data-testid={`fu-rel-total-${k}`}>{rel.total[k]}</td>)}</tr>}</tbody></table>
      </Card>
      <Card data-testid="fu-atrasados"><h3 className="mb-2 font-display font-semibold">Follow-ups atrasados por corretor</h3>
        {!atr.length ? <Empty>Nenhum follow-up atrasado.</Empty> : atr.map((c) => (
          <div key={c.corretor_id} className="border-t py-2"><b>{c.corretor_nome} ({c.leads.length})</b>
            {c.leads.map((l) => <button key={l.id} onClick={() => abrir?.(l)} className="block text-left text-sm text-red-800" data-testid={`fu-atrasado-${l.id}`}>{l.nome} · {fmtDateTime(l.proximo_followup)} · {l.origem === "padrao" ? `padrão etapa ${l.fu_padrao?.etapa_n || ""}` : "do corretor"}</button>)}</div>))}
      </Card>
    </div>
  );
}

/* ---------- Produto: excluir / desativar ---------- */
export function ProdutoAcoes({ l, onDone }) {
  const { can } = useAuth();
  const [imp, setImp] = useState(null);
  const [dlg, setDlg] = useState("");
  const [f, setF] = useState({ motivo: "", confirmacao: "" });
  useEffect(() => { if (can("produtos.excluir")) api.get(`/loteamentos/${l.id}/impacto`).then((r) => setImp(r.data)).catch(() => {}); }, [l.id]); // eslint-disable-line
  if (!can("produtos.excluir") || !imp) return null;
  const run = async (url, msg) => { try { const r = await api.post(url, f); toast.success(msg); setDlg(""); onDone?.(r.data); } catch (e) { toast.error(errMsg(e)); } };
  const C = { subdivisoes: "Subdivisões", lotes: "Quadras/conjuntos e lotes (espelho)", tabelas: "Tabelas de preços e vigências", historico_regras: "Histórico de planos/parâmetros de cálculo", documentos_fotos: "Documentos e fotos",
    orcamentos: "Simulações e cenários", links_orcamento: "Links/PDFs de simulação", leads_so_deste_produto: "Leads só deste produto (com acompanhamentos e follow-ups)", agendamentos: "Agendamentos desses leads",
    roletas: "Roletas só deste produto (apagadas)", roletas_mantidas: "Roletas de mais produtos (mantidas, só sai este produto)", escalas: "Escalas só deste produto (apagadas, com os plantões)",
    escalas_mantidas: "Escalas de mais produtos (mantidas, saem os plantões deste produto)", locais_plantao: "Locais de plantão do produto", envios_card: "Envios do card", corretores_vinculados: "Vínculos em \"Produtos que vende\"/preferencial", leads_mantidos: "Leads mantidos (têm outro produto)" };
  return (<>
    {imp.desativado ? <Button variant="outline" className="rounded-full" onClick={() => setDlg("reativar")} data-testid="produto-reativar-btn">Reativar produto</Button>
      : <Button variant="outline" className="rounded-full" onClick={() => setDlg("desativar")} data-testid="produto-desativar-btn">Desativar produto</Button>}
    <span title={imp.bloqueio || ""}><Button variant="outline" className="rounded-full border-red-400 text-red-700" disabled={!imp.pode_excluir} onClick={() => setDlg("excluir")} data-testid="produto-excluir-btn">Excluir produto</Button></span>
    {imp.bloqueio && <p className="w-full text-xs font-semibold text-red-700" data-testid="produto-excluir-bloqueio">{imp.bloqueio}</p>}
    <Dialog open={!!dlg} onOpenChange={() => setDlg("")}><DialogContent data-testid="produto-dialog">
      <DialogHeader><DialogTitle>{dlg === "excluir" ? `Excluir o produto ${imp.nome}?` : dlg === "desativar" ? `Desativar ${imp.nome}` : `Reativar ${imp.nome}`}</DialogTitle></DialogHeader>
      {dlg === "excluir" && <div className="rounded-lg border-2 border-red-500 bg-red-50 p-3 text-sm text-red-900" data-testid="produto-impacto">
        <p className="mb-1 font-bold">Será apagado definitivamente:</p>{Object.entries(imp.contagem).map(([k, v]) => <p key={k} data-testid={`impacto-${k}`}>{C[k] || k}: <b>{v}</b></p>)}</div>}
      {dlg === "desativar" && <p className="text-sm">O produto sai das telas de venda (simulação, espelho, roleta, escalas, produtos que vende). Vendas, propostas, boletos, comissões e histórico continuam funcionando.</p>}
      <TextField label={dlg === "excluir" ? "Motivo (obrigatório)" : "Motivo"} value={f.motivo} onChange={(v) => setF({ ...f, motivo: v })} testid="produto-motivo" />
      {dlg === "excluir" && <TextField label="Digite EXCLUIR para confirmar" value={f.confirmacao} onChange={(v) => setF({ ...f, confirmacao: v })} testid="produto-confirmacao" />}
      <DialogFooter><Button variant={dlg === "excluir" ? "destructive" : "default"} disabled={dlg === "excluir" && (!f.motivo.trim() || f.confirmacao !== "EXCLUIR")}
        onClick={() => run(`/loteamentos/${l.id}/${dlg}`, dlg === "excluir" ? "Produto excluído" : dlg === "desativar" ? "Produto desativado" : "Produto reativado")} data-testid="produto-confirmar">Confirmar</Button></DialogFooter>
    </DialogContent></Dialog>
  </>);
}

export function LeadsMantidos({ eid, onClose }) {
  const [d, setD] = useState(null);
  const [sel, setSel] = useState([]);
  const load = () => api.get(`/produtos-excluidos/${eid}/leads`).then((r) => { setD(r.data); setSel([]); }).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { load(); }, [eid]); // eslint-disable-line
  return (
    <Dialog open onOpenChange={onClose}><DialogContent className="max-w-2xl" data-testid="leads-mantidos">
      <DialogHeader><DialogTitle>Produto {d?.produto} excluído – leads mantidos</DialogTitle></DialogHeader>
      {d && !d.leads.length && <Empty>Nenhum lead pendente.</Empty>}
      {d?.leads.map((l) => <label key={l.id} className="flex items-center gap-2 border-b py-1 text-sm" data-testid={`mantido-${l.id}`}><Checkbox checked={sel.includes(l.id)} onCheckedChange={() => setSel(sel.includes(l.id) ? sel.filter((x) => x !== l.id) : [...sel, l.id])} />
        <span className="flex-1"><b>{l.nome}</b> · {l.produto?.nome} · {l.corretor_nome || "Sem corretor"}{l.corretor_nao_vende && <span className="ml-1 rounded bg-amber-100 px-1 text-[11px] font-semibold text-amber-900" data-testid={`mantido-nao-vende-${l.id}`}>Corretor atual não vende este produto</span>}</span></label>)}
      <DialogFooter><DistribuirBtn ids={sel} onDone={load} testid="mantidos-atribuir" /></DialogFooter>
    </DialogContent></Dialog>
  );
}
export { fmtBR, brl };
