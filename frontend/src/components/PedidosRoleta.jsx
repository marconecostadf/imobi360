import { useCallback, useEffect, useState } from "react";
import { toast } from "sonner";
import { Check, Clock, LogOut, Shuffle, UserPlus, X } from "lucide-react";
import { api, errMsg, fmtDateTime } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { Card, Empty, TextField } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";

// Corretor pede para participar de uma roleta em andamento; gerente autoriza; sai sozinho no fim do plantão — espelhado em mobile/src/components/PedidosRoleta.tsx
function useCarregar(url, vazio) {
  const [d, setD] = useState(null);
  const load = useCallback(() => api.get(url).then((r) => setD(r.data)).catch(() => setD((x) => x || vazio)), [url]); // eslint-disable-line
  useEffect(() => { load(); const t = setInterval(load, 30000); return () => clearInterval(t); }, [load]);
  return [d, load];
}

function useAcao(load) {
  const [ocupado, setOcupado] = useState(false);
  const acao = async (url, body, msg) => {
    setOcupado(true);
    try { await api.post(url, body); toast.success(msg); return true; } catch (e) { toast.error(errMsg(e)); return false; } finally { setOcupado(false); load(); }
  };
  return [acao, ocupado];
}

const ETIQUETA = { participando: ["Você está participando", "bg-emerald-100 text-emerald-800"], pendente: ["Aguardando o gerente", "bg-amber-100 text-amber-900"], bloqueada: ["Indisponível", "bg-stone-200 text-stone-800"] };

