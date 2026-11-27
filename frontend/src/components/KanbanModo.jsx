import { useEffect, useState } from "react";
import { LayoutGrid, List, MessageCircle } from "lucide-react";
import { api } from "@/lib/api";
import { abrirWhats } from "@/lib/whats";

// Linha de STATUS do card reduzido (só quando houver)
export const statusCard = (ld) => [ld.status === "agendado" && "Agendado", /proposta/.test(ld.status || "") && "Proposta emitida", ld.orc_n > 0 && "Orçamento feito",
  ld.followup_cor === "vermelho" && "Follow-up vencido"].filter(Boolean).join(" · ");

export const whatsDoLead = (ld, e) => { e.stopPropagation(); const d = String(ld.telefone || "").replace(/\D/g, ""); if (d) abrirWhats(`https://wa.me/${d}`); };

export function WhatsBtn({ ld }) {
  return <button type="button" onClick={(e) => whatsDoLead(ld, e)} className="rounded-full p-0.5 text-emerald-700 hover:bg-emerald-50" aria-label="WhatsApp" data-testid={`crm-card-whats-${ld.id}`}><MessageCircle className="h-3.5 w-3.5" /></button>;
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

// Filtro por PRODUTO na linha do termômetro: [] = Todos
export function useFiltroProduto(user) {
  const k = `kanban_produtos_${user.id}`;
  const [sel, setSel] = useState(() => { try { return JSON.parse(localStorage.getItem(k) || "[]"); } catch { return []; } });
  const [prods, setProds] = useState([]);
  useEffect(() => { api.get("/produtos").then((r) => setProds(r.data)).catch(() => {}); }, []);
  const salvar = (v) => { setSel(v); localStorage.setItem(k, JSON.stringify(v)); };
  const focado = user.role === "CORRETOR" && user.produto?.modo === "focado" ? new Set(user.produto.itens || []) : null;
  return { sel, salvar, prods, focado };
}

export function FiltroProduto({ f, leads, user }) {
  const cont = {};
  leads.forEach((l) => { const id = l.produto?.id; if (id) cont[id] = (cont[id] || 0) + 1; });
  const { focado } = f;
  const lista = f.prods.filter((p) => !focado || focado.has(p.id) || cont[p.id]);
  const ativos = new Set(lista.map((p) => p.id));
  const sel = f.sel.filter((x) => ativos.has(x));
  const todos = !sel.length;
  const clicar = (id) => {
    const nv = todos ? [id] : sel.includes(id) ? sel.filter((x) => x !== id) : [...sel, id];
    f.salvar(nv.length === lista.length ? [] : nv);
  };
  const cls = (on) => `shrink-0 rounded-full border px-3 py-1 text-xs font-semibold ${on ? "border-primary bg-primary text-primary-foreground" : "bg-card"}`;
  return (
    <div className="flex min-w-0 flex-1 items-center gap-1 overflow-x-auto pb-1" data-testid="crm-filtro-produto">
      <button type="button" className={cls(todos)} onClick={() => f.salvar([])} data-testid="crm-produto-todos">TODOS ({leads.length})</button>
      {lista.map((p) => <button key={p.id} type="button" className={cls(todos || sel.includes(p.id))} onClick={() => clicar(p.id)} data-testid={`crm-produto-${p.id}`} aria-pressed={!todos && sel.includes(p.id)}>{p.nome} ({cont[p.id] || 0})</button>)}
    </div>);
}

// mesma lista visível da linha de botões (produto ativo; corretor "focado": os que vende ou que têm lead)
export const passaProduto = (f, l) => { const ef = f.sel.filter((x) => f.prods.some((p) => p.id === x) && (!f.focado || f.focado.has(x) || x === l.produto?.id)); return !ef.length || ef.includes(l.produto?.id); };
