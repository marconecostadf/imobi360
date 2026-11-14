import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api, errMsg } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { PageHead, Card, TextField, Empty } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { FILTROS } from "@/pages/Extracao";

const fmt = (s) => (s ? new Date(s).toLocaleString("pt-BR") : "");

function ConfigExtracao() {
  const [c, setC] = useState(null);
  useEffect(() => { api.get("/config/extracao").then((r) => setC(r.data)); }, []);
  if (!c) return null;
  const salvar = () => api.put("/config/extracao", { limite_alerta: Number(c.limite_alerta), corretor_pode_extrair: !!c.corretor_pode_extrair })
    .then(() => toast.success("Configuração salva")).catch((e) => toast.error(errMsg(e)));
  return (
    <Card className="mb-4" data-testid="ext-config">
      <p className="mb-3 text-sm font-semibold">Configurações da extração</p>
      <div className="flex flex-wrap items-end gap-4">
        <TextField label="Alertar o administrador acima de (registros)" type="number" value={String(c.limite_alerta ?? "")} onChange={(v) => setC({ ...c, limite_alerta: v })} testid="ext-config-limite" />
        <label className="flex items-center gap-2 text-sm"><Switch checked={!!c.corretor_pode_extrair} onCheckedChange={(v) => setC({ ...c, corretor_pode_extrair: v })} data-testid="ext-config-corretor" />Corretor pode extrair a própria base</label>
        <Button onClick={salvar} data-testid="ext-config-salvar">Salvar</Button>
      </div>
    </Card>
  );
}

export default function ExtracaoHistorico() {
  const { user } = useAuth();
  const [h, setH] = useState(null);
  const [nomes, setNomes] = useState({});
  useEffect(() => {
    api.get("/extracao-historico").then((r) => setH(r.data));
    Promise.all([api.get("/loteamentos").catch(() => ({ data: [] })), api.get("/users/options").catch(() => ({ data: [] }))])
      .then(([l, u]) => setNomes(Object.fromEntries([...l.data.map((x) => [x.id, x.nome]), ...u.data.map((x) => [x.id, x.name])])));
  }, []);
  const filtroTxt = (base, filtros) => Object.entries(filtros || {}).map(([k, v]) => {
    const def = (FILTROS[base] || []).find((x) => x[0] === k) || [k, k];
    const val = def[2] === "date" ? String(v).split("-").reverse().join("/") : Array.isArray(def[2]) ? (def[2].find((o) => o[0] === v) || [v, v])[1] : nomes[v] || v;
    return `${def[1]}: ${val}`;
  }).join(" · ") || "—";
  return (
    <div data-testid="extracao-historico-page">
      <PageHead title="Histórico de extrações" sub={user.role === "ADMIN" ? "Todas as extrações feitas no sistema." : "As extrações que você fez."} />
      {user.permissions.includes("config.gerenciar") && <ConfigExtracao />}
      {h && (h.length === 0 ? <Empty>Nenhuma extração registrada.</Empty> : (
        <Card className="overflow-x-auto p-0">
          <table className="w-full text-sm" data-testid="ext-historico-tabela">
            <thead className="bg-secondary/60"><tr>{["Data", "Usuário", "Base", "Formato", "Registros", "Mascarado", "Filtros"].map((t) => <th key={t} className="px-3 py-2 text-left">{t}</th>)}</tr></thead>
            <tbody>{h.map((x) => (
              <tr key={x.id} className="border-t" data-testid={`ext-hist-${x.id}`}>
                <td className="px-3 py-2">{fmt(x.em)}</td><td className="px-3 py-2">{x.usuario}</td><td className="px-3 py-2">{x.base === "clientes" ? "Clientes" : "Leads"}</td>
                <td className="px-3 py-2">{x.formato === "xlsx" ? "Excel" : x.formato?.toUpperCase()}</td><td className="px-3 py-2">{x.qtd}</td><td className="px-3 py-2">{x.mascarado ? "Sim" : "Não"}</td>
                <td className="px-3 py-2 text-xs text-muted-foreground">{filtroTxt(x.base, x.filtros)}</td>
              </tr>
            ))}</tbody>
          </table>
        </Card>
      ))}
    </div>
  );
}
