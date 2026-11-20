import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Copy, MessageCircle, RefreshCw, UserPlus } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { Card } from "@/components/Kit";
import { Button } from "@/components/ui/button";

export function ConviteCorretores() {
  const { user } = useAuth();
  const [c, setC] = useState(null);
  useEffect(() => { api.get("/imobiliaria/convite").then((r) => setC(r.data)).catch(() => {}); }, []);
  if (!c) return null;
  const msg = `Olá! Crie a sua conta na equipe da ${c.nome} pelo Imobi360: ${c.link}`;
  const copiar = async () => { try { await navigator.clipboard.writeText(c.link); toast.success("Link copiado"); } catch { toast.error("Não foi possível copiar"); } };
  const novo = async () => {
    if (!window.confirm("Gerar um novo link? O link atual deixa de funcionar.")) return;
    try { setC((await api.post("/imobiliaria/convite/novo")).data); toast.success("Novo link gerado"); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Card className="mb-4 space-y-3" data-testid="convite-corretores">
      <div className="flex items-center gap-2"><UserPlus className="h-5 w-5 text-primary" /><h3 className="font-display font-semibold">Convite de corretores</h3></div>
      <p className="text-sm text-muted-foreground">Envie este link para novos corretores e SDRs: o cadastro entra direto na <b>{c.nome}</b> e aparece aqui para aprovação.</p>
      <div className="break-all rounded-lg bg-secondary px-3 py-2 font-mono text-xs" data-testid="convite-link">{c.link}</div>
      <div className="flex flex-wrap gap-2">
        <Button variant="outline" onClick={copiar} data-testid="convite-copiar"><Copy className="mr-2 h-4 w-4" />Copiar link</Button>
        <Button variant="outline" asChild data-testid="convite-whatsapp"><a href={`https://wa.me/?text=${encodeURIComponent(msg)}`} target="_blank" rel="noreferrer"><MessageCircle className="mr-2 h-4 w-4" />Enviar pelo WhatsApp</a></Button>
        {user.permissions?.includes("usuarios.gerenciar") && <Button variant="ghost" onClick={novo} data-testid="convite-novo"><RefreshCw className="mr-2 h-4 w-4" />Gerar novo link</Button>}
      </div>
    </Card>
  );
}
