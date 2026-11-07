import { toast } from "sonner";
import { Hourglass } from "lucide-react";
import { api } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { Card } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import CadastroCorretor from "@/components/CadastroCorretor";

const Shell = ({ children, title, sub }) => (
  <div className="min-h-screen bg-secondary/40 px-4 py-10">
    <div className="mx-auto max-w-3xl">
      <p className="text-[11px] tracking-[0.2em] text-amber-600">LUH IMÓVEIS · CENTRAL DE VENDAS</p>
      <h1 className="mt-2 font-display text-3xl font-bold sm:text-4xl">{title}</h1>
      <p className="mb-6 mt-1 text-sm text-muted-foreground">{sub}</p>
      {children}
    </div>
  </div>
);

export function CompletarCadastro() {
  const { user, refresh, logout } = useAuth();
  return (
    <Shell title="Complete seu cadastro" sub="Antes de liberar o acesso, preencha todos os seus dados. Depois, o gerente master analisa o pedido.">
      <Card data-testid="completar-cadastro-page">
        <CadastroCorretor user={user} submitLabel="Enviar para aprovação" onSave={async (d) => { await api.post("/me/completar-cadastro", d); toast.success("Cadastro enviado para análise"); await refresh(); }} />
      </Card>
      <button onClick={logout} className="mt-4 text-sm text-muted-foreground hover:underline" data-testid="completar-logout">Sair</button>
    </Shell>
  );
}

export function EmAnalise() {
  const { user, refresh, logout } = useAuth();
  return (
    <Shell title="Cadastro em análise" sub={`Olá, ${user.name.split(" ")[0]}! Recebemos seus dados.`}>
      <Card className="flex gap-4" data-testid="cadastro-em-analise">
        <Hourglass className="h-8 w-8 shrink-0 text-amber-500" />
        <div className="space-y-3 text-sm">
          <p>Seu pedido está com o gerente master. Você será avisado no app, por push e por e-mail assim que ele for aprovado ou recusado.</p>
          <div className="flex gap-2">
            <Button size="sm" variant="outline" onClick={refresh} data-testid="analise-refresh-btn">Verificar novamente</Button>
            <Button size="sm" variant="ghost" onClick={logout} data-testid="analise-logout-btn">Sair</Button>
          </div>
        </div>
      </Card>
    </Shell>
  );
}
