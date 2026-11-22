# Rodada: Unique parcelar Imob + R$ travado no app + Follow-up padrão + Transferir lead + Coluna TODOS + Link de convite + Excluir/Desativar produto
Contexto: app já existe (web/PWA + Expo). ATO IMOB do Unique já existe; parcelas da entrada já são mostradas com TOTAL (Urba + Imob). DIAGNÓSTICO PRIMEIRO para os itens 2 e 6 (mostrar ao root antes de corrigir). Roleta: não alterar regras.
Pedido do usuário (literal):

No sistema Imobi360, faça os seguintes ajustes (alterar SOMENTE o que está descrito abaixo; não mexer em nenhuma outra rotina, principalmente nas regras da roleta e nos demais cálculos do orçamento):
1. UNIQUE – AO PARCELAR A ENTRADA DA URBA, PARCELAR TAMBÉM A ENTRADA DA IMOBILIÁRIA (COM OPÇÃO DE RECEBER TUDO NO ATO)
- No Novo Orçamento do UNIQUE (e no preenchimento da proposta e nos cenários), sempre que a entrada da URBA for PARCELADA, mostrar logo abaixo do parcelamento o botão/chave:
  "Parcelar também a entrada da imobiliária?"  [SIM] [NÃO]
- O botão vem LIGADO AUTOMATICAMENTE em "SIM" sempre que a Urba parcelar a parte dela (com qualquer percentual de Ato Urba), e o usuário pode mudar para "NÃO".
- Com "SIM":
  - mostrar o campo "ATO IMOB" (em % ou R$, de 0 até o valor calculado da comissão da imobiliária, com as mesmas validações já definidas);
  - o RESTANTE da comissão (comissão − Ato Imob) é parcelado JUNTO com a Urba: mesma quantidade de parcelas e mesmos vencimentos das parcelas da entrada da Urba (diferença de centavos na última parcela);
  - Ato do cliente = Ato Urba + Ato Imob; com Ato Imob zerado, a comissão inteira vai para as parcelas.
- Com "NÃO" (imobiliária recebe tudo de uma vez):
  - a comissão da imobiliária (5% do valor final) é paga INTEGRALMENTE no ATO;
  - Ato do cliente = Ato Urba + comissão total da imobiliária;
  - as parcelas da entrada ficam só com a parte da Urba (parte da Imob = R$ 0,00).
