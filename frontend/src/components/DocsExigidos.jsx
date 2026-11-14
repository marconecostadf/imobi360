import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api, errMsg } from "@/lib/api";
import { Card, TextField } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";

export default function DocsExigidos({ lid }) {
  const [d, setD] = useState(null);
  const [novo, setNovo] = useState("");
  useEffect(() => { api.get(`/loteamentos/${lid}/documentos-exigidos`).then((r) => setD(r.data)); }, [lid]);
  if (!d) return null;
  const set = (i, k, v) => setD({ ...d, itens: d.itens.map((x, j) => (j === i ? { ...x, [k]: v, ...(k === "necessario" && !v ? { obrigatorio: false } : {}) } : x)) });
  const save = async () => { try { await api.put(`/loteamentos/${lid}/documentos-exigidos`, { itens: d.itens }); toast.success("Documentos exigidos salvos"); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card className="space-y-3" data-testid="docs-exigidos">
      <div>
        <h3 className="font-display text-lg font-semibold">Documentos exigidos</h3>
        <p className="text-xs text-muted-foreground">Necessário = entra no checklist. Obrigatório = aparece em destaque no checklist (não bloqueia salvar nem enviar a proposta). Estados civis vazios = vale para todos. Cônjuge = também exige do cônjuge/2º proponente.</p>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="text-left text-xs uppercase text-muted-foreground"><tr><th className="py-1">Documento</th><th>Necessário</th><th>Obrigatório</th><th>Cônjuge</th><th>Estados civis</th></tr></thead>
          <tbody>
            {d.itens.map((x, i) => (
              <tr key={x.id} className="border-t align-top" data-testid={`docs-exig-${x.id}`}>
                <td className="py-2 pr-2 font-medium">{x.nome}</td>
                <td className="py-2"><Checkbox checked={!!x.necessario} onCheckedChange={(v) => set(i, "necessario", !!v)} data-testid={`docs-exig-necessario-${x.id}`} /></td>
                <td className="py-2"><Checkbox checked={!!x.obrigatorio} disabled={!x.necessario} onCheckedChange={(v) => set(i, "obrigatorio", !!v)} data-testid={`docs-exig-obrigatorio-${x.id}`} /></td>
                <td className="py-2"><Checkbox checked={!!x.conjuge} onCheckedChange={(v) => set(i, "conjuge", !!v)} data-testid={`docs-exig-conjuge-${x.id}`} /></td>
                <td className="py-2">
                  <div className="flex flex-wrap gap-1">
                    {d.estados.map((e) => {
                      const on = (x.estados || []).includes(e);
                      return <button key={e} type="button" onClick={() => set(i, "estados", on ? x.estados.filter((y) => y !== e) : [...(x.estados || []), e])}
                        className={`rounded-full border px-2 py-0.5 text-[11px] ${on ? "border-primary bg-primary/10 text-primary" : ""}`} data-testid={`docs-exig-ec-${x.id}-${e}`}>{e}</button>;
                    })}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="flex items-end gap-2">
        <TextField className="flex-1" label="Novo documento" value={novo} onChange={setNovo} testid="docs-exig-novo" />
        <Button variant="outline" disabled={!novo.trim()} onClick={() => { setD({ ...d, itens: [...d.itens, { id: "", nome: novo.trim(), necessario: true, obrigatorio: false, estados: [], conjuge: false }] }); setNovo(""); }} data-testid="docs-exig-add">Adicionar</Button>
        <Button onClick={save} data-testid="docs-exig-salvar">Salvar</Button>
      </div>
    </Card>
  );
}
