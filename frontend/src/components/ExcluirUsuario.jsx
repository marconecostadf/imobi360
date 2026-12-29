import { useState } from "react";
import { toast } from "sonner";
import { Trash2 } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { NativeSelect } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";

const n = (q, um, varios) => `${q} ${q === 1 ? um : varios}`;

/** Quem pode ser excluído por quem (o servidor confere de novo, inclusive a equipe). */
const podeExcluir = (me, u) => u.id !== me?.id && u.role !== "ADMIN" && !(u.role === "GERENTE_ADM" && me?.perfil === "GERENTE_ADM")
  && (me?.role === "ADMIN" || ["SUPERVISOR", "CORRETOR", "SDR", "CONTROLADOR_CHAVES"].includes(u.role));

/** Excluir usuário: some das listas e perde o acesso; leads e clientes passam para quem for escolhido. */
export function ExcluirUsuario({ u, onDone, icone }) {
  const { user: me, can, meta } = useAuth();
  const [p, setP] = useState(null);
  const [dest, setDest] = useState("");
  const [busy, setBusy] = useState(false);
  if (!can("usuarios.excluir") || !podeExcluir(me, u)) return null;
  const abrir = async () => {
    try { const { data } = await api.get(`/users/${u.id}/exclusao`); setDest(""); setP(data); } catch (e) { toast.error(errMsg(e)); }
  };
  const excluir = async () => {
    setBusy(true);
    try { await api.post(`/users/${u.id}/excluir`, { destino_id: dest || null }); toast.success(`${u.name} foi excluído(a)`); setP(null); onDone?.(); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const c = p?.contagem;
  return (<>
    <Button size="sm" variant={icone ? "ghost" : "outline"} className="text-red-700" title="Excluir usuário" onClick={abrir} data-testid={`user-excluir-${u.id}`}>
      <Trash2 className={icone ? "h-4 w-4" : "mr-1 h-4 w-4"} />{!icone && "Excluir"}</Button>
    <Dialog open={!!p} onOpenChange={(o) => !o && !busy && setP(null)}><DialogContent className="max-h-[90vh] overflow-y-auto" data-testid="excluir-usuario-dialog">
      <DialogHeader><DialogTitle>Excluir {u.name}?</DialogTitle></DialogHeader>
      {c && <div className="space-y-3 text-left text-sm">
        <p>O usuário perde o acesso na hora e sai das listas, da roleta e da escala. Vendas, propostas e histórico continuam registrados com o nome dele.</p>
        {p.precisa_destino && <div className="space-y-2 rounded-lg border p-3">
          <p data-testid="excluir-usuario-carteira">Hoje com ele: <b>{[c.leads && n(c.leads, "lead", "leads"), c.clientes && n(c.clientes, "cliente", "clientes"), c.agendamentos && n(c.agendamentos, "agendamento", "agendamentos")].filter(Boolean).join(", ")}</b>.</p>
          <NativeSelect label="Quem assume" value={dest} onChange={setDest} options={p.destinos.map((d) => ({ value: d.id, label: `${d.name} (${meta?.role_label?.[d.role] || d.role})` }))} testid="excluir-usuario-destino" />
        </div>}
        {c.plantoes > 0 && <p data-testid="excluir-usuario-plantoes">{n(c.plantoes, "plantão futuro ficará vago", "plantões futuros ficarão vagos")} na escala.</p>}
        {c.equipe > 0 && <p>{n(c.equipe, "pessoa da equipe dele passa", "pessoas da equipe dele passam")} para o superior dele.</p>}
        {(c.chaves > 0 || c.materiais > 0) && <p className="font-semibold text-amber-800" data-testid="excluir-usuario-posse">Atenção: ainda está com {[c.chaves && n(c.chaves, "retirada de chaves em aberto", "retiradas de chaves em aberto"), c.materiais && n(c.materiais, "material", "materiais")].filter(Boolean).join(" e ")}. Combine a devolução.</p>}
      </div>}
      <DialogFooter className="gap-2">
        <Button variant="outline" disabled={busy} onClick={() => setP(null)}>Cancelar</Button>
        <Button variant="destructive" disabled={busy || (p?.precisa_destino && !dest)} onClick={excluir} data-testid="excluir-usuario-confirmar">{busy ? "Excluindo…" : "Excluir usuário"}</Button>
      </DialogFooter>
    </DialogContent></Dialog>
  </>);
}
