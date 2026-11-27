import { TesteTag } from "@/pages/DadosTeste";
import { LimparFiltros } from "@/components/LimparFiltros";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Plus, Search } from "lucide-react";
import { api, maskDoc, maskPhone } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { PageHead, Card, Empty } from "@/components/Kit";
import { Button } from "@/components/ui/button";

export default function Pessoas({ tipo }) {
  const { can } = useAuth();
  const [items, setItems] = useState([]);
  const [q, setQ] = useState("");
  const [papel, setPapel] = useState(tipo || new URLSearchParams(window.location.search).get("papel") || "");
  const base = "/pessoas";
  useEffect(() => {
    const t = setTimeout(() => api.get("/people", { params: { tipo: papel || undefined, q: q || undefined } }).then((r) => setItems(r.data)), 250);
    return () => clearTimeout(t);
  }, [q, papel]);
  return (
    <div data-testid="pessoas-page">
      <PageHead title="Clientes e Proprietários" sub="Cadastro único de pessoas — um CPF/CNPJ nunca se repete; a mesma pessoa pode ser cliente e proprietário.">
        <div className="flex rounded-full border p-0.5 text-xs" data-testid="pessoas-filtro-papel">
          {[["", "Todos"], ["cliente", "Clientes"], ["proprietario", "Proprietários"], ["ambos", "Ambos"]].map(([k, l]) => (
            <button key={k || "todos"} onClick={() => setPapel(k)} className={`rounded-full px-3 py-1 ${papel === k ? "bg-primary text-white" : ""}`} data-testid={`pessoas-filtro-${k || "todos"}`}>{l}</button>
          ))}
        </div>
        <div className="relative">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Nome, CPF ou telefone" className="h-9 rounded-full border pl-9 pr-4 text-sm" data-testid="pessoas-search" />
        </div>
        <LimparFiltros testid="pessoas-limpar-filtros" ativo={!!(q || papel)} onClick={() => { setQ(""); setPapel(""); window.history.replaceState(null, "", "/pessoas"); }} />
        {can("pessoas.editar") && <Button asChild className="rounded-full" data-testid="pessoa-new-btn"><Link to={`${base}/novo`}><Plus className="mr-1 h-4 w-4" /> Novo cadastro</Link></Button>}
      </PageHead>
      {items.length === 0 ? <Empty>Nenhum cadastro encontrado.</Empty> : (
        <Card className="overflow-x-auto p-0">
          <table className="w-full text-sm">
            <thead className="bg-secondary/60 text-left text-xs uppercase tracking-wide text-muted-foreground">
              <tr>{["Nome", "CPF/CNPJ", "WhatsApp", "Cidade", "Tipos", "Funil", "Docs"].map((h) => <th key={h} className="px-4 py-3">{h}</th>)}</tr>
            </thead>
            <tbody>
              {items.map((p) => (
                <tr key={p.id} className="border-t hover:bg-secondary/30">
                  <td className="px-4 py-3"><Link to={`${base}/${p.id}`} className="font-medium text-primary hover:underline" data-testid={`pessoa-link-${p.id}`}>{p.nome}</Link><TesteTag r={p} /></td>
                  <td className="px-4 py-3 tabular" data-testid={`pessoa-cpf-${p.id}`}>{(p.doc_numero || "").includes("*") ? p.doc_numero : maskDoc(p.doc_numero)}</td>
                  <td className="px-4 py-3 tabular">{maskPhone(p.whatsapp)}</td>
                  <td className="px-4 py-3">{p.endereco?.cidade || "-"}</td>
                  <td className="px-4 py-3">{p.tipos.map((t) => <span key={t} className={`mr-1 rounded-full px-2 py-0.5 text-xs ${t === "cliente" ? "bg-sky-100 text-sky-800" : "bg-amber-100 text-amber-800"}`} data-testid={`pessoa-etiqueta-${t}-${p.id}`}>{t === "cliente" ? "Cliente" : "Proprietário"}</span>)}</td>
                  <td className="px-4 py-3">{p.funil || "Novo"}</td>
                  <td className="px-4 py-3 tabular">{p.documentos?.length || 0}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}
