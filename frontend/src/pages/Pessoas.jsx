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
  const base = tipo === "cliente" ? "/clientes" : "/proprietarios";
  useEffect(() => {
    const t = setTimeout(() => api.get("/people", { params: { tipo, q: q || undefined } }).then((r) => setItems(r.data)), 250);
    return () => clearTimeout(t);
  }, [q, tipo]);
  return (
    <div data-testid={`pessoas-page-${tipo}`}>
      <PageHead title={tipo === "cliente" ? "Clientes" : "Proprietários"} sub="Base única de pessoas — um CPF/CNPJ nunca se repete.">
        <div className="relative">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Nome ou CPF" className="h-9 rounded-full border pl-9 pr-4 text-sm" data-testid="pessoas-search" />
        </div>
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
                  <td className="px-4 py-3"><Link to={`${base}/${p.id}`} className="font-medium text-primary hover:underline" data-testid={`pessoa-link-${p.doc_numero}`}>{p.nome}</Link></td>
                  <td className="px-4 py-3 tabular">{maskDoc(p.doc_numero)}</td>
                  <td className="px-4 py-3 tabular">{maskPhone(p.whatsapp)}</td>
                  <td className="px-4 py-3">{p.endereco?.cidade || "-"}</td>
                  <td className="px-4 py-3">{p.tipos.map((t) => <span key={t} className="mr-1 rounded-full bg-secondary px-2 py-0.5 text-xs">{t === "cliente" ? "Cliente" : "Proprietário"}</span>)}</td>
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
