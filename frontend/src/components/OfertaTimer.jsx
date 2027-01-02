import { useEffect, useRef, useState } from "react";
import { Timer } from "lucide-react";
import { timerCor } from "@/components/LeadTimer";

/** Segundos que faltam para aceitar o lead da roleta (restante_s vem do servidor). onFim: chamado uma vez, ao zerar. */
export function useRestante(oferta, onFim) {
  const [rest, setRest] = useState(oferta.restante_s);
  const fim = useRef(onFim);
  fim.current = onFim;
  useEffect(() => {
    const t0 = Date.now();
    const calc = () => Math.max(oferta.restante_s - (Date.now() - t0) / 1000, 0);
    setRest(calc());
    if (oferta.restante_s <= 0) return undefined;
    const i = setInterval(() => { const r = calc(); setRest(r); if (r <= 0) { clearInterval(i); fim.current?.(); } }, 1000);
    return () => clearInterval(i);
  }, [oferta]);
  return rest;
}

const CLS = { verde: "bg-emerald-600", amarelo: "bg-amber-500", vermelho: "bg-red-600 animate-pulse", vencido: "bg-red-700" };

/** Contagem regressiva do prazo para aceitar (Roleta → Prazo para aceitar). */
export default function OfertaTimer({ rest, total, testid }) {
  const s = Math.ceil(rest);
  return (
    <div className={`flex w-28 flex-col items-center rounded-xl px-2 py-1.5 text-white ${CLS[timerCor(rest, total || 1)]}`} role="timer" data-testid={testid}>
      {rest <= 0 ? <span className="py-1.5 text-center text-xs font-bold uppercase">Tempo esgotado</span> : <>
        <span className="flex items-center gap-1 font-mono text-2xl font-bold leading-none tabular"><Timer className="h-4 w-4" />{String(Math.floor(s / 60)).padStart(2, "0")}:{String(s % 60).padStart(2, "0")}</span>
        <span className="mt-0.5 text-[10px] font-semibold uppercase">para aceitar</span></>}
    </div>
  );
}
