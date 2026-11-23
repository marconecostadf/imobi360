# Rodada: Follow-up – canal (ligação/WhatsApp) e resultado, com relatório de efetividade
Contexto: o follow-up padrão (botões Enviar pelo WhatsApp, Ligar, Concluído, Reagendar, Não consegui contato) e o termômetro já existem. Não tocar na roleta.
Pedido do usuário (literal):

No sistema Imobi360, faça o seguinte ajuste (alterar SOMENTE o que está descrito abaixo; não mexer em nenhuma outra rotina, principalmente na roleta):
1. FOLLOW-UP – MARCAR O CANAL (LIGAÇÃO OU WHATSAPP) E O RESULTADO, PARA MEDIR A EFETIVIDADE
REGISTRO DO CANAL
- Ao registrar um follow-up (padrão do Gerente ou do próprio corretor) e também ao registrar um acompanhamento/contato com o lead, incluir o campo obrigatório "CANAL UTILIZADO":
  - LIGAÇÃO;
  - WHATSAPP;
  - (lista editável em Configurações, para incluir outros canais no futuro, ex.: e-mail, presencial).
- Preenchimento automático:
  - ao usar o botão "Enviar pelo WhatsApp" do follow-up → canal = WhatsApp;
  - ao usar o botão "Ligar" → canal = Ligação;
  - o corretor pode alterar antes de concluir.
REGISTRO DO RESULTADO
- Junto com o canal, o campo obrigatório "RESULTADO DO CONTATO":
  - Conversou/respondeu;
  - Não atendeu / sem resposta;
  - Agendou visita;
  - Pediu/enviou orçamento;
  - Sem interesse no momento;
  - Pediu retorno em outra data;
  - (lista editável em Configurações).
- "Não atendeu / sem resposta" mantém a regra atual de reagendar para o dia útil seguinte.
- Para WhatsApp, permitir atualizar o resultado depois (ex.: enviou sem resposta e o cliente respondeu horas depois), com registro de quando foi atualizado.
- Canal e resultado ficam gravados no histórico do lead (data/hora, corretor, canal, resultado, anotação).
MEDIÇÃO (RELATÓRIO/DASHBOARD "EFETIVIDADE DO FOLLOW-UP")
- Por CORRETOR, por CANAL e por período (e filtros por produto, equipe, origem do lead e termômetro):
  - quantidade de contatos por canal (ligação × WhatsApp) e percentual de uso de cada um;
  - taxa de contato efetivo por canal (conversou/respondeu ÷ total);
  - conversão por canal: quantos contatos geraram visita agendada, orçamento e venda (nos X dias seguintes – parâmetro, padrão 30 dias);
  - follow-ups realizados no prazo × atrasados, por canal;
  - mudança de termômetro após o contato (ex.: morno → quente), por canal;
  - ranking dos corretores por taxa de contato efetivo e por conversão, em cada canal.
- Gráficos comparando ligação × WhatsApp por corretor e para a equipe.
- O corretor vê os próprios números; Supervisor, Gerente, Gerente Administrativo, Diretor e Administrador veem os da equipe/empresa.
- Exportação em Excel/PDF.
Testes (com leads e corretores de TESTE):
- Concluir follow-up pelo botão "Enviar pelo WhatsApp" → canal WhatsApp preenchido; pelo botão "Ligar" → canal Ligação; tentar concluir sem canal ou sem resultado → não permite.
- Registrar "Não atendeu" → reagendado para o dia útil seguinte; atualizar depois um WhatsApp para "Respondeu" → registro da atualização.
- Gerar contatos variados para 2 corretores → relatório mostra as quantidades, taxas e conversões por canal corretamente, com ranking e gráficos; corretor vê só os próprios números.
- Conferir que o follow-up padrão, a roleta e as demais rotinas continuam funcionando exatamente como antes.
FINALIZAÇÃO
- Inclua as novas funções nos perfis de acesso (registro de canal e resultado para todos os perfis do CRM; relatório "Efetividade do follow-up" – próprio para o Corretor, equipe/empresa para Supervisor, Gerente, Gerente Administrativo, Diretor e Administrador; listas de canais e resultados em Configurações para Gerente e Gerente Administrativo) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (leads, follow-ups, contatos e registros de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe e os demais dados reais já cadastrados.
