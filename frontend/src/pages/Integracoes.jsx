import { PushPainel } from "@/components/PushPainel";
import { FirebaseCard } from "@/components/FirebaseCard";
import { useAuth } from "@/context/Auth";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Copy } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { PageHead, Card, NativeSelect } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";

export default function Integracoes() {
  const { user } = useAuth();
  const [c, setC] = useState(null);
  const [log, setLog] = useState([]);
  const [ver, setVer] = useState(false);
  const load = () => { api.get("/integracoes").then((r) => setC(r.data)); api.get("/integracoes/log").then((r) => setLog(r.data)); };
  useEffect(() => { load(); }, []);
  if (!c) return null;
  const act = async (fn, msg) => { try { const { data } = await fn(); toast.success(msg(data)); load(); } catch (e) { toast.error(errMsg(e)); } };
  const copy = (t) => { navigator.clipboard.writeText(t); toast.success("Copiado"); };
  const salvar = (extra = {}) => act(() => api.put("/integracoes", { ambiente: c.ambiente, push_ativo: c.push_ativo, ...extra }), () => "Integrações salvas");
  return (
    <div data-testid="integracoes-page">
      <PageHead title="Integrações" sub="Somente o Gerente Master (Administrador)." />
      <div className="grid gap-4 lg:grid-cols-2">
        <Card data-testid="integ-asaas">
          <h3 className="mb-3 font-display font-semibold">Asaas</h3>
          <div className="space-y-3 text-sm">
            <NativeSelect label="Ambiente" value={c.ambiente} allowEmpty={false} onChange={(v) => setC({ ...c, ambiente: v })} options={[{ value: "sandbox", label: "Sandbox (testes)" }, { value: "producao", label: "Produção" }]} testid="integ-ambiente" />
            <p>Chave de API: <b data-testid="integ-chave">{c.chave_configurada ? c.chave_mascarada : "não configurada"}</b> <span className="text-xs text-muted-foreground">(guardada como segredo do servidor)</span></p>
            <p className="break-all">URL do webhook: <b data-testid="integ-webhook-url">{c.webhook_url}</b> <button onClick={() => copy(c.webhook_url)} title="Copiar" aria-label="Copiar"><Copy className="inline h-3.5 w-3.5" /></button></p>
            <p className="break-all">Token do webhook: <b data-testid="integ-webhook-token">{ver ? c.webhook_token : "•".repeat(16)}</b> <button className="text-xs text-primary underline" onClick={() => setVer(!ver)} data-testid="integ-token-ver">{ver ? "ocultar" : "mostrar"}</button> <button onClick={() => copy(c.webhook_token)} title="Copiar" aria-label="Copiar"><Copy className="inline h-3.5 w-3.5" /></button></p>
            <p>Status: <b className={c.status === "conectado" ? "text-emerald-700" : "text-red-600"} data-testid="integ-status">{c.status}</b>{c.conta ? ` · ${c.conta}` : ""}{c.testado_em ? ` · testado ${new Date(c.testado_em).toLocaleString("pt-BR")}` : ""}</p>
            <p>Último retorno do webhook: <b data-testid="integ-ultimo-retorno">{c.ultimo_retorno ? new Date(c.ultimo_retorno).toLocaleString("pt-BR") : "nenhum"}</b></p>
            <div className="flex flex-wrap gap-2">
              <Button onClick={() => salvar()} data-testid="integ-salvar">Salvar</Button>
              <Button variant="outline" onClick={() => act(() => api.post("/integracoes/asaas/testar"), (d) => `Status: ${d.status}`)} data-testid="integ-testar">Testar conexão</Button>
              <Button variant="outline" onClick={() => act(() => api.post("/integracoes/asaas/sincronizar"), (d) => `${d.baixas} pagamento(s) baixado(s)`)} data-testid="integ-sincronizar">Sincronizar com o Asaas</Button>
              <Button variant="ghost" onClick={() => window.confirm("Gerar novo token? Atualize-o no painel do Asaas.") && salvar({ novo_token: true })} data-testid="integ-novo-token">Novo token</Button>
            </div>
          </div>
        </Card>
        <Card data-testid="integ-push">
          <h3 className="mb-3 font-display font-semibold">Notificações push</h3>
          <div className="space-y-3 text-sm">
            <label className="flex items-center gap-2"><Switch checked={c.push_ativo} onCheckedChange={(v) => setC({ ...c, push_ativo: v })} data-testid="integ-push-ativo" />Push ativo</label>
            <p className="text-xs text-muted-foreground">Desligado: as notificações continuam no sino, sem push. Status, teste e ativação da equipe estão no quadro abaixo.</p>
            <div className="flex gap-2"><Button onClick={() => salvar()} data-testid="integ-push-salvar">Salvar</Button></div>
          </div>
        </Card>
      </div>
      {user?.role === "ADMIN" && <FirebaseCard />}
      <PushPainel />
      <Card className="mt-4 overflow-x-auto p-0">
        <h3 className="p-4 font-display font-semibold">Log das integrações</h3>
        <table className="w-full text-xs" data-testid="integ-log"><thead className="bg-secondary/60 text-left"><tr>{["Data", "Tipo", "Evento", "Cobrança", "Resultado"].map((h) => <th key={h} className="px-3 py-2">{h}</th>)}</tr></thead>
          <tbody>{log.map((l) => <tr key={l.id} className="border-t"><td className="px-3 py-1">{new Date(l.em).toLocaleString("pt-BR")}</td><td className="px-3">{l.tipo}</td><td className="px-3">{l.evento}</td><td className="px-3">{l.cobranca || ""}</td><td className="px-3">{l.resultado}</td></tr>)}</tbody></table>
      </Card>
    </div>
  );
}
