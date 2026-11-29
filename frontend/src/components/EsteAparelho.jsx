import { useEffect, useState } from "react";
import { toast } from "sonner";
import { BellRing, BellOff } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { ativarPush, assinaturaAtual, estadoPush } from "@/lib/push";

// Central de notificações: situação das notificações NESTE aparelho + notificação de teste
export function EsteAparelho() {
  const [sub, setSub] = useState(undefined);
  const est = estadoPush();
  const load = () => assinaturaAtual().then(setSub).catch(() => setSub(null));
  useEffect(() => { load(); }, []);
  const ativo = est === "granted" && !!sub;
  const ativar = async () => { try { await ativarPush(); toast.success("Notificações ativadas neste aparelho"); load(); } catch (e) { toast.error(e.message || errMsg(e)); } };
  const testar = async () => {
    try { const { data } = await api.post("/push/test", { endpoint: sub?.endpoint || "" }); toast.success(data.entregues ? "Notificação de teste enviada – deve aparecer em instantes" : "Não foi entregue neste aparelho"); }
    catch (e) { toast.error(errMsg(e)); }
  };
  if (sub === undefined) return null;
  const msg = { denied: "Notificações BLOQUEADAS neste aparelho: libere nas configurações do navegador/aparelho (cadeado ao lado do endereço → Notificações → Permitir).",
    ios_nao_instalado: "No iPhone, instale o Imobi360 na tela inicial (Safari → Compartilhar → Adicionar à Tela de Início) e abra pelo ícone para receber notificações.",
    unsupported: "Este navegador não recebe notificações. Use Chrome, Edge ou Safari." }[est];
  return (
    <Card className="mb-4 flex flex-wrap items-center justify-between gap-3 p-4" data-testid="este-aparelho">
      <div className="flex items-center gap-2">
        {ativo ? <BellRing className="h-5 w-5 shrink-0 text-emerald-600" /> : <BellOff className="h-5 w-5 shrink-0 text-red-600" />}
        <div><p className={`font-semibold ${ativo ? "text-emerald-700" : "text-red-700"}`} data-testid="este-aparelho-status">{ativo ? "Notificações ativas neste aparelho" : "Notificações desativadas neste aparelho"}</p>
          <p className="text-xs text-muted-foreground">{ativo ? "Você recebe aqui os avisos de plantão, leads da roleta e demais notificações." : msg || "Ative para não perder aviso de plantão e lead da roleta."}</p></div>
      </div>
      <div className="flex gap-2">
        {!ativo && !["denied", "unsupported", "ios_nao_instalado"].includes(est) && <Button size="sm" onClick={ativar} data-testid="este-aparelho-ativar">Ativar notificações</Button>}
        <Button size="sm" variant="outline" disabled={!ativo} onClick={testar} data-testid="este-aparelho-teste">Enviar notificação de teste</Button>
      </div>
    </Card>);
}