- Sem parcelamento da Urba, o botão não aparece e a comissão é paga integralmente no ato.
- Na tela, as parcelas continuam mostradas com o TOTAL (Urba + Imob) e a composição, como já implementado; no PDF, na proposta e nos boletos, seguir a divisão escolhida.
- Ao mudar o botão, recalcular na hora (regra já existente de reinício dos campos financeiros).
- O saldo a financiar da Urba NÃO muda com essa escolha.
2. ERRO – CAMPO DA ENTRADA EM VALOR (R$) TRAVADO EM 1.000 NO APP MOBILE
Situação atual: no app mobile (celular), ao mudar o campo da ENTRADA de percentual para VALOR (R$), o campo limita o valor a 1.000 e fica travado (não aceita digitar valores maiores).
Antes de corrigir, diagnostique e me mostre a causa, verificando:
- se o campo tem limite de tamanho/valor (maxLength, max, step) herdado do campo de percentual;
- se a máscara de moeda está tratando o ponto de milhar como separador decimal (ex.: "1.000" lido como 1,000) ou cortando a digitação no 4º dígito;
- se o tipo de teclado/campo (type="number" × texto com máscara) no celular está conflitando com a máscara R$;
- se acontece no app Android, no PWA (Android e iPhone) e no navegador do celular, e em quais produtos (Unique, Botânico, Reserva do Vale, Vale do Sol), no orçamento, nos cenários e na proposta.
Comportamento correto:
- Ao alternar a entrada para R$, o campo aceita qualquer valor de R$ 0,00 até o valor do lote, com máscara de moeda brasileira (R$ 1.000,00 / R$ 50.000,00 / R$ 149.963,48), teclado numérico no celular e sem travar ao digitar, apagar ou colar.
- Ao alternar de % para R$ (e de R$ para %), converter o valor já informado, mantendo a mesma entrada.
- Manter as validações já existentes (entrada mínima do produto, não maior que o valor do lote).
- Corrigir o mesmo comportamento em TODOS os campos de valor em R$ do orçamento/proposta que usem o mesmo componente (desconto em R$, Ato Imob em R$ etc.).
3. ROTINA DE FOLLOW-UP PADRÃO (CONFIGURADA PELO GERENTE, PARAMETRIZÁVEL) – ASSUMIDA QUANDO O CORRETOR NÃO CADASTRAR
CONFIGURAÇÃO (DENTRO DE CONFIGURAÇÕES – TUDO PARAMETRIZÁVEL)
- Criar em Configurações a opção "FOLLOW-UP PADRÃO", onde o Gerente (e o Gerente Administrativo/Administrador) cadastra e ALTERA a qualquer momento a sequência de follow-ups dos leads. Tudo deve ser parametrizável, sem nada fixo no código:
  - etapas: incluir, editar, excluir, ativar/inativar e reordenar;
  - em cada etapa: nº da etapa, prazo em dias, horário sugerido, canal (WhatsApp, ligação, e-mail) e TEXTO PADRÃO DE SUGESTÃO;
  - sequências diferentes por PRODUTO e/ou por ETAPA DO KANBAN (ex.: "Novo lead", "Em atendimento", "Pós-visita"); se não houver sequência específica, vale a sequência geral;
  - no texto, campos automáticos: [primeiro nome do cliente], [nome do corretor], [produto], [nome da imobiliária], [link do orçamento] (quando houver).
- Sequência geral inicial já cadastrada (editável):
  1) 1 dia – WhatsApp: "Olá, [primeiro nome do cliente]! Aqui é [nome do corretor], da [nome da imobiliária]. Conseguiu ver as informações sobre o [produto]? Posso te ajudar com alguma dúvida ou simular uma condição de pagamento?"
  2) 3 dias – WhatsApp: "Oi, [primeiro nome do cliente], tudo bem? Separei algumas opções de lotes no [produto] que combinam com o que você procura. Quer que eu te envie?"
  3) 7 dias – WhatsApp: "[primeiro nome do cliente], que tal conhecer o [produto] pessoalmente? Posso agendar uma visita no dia e horário que for melhor para você."
  4) 15 dias – WhatsApp: "Oi, [primeiro nome do cliente]! Passando para saber se você ainda tem interesse no [produto]. Temos condições especiais neste mês. Posso te mostrar?"
  5) 30 dias – WhatsApp: "[primeiro nome do cliente], tudo bem? Continuo à disposição para te ajudar a encontrar o lote ideal. Me diga o melhor momento para conversarmos."
CONTAGEM DOS PRAZOS
- Os prazos de cada etapa são contados a partir do DIA EM QUE O LEAD FOI COLOCADO EM FOLLOW-UP (início da sequência para aquele lead).
  - Ex.: lead colocado em follow-up em 10/12 → etapa 1 em 11/12, etapa 2 em 13/12, etapa 3 em 17/12, etapa 4 em 25/12, etapa 5 em 09/01.
