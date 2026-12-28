import { useEffect, useState } from "react";
import { LayoutGrid, List, MessageCircle } from "lucide-react";
import { api } from "@/lib/api";
import { abrirWhats } from "@/lib/whats";
import { avisarContato } from "@/lib/contatoLead";

// Linha de STATUS do card reduzido (só quando houver)
export const statusCard = (ld) => [ld.status === "agendado" && "Agendado", /proposta/.test(ld.status || "") && "Proposta emitida", ld.orc_n > 0 && "Simulação feita",
  ld.followup_cor === "vermelho" && "Follow-up vencido"].filter(Boolean).join(" · ");

export const whatsDoLead = (ld, e, onDone) => { e.stopPropagation(); const d = String(ld.telefone || "").replace(/\D/g, ""); if (d) { avisarContato(ld.id, "whatsapp", onDone); abrirWhats(`https://wa.me/${d}`); } };

export function WhatsBtn({ ld, onDone }) {
  return <button type="button" onClick={(e) => whatsDoLead(ld, e, onDone)} className="rounded-full p-0.5 text-emerald-700 hover:bg-emerald-50" aria-label="WhatsApp" data-testid={`crm-card-whats-${ld.id}`}><MessageCircle className="h-3.5 w-3.5" /></button>;
}

// Botão duplo NORMAL | REDUZIDO (salvo por usuário neste dispositivo)
export function useModoCard(uid) {
  const k = `kanban_modo_${uid}`;
  const [m, setM] = useState(() => localStorage.getItem(k) || "normal");
  return [m, (v) => { setM(v); localStorage.setItem(k, v); }];
}

export function ModoCard({ modo, setModo }) {
  const b = (v, Ico, label) => (
    <button type="button" onClick={() => setModo(v)} title={label} className={`flex h-8 items-center gap-1 px-3 text-xs font-bold ${modo === v ? "bg-primary text-primary-foreground" : "bg-card"}`} data-testid={`crm-modo-${v}`} aria-pressed={modo === v}>
      <Ico className="h-4 w-4" /><span className="hidden sm:inline">{label}</span></button>);
  return <div className="flex overflow-hidden rounded-full border" data-testid="crm-modo">{b("normal", LayoutGrid, "NORMAL")}{b("reduzido", List, "REDUZIDO")}</div>;
}

// Filtro por INTERESSE na linha do termômetro (cadastro de Interesses): [] = Todos
export const interesseDe = (l, ints) => l.interesse?.id || ints.find((i) => i.produto_id && i.produto_id === l.produto?.id)?.id || ints.find((i) => i.nome === "OUTROS")?.id;

export function useFiltroProduto(user) {
  const k = `kanban_interesses_${user.id}`;
  const [sel, setSel] = useState(() => { try { return JSON.parse(localStorage.getItem(k) || "[]"); } catch { return []; } });
  const [todosInts, setInts] = useState([]);
  useEffect(() => { api.get("/interesses").then((r) => setInts(r.data)).catch(() => {}); }, []);
  const salvar = (v) => { setSel(v); localStorage.setItem(k, JSON.stringify(v)); };
  const focado = user.role === "CORRETOR" && user.produto?.modo === "focado" ? new Set(user.produto.itens || []) : null;
  return { sel, salvar, prods: todosInts.filter((i) => i.ativo), todosInts, focado };
}

export function FiltroProduto({ f, leads }) {
  const cont = {};
  leads.forEach((l) => { const id = interesseDe(l, f.todosInts); if (id) cont[id] = (cont[id] || 0) + 1; });
  const { focado } = f;
  const lista = f.prods.filter((p) => !focado || !p.produto_id || focado.has(p.produto_id) || cont[p.id]);
  const ativos = new Set(lista.map((p) => p.id));
  const sel = f.sel.filter((x) => ativos.has(x));
  const todos = !sel.length;
  const clicar = (id) => {
    const nv = todos ? [id] : sel.includes(id) ? sel.filter((x) => x !== id) : [...sel, id];
    f.salvar(nv.length === lista.length ? [] : nv);
  };
  const cls = (on) => `shrink-0 rounded-full border px-3 py-1 text-xs font-semibold ${on ? "text-white" : "bg-card"}`;
  return (
    <div className="flex min-w-0 flex-1 items-center gap-1 overflow-x-auto pb-1" data-testid="crm-filtro-produto">
      <button type="button" className={`${cls(todos)} ${todos ? "border-primary bg-primary" : ""}`} onClick={() => f.salvar([])} data-testid="crm-produto-todos">TODOS ({leads.length})</button>
      {lista.map((p) => { const on = todos || sel.includes(p.id); return <button key={p.id} type="button" className={cls(on)} style={on ? { background: p.cor, borderColor: p.cor } : { borderColor: p.cor, color: p.cor }} onClick={() => clicar(p.id)} data-testid={`crm-interesse-${p.id}`} aria-pressed={!todos && sel.includes(p.id)}>{p.nome} ({cont[p.id] || 0})</button>; })}
    </div>);
}

export const passaProduto = (f, l) => { const ef = f.sel.filter((x) => f.prods.some((p) => p.id === x)); return !ef.length || ef.includes(interesseDe(l, f.todosInts)); };

export function SeloInteresse({ ld, testid }) {
  const i = ld.interesse;
  if (!i) return null;
  const dif = ld.produto?.nome && ld.produto?.id !== i.produto_id;
  return <span className="inline-flex flex-wrap items-center gap-1"><span className="rounded-full px-1.5 text-[10px] font-bold text-white" style={{ background: i.cor || "#64748b" }} data-testid={testid}>{i.nome}</span>{dif && <span className="text-[11px] text-muted-foreground">{ld.produto.nome}</span>}</span>;
}
