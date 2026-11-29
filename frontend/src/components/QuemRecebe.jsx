import { useState } from "react";
import { toast } from "sonner";
import { Users } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { DateField } from "@/components/Inputs";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";

// "QUEM RECEBE AGORA?" (somente leitura, não distribui lead) + simulação de outro dia/horário
export function QuemRecebe({ id }) {
  const [d, setD] = useState(null);
  const [sim, setSim] = useState({ data: "", hora: "" });
  const ver = async (q = {}) => { try { setD((await api.get(`/roletas/${id}/quem-recebe`, { params: q })).data); } catch (e) { toast.error(errMsg(e)); } };
  return (<>
    <Button size="sm" variant="outline" onClick={() => ver()} data-testid="roleta-quem-recebe"><Users className="mr-1 h-4 w-4" />Quem recebe agora?</Button>
    {d && <Dialog open onOpenChange={() => setD(null)}><DialogContent className="max-w-lg" data-testid="quem-recebe-dialog">
      <DialogHeader><DialogTitle>{d.simulado ? `Simulação – ${d.momento}` : `Quem recebe agora? (${d.momento})`}</DialogTitle></DialogHeader>
      <p className="text-xs text-muted-foreground">Somente consulta: nenhum lead foi distribuído.</p>
      {d.modo && <p className="rounded-md bg-primary/10 p-2 text-sm font-semibold" data-testid="qr-modo">Modo agora: {d.modo}</p>}
      {!!d.presencas?.length && <p className="text-xs" data-testid="qr-presencas">Presença: {d.presencas.map((p) => `${p.nome} ${p.presenca ? `✓ ${p.presenca.hora || p.presenca}` : "– não marcou"}`).join(" · ")}</p>}
      {!!d.represados && <p className="text-sm font-bold text-red-700" data-testid="qr-represados">{d.represados} lead(s) represado(s)</p>}
      <p className="text-sm" data-testid="qr-turno">{d.turno ? <>Local/turno: <b>{d.turno.locais.join(", ")} – {d.turno.inicio}–{d.turno.fim}</b></> : d.sem_plantao}</p>
      <p className="text-sm" data-testid="qr-proxima">Próxima troca: {d.proxima_troca ? `${d.proxima_troca.hora} – entram ${d.proxima_troca.entram.join(", ")}` : "sem mais trocas no dia"}</p>
      <p className="text-xs font-bold uppercase text-emerald-800">Vão receber (ordem da roleta)</p>
      <ol className="list-decimal pl-5 text-sm" data-testid="qr-recebem">{d.recebem.map((x, i) => <li key={i}>{x.nome}{x.local ? ` – ${x.local}` : ""}</li>)}{!d.recebem.length && <li className="list-none text-muted-foreground">ninguém</li>}</ol>
      <p className="text-xs font-bold uppercase text-red-800">Não vão receber</p>
      <ul className="text-sm text-muted-foreground" data-testid="qr-nao-recebem">{d.nao_recebem.map((x, i) => <li key={i}>{x.nome}: {x.motivo}</li>)}{!d.nao_recebem.length && <li>—</li>}</ul>
      <div className="flex items-end gap-2 border-t pt-2">
        <DateField label="Data" value={sim.data} onChange={(v) => setSim({ ...sim, data: v })} testid="qr-sim-data" />
        <Input type="time" value={sim.hora} onChange={(e) => setSim({ ...sim, hora: e.target.value })} className="w-28" data-testid="qr-sim-hora" />
        <Button size="sm" onClick={() => ver(sim)} disabled={!sim.data && !sim.hora} data-testid="qr-simular">Simular</Button>
      </div>
    </DialogContent></Dialog>}
  </>);
}
