import { useEffect, useState } from "react";
import { toast } from "sonner";
import { BellRing, Smartphone } from "lucide-react";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { ativarPush, estadoPush, sincronizarPush } from "@/lib/push";
import { celularNoNavegador } from "@/components/OfertaInstalacao";

const KEY = "luh_push_prompt_em";

export const ComoAtivar = ({ estado }) => estado === "ios_nao_instalado" ? (
  <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900" data-testid="push-orientacao-ios"><Smartphone className="mr-1 inline h-4 w-4" />Instale o app na tela inicial pelo Safari para receber notificações: toque em Compartilhar → "Adicionar à Tela de Início" e abra o app pelo ícone (iOS 16.4 ou superior).</p>
) : estado === "denied" ? (
  <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900" data-testid="push-orientacao-bloqueado">As notificações estão bloqueadas. Para ativar depois: no computador, clique no cadeado ao lado do endereço → Notificações → Permitir. No Android, Configurações → Apps → Chrome (ou o app) → Notificações → Permitir. Depois recarregue a página.</p>
) : null;

export default function NotifPrompt() {
  const [open, setOpen] = useState(false);
  const [est, setEst] = useState(estadoPush());
  useEffect(() => {
    sincronizarPush();
    const ult = Number(localStorage.getItem(KEY) || 0);
    if (celularNoNavegador()) return; // no navegador do celular, primeiro a oferta de instalação; o push é pedido ao abrir o app
    if (["default", "ios_nao_instalado"].includes(estadoPush()) && Date.now() - ult > 3 * 86400000) setOpen(true);
  }, []);
  const fechar = () => { localStorage.setItem(KEY, String(Date.now())); setOpen(false); };
  const ativar = async () => {
    try { await ativarPush(); toast.success("Notificações ativadas neste aparelho"); fechar(); } catch (e) { toast.error(e.message); setEst(estadoPush()); }
  };
  return (
    <Dialog open={open} onOpenChange={(o) => !o && fechar()}>
      <DialogContent className="max-w-md" data-testid="push-prompt">
        <DialogHeader><DialogTitle className="flex items-center gap-2"><BellRing className="h-5 w-5 text-primary" />Ative as notificações</DialogTitle></DialogHeader>
        <p className="text-sm text-muted-foreground">Receba na hora, mesmo com o app fechado: leads novos e prazo de atendimento, visitas e lembretes, plantões, aprovações de propostas e cadastros, boletos e comissões.</p>
        <ComoAtivar estado={est} />
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={fechar} data-testid="push-prompt-depois">Agora não</Button>
          {est !== "ios_nao_instalado" && est !== "denied" && <Button onClick={ativar} data-testid="push-prompt-ativar"><BellRing className="mr-1 h-4 w-4" />Ativar notificações</Button>}
        </div>
      </DialogContent>
    </Dialog>
  );
}
