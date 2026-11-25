import { useEffect, useState } from "react";
import { api, fmtDateTime } from "@/lib/api";
import { br } from "@/lib/escala";
import { Card } from "@/components/Kit";

const Cel = ({ x }) => <td className={`p-1 ${x.recebeu ? "text-emerald-800" : "text-red-800"}`}>{x.recebeu ? "recebeu" : "não"}{x.em ? ` · ${fmtDateTime(x.em)}` : ""}{x.canal ? ` · ${x.canal}` : ""}{x.erro ? ` · ${x.erro}` : ""}</td>;

// Gerente/ADM: relatório (deveria receber × recebeu) e log dos avisos de plantão
export default function AvisosPlantao() {
  const [r, setR] = useState(null);
  const [log, setLog] = useState([]);
  useEffect(() => { api.get("/escala/avisos/relatorio").then((x) => setR(x.data)); api.get("/escala/avisos/log").then((x) => setLog(x.data)); }, []);
  if (!r) return null;
  return (
    <div className="space-y-4" data-testid="avisos-plantao">
      <Card className="space-y-2 p-4">
        <h3 className="font-display text-lg font-semibold">Avisos de plantão – últimos 7 dias</h3>
        <p className="text-xs" data-testid="avisos-rotina">Véspera: {r.rotina.vespera} · Antes do início: {r.rotina.antes}</p>
        <div className="overflow-x-auto"><table className="w-full text-xs" data-testid="avisos-relatorio">
          <thead><tr className="bg-secondary text-left">{["Dia", "Local / turno", "Corretor", "Aviso da véspera", "Aviso antes do início"].map((h) => <th key={h} className="p-1">{h}</th>)}</tr></thead>
          <tbody>{r.linhas.map((l, i) => <tr key={i} className="border-t" data-testid={`avisos-linha-${i}`}><td className="p-1">{br(l.data)}</td><td className="p-1">{l.local} {l.turno}</td><td className="p-1">{l.corretor}</td><Cel x={l.vespera} /><Cel x={l.antes} /></tr>)}
            {!r.linhas.length && <tr><td colSpan={5} className="p-2 text-muted-foreground">Nenhum plantão publicado no período.</td></tr>}</tbody></table></div>
      </Card>
      <Card className="space-y-2 p-4">
        <h3 className="font-display text-lg font-semibold">Log de envios</h3>
        <ul className="space-y-1 text-xs" data-testid="avisos-log">{log.map((x) => (
          <li key={x.id} data-testid={`avisos-log-${x.id}`}>{fmtDateTime(x.em)} · <b>{x.corretor_nome}</b> · {x.local_nome} {br(x.data)} {x.inicio}–{x.fim} · {x.tipo === "vespera" ? "véspera" : "antes do início"} · {x.canal} · <b className={x.status === "falhou" ? "text-red-700" : ""}>{x.status}</b>{x.erro ? ` (${x.erro})` : ""}</li>))}
          {!log.length && <li className="text-muted-foreground">Nenhum envio registrado.</li>}</ul>
      </Card>
    </div>);
}
