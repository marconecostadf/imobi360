import { useEffect, useState } from "react";
import { BellOff } from "lucide-react";
import { toast } from "sonner";
import { api, errMsg } from "@/lib/api";
import { ativarPush, estadoPush } from "@/lib/push";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";

const PASSOS = [
  ["Android (app)", "Configurações do celular → Apps → Central de Vendas → Notificações → Permitir."],
  ["iPhone (PWA)", "Ajustes → Notificações → Central de Vendas → Permitir Notificações (o app precisa estar instalado na Tela de Início)."],
  ["Navegador", "Clique no cadeado ao lado do endereço → Notificações → Permitir e recarregue a página."],
];

export function PlantaoNotifBanner() {
  const [st, setSt] = useState(null);
  const [passos, setPassos] = useState(false);
  const load = () => api.get("/me/plantao-notif").then((r) => {
    setSt(r.data);
    if (r.data.religado) toast.success("Suas notificações foram religadas para o plantão");
    if (r.data.em_plantao && estadoPush() === "denied") setPassos(true);
  }).catch(() => {});
  useEffect(() => { load(); }, []);
  const ativar = async () => {
    try { await ativarPush(); toast.success("Notificações ativadas"); setPassos(false); load(); } catch (e) { toast.error(errMsg(e)); setPassos(true); }
  };
  return (
    <>
      {st?.bloqueado && (
        <div className="sticky top-0 z-30 mb-4 flex flex-wrap items-center gap-3 rounded-xl bg-red-600 p-4 text-sm font-semibold text-white" data-testid="plantao-notif-faixa">
          <BellOff className="h-5 w-5 shrink-0" />
          <span className="flex-1">Você NÃO está recebendo leads porque suas notificações estão desligadas. Ative as notificações para voltar a receber.</span>
          <Button size="sm" variant="secondary" onClick={ativar} data-testid="plantao-notif-ativar">Ativar notificações</Button>
        </div>
      )}
      <Dialog open={passos} onOpenChange={setPassos}>
        <DialogContent data-testid="plantao-notif-passos">
          <DialogHeader><DialogTitle>Reative as notificações para o plantão</DialogTitle></DialogHeader>
          <p className="text-sm">Você está de plantão e na roleta, mas as notificações estão bloqueadas neste aparelho. Sem elas você não recebe leads.</p>
          {PASSOS.map(([t, d]) => <p key={t} className="text-sm"><b>{t}:</b> {d}</p>)}
          <Button onClick={ativar} data-testid="plantao-notif-passos-ativar">Ativar notificações</Button>
        </DialogContent>
      </Dialog>
    </>
  );
}