export function EscolherRoleta() {
  const [d, load] = useCarregar("/roleta-pedidos/roletas", []);
  const [acao, ocupado] = useAcao(load);
  const [sel, setSel] = useState(null);
  const [motivo, setMotivo] = useState("");
  if (!d) return <p className="text-sm text-muted-foreground">Carregando roletas…</p>;
  const pedir = async () => { if (await acao("/roleta-pedidos", { roleta_id: sel.id, motivo }, "Pedido enviado ao gerente")) { setSel(null); setMotivo(""); } };
  return (
    <div className="space-y-4" data-testid="escolher-roleta">
      <div><h2 className="font-display text-xl font-semibold">Participar da roleta</h2>
        <p className="text-sm text-muted-foreground">Escolha uma roleta em andamento. O gerente recebe o pedido e, se autorizar, você participa até o fim do plantão e sai sozinho(a).</p></div>
      {!d.length && <Empty>Nenhuma roleta em andamento agora.</Empty>}
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {d.map((r) => {
          const et = ETIQUETA[r.situacao];
          return (
            <Card key={r.id} className={`flex flex-col gap-3 p-4 ${r.situacao === "participando" ? "border-emerald-400" : ""}`} data-testid={`roleta-aberta-${r.id}`}>
              <div className="flex items-start gap-3">
                <span className="grid h-10 w-10 shrink-0 place-items-center rounded-lg bg-primary/10 text-primary"><Shuffle className="h-5 w-5" /></span>
                <div className="min-w-0"><p className="font-semibold leading-tight">{r.nome}</p><p className="text-sm text-muted-foreground">{r.produto_nome}</p></div>
              </div>
              <p className="flex items-center gap-1.5 text-sm"><Clock className="h-4 w-4 text-muted-foreground" />{r.h24 ? <b>Roleta 24 horas</b> : <>Em andamento até <b>{r.ate}</b></>}</p>
              {et && <p className={`self-start rounded-full px-2.5 py-1 text-xs font-semibold ${et[1]}`} data-testid={`roleta-situacao-${r.id}`}>{et[0]}</p>}
              {r.motivo && <p className="text-xs text-muted-foreground">{r.motivo}</p>}
              <div className="mt-auto">
                {r.situacao === "livre" && <Button className="h-11 w-full text-sm font-semibold" onClick={() => setSel(r)} data-testid={`roleta-pedir-${r.id}`}><UserPlus />Pedir para participar</Button>}
                {r.pedido_id && <Button variant="outline" className="h-11 w-full" disabled={ocupado} onClick={() => acao(`/roleta-pedidos/${r.pedido_id}/sair`, {}, r.situacao === "pendente" ? "Pedido cancelado" : "Você saiu da roleta")} data-testid={`roleta-desistir-${r.id}`}>{r.situacao === "pendente" ? <><X />Cancelar pedido</> : <><LogOut />Sair da roleta</>}</Button>}
              </div>
            </Card>
          );
        })}
      </div>
      <Dialog open={!!sel} onOpenChange={(v) => !v && setSel(null)}>
        <DialogContent className="max-w-md" data-testid="roleta-pedido-dialog">
          <DialogHeader><DialogTitle>Participar da roleta {sel?.nome}</DialogTitle></DialogHeader>
          <p className="text-sm">O gerente vai receber o seu pedido. Se autorizar, você recebe leads desta roleta até <b>{sel?.ate}</b>.</p>
          <TextField label="Motivo (opcional)" value={motivo} onChange={setMotivo} maxLength={300} testid="roleta-pedido-motivo" />
          <DialogFooter className="gap-2"><Button variant="outline" onClick={() => setSel(null)}>Voltar</Button><Button onClick={pedir} disabled={ocupado} data-testid="roleta-pedido-enviar">Enviar pedido</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

function Recusar({ p, onClose, acao, ocupado }) {
  const [motivo, setMotivo] = useState("");
  return (
    <Dialog open onOpenChange={(v) => !v && onClose()}>
      <DialogContent className="max-w-md" data-testid="roleta-recusar-dialog">
        <DialogHeader><DialogTitle>Não autorizar {p.corretor_nome}</DialogTitle></DialogHeader>
        <TextField label="Motivo (opcional, o corretor vê)" value={motivo} onChange={setMotivo} maxLength={300} testid="roleta-recusar-motivo" />
        <DialogFooter className="gap-2"><Button variant="outline" onClick={onClose}>Voltar</Button>
          <Button variant="destructive" disabled={ocupado} onClick={async () => { await acao(`/roleta-pedidos/${p.id}/decidir`, { aprovar: false, motivo }, "Corretor avisado"); onClose(); }} data-testid="roleta-recusar-confirmar">Não autorizar</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

/** Gerente: pedidos esperando resposta e quem está na roleta por autorização. resumo = só os pendentes (painel inicial). */
export function PedidosRoleta({ resumo, onCount }) {
  const [d, load] = useCarregar("/roleta-pedidos", { pendentes: [], na_roleta: [] });
  const [acao, ocupado] = useAcao(load);
  const [recusar, setRecusar] = useState(null);
  const n = d?.pendentes.length || 0;
  useEffect(() => { onCount?.(n); }, [n]); // eslint-disable-line
  if (!d || (resumo && !n)) return null;
  return (
    <div className={`space-y-3 ${resumo ? "mb-6" : ""}`} data-testid="roleta-pedidos">
      <h2 className={`font-display font-semibold ${resumo ? "text-lg" : "text-xl"}`}>Pedidos para entrar na roleta</h2>
      {!n && <Empty>Nenhum pedido esperando resposta.</Empty>}
      {d.pendentes.map((p) => (
        <Card key={p.id} className="flex flex-wrap items-center justify-between gap-3 border-2 border-amber-400 bg-amber-50 p-4" data-testid={`roleta-pedido-${p.id}`}>
          <div className="min-w-0 text-sm text-amber-950"><p className="text-base font-bold">{p.corretor_nome}</p><p>Roleta <b>{p.roleta_nome}</b>, até <b>{p.ate}</b></p>
            {p.motivo && <p>Motivo: {p.motivo}</p>}<p className="text-xs opacity-80">Pedido em {fmtDateTime(p.pedido_em)}</p></div>
          <div className="flex w-full gap-2 sm:w-auto">
            <Button className="h-11 flex-1 px-5 font-semibold" disabled={ocupado} onClick={() => acao(`/roleta-pedidos/${p.id}/decidir`, { aprovar: true }, `${p.corretor_nome} está na roleta`)} data-testid={`roleta-pedido-autorizar-${p.id}`}><Check />Autorizar</Button>
            <Button variant="outline" className="h-11 flex-1 bg-white px-5" disabled={ocupado} onClick={() => setRecusar(p)} data-testid={`roleta-pedido-recusar-${p.id}`}><X />Não autorizar</Button>
          </div>
        </Card>))}
      {!resumo && d.na_roleta.length > 0 && <Card className="p-4" data-testid="roleta-autorizados"><h3 className="mb-1 font-semibold">Na roleta agora, por autorização</h3>
        {d.na_roleta.map((p) => <div key={p.id} className="flex flex-wrap items-center justify-between gap-2 border-t py-2 text-sm"><span><b>{p.corretor_nome}</b> · {p.roleta_nome} · sai às <b>{p.ate}</b></span>
          <Button size="sm" variant="outline" disabled={ocupado} onClick={() => acao(`/roleta-pedidos/${p.id}/sair`, {}, `${p.corretor_nome} saiu da roleta`)} data-testid={`roleta-autorizado-retirar-${p.id}`}><LogOut />Retirar agora</Button></div>)}</Card>}
      {recusar && <Recusar p={recusar} onClose={() => setRecusar(null)} acao={acao} ocupado={ocupado} />}
    </div>
  );
}

export function AbaRoleta({ onCount }) {
  const { user, can } = useAuth();
  return <div className="space-y-8">{can("roleta.autorizar") && <PedidosRoleta onCount={onCount} />}{["CORRETOR", "SUPERVISOR"].includes(user?.role) && can("leads.ver") && <EscolherRoleta />}</div>;
}
