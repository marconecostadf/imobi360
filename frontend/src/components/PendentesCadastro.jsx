import { useState } from "react";
import { toast } from "sonner";
import { UserPlus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, NativeSelect } from "@/components/Kit";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { api, errMsg, fmtDate, maskPhone, maskCPF } from "@/lib/api";

const SUP = { CORRETOR: ["SUPERVISOR", "GERENTE"], SDR: ["CORRETOR", "SUPERVISOR", "GERENTE"], SUPERVISOR: ["GERENTE"], GERENTE: [] };

export function PendentesCadastro({ users, meta, onDone }) {
  const pend = users.filter((u) => u.pending && u.cadastro_completo !== false);
  const [sel, setSel] = useState(null);
  const [f, setF] = useState({ role: "CORRETOR", superior_id: "" });
  if (!pend.length) return null;
  const sups = users.filter((u) => u.active && (SUP[f.role] || []).includes(u.role));
  const aprovar = async () => {
    try { await api.post(`/users/${sel.id}/aprovar`, { role: f.role, superior_id: f.superior_id || null }); toast.success("Acesso aprovado"); setSel(null); onDone(); } catch (e) { toast.error(errMsg(e)); }
  };
  const recusar = async (u) => {
    if (!window.confirm(`Recusar o pedido de ${u.name}?`)) return;
    try { await api.post(`/users/${u.id}/recusar`); toast.success("Pedido recusado"); onDone(); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Card className="mb-6 border-amber-300 bg-amber-50/60 p-4" data-testid="pendentes-card">
      <p className="mb-3 flex items-center gap-2 font-semibold"><UserPlus className="h-4 w-4" />Pedidos de conta aguardando aprovação ({pend.length})</p>
      <div className="divide-y rounded-lg border bg-white">
        {pend.map((u) => (
          <div key={u.id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-sm" data-testid={`pendente-row-${u.email}`}>
            <div><p className="font-medium">{u.name}</p><p className="text-xs text-muted-foreground">{u.email} · CPF {maskCPF(u.cpf)} · {maskPhone(u.phone)} · nasc. {fmtDate(u.birth_date)}{u.creci ? ` · CRECI ${u.creci}` : ""} · pedido em {fmtDate(u.created_at)}</p>
              {u.endereco && <p className="text-xs text-muted-foreground">{u.endereco.logradouro}, {u.endereco.numero} {u.endereco.complemento} · {u.endereco.bairro} · {u.endereco.cidade}/{u.endereco.uf} · Produto: {u.produto?.modo === "focado" ? `focado (${u.produto.itens.length})` : "todos"}</p>}</div>
            <div className="flex gap-2">
              <Button size="sm" onClick={() => { setSel(u); setF({ role: "CORRETOR", superior_id: "" }); }} data-testid={`pendente-aprovar-${u.email}`}>Aprovar</Button>
              <Button size="sm" variant="ghost" className="text-red-700" onClick={() => recusar(u)} data-testid={`pendente-recusar-${u.email}`}>Recusar</Button>
            </div>
          </div>
        ))}
      </div>
      <Dialog open={!!sel} onOpenChange={() => setSel(null)}>
        <DialogContent data-testid="aprovar-dialog">
          <DialogHeader><DialogTitle>Aprovar {sel?.name}</DialogTitle></DialogHeader>
          <NativeSelect label="Perfil" value={f.role} onChange={(v) => setF({ role: v, superior_id: "" })} options={Object.keys(SUP).map((r) => ({ value: r, label: meta?.role_label?.[r] || r }))} testid="aprovar-role-select" />
          {f.role !== "GERENTE" && <NativeSelect label="Superior" value={f.superior_id} onChange={(v) => setF({ ...f, superior_id: v })} options={sups.map((u) => ({ value: u.id, label: `${u.name} (${meta?.role_label?.[u.role]})` }))} testid="aprovar-superior-select" />}
          <DialogFooter><Button onClick={aprovar} disabled={f.role !== "GERENTE" && !f.superior_id} data-testid="aprovar-confirm-btn">Aprovar acesso</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </Card>
  );
}
