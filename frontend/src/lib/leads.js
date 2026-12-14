export const LEAD_STATUS = {
  novo: { label: "Novo", cls: "bg-amber-50 border-amber-400 text-amber-900" },
  atribuido: { label: "Atribuído", cls: "bg-sky-50 border-sky-300 text-sky-900" },
  em_atendimento: { label: "Em atendimento", cls: "bg-violet-50 border-violet-300 text-violet-900" },
  agendado: { label: "Agendado", cls: "bg-blue-50 border-blue-400 text-blue-900" },
  convertido: { label: "Convertido em cliente", cls: "bg-emerald-50 border-emerald-400 text-emerald-900" },
  perdido: { label: "Perdido", cls: "bg-stone-100 border-stone-300 text-stone-600" },
  vencido: { label: "Vencido", cls: "bg-red-50 border-red-500 text-red-900" },
};
// Situações que o lead pode ter mas que não aparecem nos filtros/edição (triagem SDR, descarte pendente etc.).
const LEAD_STATUS_EXTRA = {
  triagem: { label: "Triagem SDR", cls: "bg-orange-50 border-orange-400 text-orange-900" },
  aguardando_descarte: { label: "Aguardando descarte", cls: "bg-stone-100 border-stone-400 text-stone-700" },
  atendimento: { label: "Em atendimento", cls: "bg-violet-50 border-violet-300 text-violet-900" },
};
// Nunca devolve undefined: uma situação desconhecida não pode derrubar a tela (tela branca).
export const leadStatus = (s) => LEAD_STATUS[s] || LEAD_STATUS_EXTRA[s] || { label: s ? String(s).replace(/_/g, " ") : "-", cls: "bg-secondary border-border text-foreground" };
export const AG_STATUS = {
  agendado: { label: "Agendado", cls: "bg-blue-100 border-blue-500 text-blue-900", dot: "#3b82f6" },
  confirmado: { label: "Confirmado", cls: "bg-lime-100 border-lime-500 text-lime-900", dot: "#84cc16" },
  visitou: { label: "Visitou", cls: "bg-emerald-100 border-emerald-600 text-emerald-900", dot: "#059669" },
  no_show: { label: "Não compareceu", cls: "bg-red-100 border-red-500 text-red-900", dot: "#ef4444" },
  remarcado: { label: "Remarcou", cls: "bg-orange-100 border-orange-500 text-orange-900", dot: "#f97316" },
  cancelado: { label: "Cancelado", cls: "bg-slate-100 border-slate-400 text-slate-600 line-through", dot: "#94a3b8" },
};
// Status desconhecido não pode derrubar a tela (ex.: agendamento antigo com status fora da lista).
export const agStatus = (s) => AG_STATUS[s] || { label: s || "—", cls: "bg-slate-100 border-slate-400 text-slate-700", dot: "#94a3b8" };
export const AG_TIPOS = { ligacao: "Ligação", visita: "Visita ao loteamento", reuniao: "Reunião", retorno: "Retorno" };
export const ORIGENS = ["Indicação", "Instagram", "Facebook", "Google", "Placa/Plantão", "Site", "WhatsApp", "Portal", "Outros"];
const PALETA = ["#0ea5e9", "#a855f7", "#f59e0b", "#14b8a6", "#ec4899", "#6366f1", "#84cc16", "#f43f5e", "#06b6d4", "#d97706"];
export const corDe = (id) => PALETA[[...(id || "")].reduce((a, c) => a + c.charCodeAt(0), 0) % PALETA.length];
export const pad = (n) => String(n).padStart(2, "0");
export const localInput = (iso) => { const d = new Date(iso); return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`; };
export const hhmm = (iso) => { const d = new Date(iso); return `${pad(d.getHours())}:${pad(d.getMinutes())}`; };
