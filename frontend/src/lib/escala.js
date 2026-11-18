export const DIAS = ["Dom", "Seg", "Ter", "Qua", "Qui", "Sex", "Sáb"];
export const DIAS_LONGO = ["Domingo", "Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado"];
export const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
export const parse = (s) => { const [y, m, d] = s.split("-").map(Number); return new Date(y, m - 1, d); };
export const addDays = (s, n) => { const d = parse(s); d.setDate(d.getDate() + n); return iso(d); };
export const br = (s) => (s ? s.split("-").reverse().join("/") : "");
export const diaSemana = (s) => DIAS[parse(s).getDay()];
export const hoje = () => iso(new Date());
export const inicioSemana = (s) => { const d = parse(s); d.setDate(d.getDate() - ((d.getDay() + 6) % 7)); return iso(d); };
export const range = (a, b) => { const out = []; for (let d = a; d <= b; d = addDays(d, 1)) out.push(d); return out; };
export const fimMes = (s) => { const d = parse(s); return iso(new Date(d.getFullYear(), d.getMonth() + 1, 0)); };
export const inicioMes = (s) => s.slice(0, 8) + "01";
export const descPl = (p) => `${p.local_nome} · ${diaSemana(p.data)} ${br(p.data)} · ${p.periodo_nome} (${p.inicio}–${p.fim})`;
export const SOL_TIPOS = { mudar_dia: "Mudar dia/período", mudar_local: "Mudar local", folga: "Folga/indisponibilidade", extra: "Plantão extra", regra: "Alterar regra fixa/recorrente", outro: "Outro" };
export const SOL_STATUS = { pendente: "Pendente", atendida: "Atendida", parcial: "Atendida parcialmente", nao_atendida: "Não atendida", cancelada: "Cancelada" };
export const TROCA_STATUS = { pendente: "Pendente", aguardando_gerente: "Aguardando gerente", concluida: "Concluída", recusada: "Recusada", cancelada: "Cancelada" };
export const TROCA_TIPO = { troca: "Troca", cessao: "Cessão", oferta: "Oferta a todos", vaga: "Vaga por ausência" };

// Apresentação da escala: só o primeiro nome; se dois corretores tiverem o mesmo, acrescenta a inicial do sobrenome.
export const nomesCurtos = (nomes) => {
  const cheios = [...new Set(nomes.filter(Boolean).map((n) => n.trim()))];
  const pri = (n) => n.split(/\s+/)[0];
  const cont = {};
  cheios.forEach((n) => { cont[pri(n).toLowerCase()] = (cont[pri(n).toLowerCase()] || 0) + 1; });
  const out = {};
  cheios.forEach((n) => { const p = n.split(/\s+/); out[n] = cont[p[0].toLowerCase()] > 1 && p.length > 1 ? `${p[0]} ${p[p.length - 1][0]}.` : p[0]; });
  return (n) => (n ? out[n.trim()] || n.trim().split(/\s+/)[0] : n);
};
