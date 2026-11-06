import { useEffect, useState } from "react";
import { BellRing, ArrowUpRight, ArrowDownRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { api, brl, fmtDate } from "@/lib/api";

const Delta = ({ de, para }) => {
  const up = para > de;
  const Icon = up ? ArrowUpRight : ArrowDownRight;
  return <span className={`inline-flex items-center gap-0.5 font-semibold ${up ? "text-red-700" : "text-emerald-700"}`}><Icon className="h-3.5 w-3.5" />{(((para - de) / (de || 1)) * 100).toFixed(1).replace(".", ",")}%</span>;
};

export function AvisoTabela({ lid, org, autoOpen }) {
  const [a, setA] = useState(null);
  const [open, setOpen] = useState(false);
  useEffect(() => {
    setA(null);
    if (lid) api.get("/avisos-tabela", { params: { loteamento_id: lid } }).then((r) => { setA(r.data); if (autoOpen && r.data) setOpen(true); });
  }, [lid, autoOpen]);
  if (!a || (!a.resumo.mudou && !a.resumo.saiu && (a.versao === 1 || !a.resumo.novos))) return null;
  const r = a.resumo;
  return (
    <>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900" data-testid="aviso-tabela-banner">
        <p className="flex items-center gap-2"><BellRing className="h-4 w-4" />
          <span>Tabela v{a.versao} em vigor desde {fmtDate(a.vigencia_inicio)}: <strong data-testid="aviso-tabela-mudou">{r.mudou}</strong> lote(s) mudaram de preço{r.novos ? `, ${r.novos} novo(s)` : ""}{r.saiu ? `, ${r.saiu} saíram` : ""}.</span></p>
        <Button size="sm" variant="outline" className="border-amber-400 bg-white" onClick={() => setOpen(true)} data-testid="aviso-tabela-ver-btn">Ver mudanças</Button>
      </div>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-h-[80vh] overflow-y-auto" data-testid="aviso-tabela-dialog">
          <DialogHeader><DialogTitle>O que mudou na tabela v{a.versao}</DialogTitle></DialogHeader>
          {a.mudou.length ? (
            <table className="w-full text-sm">
              <thead><tr className="text-left text-xs uppercase text-muted-foreground"><th className="py-1">{org} / Lote</th><th>De</th><th>Para</th><th>Variação</th></tr></thead>
              <tbody>{a.mudou.map((m) => { const [q, l] = m.lote.split("|"); return (
                <tr key={m.lote} className="border-t" data-testid={`aviso-row-${q}-${l}`}><td className="py-1.5">{q} / {l}</td><td className="tabular text-muted-foreground line-through">{brl(m.de)}</td><td className="tabular font-semibold">{brl(m.para)}</td><td><Delta de={m.de} para={m.para} /></td></tr>); })}</tbody>
            </table>
          ) : <p className="text-sm text-muted-foreground">Nenhum lote mudou de preço nesta tabela.</p>}
          {a.novos.length > 0 && <p className="text-sm"><strong>Novos:</strong> {a.novos.map((k) => k.replace("|", "/")).join(", ")}</p>}
          {a.saiu.length > 0 && <p className="text-sm"><strong>Saíram da tabela:</strong> {a.saiu.map((k) => k.replace("|", "/")).join(", ")}</p>}
        </DialogContent>
      </Dialog>
    </>
  );
}

export const PrecoBadge = ({ l }) => (l.preco_tabela_id && l.preco_tabela_id === l.tabela_id && l.preco_anterior != null
  ? <span className={`mt-1 flex items-center gap-0.5 text-[10px] font-semibold ${l.valor_final > l.preco_anterior ? "text-red-700" : "text-emerald-700"}`} data-testid={`preco-alterado-${l.quadra}-${l.lote}`}>
      {l.valor_final > l.preco_anterior ? <ArrowUpRight className="h-3 w-3" /> : <ArrowDownRight className="h-3 w-3" />}antes {brl(l.preco_anterior)}</span> : null);
