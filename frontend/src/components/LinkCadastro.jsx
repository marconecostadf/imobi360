import { useState } from "react";
import { toast } from "sonner";
import { MessageCircle } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { Button } from "@/components/ui/button";

export function LinkCadastroBtn({ leadId, pessoaId, nome, telefone, tipo = "cliente", size = "sm", variant = "outline", testid = "enviar-link-cadastro-btn", onDone }) {
  const [busy, setBusy] = useState(false);
  const go = async () => {
    setBusy(true);
    try {
      const { data } = await api.post("/autocadastros", { lead_id: leadId || null, pessoa_id: pessoaId || null, nome: nome || "", telefone: telefone || "", tipo });
      window.open(data.whatsapp_url, "_blank");
      toast.success("Link de cadastro gerado — conversa do WhatsApp aberta");
      onDone?.();
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const falta = !leadId && !pessoaId && (!(nome || "").trim() || (telefone || "").replace(/\D/g, "").length < 10);
  return (
    <span className="inline-flex flex-col gap-1">
      <Button size={size} variant={variant} disabled={busy || falta} onClick={go} data-testid={testid}><MessageCircle className="mr-1 h-4 w-4" />Enviar link de cadastro pelo WhatsApp</Button>
      {falta && <span className="text-xs text-muted-foreground" data-testid={`${testid}-dica`}>Preencha o nome e o WhatsApp do cliente para habilitar o envio.</span>}
    </span>
  );
}
