import { useEffect, useState } from "react";
import { api } from "@/src/api";
import { norm } from "@/src/buscaSistema";

// Mesmas constantes do web (frontend/src/lib/leads.js), com as cores em valores RN.
type Tone = { label: string; bg: string; border: string; text: string; dot?: string };
export const LEAD_STATUS: Record<string, Tone> = {
  novo: { label: "Novo", bg: "#FFFBEB", border: "#FBBF24", text: "#78350F" },
  atribuido: { label: "Atribuído", bg: "#F0F9FF", border: "#7DD3FC", text: "#0C4A6E" },
  em_atendimento: { label: "Em atendimento", bg: "#F5F3FF", border: "#C4B5FD", text: "#4C1D95" },
  agendado: { label: "Agendado", bg: "#EFF6FF", border: "#60A5FA", text: "#1E3A8A" },
  convertido: { label: "Convertido em cliente", bg: "#ECFDF5", border: "#34D399", text: "#064E3B" },
  perdido: { label: "Perdido", bg: "#F5F5F4", border: "#D6D3D1", text: "#57534E" },
  vencido: { label: "Vencido", bg: "#FEF2F2", border: "#EF4444", text: "#7F1D1D" },
};
export const AG_STATUS: Record<string, Tone> = {
  agendado: { label: "Agendado", bg: "#DBEAFE", border: "#3B82F6", text: "#1E3A8A", dot: "#3B82F6" },
  confirmado: { label: "Confirmado", bg: "#ECFCCB", border: "#84CC16", text: "#365314", dot: "#84CC16" },
  visitou: { label: "Visitou", bg: "#D1FAE5", border: "#059669", text: "#064E3B", dot: "#059669" },
  no_show: { label: "Não compareceu", bg: "#FEE2E2", border: "#EF4444", text: "#7F1D1D", dot: "#EF4444" },
  remarcado: { label: "Remarcou", bg: "#FFEDD5", border: "#F97316", text: "#7C2D12", dot: "#F97316" },
};
export const AG_TIPOS: Record<string, string> = { ligacao: "Ligação", visita: "Visita ao loteamento", reuniao: "Reunião", retorno: "Retorno" };
export const ORIGENS = ["Indicação", "Instagram", "Facebook", "Google", "Placa/Plantão", "Site", "WhatsApp", "Portal", "Outros"];
const PALETA = ["#0ea5e9", "#a855f7", "#f59e0b", "#14b8a6", "#ec4899", "#6366f1", "#84cc16", "#f43f5e", "#06b6d4", "#d97706"];
export const corDe = (id?: string) => PALETA[[...(id || "")].reduce((a, c) => a + c.charCodeAt(0), 0) % PALETA.length];
export const pad = (n: number) => String(n).padStart(2, "0");
export const hhmm = (iso: string) => { const d = new Date(iso); return `${pad(d.getHours())}:${pad(d.getMinutes())}`; };
/** Data ISO (aaaa-mm-dd) + hora local HH:MM → ISO UTC, como o web. */
export const toIso = (d: string, t?: string) => { const [y, m, dd] = d.split("-").map(Number); const [h, mi] = (t || "09:00").split(":").map(Number); return new Date(y, m - 1, dd, h || 0, mi || 0).toISOString(); };
export const validTime = (t: string) => /^([01]\d|2[0-3]):[0-5]\d$/.test(t || "");
export const dayKey = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
export const sod = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate());
export const addD = (d: Date, n: number) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);

export function useProdutos() {
  const [p, setP] = useState<any[]>([]);
  useEffect(() => { api.get("/produtos").then(setP).catch(() => {}); }, []);
  return p;
}
export const produtoResumo = (produto: any, produtos: any[]) =>
  !produto || produto.modo !== "focado" ? "Todos os produtos" : `Focado: ${produto.itens.map((i: string) => produtos.find((p) => p.id === i)?.nome || i).join(", ")}`;

// Mesma regra da Consulta de leads (backend/busca_lead.py): parte do nome, sem acento e em qualquer ordem, ou trecho do telefone com ou sem máscara.
export const casaLead = (l: any, busca: string) => {
  const q = busca.trim();
  const dg = (x: any) => String(x || "").replace(/\D/g, "");
  const tel = dg(l.telefone);
  const nome = norm(l.nome);
  if (!/[\p{L}\d]/u.test(q)) return true;
  if (!/\p{L}/u.test(q)) {
    let d = dg(q);
    if (d.startsWith("55") && (d.length === 12 || d.length === 13 || q.startsWith("+"))) d = d.slice(2);
    if (d.startsWith("0") && (d.length === 11 || d.length === 12)) d = d.slice(1);
    const vs = [d];
    if (d.length === 11 && d[2] === "9") vs.push(d.slice(0, 2) + d.slice(3));
    if (d.length === 10) vs.push(`${d.slice(0, 2)}9${d.slice(2)}`);
    return vs.some((v) => tel.includes(v)) || nome.includes(q);
  }
  return norm(q).split(/\s+/).every((t) => nome.includes(t) || (!/\p{L}/u.test(t) && !!dg(t) && tel.includes(dg(t))));
};
