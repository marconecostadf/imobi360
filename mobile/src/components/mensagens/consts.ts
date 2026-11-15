import { BASE } from "@/src/api";
import { isoToBR } from "@/src/format";

export const AG: [string, string][] = [["aniversario", "Aniversário (automático)"], ["datas", "Datas marcadas no calendário"], ["dia_mes", "Dia do mês"], ["dia_semana", "Dia da semana"], ["unica", "Única / enviar agora"]];
export const SEM = ["Dom", "Seg", "Ter", "Qua", "Qui", "Sex", "Sáb"];
export const PERFIS = ["CORRETOR", "SDR", "SUPERVISOR", "GERENTE"];
export const TIPOS_CLI: [string, string][] = [["promocional", "Promocional"], ["aniversario", "Aniversário"], ["natal", "Natal"], ["ano_novo", "Ano Novo"]];
export const VARS: Record<string, string> = { equipe: "{NOME} {PRIMEIRO_NOME} {DATA} {EQUIPE}", clientes: "{NOME_CLIENTE} {PRIMEIRO_NOME} {NOME_CORRETOR} {TELEFONE_CORRETOR} {LOTEAMENTO} {PRIMEIRO_NOME_USUARIO} {CARGO_USUARIO}" };
export const NOVA = (publico: string) => ({ publico, titulo: "", texto: "", fotos: [] as string[], link: "", tipo_cliente: "promocional", destinatarios: { modo: "todos" } as any,
  agendamento: { tipo: "unica" } as any, horario: "09:00", vigencia_ini: "", vigencia_fim: "", status: "ativa", canais: { app: true, email: true, whatsapp: true } });

export const fotoUrl = (id: string) => `${BASE}/api/public/msg-foto/${id}`;
/** Datas do calendário: "aaaa-mm-dd" (só aquele dia) ou "mm-dd" (todo ano). */
export const dataLabel = (x: string) => (x.length === 5 ? `${x.slice(3)}/${x.slice(0, 2)} (todo ano)` : isoToBR(x));
export const toggle = <T,>(arr: T[] | undefined, v: T) => ((arr || []).includes(v) ? (arr || []).filter((x) => x !== v) : [...(arr || []), v]);

export function agTxt(m: any) {
  const a = m.agendamento || {};
  const unica = a.agora ? "Enviar agora" : `Única: ${isoToBR((a.data || "").slice(0, 10))} ${(a.data || "").slice(11, 16)}`.trim();
  return ({ aniversario: "Aniversário", datas: `Datas: ${(a.datas || []).map(dataLabel).join(", ")}`, dia_mes: `Todo dia ${(a.dias_mes || []).join(", ")}`,
    dia_semana: `Toda ${(a.dias_semana || []).map((d: number) => SEM[d]).join(", ")}`, unica } as Record<string, string>)[a.tipo] || "";
}
