import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Plus, Search } from "lucide-react";
import { api } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { Field } from "@/components/Kit";
import { Button } from "@/components/ui/button";

const norm = (s) => (s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

export function useClientesLista(ativo = true) {
  const [lista, setLista] = useState([]);
  useEffect(() => { ativo && api.get("/people", { params: { tipo: "cliente" } }).then((r) => setLista(r.data)).catch(() => {}); }, [ativo]);
  return lista;
}

export function ClienteSelect({ value, onChange, clientes, leads, label = "Cliente", testid = "cliente-select", placeholder = "Selecione…", className = "", novo = true }) {
  const { can } = useAuth();
  const nav = useNavigate();
  const [q, setQ] = useState("");
  const todos = useMemo(() => (leads ? [...clientes.map((c) => ({ ...c, etiqueta: "Cliente" })), ...leads.map((l) => ({ ...l, id: `lead:${l.id}`, whatsapp: l.telefone, etiqueta: "Lead" }))] : clientes), [clientes, leads]);
  const filtrados = useMemo(() => {
    const t = norm(q), d = q.replace(/\D/g, "");
    return todos.filter((c) => !q || norm(c.nome).includes(t) || (d && ((c.doc_numero || "").includes(d) || (d.length >= 6 && (c.doc_numero || "").replace(/\D/g, "").length >= 6 && d.includes((c.doc_numero || "").replace(/\D/g, ""))) || (c.whatsapp || c.telefone || "").replace(/\D/g, "").includes(d))) || c.id === value);
  }, [q, todos, value]);
  const novoCliente = () => {
    const u = new URL(window.location.href);
    u.searchParams.delete("cli");
    nav(`/clientes/novo?retorno=${encodeURIComponent(u.pathname + u.search)}`);
  };
  return (
    <Field label={label} className={className}>
      <div className="space-y-1.5">
        <div className="flex gap-1.5">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-2 top-2.5 h-4 w-4 text-muted-foreground" />
            <input className="h-9 w-full rounded-md border border-input bg-transparent pl-8 pr-2 text-sm" placeholder="Buscar por nome, CPF ou telefone" value={q} onChange={(e) => setQ(e.target.value)} data-testid={`${testid}-busca`} />
          </div>
          {novo && can("pessoas.editar") && <Button type="button" size="sm" variant="outline" className="h-9" onClick={novoCliente} data-testid={`${testid}-novo`}><Plus className="mr-1 h-3.5 w-3.5" />Novo cliente</Button>}
        </div>
        <select data-testid={testid} value={value ?? ""} onChange={(e) => onChange(e.target.value)}
          className="flex h-9 w-full rounded-md border border-input bg-transparent px-3 text-sm shadow-sm focus:outline-none focus:ring-1 focus:ring-ring">
          <option value="">{placeholder}</option>
          {filtrados.map((c) => <option key={c.id} value={c.id}>{c.etiqueta ? `[${c.etiqueta}] ` : ""}{c.rotulo || c.nome}</option>)}
        </select>
        {value?.startsWith("lead:") && <p className="text-[11px] text-amber-800" data-testid={`${testid}-lead-aviso`}>Lead selecionado: ao emitir a proposta ele vira cliente na hora, com os dados já cadastrados.</p>}
        {q && <p className="text-[11px] text-muted-foreground" data-testid={`${testid}-contagem`}>{filtrados.length} {leads ? "lead(s)/cliente(s)" : "cliente(s)"} encontrado(s)</p>}
      </div>
    </Field>
  );
}
