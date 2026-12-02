// Catálogo de "BUSCAR NO SISTEMA" no app (menus + ações principais), filtrado pelas permissões
export const norm = (s: string) => String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
type Op = { label: string; caminho: string; to: string; perm: string | string[]; kw?: string; roles?: string[] };
const O = (label: string, caminho: string, to: string, perm: string | string[], kw = ""): Op => ({ label, caminho, to, perm, kw });

export const OPCOES: Op[] = [
  O("Painel", "Painel", "/", "painel.ver"), O("Espelho", "Espelho", "/espelho", "espelho.ver"), O("Leads", "Leads", "/leads", ["leads.gerenciar", "leads.ver"]),
  O("Agenda", "Agenda", "/agenda", "agenda.ver"), O("Novo agendamento", "Agenda › Novo agendamento", "/agenda", "agenda.ver", "visita ligacao"),
  O("Escala de plantões", "Escalas", "/escala", "escala.ver", "plantao"), O("Minha escala", "Escalas › Minha escala", "/escala?aba=minha", "escala.ver", "plantao"),
  O("Montar escala", "Escalas › Montar escala", "/escala?aba=montar", "escala.gerenciar"), O("Editar escala manualmente", "Escalas › Editar escala manualmente", "/escala?aba=editar", "escala.gerenciar"),
  O("Roleta", "Roleta", "/roleta", ["roleta.gerenciar", "roleta.plantao", "roleta.ordem"]), O("Solicitações", "Solicitações", "/solicitacoes", ["solicitacoes.atender", "orcamento.solicitar"]),
  O("Simulações", "Simulações", "/orcamentos", "orcamento.criar"), O("Nova simulação", "Simulações › Nova simulação", "/orcamento/novo", "orcamento.criar", "simulacao"),
  O("Propostas", "Propostas", "/propostas", "propostas.emitir"), O("Nova proposta", "Propostas › Nova proposta", "/proposta/nova", "propostas.emitir", "contrato venda"),
  O("Reservas", "Reservas", "/reservas", "reserva.criar"), O("Imóveis de terceiros", "Imóveis de terceiros", "/imoveis", "imoveis.ver"),
  O("Clientes e Proprietários", "Clientes e Proprietários", "/pessoas", "pessoas.ver"), O("Meu CRM", "Meu CRM", "/meu-crm", ["leads.gerenciar", "leads.ver"], "kanban"),
  O("Importar planilha", "Meu CRM › Importar planilha", "/meu-crm", "leads.importar", "importacao excel csv"),
  O("Avaliações", "Avaliações", "/avaliacoes", ["leads.gerenciar", "leads.ver"]), O("Chaves e Materiais", "Chaves e Materiais", "/chaves", ["chaves.retirar", "chaves.controle", "materiais.retirar", "materiais.controle"]),
  O("Produtos", "Produtos", "/loteamentos", "loteamentos.ver"), O("Atividades", "Atividades", "/atividades", "notificacoes.ver"),
  O("Minhas Vendas", "Minhas Vendas", "/minhas-vendas", "vendas.minhas"), O("Meus Boletos e Comissões", "Meus Boletos e Comissões", "/meu-extrato", "vendas.minhas"),
  O("Boletos a Gerar", "Boletos a Gerar", "/boletos", ["boletos.solicitar", "boletos.aprovar"]), O("Contas a Pagar – Comissões", "Contas a Pagar", "/contas-a-pagar", "comissoes.gerenciar"),
  O("Minha equipe", "Minha equipe", "/equipe", ["usuarios.resetar_senha", "equipe.editar", "usuarios.gerenciar"]), O("Tabelas de preços", "Tabelas de preços", "/tabelas", "tabelas.gerenciar"),
  O("Usuários e aprovações", "Usuários", "/usuarios", "usuarios.gerenciar"), O("Configurações", "Configurações", "/configuracoes", ["config.gerenciar", "config.equipe"]),
  O("Permissões / Perfis de acesso", "Configurações › Permissões", "/configuracoes", "config.gerenciar", "acesso perfil funcoes"),
  O("Meu perfil", "Perfil › Meu perfil", "/perfil", [], "senha foto whatsapp"), O("Sobre", "Sobre", "/sobre", []),
];

export const visiveis = (can: (p: string) => boolean) => OPCOES.filter((o) => ([] as string[]).concat(o.perm).length === 0 || ([] as string[]).concat(o.perm).some(can));
const raiz = (s: string) => norm(s).replace(/(oes|aes|ao)\b/g, "ao").replace(/s\b/g, "");
export const buscar = (lista: Op[], q: string) => {
  const t = norm(q).trim();
  if (t.length < 2) return [];
  return lista.filter((o) => { const x = `${o.label} ${o.caminho} ${o.kw}`; return norm(x).includes(t) || raiz(x).includes(raiz(t)); }).slice(0, 12);
};
