import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api, errMsg } from "@/lib/api";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";

const ST = { ativo: ["Ativo", "bg-emerald-100 text-emerald-800"], bloqueado: ["Bloqueado", "bg-red-100 text-red-800"], sem_aparelho: ["Sem aparelho", "bg-slate-100 text-slate-700"] };

export function PushPainel() {
  const [s, setS] = useState(null);
  const [p, setP] = useState(null);
  const load = () => { api.get("/push/status").then((r) => setS(r.data)).catch(() => {}); api.get("/push/painel").then((r) => setP(r.data)).catch(() => {}); };
  useEffect(() => { load(); }, []);
  const pedir = async (ids) => { try { const { data } = await api.post("/push/pedir-ativacao", { user_ids: ids }); toast.success(`Pedido de ativação enviado a ${data.enviados}`); load(); } catch (e) { toast.error(errMsg(e)); } };
  const testar = async () => { try { const { data } = await api.post("/push/test", {}); toast.success(`Push de teste: ${data.entregues}/${data.aparelhos} aparelho(s)`); } catch (e) { toast.error(errMsg(e)); } };
  if (!s || !p) return null;
  return (
    <Card className="mt-4 p-4" data-testid="push-painel">
      <h3 className="mb-2 font-display font-semibold">Push: chaves, status e ativação da equipe</h3>
      <div className="mb-3 grid gap-1 text-sm sm:grid-cols-2">
        <p>Web Push (VAPID, PWA/navegador/iPhone): <b data-testid="push-status-web">{s.web_push ? "configurado" : "não configurado"}</b> · chave pública {s.vapid_publica}</p>
        <p>App Android (direto pelo Firebase): <b data-testid="push-status-app">{s.app_relay ? "configurado" : "falta enviar o service-account.json"}</b></p>
        <p>Navegadores inscritos: <b>{s.inscritos_web}</b> · aparelhos do app: <b>{s.app_relay_aparelhos + s.app_expo}</b></p>
        <p>Fila: <b>{p.fila.pendentes}</b> pendente(s) · <b>{p.fila.falhas}</b> falha(s)</p>
      </div>
      {!!s.ultimas_falhas.length && <div className="mb-3 rounded-lg bg-red-50 p-2 text-xs text-red-800" data-testid="push-falhas">{s.ultimas_falhas.map((f, i) => <p key={i}>{f.title}: {f.erro} ({f.tentativas} tentativa(s))</p>)}</div>}
      <div className="mb-3 flex flex-wrap gap-2 text-sm">
        {Object.entries(p.contagem).map(([k, n]) => <span key={k} className={`rounded-full px-3 py-1 font-semibold ${ST[k][1]}`} data-testid={`push-contagem-${k}`}>{ST[k][0]}: {n}</span>)}
        <span className="text-xs text-muted-foreground">Entregas (7 dias): {Object.entries(p.entregas_7d).map(([k, n]) => `${k.replaceAll("_", " ")} ${n}`).join(" · ") || "—"}</span>
      </div>
      <div className="mb-3 flex gap-2">
        <Button size="sm" variant="outline" onClick={testar} data-testid="push-painel-teste">Enviar push de teste</Button>
        <Button size="sm" onClick={() => window.confirm("Reenviar o pedido de ativação a todos que não estão com push ativo?") && pedir([])} data-testid="push-pedir-todos">Reenviar pedido a quem não ativou</Button>
      </div>
      <div className="max-h-72 divide-y overflow-y-auto">
        {p.usuarios.map((u) => (
          <div key={u.id} className="flex items-center justify-between py-1.5 text-sm" data-testid={`push-user-${u.id}`}>
            <span>{u.nome} <span className={`ml-1 rounded-full px-2 py-0.5 text-[10px] font-bold ${ST[u.status][1]}`}>{ST[u.status][0]}</span> <span className="text-xs text-muted-foreground">{u.aparelhos} aparelho(s){u.pedido_reenviado ? " · pedido enviado" : ""}</span></span>
            {u.status !== "ativo" && <Button size="sm" variant="ghost" onClick={() => pedir([u.id])} data-testid={`push-pedir-${u.id}`}>Pedir ativação</Button>}
          </div>
        ))}
      </div>
    </Card>
  );
}
