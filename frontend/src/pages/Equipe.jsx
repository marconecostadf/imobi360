import { useEffect, useState } from "react";
import { toast } from "sonner";
import { KeyRound, MessageCircle, Copy } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { PageHead } from "@/components/Kit";
import { useAuth } from "@/context/Auth";
import { api, errMsg, digits, maskPhone } from "@/lib/api";

export default function Equipe() {
  const { user, meta } = useAuth();
  const [users, setUsers] = useState([]);
  const [res, setRes] = useState(null);
  useEffect(() => { api.get("/users").then((r) => setUsers(r.data.filter((u) => u.id !== user.id && u.role !== "ADMIN"))); }, [user.id]);
  const reset = async (u) => {
    if (!window.confirm(`Gerar senha provisória para ${u.name}? A senha atual deixará de funcionar.`)) return;
    try { const { data } = await api.post(`/users/${u.id}/reset-senha`); setRes(data); } catch (e) { toast.error(errMsg(e)); }
  };
  const msg = res && `Olá, ${res.name.split(" ")[0]}! Sua senha da Central de Vendas LUH IMÓVEIS foi redefinida.\nLogin: ${res.email}\nSenha provisória: ${res.temp_password}\nAo entrar, crie sua nova senha. Acesse: ${window.location.origin}/login`;
  return (
    <div data-testid="equipe-page">
      <PageHead title="Minha equipe" sub="Gere uma senha provisória e envie pelo WhatsApp do corretor." />
      <Card className="divide-y p-0">
        {users.map((u) => (
          <div key={u.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3" data-testid={`equipe-row-${u.email}`}>
            <div><p className="font-medium">{u.name}</p><p className="text-xs text-muted-foreground">{meta?.role_label?.[u.role]} · {u.email} · {maskPhone(u.phone)}</p></div>
            <Button size="sm" variant="outline" onClick={() => reset(u)} disabled={!u.active} data-testid={`equipe-reset-${u.email}`}><KeyRound className="mr-1 h-4 w-4" />Resetar senha</Button>
          </div>
        ))}
        {!users.length && <p className="p-6 text-sm text-muted-foreground">Nenhum usuário na sua equipe.</p>}
      </Card>
      <Dialog open={!!res} onOpenChange={() => setRes(null)}>
        <DialogContent data-testid="equipe-reset-dialog">
          <DialogHeader><DialogTitle>Senha provisória de {res?.name}</DialogTitle></DialogHeader>
          <div className="flex items-center justify-between rounded-lg bg-secondary p-4">
            <p className="font-mono text-xl font-bold" data-testid="equipe-temp-password">{res?.temp_password}</p>
            <Button size="sm" variant="ghost" onClick={() => { navigator.clipboard.writeText(res.temp_password); toast.success("Copiada"); }} data-testid="equipe-copy-btn"><Copy className="h-4 w-4" /></Button>
          </div>
          <Button className="bg-[#1fa855] hover:bg-[#168a45]" onClick={() => window.open(`https://wa.me/${res?.phone ? "55" + digits(res.phone) : ""}?text=${encodeURIComponent(msg)}`, "_blank")} data-testid="equipe-whatsapp-btn"><MessageCircle className="mr-1 h-4 w-4" />Enviar pelo WhatsApp</Button>
          <p className="text-xs text-muted-foreground">No primeiro login com esta senha, a troca é obrigatória.</p>
        </DialogContent>
      </Dialog>
    </div>
  );
}
