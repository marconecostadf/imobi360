import { useEffect, useState } from "react";
import { CheckCircle2, XCircle } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";

const fmt = (v) => (v === null || v === undefined ? "(vazio)" : typeof v === "object" ? JSON.stringify(v) : String(v));

// Somente leitura: mostra por que o usuário está (ou não) na força de trabalho da escala
export function DiagnosticoEscala({ u, onClose }) {
  const [d, setD] = useState(null);
  const [erro, setErro] = useState("");
  useEffect(() => { api.get(`/users/${u.id}/diagnostico-escala`).then((r) => setD(r.data)).catch((e) => setErro(errMsg(e))); }, [u.id]);
  return (
    <Dialog open onOpenChange={onClose}>
      <DialogContent className="max-h-[90vh] max-w-2xl overflow-y-auto" data-testid="diag-dialog">
        <DialogHeader><DialogTitle>Diagnóstico da escala — {u.name}</DialogTitle></DialogHeader>
        {erro && <p className="text-sm text-red-700" data-testid="diag-erro">{erro}</p>}
        {!d && !erro && <p className="text-sm text-muted-foreground">Verificando…</p>}
        {d && <div className="space-y-3 text-sm">
          <p className={`rounded-lg p-3 font-semibold ${d.na_forca ? "bg-emerald-50 text-emerald-800" : "bg-red-50 text-red-800"}`} data-testid="diag-resultado">
            {d.na_forca ? "Está na força de trabalho da escala." : `Fora da força de trabalho: ${d.motivo}`}</p>
          <table className="w-full text-xs"><tbody>{d.verificacoes.map((c, i) => (
            <tr key={c.campo} className="border-t align-top" data-testid={`diag-item-${i}`}>
              <td className="py-1 pr-2">{c.ok ? <CheckCircle2 className="h-4 w-4 text-emerald-600" /> : <XCircle className="h-4 w-4 text-red-600" />}</td>
              <td className="py-1 pr-2 font-semibold">{c.campo}</td>
              <td className="py-1 pr-2 font-mono">{fmt(c.valor)} <span className="text-muted-foreground">({c.tipo})</span></td>
              <td className="py-1 text-muted-foreground">{c.regra}</td>
            </tr>))}</tbody></table>
          {d.outras_contas.length > 0 && <div data-testid="diag-outras"><p className="font-semibold">Outras contas com mesmo nome/CPF/e-mail/telefone</p>
            {d.outras_contas.map((o) => <p key={o.id} className="text-xs">{o.name} · {o.email} · {o.role} · ativo {fmt(o.active)} · imobiliária {fmt(o.imobiliaria_id)} · {o.na_forca ? "na força de trabalho" : "fora"}</p>)}</div>}
          {d.fora_dos_participantes.length > 0 && <p className="text-xs" data-testid="diag-participantes">Não marcado como participante em: {d.fora_dos_participantes.join(", ")}</p>}
        </div>}
      </DialogContent>
    </Dialog>
  );
}
