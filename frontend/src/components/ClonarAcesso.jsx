import { useState } from "react";
import { Copy } from "lucide-react";
import { toast } from "sonner";
import { api, errMsg } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";

// Sempre LEVANDO: a origem é o usuário/perfil onde o botão está; o destino é escolhido aqui.
export function LevarAcessoDialog({ origem, users, url, onClose, onDone }) {
  const [sel, setSel] = useState([]);
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);
  if (!origem) return null;
  const alvos = users.filter((u) => u.id !== origem.id && !["ADMIN", "GERENTE_ADM"].includes(u.role) && !u.pending && (!q || u.name.toLowerCase().includes(q.toLowerCase())));
  const go = async () => {
    if (!window.confirm(`Levar os acessos de "${origem.nome}" para ${sel.length} usuário(s)? As permissões atuais deles serão substituídas.`)) return;
    setBusy(true);
    try { const { data } = await api.post(url, { destino_ids: sel }); toast.success(`Acesso levado para ${data.alterados} usuário(s)`); onDone?.(); onClose(); } catch (e) { toast.error(errMsg(e)); }
    setBusy(false);
  };
  return (
    <Dialog open onOpenChange={onClose}>
      <DialogContent className="max-h-[85vh] overflow-y-auto" data-testid="levar-acesso-dialog">
        <DialogHeader><DialogTitle>Clonar acesso de {origem.nome} → para…</DialogTitle></DialogHeader>
        <p className="text-sm text-muted-foreground">Copia os acessos e licenças de <b>{origem.nome}</b> PARA os usuários escolhidos. Nada é trazido para {origem.nome}.</p>
        <Input placeholder="Buscar usuário" value={q} onChange={(e) => setQ(e.target.value)} data-testid="levar-acesso-busca" />
        <div className="max-h-72 space-y-1 overflow-y-auto">
          {alvos.map((u) => (
            <label key={u.id} className="flex items-center gap-2 rounded px-2 py-1 text-sm hover:bg-secondary">
              <Checkbox checked={sel.includes(u.id)} onCheckedChange={() => setSel(sel.includes(u.id) ? sel.filter((x) => x !== u.id) : [...sel, u.id])} data-testid={`levar-acesso-destino-${u.id}`} />
              {u.name} <span className="text-xs text-muted-foreground">{u.role}</span>
            </label>
          ))}
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={onClose}>Cancelar</Button>
          <Button disabled={!sel.length || busy} onClick={go} data-testid="levar-acesso-confirmar">Levar acesso ({sel.length})</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export function ClonarPerfilBtn({ origem, nome, onDone }) {
  const [open, setOpen] = useState(false);
  const [n, setN] = useState("");
  const go = async () => {
    try { await api.post("/perfis-acesso/clonar", { origem, nome: n }); toast.success(`Perfil "${n}" criado com os acessos de ${nome}`); setOpen(false); setN(""); onDone?.(); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <>
      <button type="button" title={`Clonar ${nome} para um perfil novo`} onClick={() => setOpen(true)} className="ml-1 inline-flex align-middle text-primary hover:opacity-70" data-testid={`perfil-clonar-${origem}`}><Copy className="h-3.5 w-3.5" /></button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent data-testid="perfil-clonar-dialog">
          <DialogHeader><DialogTitle>Clonar perfil {nome} → perfil novo</DialogTitle></DialogHeader>
          <p className="text-sm text-muted-foreground">Os acessos de <b>{nome}</b> serão levados para o novo perfil. {nome} não muda.</p>
          <Input placeholder="Nome do novo perfil (ex.: Corretor Júnior)" value={n} onChange={(e) => setN(e.target.value)} data-testid="perfil-clonar-nome" />
          <DialogFooter><Button disabled={n.trim().length < 3} onClick={go} data-testid="perfil-clonar-confirmar">Criar perfil</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}
