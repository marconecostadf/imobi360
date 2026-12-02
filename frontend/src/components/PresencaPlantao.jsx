import { useEffect, useState } from "react";
import { toast } from "sonner";
import { MapPinCheck, UsersRound } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { explicar } from "@/components/PermissaoExplica";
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
  const [falha, setFalha] = useState({});
  const [busy, setBusy] = useState(null);
  const enviar = async (id, body) => {
    try { const { data } = await api.post(`/plantoes/${id}/presenca`, body); toast.success(data.pendente ? "Presença enviada para aprovação do gerente" : "Presença confirmada no plantão"); load(); window.dispatchEvent(new Event("presenca-changed")); }
    catch (e) { const m = errMsg(e); toast.error(m); if (!body?.falhou) setFalha((f) => ({ ...f, [id]: m })); } finally { setBusy(null); }
  };
  // "Estou no plantão": confere a localização (GPS) com o local cadastrado
  const marcar = async (id) => {
    if (!(await explicar("plantao"))) return;
    if (!navigator.geolocation) { setFalha((f) => ({ ...f, [id]: "Este aparelho não informa a localização." })); return; }
    setBusy(id);
    navigator.geolocation.getCurrentPosition((p) => enviar(id, { lat: p.coords.latitude, lng: p.coords.longitude, precisao: p.coords.accuracy }),
      (er) => { setBusy(null); setFalha((f) => ({ ...f, [id]: er.code === 1 ? "Localização bloqueada no aparelho." : "Não foi possível obter a localização." })); },
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 });
  };
  const falhou = (id) => { const m = window.prompt("Explique o motivo (vai para a aprovação do gerente):", falha[id] || "GPS sem sinal"); if (m != null) enviar(id, { falhou: true, motivo: m }); };
  const hm = new Date().toLocaleTimeString("pt-BR", { timeZone: "America/Sao_Paulo", hour: "2-digit", minute: "2-digit" });
  const vis = rows.filter((p) => p.pode_marcar || p.presenca_pendente || (p.presenca && p.fim > hm));
  if (!vis.length) return null;
  return (
    <Card className="mb-6 space-y-2 border-2 border-primary/40 p-4" data-testid="meu-plantao-hoje">
      <p className="flex items-center gap-2 font-semibold"><MapPinCheck className="h-5 w-5 text-primary" />Confirme sua presença no plantão</p>
      {vis.map((p) => (
        <div key={p.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border px-3 py-2" data-testid={`meu-plantao-${p.id}`}>
          <span className="text-sm"><b>{p.local_nome}</b> · {p.inicio}–{p.fim}</span>
          {p.presenca ? <span className="rounded-full bg-emerald-600 px-3 py-1 text-xs font-bold text-white" data-testid={`meu-plantao-presenca-${p.id}`}>NO PLANTÃO até {p.fim} · desde {p.presenca.hora}</span>
            : p.presenca_pendente ? <span className="rounded-full bg-amber-100 px-2 py-0.5 text-xs font-semibold text-amber-900" data-testid={`meu-plantao-pendente-${p.id}`}>Presença aguardando aprovação do gerente</span>
            : p.pode_marcar ? <div className="flex flex-wrap items-center gap-2">
                <Button size="lg" className="h-12 px-6 text-base" disabled={busy === p.id} onClick={() => marcar(p.id)} data-testid={`estou-no-plantao-${p.id}`}><MapPinCheck className="mr-1 h-5 w-5" />{busy === p.id ? "Conferindo localização…" : "ESTOU NO PLANTÃO"}</Button>
                {falha[p.id] && <Button variant="outline" onClick={() => falhou(p.id)} data-testid={`presenca-falhou-${p.id}`}>ESTOU NO LOCAL, MAS A LOCALIZAÇÃO FALHOU</Button>}
                {falha[p.id] && <span className="w-full text-xs text-red-700" data-testid={`presenca-falha-msg-${p.id}`}>{falha[p.id]} Ligue o GPS e toque de novo em "Estou no plantão", ou peça a aprovação do gerente.</span>}
              </div>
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
            {p.presenca_pendente && <span className="flex items-center gap-1 text-xs" data-testid={`presenca-pendente-${p.id}`}>Pendente ({p.presenca_pendente.motivo}{p.presenca_pendente.distancia_m != null ? ` · GPS a ${p.presenca_pendente.distancia_m} m, ±${p.presenca_pendente.precisao_m ?? "?"} m` : ""})
              {p.presenca_pendente.lat != null && <a className="text-primary underline" href={`https://www.google.com/maps?q=${p.presenca_pendente.lat},${p.presenca_pendente.lng}`} target="_blank" rel="noreferrer">onde estava</a>}
              <Button size="sm" className="h-7" onClick={() => api.post(`/plantoes/${p.id}/presenca/decidir`, { aprovar: true }).then(() => { toast.success("Presença aprovada"); window.dispatchEvent(new Event("presenca-changed")); }).catch((e) => toast.error(errMsg(e)))} data-testid={`presenca-aprovar-${p.id}`}>Aprovar</Button>
              <Button size="sm" variant="outline" className="h-7" onClick={() => api.post(`/plantoes/${p.id}/presenca/decidir`, { aprovar: false }).then(() => { toast.success("Presença recusada"); window.dispatchEvent(new Event("presenca-changed")); }).catch((e) => toast.error(errMsg(e)))} data-testid={`presenca-recusar-${p.id}`}>Recusar</Button></span>}
            <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${SIT[p.situacao][1]}`} data-testid={`presenca-status-${p.id}`}>
              {p.situacao === "chegou" ? `Chegou às ${p.presenca.hora}${p.presenca.atraso_min ? ` (${p.presenca.atraso_min} min de atraso)` : ""}` : SIT[p.situacao][0]}
            </span>
          </div>
        ))}
      </div>
    </Card>
  );
}
