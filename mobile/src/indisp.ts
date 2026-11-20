import { br, DIAS } from "@/src/escala";

// Mesma regra do backend (escala_regras.restrito). Espelho de frontend/src/lib/indisp.js
export const turnoPer = (p: any) => (["manha", "tarde", "outro"].includes(p.turno) ? p.turno : p.inicio < "12:00" && p.fim <= "14:00" ? "manha" : p.inicio >= "12:00" && p.inicio < "18:00" && p.fim <= "19:00" ? "tarde" : null);
export const TIPOS: Record<string, string> = { semana: "Dias da semana", periodo: "Período", datas: "Datas específicas" };
export const TURNOS: Record<string, string> = { dia: "Dia todo", manha: "Somente manhã", tarde: "Somente tarde" };
const wd = (d: string) => new Date(`${d}T12:00:00`).getDay();

export function bateData(r: any, d: string) {
  const t = r.tipo || "semana";
  if (t === "datas") return (r.datas || []).includes(d);
  if ((r.inicio && d < r.inicio) || (r.fim && d > r.fim)) return false;
  return t === "periodo" || (r.dias || []).includes(wd(d));
}

export const indisponivel = (rs: any[], d: string, localId: string, turno?: string | null) => (rs || []).find((r: any) => r.status === "aprovada" && bateData(r, d)
  && (!r.locais?.length || r.locais.includes(localId)) && ((r.turno || "dia") === "dia" || !turno || r.turno === turno));

export function descIndisp(r: any) {
  const t = r.tipo || "semana";
  const q = t === "datas" ? (r.datas || []).map((d: string) => br(d)).join(", ")
    : t === "periodo" ? `de ${br(r.inicio)} a ${br(r.fim)}`
      : `${(r.dias || []).map((d: number) => DIAS[d]).join(", ")}${r.inicio || r.fim ? ` (${r.inicio ? `de ${br(r.inicio)}` : ""}${r.fim ? ` até ${br(r.fim)}` : ""})` : ""}`;
  return `${TIPOS[t]}: ${q}${(r.turno || "dia") !== "dia" ? ` · ${TURNOS[r.turno].toLowerCase()}` : ""}`;
}

export function situacao(r: any, hoje: string) {
  const fim = (r.tipo || "semana") === "datas" ? [...(r.datas || [])].sort().pop() : r.fim;
  const ini = (r.tipo || "semana") === "datas" ? [...(r.datas || [])].sort()[0] : r.inicio;
  if (fim && fim < hoje) return "encerradas";
  if (ini && ini > hoje) return "futuras";
  return "vigentes";
}
