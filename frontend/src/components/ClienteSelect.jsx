import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Plus, Search, X } from "lucide-react";
import { api } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { Field } from "@/components/Kit";
import { Button } from "@/components/ui/button";

const norm = (s) => (s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
const dig = (s) => (s || "").replace(/\D/g, "");
export const MAX_SUGESTOES = 10;

export function useClientesLista(ativo = true) {
  const [lista, setLista] = useState([]);
  useEffect(() => { ativo && api.get("/people", { params: { tipo: "cliente" } }).then((r) => setLista(r.data)).catch(() => {}); }, [ativo]);
  return lista;
}

/** Opções de cliente para o BuscaCliente: busca por nome, CPF ou telefone. */
export const clienteOpts = (clientes, { etiqueta, valor = (c) => c.id } = {}) =>
  (clientes || []).map((c) => ({ value: valor(c), label: c.rotulo || c.nome, nome: c.nome, etiqueta, search: `${dig(c.doc_numero)} ${dig(c.whatsapp)} ${dig(c.telefone)}` }));

const digBusca = (q) => (/[a-z]/i.test(q) ? "" : dig(q));
const casa = (o, q, ids) => {
  const t = norm(q), d = digBusca(q);
  return norm(o.label).includes(t) || norm(o.nome).includes(t) || (d.length >= 3 && ((o.search || "").includes(d) || ids.has(o.value)));
};

// CPF vem mascarado na lista (LGPD): a busca por dígitos também pergunta ao servidor, que compara com o número completo.
function useIdsPorDigitos(q) {
  const [ids, setIds] = useState(new Set());
  const d = digBusca(q);
  useEffect(() => {
    if (d.length < 3) { setIds(new Set()); return undefined; }
    const t = setTimeout(() => api.get("/people", { params: { q: d } }).then((r) => setIds(new Set(r.data.map((p) => p.id)))).catch(() => {}), 250);
    return () => clearTimeout(t);
  }, [d]);
  return ids;
}

/**
 * Campo de busca de cliente: ao digitar, abre logo abaixo uma lista com até 10 clientes
 * encontrados para clicar e selecionar (setas + Enter também funcionam).
 */
export function BuscaCliente({ value, onChange, opcoes, placeholder = "Buscar por nome, CPF ou telefone", testid = "busca-cliente", disabled, vazio = "Selecione…" }) {
  const [q, setQ] = useState("");
  const [aberto, setAberto] = useState(false);
  const [ativo, setAtivo] = useState(0);
  const ref = useRef(null);
  const atual = useMemo(() => opcoes.find((o) => o.value === value), [opcoes, value]);
  const ids = useIdsPorDigitos(q);
  const achados = useMemo(() => (q ? opcoes.filter((o) => casa(o, q, ids)) : opcoes), [opcoes, q, ids]);
  const lista = achados.slice(0, MAX_SUGESTOES);
  useEffect(() => { setAtivo(0); }, [q]);
  useEffect(() => {
    if (!aberto) return undefined;
    const fora = (e) => { if (ref.current && !ref.current.contains(e.target)) { setAberto(false); setQ(""); } };
    document.addEventListener("mousedown", fora);
    return () => document.removeEventListener("mousedown", fora);
  }, [aberto]);
  // no celular, dentro de uma janela que rola, sobe o campo para a lista aparecer inteira
  useEffect(() => {
    if (aberto && ref.current?.closest("[data-janela]") && window.matchMedia("(max-width: 639px)").matches) ref.current.scrollIntoView({ block: "start" });
  }, [aberto]);
  const escolher = (o) => { onChange(o.value); setQ(""); setAberto(false); };
  const tecla = (e) => {
    if (e.key === "ArrowDown") { e.preventDefault(); setAberto(true); setAtivo((i) => Math.min(i + 1, lista.length - 1)); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setAtivo((i) => Math.max(i - 1, 0)); }
    else if (e.key === "Enter" && aberto && lista[ativo]) { e.preventDefault(); escolher(lista[ativo]); }
    else if (e.key === "Escape") { setAberto(false); setQ(""); }
  };
  const texto = aberto ? q : (atual ? `${atual.etiqueta ? `[${atual.etiqueta}] ` : ""}${atual.label}` : "");
  return (
    <div ref={ref} className="relative" data-testid={testid}>
      <Search className="pointer-events-none absolute left-2 top-2.5 h-4 w-4 text-muted-foreground" />
      <input className="h-9 w-full rounded-md border border-input bg-transparent pl-8 pr-8 text-sm shadow-sm focus:outline-none focus:ring-1 focus:ring-ring disabled:opacity-50"
        placeholder={atual ? placeholder : (vazio && vazio !== "Selecione…" ? `${vazio} · ${placeholder}` : placeholder)} value={texto} disabled={disabled} autoComplete="off"
        role="combobox" aria-expanded={aberto} aria-autocomplete="list"
        onFocus={() => setAberto(true)} onChange={(e) => { setQ(e.target.value); setAberto(true); }} onKeyDown={tecla} data-testid={`${testid}-busca`} />
      {value && !disabled && (
        <button type="button" className="absolute right-2 top-2.5 text-muted-foreground hover:text-foreground" title="Limpar" onClick={() => { onChange(""); setQ(""); }} data-testid={`${testid}-limpar`}><X className="h-4 w-4" /></button>
      )}
      {aberto && (
        <div role="listbox" className="absolute left-0 right-0 top-full z-50 mt-1 overflow-hidden rounded-md border bg-popover text-popover-foreground shadow-lg" data-testid={`${testid}-lista`}>
          {lista.length === 0 && <p className="px-3 py-2 text-sm text-muted-foreground">Nenhum cliente encontrado</p>}
          {lista.map((o, i) => (
            <button type="button" role="option" aria-selected={o.value === value} key={o.value}
              onMouseDown={(e) => e.preventDefault()} onMouseEnter={() => setAtivo(i)} onClick={() => escolher(o)}
              className={`flex w-full items-center gap-2 truncate px-3 py-1.5 text-left text-sm ${i === ativo ? "bg-accent" : ""} ${o.value === value ? "font-semibold" : ""}`}
              data-testid={`${testid}-opt-${i}`}>
              {o.etiqueta && <span className={`shrink-0 rounded px-1.5 text-[10px] font-semibold ${o.etiqueta === "Lead" ? "bg-amber-100 text-amber-900" : "bg-emerald-100 text-emerald-900"}`}>{o.etiqueta}</span>}
              <span className="truncate">{o.label}</span>
            </button>
          ))}
          {achados.length > lista.length && <p className="border-t px-3 py-1 text-[11px] text-muted-foreground" data-testid={`${testid}-mais`}>Mostrando {lista.length} de {achados.length}. Digite mais do nome para refinar.</p>}
        </div>
      )}
    </div>
  );
}

export function ClienteSelect({ value, onChange, clientes, leads, label = "Cliente", testid = "cliente-select", placeholder = "Selecione…", className = "", novo = true }) {
  const { can } = useAuth();
  const nav = useNavigate();
  const opcoes = useMemo(() => (leads
    ? [...clienteOpts(clientes, { etiqueta: "Cliente" }), ...clienteOpts((leads || []).map((l) => ({ ...l, whatsapp: l.telefone })), { etiqueta: "Lead", valor: (l) => `lead:${l.id}` })]
    : clienteOpts(clientes)), [clientes, leads]);
  const novoCliente = () => {
    const u = new URL(window.location.href);
    u.searchParams.delete("cli");
    nav(`/clientes/novo?retorno=${encodeURIComponent(u.pathname + u.search)}`);
  };
  return (
    <Field label={label} className={className}>
      <div className="space-y-1.5">
        <div className="flex gap-1.5">
          <div className="flex-1"><BuscaCliente value={value} onChange={onChange} opcoes={opcoes} testid={testid} vazio={placeholder} /></div>
          {novo && can("pessoas.editar") && <Button type="button" size="sm" variant="outline" className="h-9" onClick={novoCliente} data-testid={`${testid}-novo`}><Plus className="mr-1 h-3.5 w-3.5" />Novo cliente</Button>}
        </div>
        {value?.startsWith("lead:") && <p className="text-[11px] text-amber-800" data-testid={`${testid}-lead-aviso`}>Lead selecionado: ao emitir a proposta ele vira cliente na hora, com os dados já cadastrados.</p>}
      </div>
    </Field>
  );
}
