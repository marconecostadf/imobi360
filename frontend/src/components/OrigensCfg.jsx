import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { GripVertical, Trash2 } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { Card } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";

// Lista de origens ativas para os campos de lead (sem digitação livre); inclui a atual se estiver inativa.
export function useOrigens(atual) {
  const [l, setL] = useState([]);
  useEffect(() => { api.get("/origens", { params: { ativas: true } }).then((r) => setL(r.data.map((o) => o.descricao))).catch(() => {}); }, []);
  return atual && !l.includes(atual) ? [...l, atual] : l;
}

export default function OrigensCfg() {
  const [l, setL] = useState([]);
  const [nova, setNova] = useState("");
  const [drag, setDrag] = useState(null);
  const load = useCallback(() => api.get("/origens").then((r) => setL(r.data)).catch((e) => toast.error(errMsg(e))), []);
  useEffect(() => { load(); }, [load]);
  const run = async (f, ok) => { try { await f(); ok && toast.success(ok); load(); } catch (e) { toast.error(errMsg(e)); } };
  const soltar = (i) => {
    if (drag == null || drag === i) return;
    const n = [...l]; const [x] = n.splice(drag, 1); n.splice(i, 0, x); setL(n); setDrag(null);
    run(() => api.put("/origens-ordem", { ids: n.map((o) => o.id) }), "Ordem salva");
  };
  return (
    <Card className="space-y-3" data-testid="origens-cfg">
      <div><h3 className="font-display text-lg font-semibold">Origens do Lead</h3>
        <p className="text-xs text-muted-foreground">Lista usada em todas as telas de lead. Inativa some para novos leads e continua nos antigos e nos relatórios. Origem já usada não pode ser excluída — só inativada. Arraste para ordenar.</p></div>
      <div className="flex gap-2">
        <Input value={nova} onChange={(e) => setNova(e.target.value)} placeholder="Nova origem (ex.: Indicação)" data-testid="origem-nova-input" />
        <Button onClick={() => run(() => api.post("/origens", { descricao: nova }), "Origem criada").then(() => setNova(""))} disabled={!nova.trim()} data-testid="origem-nova-btn">+ Nova origem</Button>
      </div>
      <div className="space-y-1">
        {l.map((o, i) => (
          <div key={o.id} draggable onDragStart={() => setDrag(i)} onDragOver={(e) => e.preventDefault()} onDrop={() => soltar(i)} className={`flex items-center gap-2 rounded-lg border p-2 ${o.ativa ? "" : "opacity-60"}`} data-testid={`origem-${o.id}`}>
            <GripVertical className="h-4 w-4 cursor-grab text-muted-foreground" />
            <Input defaultValue={o.descricao} onBlur={(e) => e.target.value.trim() !== o.descricao && run(() => api.put(`/origens/${o.id}`, { descricao: e.target.value, ativa: o.ativa }), "Origem atualizada em todos os leads")} className="h-8" data-testid={`origem-desc-${o.id}`} />
            <span className="whitespace-nowrap text-xs text-muted-foreground">{o.usos || 0} lead(s)</span>
            <label className="flex items-center gap-1 text-xs"><Switch checked={o.ativa} onCheckedChange={(v) => run(() => api.put(`/origens/${o.id}`, { descricao: o.descricao, ativa: v }), v ? "Origem ativada" : "Origem inativada")} data-testid={`origem-ativa-${o.id}`} />{o.ativa ? "Ativa" : "Inativa"}</label>
            <Button size="icon" variant="ghost" disabled={o.usos > 0} title={o.usos > 0 ? "Já usada: só pode inativar" : "Excluir"} onClick={() => run(() => api.delete(`/origens/${o.id}`), "Origem excluída")} data-testid={`origem-excluir-${o.id}`}><Trash2 className="h-4 w-4" /></Button>
          </div>
        ))}
      </div>
    </Card>
  );
}
