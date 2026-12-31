// Utilitários da escala de plantões (espelho de frontend/src/lib/escala.js).
export const DIAS = ["Dom", "Seg", "Ter", "Qua", "Qui", "Sex", "Sáb"];
export const DIAS_LONGO = ["Domingo", "Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado"];
const p2 = (n: number) => String(n).padStart(2, "0");
export const iso = (d: Date) => `${d.getFullYear()}-${p2(d.getMonth() + 1)}-${p2(d.getDate())}`;
export const parse = (s: string) => { const [y, m, d] = s.split("-").map(Number); return new Date(y, m - 1, d); };
export const addDays = (s: string, n: number) => { const d = parse(s); d.setDate(d.getDate() + n); return iso(d); };
export const br = (s?: string | null) => (s ? s.split("-").reverse().join("/") : "");
export const diaSemana = (s: string) => DIAS[parse(s).getDay()];
export const hoje = () => iso(new Date());
export const inicioSemana = (s: string) => { const d = parse(s); d.setDate(d.getDate() - ((d.getDay() + 6) % 7)); return iso(d); };
export const range = (a: string, b: string) => { const out: string[] = []; for (let d = a; d <= b; d = addDays(d, 1)) out.push(d); return out; };
export const fimMes = (s: string) => { const d = parse(s); return iso(new Date(d.getFullYear(), d.getMonth() + 1, 0)); };
export const inicioMes = (s: string) => s.slice(0, 8) + "01";
export const addMonths = (s: string, n: number) => { const d = parse(s); d.setMonth(d.getMonth() + n); return iso(d); };
export const descPl = (p: any) => `${p.local_nome} · ${diaSemana(p.data)} ${br(p.data)} · ${p.periodo_nome} (${p.inicio}–${p.fim})`;
export const SOL_TIPOS: Record<string, string> = { mudar_dia: "Mudar dia/período", mudar_local: "Mudar local", folga: "Folga/indisponibilidade", extra: "Plantão extra", regra: "Alterar regra fixa/recorrente", outro: "Outro" };
export const SOL_STATUS: Record<string, string> = { pendente: "Pendente", atendida: "Atendida", parcial: "Atendida parcialmente", nao_atendida: "Não atendida", cancelada: "Cancelada" };
export const TROCA_STATUS: Record<string, string> = { pendente: "Pendente", aguardando_gerente: "Aguardando gerente", concluida: "Concluída", recusada: "Recusada", cancelada: "Cancelada" };
export const TROCA_TIPO: Record<string, string> = { troca: "Troca", cessao: "Cessão", oferta: "Oferta a todos", vaga: "Vaga por ausência" };
export const opts = (list: any[], label = (x: any) => x.nome || x.name) => list.map((x) => ({ value: x.id, label: label(x) }));

// Apresentação da escala: só o primeiro nome; se dois corretores tiverem o mesmo, acrescenta a inicial do sobrenome.
export const nomesCurtos = (nomes: (string | null | undefined)[]) => {
  const cheios = [...new Set((nomes.filter(Boolean) as string[]).map((n) => n.trim()))];
  const pri = (n: string) => n.split(/\s+/)[0];
  const cont: Record<string, number> = {};
  cheios.forEach((n: string) => { cont[pri(n).toLowerCase()] = (cont[pri(n).toLowerCase()] || 0) + 1; });
  const out: Record<string, string> = {};
  cheios.forEach((n: string) => { const p = n.split(/\s+/); out[n] = cont[p[0].toLowerCase()] > 1 && p.length > 1 ? `${p[0]} ${p[p.length - 1][0]}.` : p[0]; });
  return (n?: string | null) => (n ? out[n.trim()] || n.trim().split(/\s+/)[0] : n);
};

// Nome do período (igual ao periodo_nome do servidor) e nome sugerido ao duplicar: troca só o período, se ele fizer parte do nome.
const MESES = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"];
export const periodoNome = (ini: string, fim: string) => {
  const mes = `${MESES[Number(ini.slice(5, 7)) - 1]}/${ini.slice(0, 4)}`;
  if (ini.slice(0, 7) === fim.slice(0, 7)) {
    const [a, b, ult] = [ini.slice(8), fim.slice(8), fimMes(ini).slice(8)];
    if (a === "01" && b === ult) return mes;
    if (a === "01" && b === "15") return `1ª quinzena de ${mes}`;
    if (a === "16" && b === ult) return `2ª quinzena de ${mes}`;
  }
  return `${br(ini).slice(0, 5)} a ${br(fim)}`;
};
export const nomeDuplicada = (e: any, ini: string, fim: string): string => (ini && fim && fim >= ini ? e.nome.replace(periodoNome(e.inicio, e.fim), () => periodoNome(ini, fim)) : e.nome);
