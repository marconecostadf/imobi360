import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";

// Pergunta antes de qualquer e-mail sair para o cliente (pedido do Marcone): enviar agora, seguir sem enviar ou voltar.
export function emailsCliente(cli) {
  return [cli?.email, cli?.conjuge?.email].filter(Boolean).join(" e ");
}

export default function ConfirmarEmailCliente({ open, onClose, onEscolha, titulo, emails, acaoSim = "Sim, enviar e-mail", acaoNao = "Não enviar agora", testid = "confirma-email" }) {
  return (
    <Dialog open={open} onOpenChange={(v) => !v && onClose()}>
      <DialogContent data-testid={testid}>
        <DialogHeader><DialogTitle>{titulo || "Enviar e-mail ao cliente?"}</DialogTitle></DialogHeader>
        <p className="text-sm text-muted-foreground">
          {emails ? <>O e-mail vai para <b>{emails}</b>.</> : "O e-mail vai para o endereço cadastrado do cliente."} Corretor e gerente recebem a cópia de qualquer forma.
          {" "}Se não enviar agora, você manda depois pelo botão “Reenviar e-mails” da proposta.
        </p>
        <DialogFooter className="gap-2">
          <Button variant="ghost" onClick={onClose} data-testid={`${testid}-voltar`}>Voltar</Button>
          <Button variant="outline" onClick={() => onEscolha(false)} data-testid={`${testid}-nao`}>{acaoNao}</Button>
          <Button onClick={() => onEscolha(true)} data-testid={`${testid}-sim`}>{acaoSim}</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