- Se a sequência for suspensa (o corretor agendou o próprio follow-up) e depois retomada, a contagem recomeça no dia da retomada, a partir da próxima etapa.
PRIORIDADE: FOLLOW-UP DO CORRETOR × FOLLOW-UP PADRÃO
- Se o CORRETOR cadastrou o próprio follow-up/agendamento para o lead (tarefa, lembrete, visita ou retorno na agenda), vale o do corretor.
- Se o corretor NÃO cadastrou nenhum follow-up futuro para o lead, o sistema ASSUME AUTOMATICAMENTE o follow-up padrão do Gerente como prioridade: coloca o lead em follow-up e cria a próxima etapa na agenda do corretor, com o texto de sugestão.
- Quando o corretor cadastrar o próprio follow-up depois, o padrão é suspenso enquanto existir um follow-up futuro do corretor; ao concluir o dele sem agendar outro, o padrão volta a valer (retomada).
- A sequência para quando o lead for Encerrado, Descartado, virar Proposta/Venda ou for excluído.
COMO O CORRETOR RECEBE E USA
- No dia/horário do follow-up, o corretor recebe notificação (push + painel, respeitando o horário de notificações dele): "Follow-up: [nome do lead] – etapa [N]", e o lead aparece em destaque no kanban/agenda.
- Ao abrir o follow-up, mostrar o TEXTO PADRÃO DE SUGESTÃO já preenchido com os dados do lead, editável, com os botões:
  - "Enviar pelo WhatsApp" (abre o WhatsApp do cliente com o texto pronto);
  - "Ligar"; "Copiar texto";
  - "Concluído" (registra o contato no histórico do lead e agenda automaticamente a próxima etapa, se o corretor não agendar outro);
  - "Reagendar" (nova data/hora);
  - "Não consegui contato" (registra a tentativa e reagenda para o dia útil seguinte).
- Follow-up vencido e não realizado: o card do lead fica destacado como "Follow-up atrasado", e o Gerente da equipe vê a lista de follow-ups atrasados por corretor (painel/dashboard).
RELATÓRIO
- Tela/relatório "Follow-ups": por corretor e período, quantidade de follow-ups previstos, realizados, atrasados e reagendados, e quantos foram do padrão do Gerente × do próprio corretor.
4. BOTÃO "TRANSFERIR LEAD" – SOMENTE PARA A CADEIA SUPERIOR DOS CORRETORES
QUEM VÊ
- Na tela de Leads (lista, kanban/CRM e dentro do lead), incluir o botão "TRANSFERIR LEAD", que aparece SOMENTE para a CADEIA SUPERIOR DOS CORRETORES: Supervisor, Gerente, Gerente Administrativo (Gerente Master/Administrador), Diretor e Administrador. Para Corretor, SDR e Financeiro o botão NÃO aparece.
COMO FUNCIONA
- Permitir transferir um lead ou VÁRIOS em lote (leads selecionados).
- Ao clicar: escolher o corretor de destino (lista de corretores ativos com busca, mostrando os produtos que cada um vende e um aviso se o corretor não vende o produto de interesse do lead), motivo (opcional) e a opção "Transferir também os agendamentos e follow-ups futuros" (padrão: Sim).
- O lead passa para o corretor de destino com todo o histórico (acompanhamentos, orçamentos, anotações).
- A transferência NÃO conta como vez na roleta e não altera a ordem/rodada da roleta.
TRANSFERÊNCIA DENTRO DA MESMA EQUIPE (origem e destino da mesma equipe)
- O corretor que RECEBE o lead recebe como um lead novo comum ("Novo lead recebido: [nome]"), SEM saber que veio de outro corretor: nenhuma menção a transferência nem ao corretor anterior.
- Para ele, os acompanhamentos e anotações anteriores continuam visíveis, mas aparecem como "Atendimento anterior", SEM o nome do corretor anterior.
- O corretor de ORIGEM NÃO recebe nenhuma notificação.
- Na tela de transferência, mostrar a informação "Mesma equipe – o corretor de destino não saberá a origem".
TRANSFERÊNCIA ENTRE EQUIPES DIFERENTES
- Manter as notificações: o corretor de destino recebe o aviso de lead transferido e o de origem é avisado.
HISTÓRICO
- Em todos os casos, registrar no histórico do lead quem transferiu, de quem, para quem, data/hora e motivo – visível somente para a cadeia superior.
5. MEU CRM – PRIMEIRA COLUNA "TODOS" (SOMENTE PARA OS GESTORES E SDR), COM SELEÇÃO, FILTROS E ATRIBUIÇÃO
- No "Meu CRM" (kanban), criar a PRIMEIRA coluna, à esquerda, chamada "TODOS", onde aparecem TODOS os leads (de todas as etapas/status) que o perfil já pode ver, com o contador no título (ex.: "TODOS (128)").
- A coluna "TODOS" existe SOMENTE para SDR, Supervisor, Gerente, Gerente Administrativo, Diretor e Administrador. Para o CORRETOR, NÃO criar essa coluna (o CRM dele continua como está hoje).
- As demais colunas (etapas/status) continuam como estão; os leads aparecem também na sua coluna de status. Arrastar um lead da coluna "TODOS" para uma coluna de status muda o status, como já funciona entre colunas.
- FILTROS no topo da coluna "TODOS":
  - por CORRETOR (seleção múltipla, com opção "Sem corretor/Aguardando distribuição");
  - por STATUS/etapa (seleção múltipla);
  - busca por nome/telefone;
  - botão "Limpar filtros". A coluna mostra o contador filtrado.
