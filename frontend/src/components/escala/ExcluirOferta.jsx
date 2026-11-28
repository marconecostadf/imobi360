import { useState } from "react";
import { toast } from "sonner";
import { api, errMsg } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";

const MOTIVOS = ["Plantão estratégico", "Oferta fora do prazo", "Corretor deve cumprir o plantão", "Outro"];
export const podeExcluirOferta = (user) => ["GERENTE", "GERENTE_ADM", "DIRETOR", "ADMIN"].includes(user?.role);

export function ExcluirOfertaBtn({ tid, onDone, testid, size = "sm" }) {
  const { user } = useAuth();
  const [open, setOpen] = useState(false);
  const [mot, setMot] = useState("");
  const [outro, setOutro] = useState("");
  if (!podeExcluirOferta(user)) return null;
  const motivo = mot === "Outro" ? outro.trim() : mot;
  const excluir = async () => {
    if (!motivo) return toast.error("Informe o motivo da exclusão");
    try { await api.post(`/escala/trocas/${tid}/excluir`, { motivo }); toast.success("Oferta excluída – o corretor foi avisado"); setOpen(false); onDone?.(); window.dispatchEvent(new Event("notif-changed")); }
    catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <span onClick={(e) => e.stopPropagation()}>
      <Button size={size} variant="outline" className="border-red-300 text-red-700" onClick={() => setOpen(true)} data-testid={testid || `excluir-oferta-${tid}`}>EXCLUIR OFERTA</Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent data-testid="excluir-oferta-dialog">
          <DialogHeader><DialogTitle>Excluir oferta de plantão?</DialogTitle></DialogHeader>
          <p className="text-sm text-muted-foreground">O plantão continua com o corretor que ofertou. Ele e quem pediu para assumir serão avisados.</p>
          <div className="flex flex-wrap gap-2">{MOTIVOS.map((m) => <button key={m} type="button" onClick={() => setMot(m)} className={`rounded-full border px-3 py-1 text-xs font-semibold ${mot === m ? "bg-primary text-white" : "bg-card"}`} data-testid={`excluir-oferta-motivo-${m.split(" ")[0].toLowerCase()}`}>{m}</button>)}</div>
          {mot === "Outro" && <textarea rows={2} className="w-full rounded-md border p-2 text-sm" placeholder="Motivo (obrigatório)" value={outro} onChange={(e) => setOutro(e.target.value)} data-testid="excluir-oferta-motivo-texto" />}
          <DialogFooter><Button variant="ghost" onClick={() => setOpen(false)} data-testid="excluir-oferta-voltar">Voltar</Button>
            <Button className="bg-red-600 hover:bg-red-700" disabled={!motivo} onClick={excluir} data-testid="excluir-oferta-confirmar">Confirmar exclusão</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </span>);
}
