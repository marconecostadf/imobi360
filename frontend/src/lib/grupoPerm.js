// Grupo/menu de cada permissão (prefixo da chave)
const G = { painel: "Painel", espelho: "Espelho", leads: "Leads", agenda: "Agenda", escala: "Escala de plantões", roleta: "Roleta", solicitacoes: "Solicitações", orcamento: "Simulações",
  reserva: "Reservas", propostas: "Propostas", vendas: "Vendas", boletos: "Boletos", comissoes: "Comissões", imoveis: "Imóveis de terceiros", pessoas: "Clientes e Proprietários",
  crm: "Meu CRM", followup: "Follow-up", avaliacoes: "Avaliações", chaves: "Chaves e Materiais", materiais: "Chaves e Materiais", loteamentos: "Produtos", produtos: "Produtos",
  tabelas: "Tabelas de preços", usuarios: "Usuários", equipe: "Minha equipe", mensagens: "Mensagens", extracao: "Extração", notificacoes: "Atividades", config: "Configurações",
  versoes: "Versões do App", integracoes: "Integrações", importacao: "Importação", modelos_doc: "Modelos de documentos", sdr: "SDR / Roleta" };
export const grupoPerm = (k) => G[k.split(".")[0]] || k.split(".")[0].replace(/_/g, " ");