- SELEÇÃO: caixinha de seleção em cada card da coluna "TODOS" e a opção "Selecionar todos os filtrados".
- Com leads selecionados, mostrar a barra de ações:
  - "ATRIBUIR NA ROLETA" (escolher a roleta – distribuição conforme as regras atuais da roleta, sem alterá-las);
  - "ATRIBUIR DIRETO" (escolher o corretor – atribuição direta conforme a regra atual, sem contar como vez na roleta);
  - "TRANSFERIR" (somente para a cadeia superior dos corretores – item 4).
- Mostrar confirmação com a quantidade de leads e o destino antes de executar, e o resumo depois ("12 leads atribuídos").
- Aplicar no computador, no celular (PWA) e no app Android (no celular, a coluna "TODOS" é a primeira aba/coluna com rolagem horizontal).
6. TELA "USUÁRIOS E APROVAÇÕES" – LINK DE CONVITE SEMPRE VISÍVEL
Situação atual: o link de convite (para o novo usuário criar a conta) só aparece quando existe alguma aprovação pendente.
- Antes de corrigir, verifique e me mostre a condição que hoje esconde o link quando não há aprovações pendentes.
- Comportamento correto: o link de convite deve aparecer SEMPRE, assim que se entra na tela "Usuários e Aprovações", no topo da tela, independentemente de haver ou não aprovações pendentes, com os botões "Copiar link" e "Enviar pelo WhatsApp" (os mesmos que já existem).
- Quando não houver aprovações pendentes, a lista de aprovações mostra "Nenhuma aprovação pendente", e o link de convite continua visível acima.
- Manter as permissões atuais de quem vê a tela e o link.
7. TELA DE PRODUTOS – ENTRAR NO PRODUTO, EXCLUIR OU DESATIVAR
ACESSO
- Na tela "Produtos", permitir ENTRAR no produto (abrir o cadastro completo) e, dentro dele, os botões "EXCLUIR PRODUTO" e "DESATIVAR PRODUTO".
- Os botões aparecem SOMENTE para os GERENTES (Gerente e Gerente Administrativo/Administrador). Corretor, SDR, Supervisor, Diretor e Financeiro não veem os botões.
PRODUTO COM PROPOSTA OU VENDA – NÃO EXCLUI, SOMENTE DESATIVA
- Se o produto tiver PROPOSTA ou VENDA vinculada, o botão "EXCLUIR" fica bloqueado com a mensagem: "Este produto possui vendas e não pode ser excluído. Use 'Desativar produto'."
- "DESATIVAR PRODUTO":
  - o produto sai da lista de PRODUTOS ATIVOS e passa para a lista "PRODUTOS DESATIVADOS" (aba/seção na própria tela de Produtos);
  - deixa de aparecer em novos orçamentos, espelho, roleta, escalas, "Produtos que vende" e produto preferencial;
  - vendas, propostas, boletos/cobranças no Asaas, comissões, contas a pagar e todo o histórico CONTINUAM funcionando normalmente (nada é cancelado nem apagado);
  - na lista de desativados, botão "REATIVAR" (volta para os ativos);
  - registrar no histórico quem desativou/reativou, quando e motivo.
