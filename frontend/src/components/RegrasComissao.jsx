import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api, errMsg } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { Card, NativeSelect } from "@/components/Kit";
import { Button } from "@/components/ui/button";

const BASES = [["venda", "Valor da venda"], ["desconto", "Valor com desconto (apurado)"], ["imobiliaria", "Parte da imobiliária"], ["recebido", "Valor efetivamente recebido"]];

export default function RegrasComissao({ lid }) {
  const { can } = useAuth();
  const [d, setD] = useState(null);
  const [rg, setRg] = useState({});
  useEffect(() => { api.get(`/loteamentos/${lid}/regras-comissao`).then((r) => { setD(r.data); setRg(r.data.regras); }); }, [lid]);
  if (!d) return null;
  const edit = can("comissao.regras");
  const set = (f, k, v) => setRg({ ...rg, [f]: { tipo: "pct", base: "venda", valor: 0, ...rg[f], [k]: v } });
  const somaPct = Object.values(rg).filter((x) => x?.tipo !== "fixo" && ["venda", "desconto"].includes(x?.base)).reduce((s, x) => s + Number(x.valor || 0), 0);
  const salvar = () => api.put(`/loteamentos/${lid}/regras-comissao`, { regras: rg }).then(() => toast.success("Regras de comissão salvas")).catch((e) => toast.error(errMsg(e)));
  return (
    <Card data-testid="regras-comissao">
      <h3 className="mb-1 font-display font-semibold">Regras de comissão</h3>
      <p className="mb-3 text-xs text-muted-foreground">Níveis em branco ou não usados na estrutura não recebem (a parte volta para a imobiliária). Venda já emitida mantém a regra da época.</p>
      <table className="w-full text-sm"><tbody>{Object.entries(d.funcoes).map(([f, label]) => (
        <tr key={f} className="border-t">
          <td className="py-2 font-medium">{label}</td>
          <td><NativeSelect value={rg[f]?.tipo || "pct"} allowEmpty={false} onChange={(v) => set(f, "tipo", v)} options={[{ value: "pct", label: "Percentual" }, { value: "fixo", label: "Valor fixo" }]} testid={`rc-tipo-${f}`} disabled={!edit} /></td>
          <td><input type="number" step="0.01" min="0" disabled={!edit} value={rg[f]?.valor ?? 0} onChange={(e) => set(f, "valor", e.target.value)} className="w-24 rounded border px-2 py-1" data-testid={`rc-valor-${f}`} /></td>
          <td><NativeSelect value={rg[f]?.base || "venda"} allowEmpty={false} onChange={(v) => set(f, "base", v)} options={BASES.map(([value, l]) => ({ value, label: l }))} testid={`rc-base-${f}`} disabled={!edit} /></td>
        </tr>
      ))}</tbody></table>
      {d.intermediacao_pct ? <p className="mt-2 text-sm" data-testid="rc-imobiliaria-resta">Imobiliária (o que resta): {(d.intermediacao_pct - somaPct).toFixed(2)}% de {d.intermediacao_pct}% da intermediação</p> : null}
      {edit && <Button className="mt-3" onClick={salvar} data-testid="rc-salvar">Salvar regras de comissão</Button>}
    </Card>
  );
}
