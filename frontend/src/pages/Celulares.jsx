import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Smartphone } from "lucide-react";
import { api, errMsg, fmtDateTime } from "@/lib/api";
import { Card, PageHead } from "@/components/Kit";
import { Button } from "@/components/ui/button";

export const ST_CEL = {
  celular: ["Aceitou no celular", "bg-emerald-100 text-emerald-800"],
  erro_app: ["Erro no app do celular", "bg-red-100 text-red-800"],
  so_navegador: ["Só no navegador", "bg-sky-100 text-sky-800"],
  bloqueado: ["Bloqueou as notificações", "bg-red-100 text-red-800"],
  falta: ["Ainda falta", "bg-amber-100 text-amber-900"],
};

export default function Celulares() {
  const [d, setD] = useState(null);
  const [f, setF] = useState("");
  const load = () => api.get("/push/celulares").then((r) => setD(r.data)).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { load(); }, []);
  const pedir = async (ids) => { try { const { data } = await api.post("/push/pedir-ativacao", { user_ids: ids }); toast.success(`Pedido de ativação enviado a ${data.enviados}`); load(); } catch (e) { toast.error(errMsg(e)); } };
  if (!d) return null;
  const lista = d.usuarios.filter((u) => !f || u.status === f);
  return (
    <div data-testid="celulares-page">
      <PageHead title="Celulares registrados" sub="Quem da equipe já aceitou as notificações no celular (app Android antigo – o app instalado (PWA) usa as notificações do navegador) e quem ainda falta." />
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <button onClick={() => setF("")} className={`rounded-full border px-3 py-1 text-sm font-semibold ${!f ? "bg-primary text-white" : ""}`} data-testid="celulares-filtro-todos">Todos: {d.usuarios.length}</button>
        {Object.entries(ST_CEL).map(([k, [l, c]]) => (
          <button key={k} onClick={() => setF(k)} className={`rounded-full px-3 py-1 text-sm font-semibold ${c} ${f === k ? "ring-2 ring-primary" : ""}`} data-testid={`celulares-contagem-${k}`}>{l}: {d.contagem[k]}</button>
        ))}
        <Button size="sm" className="ml-auto" onClick={() => window.confirm("Enviar o pedido de ativação a todos que ainda não aceitaram no celular?") && pedir([])} data-testid="celulares-pedir-todos">Pedir a quem falta</Button>
      </div>
      <Card className="divide-y p-0">
        {lista.map((u) => (
          <div key={u.id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5" data-testid={`celular-user-${u.id}`}>
            <div>
              <p className="text-sm font-semibold">{u.nome} <span className="text-xs font-normal text-muted-foreground">{u.role}</span></p>
              <p className="text-xs text-muted-foreground">
                {u.celulares.length ? u.celulares.map((c) => `${c.nome}${c.em ? ` · desde ${fmtDateTime(c.em)}` : ""}`).join(" | ") : u.navegadores ? `${u.navegadores} navegador(es), nenhum celular` : "Nenhum aparelho"}
                {u.pedido_reenviado ? " · pedido enviado" : ""}
              </p>
              {u.erro && <p className="text-xs font-semibold text-red-700" data-testid={`celular-erro-${u.id}`}>{u.erro}{u.ultimo_estado ? ` (${fmtDateTime(u.ultimo_estado)})` : ""}</p>}
            </div>
            <div className="flex items-center gap-2">
              <span className={`rounded-full px-2 py-0.5 text-xs font-bold ${ST_CEL[u.status][1]}`} data-testid={`celular-status-${u.id}`}><Smartphone className="mr-1 inline h-3 w-3" />{ST_CEL[u.status][0]}</span>
              {u.status !== "celular" && <Button size="sm" variant="ghost" onClick={() => pedir([u.id])} data-testid={`celular-pedir-${u.id}`}>Pedir ativação</Button>}
            </div>
          </div>
        ))}
        {!lista.length && <p className="p-6 text-center text-sm text-muted-foreground">Ninguém neste filtro.</p>}
      </Card>
    </div>
  );
}
