import { useEffect, useState } from "react";

const fmt = (s) => `${String(Math.floor(s / 3600)).padStart(2, "0")}:${String(Math.floor((s % 3600) / 60)).padStart(2, "0")}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

export const timerCor = (rest, total) => (rest <= 0 ? "vencido" : rest / total > 0.5 ? "verde" : rest / total > 0.2 ? "amarelo" : "vermelho");

export default function LeadTimer({ l, testid }) {
  const [rest, setRest] = useState(l.timer_restante_s);
  useEffect(() => {
    setRest(l.timer_restante_s);
    if (l.timer_restante_s == null || l.timer_pausado) return undefined;
    const t0 = Date.now();
    const i = setInterval(() => setRest(Math.max(l.timer_restante_s - (Date.now() - t0) / 1000, 0)), 1000);
    return () => clearInterval(i);
  }, [l.timer_restante_s, l.timer_pausado]);
  if (l.status === "vencido") return <span className="rounded-full bg-red-600 px-2 py-0.5 text-[11px] font-bold uppercase text-white" data-testid={testid}>Vencido</span>;
  if (rest == null) return null;
  const c = timerCor(rest, l.timer_total_s);
  const cls = { verde: "bg-emerald-600", amarelo: "bg-amber-500", vermelho: "bg-red-600 animate-pulse", vencido: "bg-red-700" }[c];
  return <span className={`rounded-full px-2 py-0.5 font-mono text-[11px] font-bold text-white tabular ${cls}`} data-testid={testid} title={l.timer_inicia_em ? `Horário noturno: começa a contar em ${new Date(l.timer_inicia_em).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" })}` : l.timer_pausado ? "Pausado fora do horário" : "Tempo para atender"}>{fmt(rest)}{l.timer_inicia_em ? ` · inicia ${new Date(l.timer_inicia_em).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}` : l.timer_pausado ? " ⏸" : ""}</span>;
}
