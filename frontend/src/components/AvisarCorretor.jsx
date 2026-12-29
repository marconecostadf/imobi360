import { useState } from "react";
import { BellRing } from "lucide-react";
import { toast } from "sonner";
import { api, errMsg, fmtDateTime } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { NotaField } from "@/components/NotaField";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";

/** Avisa o corretor dono do lead que o cliente entrou em contato novamente (o lead sobe para o topo da coluna do kanban). */
export function AvisarCorretorBtn({ ld, onDone, testid = "lead-avisar-corretor" }) {
  const { user, can } = useAuth();
  const [open, setOpen] = useState(false);
  const [recado, setRecado] = useState("");
  const [busy, setBusy] = useState(false);
  if (!(can("leads.gerenciar") || can("leads.distribuir")) || !ld.corretor_id || ld.corretor_id === user?.id || ld.status === "perdido" || ld.encerrado || ld.descarte_pendente) return null;
  const enviar = async () => {
    setBusy(true);
    try {
      const { data } = await api.post(`/leads/${ld.id}/novo-contato`, { recado });
      toast.success(`Aviso enviado para ${data.corretor_nome || "o corretor"}. O lead está no topo da coluna "${data.coluna}".`);
      setOpen(false); setRecado(""); onDone?.();
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <>
      <Button size="sm" variant="outline" className="whitespace-nowrap border-amber-500" title="Avisar o corretor que o cliente entrou em contato novamente" onClick={() => setOpen(true)} data-testid={testid}><BellRing className="mr-1 h-4 w-4 text-amber-600" />Avisar corretor</Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent data-testid="avisar-corretor-dialog">
          <DialogHeader><DialogTitle>Cliente entrou em contato novamente</DialogTitle></DialogHeader>
          <p className="text-sm">Avisar <b>{ld.corretor_nome}</b> que <b>{ld.nome}</b> entrou em contato novamente? O lead sobe para o topo da coluna em que está no kanban.</p>
          {ld.reentrada?.contato && <p className="text-xs text-amber-800" data-testid="avisar-corretor-ultimo">Já avisado em {fmtDateTime(ld.reentrada.em)}, ainda sem retorno do corretor.</p>}
          <NotaField label="Recado para o corretor (opcional)" placeholder="Ex.: pediu para ligar depois das 18h" value={recado} onChange={setRecado} testid="avisar-corretor-recado" />
          <DialogFooter><Button onClick={enviar} disabled={busy} data-testid="avisar-corretor-enviar">Avisar corretor</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}
