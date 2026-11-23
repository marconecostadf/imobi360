import { useState } from "react";
import { CalendarClock } from "lucide-react";
import { Button } from "@/components/ui/button";
import { DateInput } from "@/components/Inputs";
import { acharParte } from "@/components/ParcelasImob";
import { aplicarDia, comDia, diasDe, erroData, hojeISO, listaBase, pad, proxPermitido } from "@/lib/datasPlano";

// Topo do plano de pagamento: DIA DE VENCIMENTO + 1ª parcela após o ato → mesmo dia em todas as parcelas (loteadora e imobiliária) e no financiamento.
export default function DatasPlano({ res, regras, f, setF }) {
  const hoje = hojeISO();
  const dias = diasDe(regras);
  const [aviso, setAviso] = useState("");
  const [erro, setErro] = useState("");
  const pLot = acharParte(res, regras, "lot");
  const pImob = acharParte(res, regras, "imob");
  if (!pLot && !pImob) return null;
  const lot = listaBase(pLot, f.parcelas_lot);
  const imob = listaBase(pImob, f.parcelas_imob);
  const ref = lot.length > inicioDe(lot) ? lot : imob;
  const primeiraAtual = f.primeiro_vencimento || ref[inicioDe(ref)]?.vencimento || proxPermitido(hoje, dias);
  const diaAtual = Number(f.dia_vencimento || primeiraAtual.split("-")[2]);
  function inicioDe(l) { return l[0] && (l[0].vencimento || "") <= hoje ? 1 : 0; }
  const aplicar = (dia, primeira, sobrescrever = false) => {
    const e = erroData(primeira, 1, dias, hoje);
    if (e) { setErro(e); return; }
    setErro("");
    const o = { dia, primeira, hoje, sobrescrever };
    setF({ ...f, dia_vencimento: dia, primeiro_vencimento: primeira, ...(pLot ? { parcelas_lot: aplicarDia(lot, o) } : {}), ...(pImob && !pImob.datas_urba ? { parcelas_imob: aplicarDia(imob, o) } : {}) });
    setAviso(`Datas atualizadas com o dia ${pad(dia)} em todas as parcelas`);
  };
  const reaplicar = () => {
    const temAjuste = [...lot, ...imob].some((x) => x.data_ajustada);
    aplicar(diaAtual, primeiraAtual, temAjuste && window.confirm("Sobrescrever também as datas ajustadas manualmente?"));
  };
  return (
    <div className="mt-4 rounded-xl border bg-secondary/40 p-4" data-testid="datas-plano">
      <p className="mb-2 flex items-center gap-2 text-sm font-semibold"><CalendarClock className="h-4 w-4" />Datas do plano de pagamento</p>
      <div className="flex flex-wrap items-end gap-3">
        <label className="text-xs font-semibold">DIA DE VENCIMENTO
          <select className="mt-1 block rounded border px-2 py-1.5 text-sm" value={diaAtual} onChange={(e) => { const d = Number(e.target.value); aplicar(d, comDia(primeiraAtual, d, hoje)); }} data-testid="datas-plano-dia">
            {(dias.length ? dias : Array.from({ length: 31 }, (_, i) => i + 1)).map((d) => <option key={d} value={d}>{pad(d)}</option>)}
          </select></label>
        <div className="text-xs font-semibold">1ª PARCELA APÓS O ATO<DateInput value={primeiraAtual} onChange={(v) => v && aplicar(Number(v.split("-")[2]), v)} testid="datas-plano-primeira" /></div>
        <Button size="sm" variant="outline" type="button" onClick={reaplicar} data-testid="datas-plano-reaplicar">Reaplicar o mesmo dia em todas</Button>
      </div>
      <p className="mt-2 text-xs text-muted-foreground">Dias permitidos: {dias.length ? dias.map(pad).join(", ") : "livre"} · ato na data da proposta · anuais/intermediárias ano a ano no mesmo dia · o financiamento segue o mesmo dia.</p>
      {erro && <p className="mt-1 text-sm font-semibold text-red-600" data-testid="datas-plano-erro">{erro}</p>}
      {aviso && !erro && <p className="mt-1 text-xs text-emerald-700" data-testid="datas-plano-aviso">{aviso}</p>}
    </div>
  );
}