- O botão "Desativar produto" também pode ser usado para qualquer produto, mesmo sem vendas.
PRODUTO SEM PROPOSTA/VENDA – REGRAS DE EXCLUSÃO
- Produto SEM leads e SEM orçamentos vinculados: os gerentes podem excluir, com confirmação ("Excluir o produto [nome]?").
- Produto COM leads e/ou orçamentos vinculados (e sem proposta/venda): SOMENTE o GERENTE ADMINISTRATIVO (Gerente Master/Administrador) pode excluir. Para o Gerente, o botão aparece desabilitado com a mensagem "Este produto possui leads/orçamentos vinculados – somente o Gerente Administrativo pode excluir".
- Antes de excluir, mostrar a janela de IMPACTO, em destaque vermelho, com as quantidades do que será apagado:
  - quadras/conjuntos e lotes (espelho), tabelas de preços e vigências, planos e parâmetros de cálculo, condições, documentos, checklist, modelos de documentos e fotos do produto;
  - orçamentos e cenários (e PDFs) do produto;
  - leads vinculados SOMENTE a esse produto, com seus acompanhamentos, agendamentos e follow-ups;
  - roletas, locais/escalas de plantão e configurações ligadas somente a esse produto;
  - vínculos do produto no cadastro dos corretores ("Produtos que vende"), produto preferencial e preferências.
- Para confirmar: motivo obrigatório e digitar a palavra EXCLUIR.
EXCLUSÃO EM CASCATA (APAGAR TUDO, INCLUSIVE OS RELACIONAMENTOS)
- Ao confirmar, excluir definitivamente o produto e TODOS os registros relacionados a ele (lista acima), sem deixar registros órfãos no banco.
- LEADS SOMENTE DESSE PRODUTO: excluídos com tudo o que está ligado a eles (mesma exclusão em cascata de leads já existente).
- LEADS QUE TAMBÉM TÊM INTERESSE EM OUTROS PRODUTOS: MANTIDOS, removendo apenas o vínculo com o produto excluído; e:
  - avisar o GERENTE (painel): "O produto [nome] foi excluído. [N] leads tinham interesse também em outros produtos e foram mantidos. Atribua-os aos corretores que atendem esses produtos.";
  - o aviso abre a LISTA desses leads, com o produto de interesse que restou, o corretor atual e o destaque "Corretor atual não vende este produto" quando for o caso;
  - na lista, botões "ATRIBUIR NA ROLETA DO PRODUTO" e "ATRIBUIR DIRETO" (mostrando somente os corretores que vendem aquele produto), com seleção de vários leads de uma vez.
