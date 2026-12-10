// Catálogo das opções do sistema para "BUSCAR NO SISTEMA" (menus + ações principais), filtrado pelas permissões do usuário
export const norm = (s) => String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
// singular/plural: "permissoes"/"permissao", "acoes"/"acao", "escalas"/"escala"
const raiz = (s) => norm(s).replace(/(oes|aes|ao)\b/g, "ao").replace(/s\b/g, "");

const A = (label, caminho, to, perm, kw = "") => ({ label, caminho, to, perm, kw });
export const ACOES = [
  A("Nova proposta", "Propostas › Nova proposta", "/propostas", "propostas.emitir", "emitir contrato venda"),
  A("Nova simulação", "Simulações › Nova simulação", "/orcamentos", "orcamento.criar", "orcamento simulacao"),
  A("Importar planilha", "Meu CRM › Importar planilha", "/meu-crm", "leads.importar", "importacao excel csv leads"),
  A("Novo agendamento", "Agenda › Novo agendamento", "/agenda", "agenda.ver", "visita ligacao"),
  A("Minha escala", "Escalas › Minha escala", "/escala?aba=minha", "escala.ver", "plantao"),
  A("Escala geral", "Escalas › Escala geral", "/escala?aba=geral", ["escala.ver", "escala.geral"], "plantao"),
  A("Montar escala", "Escalas › Montar escala", "/escala?aba=montar", "escala.gerenciar", "gerar plantao"),
  A("Editar escala manualmente", "Escalas › Editar escala manualmente", "/escala?aba=editar", "escala.gerenciar", "substituir retirar plantao"),
  A("Avisos de plantão", "Escalas › Avisos de plantão", "/escala?aba=avisos", "escala.avisos", "lembrete"),
  A("Locais e parâmetros da escala", "Escalas › Locais e parâmetros", "/escala?aba=locais", "escala.gerenciar", "local plantao"),
  A("Permissões / Perfis de acesso", "Configurações › Permissões", "/configuracoes?aba=perm", "config.gerenciar", "permissao acesso perfil funcoes"),
  A("Fileiras do Kanban", "Configurações › Fileiras do Kanban", "/configuracoes?aba=fileiras", "crm.fileiras", "colunas crm"),
  A("Follow-up padrão", "Configurações › Follow-up padrão", "/configuracoes?aba=followup", "followup.config", "funil"),
  A("Mensagens WhatsApp", "Configurações › Mensagens WhatsApp", "/configuracoes?aba=mensagens", "config.gerenciar", "modelos"),
  A("Importação e termômetro", "Configurações › Importação e termômetro", "/configuracoes?aba=importacao", "importacao.config", "planilha"),
  A("Meu perfil", "Perfil › Meu perfil", "/perfil", [], "senha foto whatsapp"),
];

export function opcoes(nav, ok) {
  return [...nav.map((n) => ({ label: n.label, caminho: n.label, to: n.to, perm: n.perm, kw: "" })), ...ACOES].filter((o) => ok(o));
}

export const buscar = (lista, q) => {
  const t = norm(q).trim();
  if (t.length < 2) return [];
  const r = raiz(t);
  return lista.filter((o) => { const x = `${o.label} ${o.caminho} ${o.kw}`; return norm(x).includes(t) || raiz(x).includes(r); }).slice(0, 12);
};
