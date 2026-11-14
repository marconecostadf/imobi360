import { useState } from "react";
import { toast } from "sonner";
import { MessageCircle } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { Button } from "@/components/ui/button";

export function LinkCadastroBtn({ leadId, pessoaId, nome, telefone, size = "sm", variant = "outline", testid = "enviar-link-cadastro-btn", onDone }) {
  const [busy, setBusy] = useState(false);
  const go = async () => {
    setBusy(true);
    try {
      const { data } = await api.post("/autocadastros", { lead_id: leadId || null, pessoa_id: pessoaId || null, nome: nome || "", telefone: telefone || "" });
      window.open(data.whatsapp_url, "_blank");
      toast.success("Link de cadastro gerado — conversa do WhatsApp aberta");
      onDone?.();
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return <Button size={size} variant={variant} disabled={busy} onClick={go} data-testid={testid}><MessageCircle className="mr-1 h-4 w-4" />Enviar link de cadastro pelo WhatsApp</Button>;
}
