# Rodada: Hierarquia, Avaliações, Menu web recolhível, Sessões, Fileiras do Kanban, Nome da empresa, Nome de guerra, Destaque do endereço
Contexto: app já existe (web/PWA + Expo). Coluna "TODOS" do CRM já existe (rodada anterior). Contas vinculadas Gerente/Gerente Adm já existem. MOSTRAR AO ROOT ANTES DE ALTERAR: item 1 (hierarquia atual e como ficará) e item 6 (lista dos lugares com "LUH" fixo). Roleta e cálculos do orçamento: não alterar.
Pedido do usuário (literal):

No sistema Imobi360, faça os seguintes ajustes (alterar SOMENTE o que está descrito abaixo; não mexer em nenhuma outra rotina, principalmente nas regras da roleta e nos cálculos do orçamento):
1. CONFIGURAÇÕES – GERENTE ADMINISTRATIVO ACIMA DO GERENTE
- O cargo "GERENTE ADMINISTRATIVO" é o MESMO cargo hoje chamado de Gerente Master/Administrador.
- Em Configurações (estrutura de cargos/hierarquia), exibir esse cargo ACIMA do cargo "GERENTE", na ordem de exibição e na hierarquia (aprovações e avisos que sobem na hierarquia passam do Gerente para ele).
- Somente posição/ordem: não alterar o nome atual do cargo nas telas, nenhuma permissão e o cargo de nenhum usuário.
- Antes de alterar, me mostre a hierarquia atual e como ficará.
2. AGENDAMENTO DE AVALIAÇÃO DE IMÓVEL (CADASTRADO PELO CORRETOR) – NO MENU LATERAL
- Criar a rotina "AVALIAÇÕES", com item próprio na BARRA LATERAL DO MENU (ícone + "Avaliações").
- O CORRETOR cadastra o agendamento da avaliação com:
  - DADOS DO PROPRIETÁRIO/SOLICITANTE: nome, telefone/WhatsApp (formato do país, E.164), e-mail (opcional);
  - DADOS DO IMÓVEL: tipo (lote, casa, apartamento, chácara, comercial, outros – lista dos tipos de imóvel já cadastrados), endereço completo com CEP (busca automática), condomínio/empreendimento, quadra/lote/unidade, área do terreno e construída (m²), quartos, suítes, vagas, situação (quitado/financiado/ágio), valor pretendido pelo proprietário, observações e fotos (opcional);
  - AGENDAMENTO: data e hora da avaliação (calendário), duração estimada e responsável (o próprio corretor; o Gerente pode indicar outro).
CONVOCAR UM SUPERIOR PARA ACOMPANHAR
- No cadastro/edição do agendamento, incluir a opção "CONVOCAR SUPERIOR PARA ACOMPANHAR" (marcar/desmarcar).
- Ao marcar, o corretor escolhe UM OU MAIS superiores da hierarquia dele (Supervisor, Gerente, Gerente Administrativo ou Diretor da sua equipe/estrutura) e pode escrever uma mensagem (opcional).
- Ao salvar, o(s) superior(es) convocado(s) recebem NOTIFICAÇÃO (push + painel): "[Corretor] convocou você para acompanhar a avaliação em [data] às [hora] – [tipo do imóvel], [bairro/cidade]", com os dados do imóvel, o endereço (com link para abrir no mapa) e a mensagem, e os botões "ACEITAR" e "RECUSAR" (recusa com motivo opcional).
- A resposta é avisada ao corretor (painel): "[Superior] confirmou/recusou o acompanhamento da avaliação de [data]".
- Ao aceitar, a avaliação entra na AGENDA do superior e ele recebe os lembretes configurados.
- Se a avaliação for reagendada ou cancelada, os superiores convocados são avisados automaticamente.
- No agendamento, mostrar os convocados com o status de cada um: "Aguardando resposta", "Confirmado", "Recusado".
- Se o superior não responder até o prazo configurado antes da avaliação (padrão: 2 horas antes), reenviar a notificação uma vez.
SITUAÇÕES, LEMBRETES E CONCLUSÃO
- Situações: "Agendada", "Confirmada", "Realizada", "Reagendada", "Cancelada" (com motivo).
- O agendamento aparece também na agenda do corretor.
- Após "Realizada": campos "Valor avaliado", "Parecer" (o superior que acompanhou também pode registrar o parecer dele) e anexos, e o botão "CONVERTER EM CAPTAÇÃO" (leva os dados para o cadastro de imóveis de terceiros/captação já existente, com o corretor como captador).
- Tela "Avaliações": lista e calendário, filtros por situação, período, corretor e "com acompanhamento de superior"; o Corretor vê as dele; os superiores veem as da equipe/empresa e, em destaque, as que foram convocados a acompanhar.
CONFIGURAÇÃO DOS LEMBRETES (PARAMETRIZÁVEL)
- Em Configurações → "Avaliações", parametrizar:
  - os LEMBRETES: um ou mais, cada um com a antecedência em dias, horas ou minutos e para quem vai (corretor, superiores convocados ou ambos); padrão inicial: 1 dia antes e 1 hora antes, para ambos;
  - o prazo de REENVIO da convocação ao superior que não respondeu (padrão: 2 horas antes).
