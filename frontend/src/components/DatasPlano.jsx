import { useState } from "react";
import { CalendarClock } from "lucide-react";
import { Button } from "@/components/ui/button";
import { DateInput } from "@/components/Inputs";
import { acharParte } from "@/components/ParcelasImob";
import { aplicarDia, comDia, diasDe, erroData, hojeISO, listaBase, pad, proxPermitido, toISO } from "@/lib/datasPlano";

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
    setF({ ...f, dia_vencimento: dia, primeiro_vencimento: primeira, data_financiamento: "", ...(pLot ? { parcelas_lot: aplicarDia(lot, o) } : {}), ...(pImob && !pImob.datas_urba ? { parcelas_imob: aplicarDia(imob, o) } : {}) });
    setAviso(`Datas atualizadas com o dia ${pad(dia)}`);
  };
  const fin = f.data_financiamento || toISO(res.data_financiamento || "");
  const setFin = (v) => {
    if (!v) return;
    const lim = toISO(res.ultima_entrada || "");
    const e = lim && v <= lim ? `A data do 1º pagamento do financiamento deve ser posterior à última parcela da entrada/Plano Fácil (${res.ultima_entrada})` : erroData(v, 1, dias, hoje);
    if (e) { setErro(e); return; }
    setErro("");
    setF({ ...f, data_financiamento: v });
    setAviso("Financiamento e anuais a partir da nova data");
  };
  const errFin = (res.erros || []).find((e) => e.includes("1º pagamento do financiamento") || (f.data_financiamento && e.startsWith("Dia não permitido")));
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
        {res.data_financiamento && <div className="text-xs font-semibold">DATA DO 1º PAGAMENTO DO FINANCIAMENTO<DateInput value={fin} onChange={setFin} testid="datas-plano-financiamento" />
          {(f.data_financiamento || (f.data_financiamento !== "" && res.data_financiamento_sugerida && res.data_financiamento !== res.data_financiamento_sugerida)) && <button type="button" className="block text-[10px] font-normal text-primary underline" onClick={() => { setF({ ...f, data_financiamento: "" }); setErro(""); }} data-testid="datas-plano-financiamento-auto">voltar à data calculada</button>}</div>}
        <div className="text-xs font-semibold">1ª PARCELA DA ENTRADA APÓS O ATO<DateInput value={primeiraAtual} onChange={(v) => v && aplicar(Number(v.split("-")[2]), v)} testid="datas-plano-primeira" /></div>
        <Button size="sm" variant="outline" type="button" onClick={reaplicar} data-testid="datas-plano-reaplicar">Reaplicar o dia de vencimento em todas</Button>
      </div>
      <p className="mt-2 text-xs text-muted-foreground">Dias permitidos: {dias.length ? dias.map(pad).join(", ") : "livre"} · ato na data da proposta · entrada mês a mês no dia · Plano Fácil logo após a entrada · 1º pagamento do financiamento no mês seguinte à última parcela da entrada/Plano Fácil · anuais ano a ano no mesmo dia.</p>
      {(erro || errFin) && <p className="mt-1 text-sm font-semibold text-red-600" data-testid="datas-plano-erro">{erro || errFin}</p>}
      {aviso && !erro && <p className="mt-1 text-xs text-emerald-700" data-testid="datas-plano-aviso">{aviso}</p>}
    </div>
  );
}
