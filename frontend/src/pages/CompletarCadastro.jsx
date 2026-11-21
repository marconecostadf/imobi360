import { useEffect, useState } from "react";
import { MarcaTxt } from "@/components/Marca";
import { toast } from "sonner";
import { Hourglass } from "lucide-react";
import { api, waNum } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { Card } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import CadastroCorretor from "@/components/CadastroCorretor";

const Shell = ({ children, title, sub }) => (
  <div className="min-h-screen bg-secondary/40 px-4 py-10">
    <div className="mx-auto max-w-3xl">
      <p className="text-[11px] tracking-[0.2em] text-amber-600"><MarcaTxt luh="LUH IMÓVEIS · IMOBI360" /></p>
      <h1 className="mt-2 font-display text-3xl font-bold sm:text-4xl">{title}</h1>
      <p className="mb-6 mt-1 text-sm text-muted-foreground">{sub}</p>
      {children}
    </div>
  </div>
);

export function CompletarCadastro() {
  const { user, refresh, logout } = useAuth();
  const [op, setOp] = useState(null);
  useEffect(() => { api.get("/me/cadastro-opcoes").then((r) => setOp(r.data)).catch(() => {}); }, []);
  const ativo = !user.pending && user.cadastro_status !== "devolvido";
  return (
    <Shell title="Complete seu cadastro" sub={ativo ? "Para continuar usando o sistema, complete os dados obrigatórios do seu cadastro." : "Antes de liberar o acesso, preencha todos os seus dados. Depois, o seu gerente analisa e aprova."}>
      {user.devolvido_motivo && <Card className="mb-4 border-amber-300 bg-amber-50 text-sm" data-testid="completar-motivo"><b>Cadastro devolvido para correção:</b> {user.devolvido_motivo}</Card>}
      {op?.faltando?.length > 0 && <p className="mb-3 text-sm text-muted-foreground" data-testid="completar-faltando">Faltam: {op.faltando.join(", ")}.</p>}
      <Card data-testid="completar-cadastro-page">
        {op && <CadastroCorretor primeiroAcesso user={op.rascunho ? { ...user, ...op.rascunho, termos_aceitos_em: user.termos_aceitos_em } : user} submitLabel={ativo ? "Salvar e continuar" : "Enviar para aprovação"}
          onDraft={(d) => api.put("/me/cadastro-rascunho", d).catch(() => {})}
          onSave={async (d) => { const r = await api.post("/me/completar-cadastro", d); toast.success(r.data?.message || (ativo ? "Cadastro atualizado" : "Cadastro enviado para análise")); await refresh(); }} />}
      </Card>
      <button onClick={logout} className="mt-4 text-sm text-muted-foreground hover:underline" data-testid="completar-logout">Sair</button>
    </Shell>
  );
}

export function AceiteTermos() {
  const { user, refresh, logout } = useAuth();
  const [busy, setBusy] = useState(false);
  const novo = !!user.termos_aceitos_em;
  const aceitar = async () => {
    setBusy(true);
    try { await api.post("/termos/aceitar"); toast.success("Aceite registrado"); await refresh(); } catch (e) { toast.error("Não foi possível registrar o aceite"); } finally { setBusy(false); }
  };
  return (
    <Shell title={novo ? "Termos atualizados" : "Termos de Uso e Privacidade"} sub={`Olá, ${user.name.split(" ")[0]}! ${novo ? "Os Termos de Uso e a Política de Privacidade foram atualizados." : "Antes de continuar, leia os documentos abaixo."}`}>
      <Card className="space-y-4" data-testid="aceite-termos">
        <p className="text-sm">Para usar o sistema, leia e aceite os Termos de Uso e a Política de Privacidade (LGPD).</p>
        <div className="flex flex-wrap gap-2">
          <a href="/termos" target="_blank" rel="noreferrer" className="text-sm font-semibold text-primary underline" data-testid="aceite-link-termos">Termos de Uso</a>
          <a href="/privacidade" target="_blank" rel="noreferrer" className="text-sm font-semibold text-primary underline" data-testid="aceite-link-privacidade">Política de Privacidade</a>
        </div>
        <div className="flex gap-2">
          <Button onClick={aceitar} disabled={busy} data-testid="aceite-termos-btn">Li e aceito</Button>
          <Button variant="ghost" onClick={logout} data-testid="aceite-logout-btn">Sair</Button>
        </div>
      </Card>
    </Shell>
  );
}

export function EmAnalise() {
  const { user, refresh, logout } = useAuth();
  const [g, setG] = useState(null);
  useEffect(() => { api.get("/me/cadastro-opcoes").then((r) => setG(r.data.gerente)).catch(() => {}); }, []);
  return (
    <Shell title="Cadastro em análise" sub={`Olá, ${user.name.split(" ")[0]}! Recebemos seus dados.`}>
      <Card className="flex gap-4" data-testid="cadastro-em-analise">
        <Hourglass className="h-8 w-8 shrink-0 text-amber-500" />
        <div className="space-y-3 text-sm">
          <p>Seu cadastro está com o seu gerente (e o gerente master). Você será avisado no app, por push e por e-mail assim que ele for aprovado, devolvido ou recusado.</p>
          {g && <p data-testid="analise-gerente">Seu gerente: <b>{g.name}</b>{g.phone && <> · <a className="text-primary underline" href={`https://wa.me/${waNum(g.phone)}`} target="_blank" rel="noreferrer">WhatsApp {g.phone}</a></>}{g.email && <> · {g.email}</>}</p>}
          <div className="flex gap-2">
            <Button size="sm" variant="outline" onClick={refresh} data-testid="analise-refresh-btn">Verificar novamente</Button>
            <Button size="sm" variant="ghost" onClick={logout} data-testid="analise-logout-btn">Sair</Button>
          </div>
        </div>
      </Card>
    </Shell>
  );
}