- ROLETAS/ESCALAS: roletas e escalas ligadas somente a esse produto são excluídas; se ligadas a mais produtos, apenas o vínculo é removido (sem nenhuma outra alteração nas regras da roleta).
- Corretores e gerentes afetados recebem aviso (painel): "O produto [nome] foi excluído pela administração".
- Log de auditoria (mantido após a exclusão): quem excluiu, data/hora, motivo, nome do produto e quantidade de registros apagados por tipo.
Testes (com orçamentos, leads, produtos e corretores de TESTE):
- Unique com entrada da Urba parcelada em 3x (Ato Urba 3% e também 2%) → botão já vem em "SIM", com Ato Imob e restante da comissão parcelado junto com a Urba nas mesmas datas; mudar para "NÃO" → comissão integral no ato.
- Sem parcelamento da Urba → botão não aparece.
- Conferir que o saldo a financiar e as parcelas do financiamento da Urba não mudam e que PDF, proposta e boletos seguem a escolha.
- No app Android, no PWA (Android e iPhone) e no navegador do celular: alternar a entrada para R$ e digitar R$ 1.000,00, R$ 10.000,00, R$ 50.000,00 e R$ 149.963,48 → aceita sem travar; alternar para % e voltar → converte corretamente; repetir em todos os produtos, nos cenários e na proposta; testar também desconto em R$ e Ato Imob em R$.
- Follow-up: como Gerente, conferir a sequência padrão em Configurações, alterar um prazo e um texto e criar uma sequência específica para um produto; lead de TESTE sem follow-up do corretor → entra em follow-up e as etapas são agendadas contando a partir desse dia (ex.: 10/12 → 11/12, 13/12, 17/12, 25/12, 09/01); notificação, texto preenchido e "Enviar pelo WhatsApp"; "Concluído" → próxima etapa; "Não consegui contato" → dia útil seguinte.
- Corretor cadastra o próprio retorno → padrão suspenso; conclui sem agendar outro → padrão retomado, contando a partir da retomada.
- Lead encerrado/descartado/com proposta → sequência para. Follow-up vencido → "Follow-up atrasado" e lista para o Gerente; relatório "Follow-ups" correto.
- Transferir: como Supervisor e como Gerente, transferir 1 lead e depois 3 em lote → leads no novo corretor com histórico, agendamentos e follow-ups; roleta sem alteração. Mesma equipe → o corretor de destino recebe como "Novo lead", sem saber a origem (anotações anteriores sem o nome do corretor anterior) e o de origem não é avisado. Equipes diferentes → avisos enviados. Como Corretor, SDR e Financeiro → botão não aparece.
- Meu CRM: como Gerente/SDR → coluna "TODOS" como primeira, com contador, filtros por corretor e status, seleção, "Atribuir na roleta" e "Atribuir direto" funcionando conforme as regras atuais; como Corretor → CRM sem a coluna "TODOS".
- Usuários e Aprovações: sem nenhuma aprovação pendente → o link de convite aparece no topo ao entrar na tela; com aprovações pendentes → continua aparecendo.
- Produtos: produto de TESTE sem leads/orçamentos → Gerente exclui. Produto de TESTE com lotes, tabela, orçamentos e 2 leads (um só com esse produto e outro com mais um produto) → como Gerente, botão desabilitado com a mensagem; como Gerente Administrativo → janela de impacto, motivo e EXCLUIR → produto e relacionamentos apagados, lead exclusivo excluído, o outro mantido sem o vínculo, Gerente avisado com a lista e atribuição para corretores que vendem o produto restante; log registrado, sem registros órfãos. Produto de TESTE com venda → "Excluir" bloqueado; "Desativar" → vai para "Produtos desativados", some das telas de venda e boletos/comissões continuam; "Reativar" → volta aos ativos.
- Conferir que a roleta e os demais cálculos e rotinas continuam funcionando exatamente como antes.
FINALIZAÇÃO
- Inclua os ajustes nos perfis de acesso (orçamento/proposta para todos os perfis que fazem orçamento; configuração do "Follow-up padrão" para Gerente e Gerente Administrativo; uso dos follow-ups pelo Corretor; acompanhamento de atrasados e relatório para Supervisor, Gerente, Gerente Administrativo, Diretor e Administrador; botão "Transferir lead" para Supervisor, Gerente, Gerente Administrativo, Diretor e Administrador; coluna "TODOS" para SDR, Supervisor, Gerente, Gerente Administrativo, Diretor e Administrador – não para o Corretor; link de convite visível na tela "Usuários e Aprovações" para os perfis que já acessam a tela; excluir/desativar produto somente para os Gerentes, e excluir produto com leads/orçamentos somente para o Gerente Administrativo) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (orçamentos, cenários, propostas, boletos de sandbox, PDFs, leads, follow-ups, transferências, produtos e notificações de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe, os produtos reais, a sequência padrão inicial de follow-up e os demais dados reais já cadastrados.
