import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { CheckCircle2, Send, Upload } from "lucide-react";
import { api, errMsg, fmtDateTime } from "@/lib/api";
import { Card } from "@/components/Kit";
import { Button } from "@/components/ui/button";

/** Push do celular direto pelo Firebase: upload do service-account.json (só ADMINISTRADOR) + teste. */
export function FirebaseCard() {
  const [d, setD] = useState(null);
  const [busy, setBusy] = useState(false);
  const [teste, setTeste] = useState(null);
  const inp = useRef(null);
  const load = () => api.get("/integracoes/firebase").then((r) => setD(r.data)).catch(() => {});
  useEffect(() => { load(); }, []);
  if (!d) return null;
  const enviar = async (f) => {
    if (!f) return;
    setBusy(true);
    const fd = new FormData();
    fd.append("arquivo", f);
    try { await api.post("/integracoes/firebase", fd, { headers: { "Content-Type": "multipart/form-data" } }); toast.success("Arquivo do Firebase salvo e validado"); load(); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); if (inp.current) inp.current.value = ""; }
  };
  const testar = async () => {
    setBusy(true);
    try { const { data } = await api.post("/integracoes/firebase/testar"); setTeste(data); load(); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <Card className="mt-4 space-y-3 text-sm" data-testid="integ-firebase">
      <h3 className="font-display font-semibold">Push no celular (Firebase)</h3>
      <p className="text-xs text-muted-foreground">As notificações do app Android antigo (APK) são enviadas direto pelo Firebase com o arquivo <b>service-account.json</b> (Firebase › Configurações do projeto › Contas de serviço › Gerar nova chave privada). O arquivo fica guardado criptografado e nunca é exibido.</p>
      {d.configurado ? (
        <div className="space-y-1" data-testid="firebase-status">
          <p className="flex items-center gap-1"><CheckCircle2 className="h-4 w-4 text-emerald-600" />Configurado · projeto <b data-testid="firebase-projeto">{d.project_id}</b></p>
          <p className="text-xs text-muted-foreground">Conta: {d.client_email} · enviado em {fmtDateTime(d.enviado_em)} por {d.enviado_por}</p>
          {!d.projeto_confere && <p className="rounded-md bg-red-50 p-2 text-xs font-semibold text-red-700" data-testid="firebase-projeto-errado">Atenção: este arquivo é do projeto "{d.project_id}", mas o app usa o projeto "{d.projeto_app}". Os envios vão falhar — envie o arquivo do projeto {d.projeto_app}.</p>}
        </div>
      ) : <p className="font-semibold text-red-600" data-testid="firebase-status">Não configurado — o push do celular não funciona até enviar o arquivo.</p>}
      <p className="text-xs text-muted-foreground">Celulares com o app registrado: <b data-testid="firebase-aparelhos">{d.aparelhos_app}</b>{d.aparelhos_sem_token ? ` · ${d.aparelhos_sem_token} registro(s) antigo(s) aguardando o app reabrir` : ""}</p>
      <input ref={inp} type="file" accept=".json,application/json" className="hidden" onChange={(e) => enviar(e.target.files?.[0])} data-testid="firebase-arquivo-input" />
      <div className="flex flex-wrap gap-2">
        <Button onClick={() => inp.current?.click()} disabled={busy} data-testid="firebase-enviar"><Upload className="mr-1 h-4 w-4" />{d.configurado ? "Substituir arquivo" : "Enviar service-account.json"}</Button>
        <Button variant="outline" onClick={testar} disabled={busy || !d.configurado} data-testid="firebase-testar"><Send className="mr-1 h-4 w-4" />Enviar push de teste para o meu celular</Button>
      </div>
      {(teste || d.ultimo_teste) && (() => { const t = teste || d.ultimo_teste; return (
        <p className={`rounded-md p-2 text-xs font-semibold ${t.ok ? "bg-emerald-50 text-emerald-800" : "bg-red-50 text-red-700"}`} data-testid="firebase-teste-resultado">{t.mensagem}{t.em ? ` (${fmtDateTime(t.em)})` : ""}</p>
      ); })()}
    </Card>
  );
}
