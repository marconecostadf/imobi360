import { useState } from "react";
import { toast } from "sonner";
import { Stethoscope } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { br } from "@/lib/escala";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";

// Diagnóstico da geração (somente leitura): roda o gerador em memória, sem gravar nada.
export function DiagnosticoGeracao({ cfg, escalaId }) {
  const [d, setD] = useState(null);
  const [busy, setBusy] = useState(false);
  const [todos, setTodos] = useState(false);
  const abrir = async () => {
    setBusy(true);
    try { setD((await api.post("/escala/diagnostico", { ...cfg, escala_id: escalaId || null })).data); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (<>
    <Button variant="outline" onClick={abrir} disabled={busy || !cfg.local_ids?.length} data-testid="montar-diagnostico"><Stethoscope className="mr-1 h-4 w-4" />{busy ? "Analisando…" : "Diagnóstico da geração"}</Button>
    {d && <Dialog open onOpenChange={() => setD(null)}><DialogContent className="max-h-[90vh] max-w-5xl overflow-y-auto" data-testid="diag-dialog">
      <DialogHeader><DialogTitle>Diagnóstico da geração (somente leitura – nada foi gravado)</DialogTitle></DialogHeader>
      <p className="text-xs text-muted-foreground">Simulação: vagas e origem são as da configuração atual; os nomes escolhidos podem variar a cada geração (desempate aleatório).</p>
      <p className="text-sm" data-testid="diag-resumo">{d.resumo.dias_turno} dia(s)/turno · vagas configuradas {d.resumo.vagas} · preenchidas {d.resumo.preenchidas} · <b className={d.resumo.abertas ? "text-red-700" : ""}>abertas {d.resumo.abertas}</b></p>
      {d.avisos.filter((a) => a.tipo === "qtd_menor").map((a, i) => <p key={i} className="rounded bg-red-50 p-2 text-xs text-red-800" data-testid={`diag-qtd-menor-${i}`}>{a.mensagem}</p>)}
      <div className="overflow-x-auto"><table className="w-full text-xs" data-testid="diag-tabela">
        <thead><tr className="bg-secondary text-left">{["Dia", "Local / turno", "Vagas (origem)", "Preenchidas", "Na escala", "Motivo / regras quebradas", "Corretores descartados"].map((h) => <th key={h} className="p-1">{h}</th>)}</tr></thead>
        <tbody>{d.linhas.map((l, i) => {
          const falta = l.configuradas !== "TODOS" && l.preenchidas < l.configuradas;
          return (
            <tr key={i} className={`border-t align-top ${falta ? "bg-red-50" : ""}`} data-testid={`diag-linha-${i}`}>
              <td className="p-1 whitespace-nowrap">{br(l.data)}</td><td className="p-1">{l.local} – {l.periodo}</td>
              <td className="p-1"><b>{l.configuradas}</b> <span className="text-muted-foreground">({l.origem}{l.origem !== "vagas do período" ? `; período: ${l.vagas_periodo}` : ""})</span></td>
              <td className="p-1">{l.preenchidas}{falta && <b className="ml-1 text-red-700">VAGA ABERTA</b>}</td>
              <td className="p-1">{l.na_escala ? `${l.na_escala.preenchidas}/${l.na_escala.vagas}` : "—"}</td>
              <td className="p-1">{l.motivo || "—"}{l.regras_quebradas.length > 0 && <div className="text-amber-800">{l.regras_quebradas.join("; ")}</div>}</td>
              <td className="p-1">{l.descartados.map((x) => `${x.nome}: ${x.motivo}`).join("; ") || "—"}</td>
            </tr>);
        })}</tbody></table></div>
      <p className="font-semibold">Corretores</p>
      <ul className="space-y-1 text-xs" data-testid="diag-corretores">{d.corretores.map((c) => (
        <li key={c.nome}><b>{c.nome}</b>: {c.motivo || `${c.plantoes} plantão(ões)`}{c.nao_vende?.length ? ` · não vende: ${c.nao_vende.join(", ")}` : ""}
          {c.motivos?.length ? ` · descartado: ${c.motivos.map((m) => `${m.motivo} (${m.vezes}×)`).join("; ")}` : ""}</li>))}
        {todos && (d.nao_participantes || []).map((c) => <li key={c.nome} className="text-gray-400" data-testid="diag-nao-participante"><b>{c.nome}</b>: {c.motivo}</li>)}</ul>
      <label className="flex items-center gap-2 text-xs"><input type="checkbox" checked={todos} onChange={(e) => setTodos(e.target.checked)} data-testid="diag-mostrar-nao-participantes" />Mostrar também os não participantes</label>
    </DialogContent></Dialog>}
  </>);
}