- Os lembretes respeitam o horário de notificações de cada usuário.
- Quem altera: Gerente e Gerente Administrativo.
3. MENU DA VERSÃO WEB – RECOLHER/EXPANDIR E ABRIR AO PASSAR O MOUSE
- No menu lateral da versão WEB (computador), incluir o botão para RECOLHER e EXPANDIR o menu (ícone de seta/«»).
- Menu RECOLHIDO: mostra só os ícones (com o nome do item ao passar o mouse sobre o ícone), liberando espaço na tela.
- Com o menu recolhido, ao PASSAR O MOUSE sobre a barra, o menu ABRE por cima do conteúdo (sobreposto) e volta a recolher ao tirar o mouse; o botão fixa o menu aberto ou recolhido.
- A escolha (recolhido/expandido) fica gravada nas preferências do usuário.
- Não alterar o menu do celular (PWA/app).
4. SESSÕES – CORRETOR COM ATÉ 2 SESSÕES; DEMAIS PERFIS COM VÁRIAS SESSÕES E AVISO DE NOVO ACESSO
CORRETOR
- O CORRETOR pode ficar conectado ao mesmo tempo em NO MÁXIMO 2 sessões: UMA no computador (navegador web) e UMA no celular (app Android, PWA ou navegador do celular).
- Novo login no MESMO tipo de aparelho (ex.: outro computador) encerra a sessão anterior desse tipo, com o aviso "Sua sessão foi encerrada porque você entrou em outro computador/celular"; a sessão do outro tipo continua.
DEMAIS PERFIS
- Os demais perfis (SDR, Supervisor, Gerente, Gerente Administrativo, Diretor, Financeiro, Administrador) podem ter VÁRIAS sessões ao mesmo tempo, em quantos aparelhos quiserem (a regra de sessão única deixa de valer para eles).
AVISO DE NOVO ACESSO (TODOS OS PERFIS)
- A cada novo login, o usuário recebe aviso (push + painel): "Novo acesso à sua conta: [computador/celular – navegador/app] em [data e hora]", com os botões "Fui eu" e "Não fui eu – encerrar as outras sessões".
SESSÕES ATIVAS
- Em "Meu perfil" e, para o Gerente/Administrador, no cadastro do usuário: lista das sessões ativas (tipo de aparelho, navegador/app, data/hora do login) com o botão "Encerrar sessão".
- Deixar em Configurações (Segurança/Sessões) a regra por perfil (limite de sessões e tipos de aparelho), já configurada assim: Corretor = 1 computador + 1 celular; demais perfis = sem limite.
5. CONFIGURAÇÕES – FILEIRAS (COLUNAS) DO KANBAN
- Criar em Configurações a opção "FILEIRAS DO KANBAN", para CRIAR, RENOMEAR, REMOVER e ORDENAR as fileiras (colunas/etapas) do CRM.
- Cada fileira tem: nome, cor, campo "ORDEM" (número que define a posição de apresentação na tela e a sequência do fluxo do lead), e ativa/inativa.
- A ordem pode ser alterada digitando o número na caixa "Ordem" ou arrastando; a tela do kanban passa a mostrar as fileiras nessa ordem.
- REMOVER uma fileira: os leads que estiverem nela MIGRAM AUTOMATICAMENTE para a fileira de NÍVEL ANTERIOR (a de ordem imediatamente menor); se for a primeira fileira do fluxo, migram para a seguinte. Antes, mostrar a confirmação "X leads serão movidos para [fileira]"; registrar a migração no histórico de cada lead.
- Fileiras do sistema que outras regras usam ("Todos", "Encerrado", "Descartar/Descartado", "Proposta/Venda") ficam marcadas como "do sistema": podem ser renomeadas e reordenadas (exceto "Todos", que é sempre a primeira), mas NÃO removidas.
- Quem configura: Gerente Administrativo, Administrador e Gerente (se autorizado no perfil). A configuração vale para todos os usuários do CRM.
6. NOME DA EMPRESA NO LUGAR DA PALAVRA FIXA "LUH"
- Em TODOS os lugares do app onde a palavra "LUH" (ou "Luh Imóveis") estiver FIXA no código (telas, mensagens, e-mails, WhatsApp, notificações, PDFs, títulos, textos de ajuda), trocar pelo campo do nome da EMPRESA LIGADA (Configurações → Dados da imobiliária), usando o PRIMEIRO NOME da empresa (ex.: empresa "LUH IMÓVEIS LTDA" → "LUH"); onde hoje aparece o nome completo, usar o nome completo cadastrado.
- Antes de alterar, me mostre a lista dos lugares onde "LUH" está fixo.
- Não alterar os dados cadastrados nem os textos dos modelos de contrato (que já usam o campo da imobiliária).
- Resultado visual igual ao de hoje enquanto a empresa cadastrada for a LUH Imóveis.
7. NOME DE GUERRA DO CORRETOR NA IMPRESSÃO DE ORÇAMENTOS E CENÁRIOS
- No cadastro do corretor (e em "Meu perfil"), incluir o campo "NOME DE GUERRA" (nome profissional usado com os clientes), NÃO obrigatório.
- O campo já vem PREENCHIDO com o PRIMEIRO e o ÚLTIMO nome do corretor (editável). Para os corretores já cadastrados, preencher uma única vez da mesma forma.
- Na impressão, no PDF e no envio de ORÇAMENTOS e CENÁRIOS (inclusive comparativo), mostrar SOMENTE o nome de guerra do corretor; se o campo estiver vazio, usar o primeiro e o último nome.
- Contratos, propostas e documentos oficiais continuam com o nome completo.
8. DESTAQUE DO ENDEREÇO DO LOTE NA IMPRESSÃO DE ORÇAMENTOS, CENÁRIOS E PROPOSTA
- Na impressão/PDF/envio de ORÇAMENTOS, CENÁRIOS (inclusive comparativo) e da PROPOSTA, dar mais destaque ao ENDEREÇO DO LOTE (produto, quadra/conjunto, lote e endereço): em NEGRITO e com fonte 2 PONTOS MAIOR que a fonte usada hoje nessa informação.
- Manter o layout da página (sem quebrar para outra página); se precisar, ajustar o espaçamento. No pré-contrato do Botânico, manter tudo em 1 página por lado.
Testes (com usuários, leads, avaliações e orçamentos de TESTE):
- Hierarquia: o Gerente Administrativo aparece acima do Gerente em Configurações; nomes, permissões e cargos dos usuários sem alteração.
- Avaliações: corretor agenda uma avaliação com todos os dados → aparece no menu lateral, na lista, no calendário e na agenda; lembretes conforme Configurações; alterar os lembretes (ex.: 2 dias e 30 minutos) → novas avaliações seguem a nova regra; marcar "Realizada" e "Converter em captação" → dados levados para o cadastro do imóvel.
- Convocação: corretor convoca o Gerente e o Supervisor → ambos recebem push/painel; um aceita (avaliação entra na agenda dele com lembretes) e o outro recusa com motivo → corretor avisado; reagendar → convocados avisados; sem resposta até o prazo → notificação reenviada; superior registra parecer após "Realizada".
- Menu web: recolher, expandir, passar o mouse com o menu recolhido → abre sobreposto e fecha ao sair; preferência mantida ao recarregar; celular sem alteração.
- Sessões: corretor logado no computador e no celular ao mesmo tempo → as duas ativas; entrar em outro computador → só a sessão do computador anterior cai. Gerente logado em 3 aparelhos → todas ativas, com aviso de novo acesso a cada login; "Não fui eu" → encerra as outras sessões.
- Fileiras: criar, renomear, reordenar pela caixa "Ordem" e remover uma fileira com leads → leads migrados para a fileira anterior com histórico; remover a primeira → leads vão para a seguinte; tentar remover fileira do sistema → não permite.
- "LUH": conferir a lista e que tudo continua aparecendo igual; trocar (em teste) o nome da empresa → app mostra o novo primeiro nome; voltar ao real.
- Nome de guerra: corretores existentes com o campo preenchido com primeiro e último nome; editar → impressão de orçamento e comparativo com o nome de guerra; apagar o campo → primeiro e último nome.
- Impressão: endereço do lote em negrito e 2 pontos maior no orçamento, nos cenários e na proposta, sem quebrar a página.
- Conferir que a roleta, os cálculos e as demais rotinas continuam funcionando exatamente como antes.
FINALIZAÇÃO
- Inclua os ajustes nos perfis de acesso (Gerente Administrativo acima do Gerente; "Avaliações" para Corretor – as próprias, com convocação de superior – e para Supervisor, Gerente, Gerente Administrativo, Diretor e Administrador – da equipe/empresa, com aceite/recusa da convocação e registro de parecer; configuração dos lembretes de avaliação para Gerente e Gerente Administrativo; menu recolhível para todos na web; 2 sessões para o Corretor e sessões ilimitadas com aviso de novo acesso para os demais perfis; "Fileiras do Kanban" para Gerente Administrativo, Administrador e Gerente se autorizado; nome da empresa no lugar de "LUH" para todos; nome de guerra no cadastro do corretor e em Meu perfil) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (usuários, leads, avaliações, convocações, sessões, fileiras, orçamentos, propostas, PDFs e notificações de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe (com o nome de guerra preenchido), as fileiras reais do kanban, os dados reais da empresa e os demais dados reais já cadastrados.
