import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import { br } from "@/lib/escala";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { comConfirmacao } from "@/components/escala/Regras";
import { erroEscala } from "@/components/escala/ErroEscala";

const GRUPOS = [["disponiveis", "Disponíveis", "text-emerald-800"], ["com_alerta", "Com alerta", "text-amber-800"], ["impedidos", "Impedidos", "text-red-800"]];

function Item({ c, grupo, onEscolher }) {
  const imp = grupo === "impedidos";
  return (
    <li className={`rounded border p-2 text-xs ${c.participa ? "" : "opacity-70"}`} data-testid={`subst-${grupo}-${c.id}`}>
      <div className="flex items-center justify-between gap-2">
        <b>{c.name}</b>{!c.participa && <span className="text-muted-foreground">não participa desta escala</span>}
        {!imp && <button type="button" className="rounded bg-primary px-2 py-0.5 text-[11px] font-semibold text-primary-foreground" onClick={() => onEscolher(c)} data-testid={`subst-escolher-${c.id}`}>Escolher</button>}
      </div>
      {(c.alertas || []).map((a, i) => <p key={i} className="text-amber-800">{a}</p>)}
      {c.motivo && <p className="text-red-800">{c.motivo}</p>}
    </li>);
}

// "SUBSTITUIR": quem entra no lugar do corretor da célula, com a crítica de conflito/regras
export function Substituir({ p, onClose, onOk }) {
  const [d, setD] = useState(null);
  useEffect(() => { api.get(`/plantoes/${p.id}/substitutos`).then((r) => setD(r.data)).catch((e) => { erroEscala(e); onClose(); }); }, [p.id]); // eslint-disable-line
  const escolher = async (c) => {
    try { await comConfirmacao((x) => api.put(`/plantoes/${p.id}`, { corretor_id: c.id, ...x })); toast.success(`${c.name} substituiu ${p.corretor_nome}`); onOk(); } catch (e) { erroEscala(e); }
  };
  return (
    <Dialog open onOpenChange={onClose}><DialogContent className="max-h-[85vh] max-w-xl overflow-y-auto" data-testid="subst-dialog">
      <DialogHeader><DialogTitle>Substituir {p.corretor_nome} – {br(p.data)} {p.inicio}–{p.fim}</DialogTitle></DialogHeader>
      {!d ? <p className="text-sm text-muted-foreground">Carregando…</p> : GRUPOS.map(([k, l, cor]) => (
        <div key={k} data-testid={`subst-grupo-${k}`}><p className={`mb-1 text-xs font-bold uppercase ${cor}`}>{l} ({d[k].length})</p>
          <ul className="mb-3 space-y-1">{d[k].map((c) => <Item key={c.id} c={c} grupo={k} onEscolher={escolher} />)}</ul></div>))}
    </DialogContent></Dialog>);
}
