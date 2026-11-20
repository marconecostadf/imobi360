import { useEffect, useState } from "react";
import { toast } from "sonner";
import { MapPinCheck, UsersRound } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { Card } from "@/components/Kit";
import { Button } from "@/components/ui/button";

export const SIT = {
  chegou: ["Chegou", "bg-emerald-100 text-emerald-800"],
  atrasado: ["Ainda não marcou (turno começou)", "bg-red-100 text-red-800"],
  aguardando: ["Turno ainda não começou", "bg-slate-100 text-slate-700"],
  nao_marcou: ["Não marcou presença", "bg-stone-200 text-stone-700"],
};

/** Corretor: plantões de hoje com o botão "Estou no plantão". */
export function MeuPlantaoHoje() {
  const [rows, setRows] = useState([]);
  const load = () => api.get("/plantao/meu-hoje").then((r) => setRows(r.data)).catch(() => {});
  useEffect(() => { load(); window.addEventListener("presenca-changed", load); return () => window.removeEventListener("presenca-changed", load); }, []); // eslint-disable-line
  const marcar = async (id) => { try { await api.post(`/plantoes/${id}/presenca`); toast.success("Presença registrada — o gerente foi avisado"); load(); window.dispatchEvent(new Event("presenca-changed")); } catch (e) { toast.error(errMsg(e)); } };
  const vis = rows.filter((p) => p.pode_marcar);
  if (!vis.length) return null;
  return (
    <Card className="mb-6 space-y-2 border-2 border-primary/40 p-4" data-testid="meu-plantao-hoje">
      <p className="flex items-center gap-2 font-semibold"><MapPinCheck className="h-5 w-5 text-primary" />Confirme sua presença no plantão</p>
      {vis.map((p) => (
        <div key={p.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border px-3 py-2" data-testid={`meu-plantao-${p.id}`}>
          <span className="text-sm"><b>{p.local_nome}</b> · {p.inicio}–{p.fim}</span>
          {p.presenca ? <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-xs font-semibold text-emerald-800" data-testid={`meu-plantao-presenca-${p.id}`}>Presença marcada às {p.presenca.hora}</span>
            : p.pode_marcar ? <Button onClick={() => marcar(p.id)} data-testid={`estou-no-plantao-${p.id}`}><MapPinCheck className="mr-1 h-4 w-4" />Estou no plantão</Button>
              : <span className="text-xs text-muted-foreground">O botão "Estou no plantão" aparece perto do início</span>}
        </div>
      ))}
    </Card>
  );
}

/** Gerente/ADM: quem já chegou ao plantão hoje. */
export function PresencaHoje() {
  const [d, setD] = useState(null);
  useEffect(() => { const l = () => api.get("/plantao/presenca-hoje").then((r) => setD(r.data)).catch(() => {}); l(); const t = setInterval(l, 60000); return () => clearInterval(t); }, []);
  if (!d?.plantoes?.length) return null;
  return (
    <Card className="mb-6 space-y-3 p-4" data-testid="presenca-hoje" id="presenca">
      <div className="flex flex-wrap items-center gap-2">
        <p className="mr-2 flex items-center gap-2 font-semibold"><UsersRound className="h-5 w-5 text-primary" />Presença no plantão hoje</p>
        {Object.entries(d.contagem).filter(([, n]) => n).map(([k, n]) => <span key={k} className={`rounded-full px-2 py-0.5 text-xs font-semibold ${SIT[k][1]}`} data-testid={`presenca-contagem-${k}`}>{SIT[k][0]}: {n}</span>)}
      </div>
      <div className="divide-y">
        {d.plantoes.map((p) => (
          <div key={p.id} className="flex flex-wrap items-center justify-between gap-2 py-1.5 text-sm" data-testid={`presenca-${p.id}`}>
            <span><b>{p.corretor_nome}</b> · {p.local_nome} · {p.inicio}–{p.fim}</span>
            <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${SIT[p.situacao][1]}`} data-testid={`presenca-status-${p.id}`}>
              {p.situacao === "chegou" ? `Chegou às ${p.presenca.hora}${p.presenca.atraso_min ? ` (${p.presenca.atraso_min} min de atraso)` : ""}` : SIT[p.situacao][0]}
            </span>
          </div>
        ))}
      </div>
    </Card>
  );
}
