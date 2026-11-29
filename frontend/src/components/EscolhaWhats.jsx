import { useEffect, useState } from "react";
import { toast } from "sonner";
import { MessageCircle } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { ehAndroid } from "@/lib/whats";
import { instalado } from "@/components/InstalarApp";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";

// 1º acesso pelo app instalado (PWA) no Android: o corretor escolhe uma vez qual WhatsApp usa (substitui a identificação automática do APK)
export const precisaEscolher = (u, android = ehAndroid(), pwa = instalado()) => !!u && android && pwa && (!u.whatsapp_pref?.celular || u.whatsapp_pref.celular === "auto");

export function EscolhaWhats() {
  const { user, refresh } = useAuth();
  const [open, setOpen] = useState(false);
  const hoje = new Date().toDateString();
  useEffect(() => { setOpen(precisaEscolher(user) && localStorage.getItem("escolha_whats_depois") !== hoje); }, [user]); // eslint-disable-line
  const escolher = async (celular) => {
    try { await api.put("/me/whatsapp-pref", { celular, computador: user.whatsapp_pref?.computador || "web" }); toast.success("Preferência do WhatsApp salva (pode mudar em Meu perfil)"); setOpen(false); refresh?.(); }
    catch (e) { toast.error(errMsg(e)); }
  };
  const Op = ({ v, t, d }) => <button type="button" onClick={() => escolher(v)} className="w-full rounded-lg border p-3 text-left hover:border-primary hover:bg-primary/5" data-testid={`escolha-whats-${v}`}><p className="font-semibold">{t}</p><p className="text-xs text-muted-foreground">{d}</p></button>;
  return (
    <Dialog open={open} onOpenChange={() => {}}>
      <DialogContent className="max-w-sm [&>button]:hidden" data-testid="escolha-whats">
        <DialogHeader><DialogTitle className="flex items-center gap-2"><MessageCircle className="h-5 w-5 text-[#1fa855]" />Qual WhatsApp você usa?</DialogTitle></DialogHeader>
        <p className="text-sm text-muted-foreground">Os botões de WhatsApp do sistema vão abrir direto no aplicativo escolhido.</p>
        <div className="space-y-2">
          <Op v="business" t="WhatsApp Business" d="Ícone com a letra B" />
          <Op v="whatsapp" t="WhatsApp" d="WhatsApp comum (ícone verde)" />
          <Op v="perguntar" t="Uso os dois – perguntar a cada envio" d="O sistema pergunta qual abrir em cada mensagem" />
        </div>
        <div><Button variant="ghost" size="sm" className="w-full" onClick={() => { localStorage.setItem("escolha_whats_depois", hoje); setOpen(false); }} data-testid="escolha-whats-depois">Escolher depois</Button></div>
      </DialogContent>
    </Dialog>);
}
