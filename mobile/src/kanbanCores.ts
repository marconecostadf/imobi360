// Kanban colorido: cor translúcida conforme o momento do lead (verde = novo, vermelho = vencido).
export const CORES_KANBAN = {
  vencido: { rot: "Vencido / atrasado", web: "bg-red-500/15 border-red-300", rn: ["rgba(239,68,68,0.14)", "rgba(239,68,68,0.45)"] },
  hoje: { rot: "Vence hoje", web: "bg-yellow-400/20 border-yellow-300", rn: ["rgba(250,204,21,0.20)", "rgba(202,138,4,0.45)"] },
  novo: { rot: "Novo", web: "bg-emerald-500/15 border-emerald-300", rn: ["rgba(16,185,129,0.14)", "rgba(16,185,129,0.45)"] },
  em_contato: { rot: "Em contato", web: "bg-sky-500/15 border-sky-300", rn: ["rgba(14,165,233,0.14)", "rgba(14,165,233,0.45)"] },
  visita_agendada: { rot: "Visita agendada", web: "bg-indigo-500/15 border-indigo-300", rn: ["rgba(99,102,241,0.14)", "rgba(99,102,241,0.45)"] },
  visitou: { rot: "Visitou", web: "bg-teal-500/15 border-teal-300", rn: ["rgba(20,184,166,0.14)", "rgba(20,184,166,0.45)"] },
  em_negociacao: { rot: "Em negociação", web: "bg-orange-500/15 border-orange-300", rn: ["rgba(249,115,22,0.14)", "rgba(249,115,22,0.45)"] },
  proposta: { rot: "Proposta", web: "bg-violet-500/15 border-violet-300", rn: ["rgba(139,92,246,0.14)", "rgba(139,92,246,0.45)"] },
  vendido: { rot: "Vendido", web: "bg-fuchsia-500/15 border-fuchsia-300", rn: ["rgba(217,70,239,0.14)", "rgba(217,70,239,0.45)"] },
  outra: { rot: "Outras situações", web: "bg-slate-500/10 border-slate-300", rn: ["rgba(100,116,139,0.10)", "rgba(100,116,139,0.40)"] },
};

export function momentoLead(ld: any): keyof typeof CORES_KANBAN {
  const esgotado = ld.timer_restante_s === 0 && !ld.timer_pausado;
  if (ld.followup_cor === "vermelho" || esgotado) return "vencido";
  if (ld.followup_cor === "amarelo") return "hoje";
  return (ld.crm_etapa in CORES_KANBAN ? ld.crm_etapa : "outra") as keyof typeof CORES_KANBAN;
}
