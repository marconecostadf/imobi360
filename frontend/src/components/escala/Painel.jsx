import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { fimMes, hoje, inicioMes, br, TROCA_TIPO, SOL_TIPOS, SOL_STATUS } from "@/lib/escala";
import { Card } from "@/components/Kit";
import { DateField } from "@/components/Inputs";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";

const COLS = [["escalados", "Escalados"], ["realizados", "Realizados"], ["trocados", "Trocados"], ["cedidos", "Cedidos"], ["ausencias", "Ausências"],
  ["sol_atendidas", "Solic. atendidas"], ["sol_nao_atendidas", "Solic. não atendidas"], ["sol_pendentes", "Solic. pendentes"]];

function Historico({ c, onClose }) {
  const [h, setH] = useState(null);
  useEffect(() => { api.get(`/escala/historico/${c.corretor_id}`).then((r) => setH(r.data)); }, [c]);
  return (
    <Dialog open onOpenChange={onClose}><DialogContent className="max-h-[80vh] max-w-2xl overflow-auto" data-testid="historico-dialog">
      <DialogHeader><DialogTitle>Histórico de escala — {c.nome}</DialogTitle></DialogHeader>
      {h && <div className="space-y-3 text-sm">
        <div><b>Trocas e cessões</b>{h.trocas.map((t) => <p key={t.id} className="text-xs">{TROCA_TIPO[t.tipo]} · {t.plantao_desc} · {t.status}</p>)}{!h.trocas.length && <p className="text-xs text-muted-foreground">—</p>}</div>
        <div><b>Ausências</b>{h.ausencias.map((a) => <p key={a.id} className="text-xs">{a.plantao_desc} · {a.motivo} · {a.antecipado ? "com aviso antecipado" : `aviso com ${a.horas_antes}h`}</p>)}{!h.ausencias.length && <p className="text-xs text-muted-foreground">—</p>}</div>
        <div><b>Solicitações</b>{h.solicitacoes.map((s) => <p key={s.id} className="text-xs">{SOL_TIPOS[s.tipo]} · {SOL_STATUS[s.status]} · {s.motivo}</p>)}{!h.solicitacoes.length && <p className="text-xs text-muted-foreground">—</p>}</div>
      </div>}
    </DialogContent></Dialog>
  );
}

export default function Painel() {
  const [ini, setIni] = useState(inicioMes(hoje()));
  const [fim, setFim] = useState(fimMes(hoje()));
  const [d, setD] = useState(null);
  const [hist, setHist] = useState(null);
  useEffect(() => { if (ini && fim) api.get("/escala/painel", { params: { inicio: ini, fim } }).then((r) => setD(r.data)); }, [ini, fim]);
  return (
    <div className="space-y-4" data-testid="escala-painel">
      <Card className="flex flex-wrap items-end gap-3 p-4">
        <DateField label="De" value={ini} onChange={setIni} testid="painel-inicio" className="w-40" />
        <DateField label="Até" value={fim} onChange={setFim} testid="painel-fim" className="w-40" />
        {d && <><div className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-800" data-testid="painel-vagas">{d.vagas_nao_preenchidas} vaga(s) não preenchida(s)</div>
          <div className="rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-900" data-testid="painel-pendentes">{d.solicitacoes_pendentes} solicitação(ões) pendente(s)</div></>}
      </Card>
      <Card className="overflow-x-auto p-0">
        <table className="w-full text-sm"><thead className="bg-secondary/60 text-left text-xs uppercase text-muted-foreground"><tr><th className="p-2">Corretor</th>{COLS.map(([, l]) => <th key={l} className="p-2 text-right">{l}</th>)}</tr></thead>
          <tbody>{d?.corretores.map((c) => (
            <tr key={c.corretor_id} className="cursor-pointer border-t hover:bg-secondary/40" onClick={() => setHist(c)} data-testid={`painel-linha-${c.corretor_id}`}>
              <td className="p-2 font-semibold">{c.nome}</td>{COLS.map(([k]) => <td key={k} className="tabular p-2 text-right">{c[k]}</td>)}</tr>))}</tbody></table>
        {d && !d.corretores.length && <p className="p-4 text-sm text-muted-foreground">Nenhum corretor.</p>}
      </Card>
      <p className="text-xs text-muted-foreground">Período {br(ini)} a {br(fim)}. Clique em um corretor para ver o histórico.</p>
      {hist && <Historico c={hist} onClose={() => setHist(null)} />}
    </div>
  );
}
