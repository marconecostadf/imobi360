import { useEffect, useState } from "react";
import { toast } from "sonner";
import { ChevronLeft, ChevronRight, MoreVertical, Trash2 } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";

// Ordem PESSOAL das colunas (salva no usuário); [] = ordem padrão
export function useOrdemPessoal() {
  const [ordem, setOrdem] = useState([]);
  useEffect(() => { api.get("/crm/minha-ordem").then((r) => setOrdem(r.data.ordem)).catch(() => {}); }, []);
  const salvar = async (o) => { setOrdem(o); try { await api.put("/crm/minha-ordem", { ordem: o }); } catch (e) { toast.error(errMsg(e)); } };
  return [ordem, salvar];
}

export const ordenar = (colunas, ordem) => {
  const pos = new Map(ordem.map((id, i) => [id, i]));
  return colunas.map((c, i) => [c, pos.has(c.id) ? pos.get(c.id) : ordem.length + i]).sort((a, b) => a[1] - b[1]).map((x) => x[0]);
};

export const mover = (cols, id, para) => {
  const ids = cols.map((c) => c.id).filter((x) => x !== id);
  ids.splice(Math.max(0, Math.min(para, ids.length)), 0, id);
  return ids;
};

export function ApagarColuna({ cid, onClose, onDone }) {
  const [p, setP] = useState(null);
  const [dest, setDest] = useState("");
  const [conf, setConf] = useState(null);
  useEffect(() => { api.get(`/crm/colunas/${cid}/apagar`).then((r) => setP(r.data)).catch((e) => { toast.error(errMsg(e)); onClose(); }); }, [cid]); // eslint-disable-line
  const ir = async (confirmar) => {
    try {
      const { data } = await api.post(`/crm/colunas/${cid}/apagar`, { destino: dest, confirmar });
      toast.success(`Coluna ${p.nome} apagada${data.movidos ? ` – ${data.movidos} lead(s) movidos para ${data.destino}` : ""}`);
      onDone();
    } catch (e) { const d = e.response?.data?.detail; if (d?.code === "confirmar_apagar") setConf(d.message); else toast.error(errMsg(e)); }
  };
  if (!p) return null;
  return (
    <Dialog open onOpenChange={onClose}><DialogContent className="max-w-md" data-testid="apagar-coluna-dialog">
      <DialogHeader><DialogTitle>Apagar coluna {p.nome}</DialogTitle></DialogHeader>
      {p.motivo_protegida ? <p className="text-sm text-red-700" data-testid="apagar-coluna-protegida">{p.motivo_protegida}</p> : <>
        <p className="text-sm" data-testid="apagar-coluna-qtd">{p.leads ? `Esta coluna tem ${p.leads} lead(s) (de todos os corretores). Escolha para onde eles vão:` : "Esta coluna não tem leads."}</p>
        {p.leads > 0 && <select className="h-10 w-full rounded-md border px-2 text-sm" value={dest} onChange={(e) => { setDest(e.target.value); setConf(null); }} data-testid="apagar-coluna-destino">
          <option value="">Coluna de destino…</option>{p.destinos.map((x) => <option key={x.id} value={x.id}>{x.nome}</option>)}</select>}
        {conf && <p className="rounded-lg bg-amber-50 p-2 text-sm text-amber-900" data-testid="apagar-coluna-confirmacao">{conf}</p>}
        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={onClose} data-testid="apagar-coluna-cancelar">Cancelar</Button>
          <Button variant="destructive" disabled={p.leads > 0 && !dest} onClick={() => ir(!!conf)} data-testid="apagar-coluna-ok">{conf ? "Confirmar e apagar" : "Apagar coluna"}</Button>
        </div></>}
    </DialogContent></Dialog>);
}

// Menu da coluna: mover para a esquerda/direita (ordem pessoal) e APAGAR COLUNA (Gerente Adm./Diretor/Admin)
export function MenuColuna({ col, idx, total, onMover, podeApagar, onApagar }) {
  return (
    <DropdownMenu><DropdownMenuTrigger asChild><button type="button" className="rounded p-0.5 hover:bg-secondary" data-testid={`crm-coluna-menu-${col.id}`}><MoreVertical className="h-3.5 w-3.5" /></button></DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        <DropdownMenuItem disabled={idx === 0} onClick={() => onMover(idx - 1)} data-testid={`crm-coluna-esq-${col.id}`}><ChevronLeft className="mr-1 h-4 w-4" />Mover para a esquerda</DropdownMenuItem>
        <DropdownMenuItem disabled={idx === total - 1} onClick={() => onMover(idx + 1)} data-testid={`crm-coluna-dir-${col.id}`}><ChevronRight className="mr-1 h-4 w-4" />Mover para a direita</DropdownMenuItem>
        {podeApagar && <DropdownMenuItem className="text-red-700" onClick={onApagar} data-testid={`crm-coluna-apagar-${col.id}`}><Trash2 className="mr-1 h-4 w-4" />Apagar coluna</DropdownMenuItem>}
      </DropdownMenuContent></DropdownMenu>);
}
