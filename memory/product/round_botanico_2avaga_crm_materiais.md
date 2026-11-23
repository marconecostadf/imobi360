# Rodada: Botânico 2ª vaga nunca preenchida (PRIORIDADE) + Barra de rolagem superior no CRM + "Importar Planilha" + Orçar/Ver orçamento + Materiais na rotina de chaves
Contexto:
- O usuário publicou a correção anterior (recalc passa a criar as vagas que faltam como "VAGO"). Agora a 2ª vaga de CADA turno fica SEMPRE "VAGA ABERTA – PREENCHER MANUALMENTE", mesmo com corretores livres, ao gerar e ao regerar. Investigue também a hipótese (i): os plantões "VAGO" criados pela correção anterior, ou o "Completar vagas" e a regeração, são gravados como manuais/abertos e o motor não os preenche. Ou o "um plantão por dia" ou o controle de "já escalado no dia" conta o corretor da 1ª vaga como conflito.
- O construtor NÃO acessa a produção: trabalhar com uma cópia TEST do Botânico do preview, reproduzindo o sintoma. Se no preview não reproduzir, provar a causa pelo código e pelos cenários.
- ETAPA 1 (provas) vai ao root antes de corrigir. Não alterar a escala real do Botânico. Não tocar na roleta (distribuição, rodadas, ordem).
- Item 5: tudo o que já funciona em CHAVES fica exatamente igual.

Pedido do usuário (literal):

No sistema Imobi360, faça os seguintes ajustes. Alterar SOMENTE o que for necessário; não mexer em nenhuma outra rotina, principalmente na roleta. Não alterar a escala publicada real do Botânico (trabalhar numa cópia de teste).
1. ERRO – ESCALA DO BOTÂNICO: A 2ª VAGA DO MESMO TURNO NUNCA É PREENCHIDA (SEMPRE "VAGA ABERTA – PREENCHER MANUALMENTE")
Situação atual:
- O plantão do Botânico está CONFIGURADO com 2 VAGAS por turno na tela de configuração do plantão (2 corretores no MESMO horário) – a configuração está correta e não deve ser alterada; o erro está no gerador.
- Ao gerar/regerar, o gerador preenche só a 1ª vaga de cada turno; a 2ª vaga fica SEMPRE como "VAGA ABERTA – PREENCHER MANUALMENTE", em TODOS os dias, mesmo havendo corretores disponíveis.
ETAPA 1 – DIAGNÓSTICO COM PROVAS (cópia de teste do Botânico)
- Para um dia de semana e um sábado, mostrar o rastreamento do preenchimento da 2ª VAGA de cada turno:
  - lista de TODOS os corretores do Botânico e, para cada um, APTO/DESCARTADO e a regra/condição exata que o descartou para a 2ª vaga;
  - o motivo que o sistema gravou para a "vaga aberta".
- Verificar especificamente se:
  a) a regra "NÃO PERMITIR O MESMO CORRETOR NOS DOIS PLANTÕES DO MESMO DIA" está sendo aplicada às VAGAS do MESMO TURNO (tratando a 2ª vaga como "outro plantão do dia") e bloqueando qualquer corretor que já tenha algo no dia – essa regra vale só entre turnos diferentes (manhã × tarde) e para o MESMO corretor;
  b) a regra "EVITAR A MESMA DUPLA" / "VARIAÇÃO DE DUPLAS" está sendo tratada como OBRIGATÓRIA e descartando todos os candidatos da 2ª vaga;
  c) a regra "EVITAR O MESMO CORRETOR EM DIAS CONSECUTIVOS" está sendo tratada como OBRIGATÓRIA;
  d) a preferência/percentual de turno ou o equilíbrio de plantões está bloqueando (em vez de só ordenar a preferência);
  e) o gerador considera, para a 2ª vaga, o corretor da 1ª vaga como "já escalado no dia" e por isso descarta todos os que trabalham no outro turno, ou reduz a lista a vazio por outro filtro;
  f) existe um limite de "1 corretor por turno" fixo no código, ou a quantidade de vagas é lida como 2 mas o laço de preenchimento para depois da 1ª;
  g) a 2ª vaga está sendo criada como "manual" de propósito por alguma configuração (ex.: quantidade mínima = 1 e ideal = 2, tratando a ideal como opcional);
  h) a regeração usa outro caminho no código ou uma cópia antiga dos parâmetros, diferente da geração de escala nova.
- Mostrar o trecho/condição do código responsável e a prova (dados) de qual das hipóteses acima é a causa.
ETAPA 2 – CORREÇÃO
- O gerador deve preencher TODAS as vagas configuradas do turno (2 corretores DIFERENTES no mesmo horário), escolhendo entre os corretores aptos, usando sempre a configuração ATUAL do plantão.
- A regra "não permitir o mesmo corretor nos dois plantões do mesmo dia" impede apenas que o MESMO corretor fique na manhã E na tarde do mesmo dia; ela NÃO impede dois corretores diferentes no mesmo turno.
- Regras de "evitar" (dupla repetida, variação de duplas, dias consecutivos), preferência/percentual de turno e equilíbrio são PREFERÊNCIAS: servem para escolher o melhor candidato; se só houver candidatos que quebram uma dessas regras, o gerador PREENCHE a vaga com o que quebra menos e INFORMA a regra quebrada e o motivo.
- "VAGA ABERTA – PREENCHER MANUALMENTE" só pode acontecer quando NENHUM corretor estiver apto pelas regras OBRIGATÓRIAS (funcionamento/exclusões, indisponibilidade, escala de maior prioridade, não vende o produto, inativo/cadastro incompleto, mesmo corretor já no outro turno do dia com o parâmetro ligado), sempre com o motivo concreto (ex.: "todos os 5 corretores do Botânico indisponíveis ou já escalados neste dia").
- A mesma correção vale para "Gerar nova escala", "Gerar novamente/regerar" e "Completar vagas em aberto", que devem usar o MESMO motor e a MESMA ordem de prioridade:
  1º regras obrigatórias; 2º quantidade de vagas configurada; 3º regras de evitar (com inversão de manhã/tarde quando a repetição for inevitável); 4º preferência/percentual de turno com distribuição uniforme; 5º variação de duplas e escolha aleatória; 6º equilíbrio de plantões.
- Ao final de toda geração e regeração, mostrar no resumo um RELATÓRIO DE CONFORMIDADE: para cada regra, CUMPRIDA / QUEBRADA (onde, quem e motivo) / NÃO SE APLICA.
ETAPA 3 – PROVA
- Gerar e regerar a cópia de teste do Botânico e mostrar a tabela de TODOS os dias/turnos: vagas configuradas × corretores escalados (nomes) × vagas abertas (com motivo) × regras quebradas (com motivo).
- Resultado esperado: 2 corretores diferentes em cada turno, salvo dias em que realmente não houver corretor apto (com o motivo).
- Mostrar a Roleta do Plantão de teste de um turno com os 2 corretores.
- Repetir em outro local com 2 vagas para confirmar.
- Depois da prova, me avisar que a escala real do Botânico pode ser regerada (eu decido quando).
2. MEU CRM – BARRA DE ROLAGEM HORIZONTAL TAMBÉM NA PARTE DE CIMA
- Na tela "Meu CRM" (kanban), incluir uma BARRA DE ROLAGEM HORIZONTAL (para os lados) na PARTE DE CIMA da tela, posicionada logo ABAIXO do RESUMO (cards/totais do topo) e logo ACIMA da LEGENDA DAS CAIXAS (títulos das colunas/fileiras).
- Essa barra fica SINCRONIZADA com a rolagem horizontal das colunas: mover a barra de cima rola as colunas, e rolar as colunas (pela barra de baixo, pelo mouse ou pelo toque) move a barra de cima.
- Manter a barra de rolagem de baixo como está.
- A barra de cima fica sempre visível ao abrir a tela, sem precisar descer até o fim das colunas.
- Aplicar na versão web (computador); no celular, manter a rolagem por toque como está.
3. MEU CRM – TEXTO DO BOTÃO "IMPORTAR PLANILHA"
- O botão/link "IMPORTAR PLANILHA" está todo em letras maiúsculas. Seguir o mesmo padrão dos demais botões da tela, escrevendo "Importar Planilha" (iniciais maiúsculas), com o mesmo estilo (fonte, tamanho, cor e ícone) dos outros botões.
- Somente o texto/estilo: não alterar o funcionamento da importação.
4. KANBAN – "ORÇAR" SÓ QUANDO NÃO HOUVER ORÇAMENTO; COM ORÇAMENTO, "VER ORÇAMENTO"
- Dentro da caixinha (card) do lead no kanban/Meu CRM:
  - lead SEM orçamento vinculado → mostrar o link "Orçar" (como hoje);
  - lead COM orçamento vinculado (de qualquer cenário/produto) → NÃO mostrar "Orçar" e, no lugar, mostrar o link "Ver orçamento".
- "Ver orçamento":
  - com UM orçamento vinculado → abre direto esse orçamento (com os cenários);
  - com MAIS DE UM orçamento vinculado → abre uma lista com os orçamentos do lead (nome do orçamento, produto, data e quantidade de cenários), do mais recente para o mais antigo, para escolher qual abrir; nessa lista, incluir também o botão "Novo orçamento", para quando o corretor precisar fazer outro.
- Ao criar o primeiro orçamento para o lead, a caixinha troca "Orçar" por "Ver orçamento" automaticamente (sem precisar recarregar); se todos os orçamentos vinculados forem excluídos, volta a mostrar "Orçar".
- Somente a exibição dos links na caixinha: não alterar a rotina de orçamento nem os demais links do card.
- Aplicar no computador, no celular (PWA) e no app Android.
5. ROTINA DE CHAVES – ADAPTAR TAMBÉM PARA MATERIAIS DA IMOBILIÁRIA (SEM PRAZO, COM HISTÓRICO E TRANSFERÊNCIA ENTRE CORRETORES)
OBJETIVO
- Usar a base da rotina já implementada de empréstimo de chaves (retirada com selfie, link de confirmação por WhatsApp, devolução, painel e histórico) também para os MATERIAIS DA IMOBILIÁRIA (ex.: placas, faixas, banners, cavaletes, tablets, notebook, projetor, tenda, mesas e cadeiras de plantão, uniformes, folders e brindes).
- Tudo o que já funciona para CHAVES continua exatamente como está (inclusive prazos, alertas, cobranças e senhas).
- Para MATERIAIS: NÃO há prazo de devolução, NÃO há alertas de atraso e NÃO há mensagens de cobrança. A ênfase é o HISTÓRICO completo de com quem cada material está (cadeia de posse) e a TRANSFERÊNCIA entre corretores.
MENU E TELAS
- Renomear o menu "Chaves" para "Chaves e Materiais", com as telas: "Painel", "Retirar", "Transferir material", "Devolver", "Cadastro de chaves dos imóveis", "Cadastro de materiais" e "Histórico".
- Na tela "Retirar", escolher primeiro o TIPO: "Chaves de imóvel" (fluxo atual) ou "Materiais".
CADASTRO DE MATERIAIS
- Criar o "Cadastro de materiais" com: nome, categoria (lista editável: sinalização, equipamentos, mobiliário de stand, uniformes, material gráfico, brindes, outros), código/patrimônio (opcional), foto, local de guarda, QUANTIDADE TOTAL, valor unitário (opcional, para controle de perdas), observações e o tipo:
  - RETORNÁVEL (fica com quem retirou até devolver ou transferir – ex.: placa, tablet, tenda);
  - CONSUMÍVEL (não volta – ex.: folders, brindes): na retirada apenas dá baixa no estoque.
- Mostrar para cada material: quantidade na imobiliária (disponível), quantidade com cada corretor e quantidade baixada (consumida/avariada/perdida); alerta opcional de estoque mínimo (aviso ao responsável quando o disponível ficar abaixo).
RETIRADA DE MATERIAIS (DA IMOBILIÁRIA PARA O CORRETOR)
- Escolher UM OU MAIS materiais e a QUANTIDADE de cada um (não permitir quantidade maior que a disponível na imobiliária).
- Vínculo opcional com um local/plantão ou evento (ex.: "Plantão Tenda – Botânico", "Feirão de sábado").
- Mantém: SELFIE obrigatória pela câmera, quem retira, mensagem por WhatsApp com LINK DE CONFIRMAÇÃO e situação "Aguardando confirmação" → "Retirada confirmada".
- SEM prazo de devolução, sem lembretes e sem cobranças.
- Após confirmada, o material passa a constar como "EM POSSE de [corretor]".
TRANSFERÊNCIA DE MATERIAIS ENTRE CORRETORES (ENVIO E RECEBIMENTO)
- Tela "Transferir material": o corretor que está com o material (ou o responsável pelo controle) registra o ENVIO:
  - escolher os materiais e as quantidades que estão em posse dele (não permitir enviar mais do que tem);
  - escolher o corretor que vai RECEBER;
  - motivo/observação (opcional, ex.: "passagem de plantão Tenda") e foto opcional do material.
- Situação da transferência: "EM TRÂNSITO – aguardando recebimento". O corretor de destino recebe notificação (push + painel) "[Corretor] enviou para você: [materiais e quantidades]", com os botões "CONFIRMAR RECEBIMENTO" e "RECUSAR" (com motivo).
- Ao confirmar o recebimento (com selfie opcional, conforme parâmetro em Configurações), a posse passa para o corretor de destino ("EM POSSE de [corretor de destino]") e o corretor de origem é avisado (painel).
- Recebimento parcial: o destino informa a quantidade recebida; a diferença fica como "Divergência na transferência" para o responsável pelo controle analisar.
- Recusa: a posse volta para o corretor de origem, com o motivo registrado.
- Enquanto estiver em trânsito, o material não pode ser transferido de novo.
- O responsável pelo controle (SDR) e os gestores veem todas as transferências em andamento.
DEVOLUÇÃO DE MATERIAIS (DO CORRETOR PARA A IMOBILIÁRIA)
- O corretor que está com o material devolve à imobiliária, sem prazo: o responsável pelo controle confere a quantidade devolvida de cada material (devolução parcial permitida) e marca, por item, "Em bom estado", "Avariado" ou "Perdido" (com observação e foto opcional).
- Itens avariados/perdidos dão baixa no estoque e ficam registrados com o valor (se cadastrado) e o responsável.
HISTÓRICO (ÊNFASE PRINCIPAL)
- Histórico completo e permanente de cada material (cadeia de posse): retirada, cada transferência (de quem, para quem, enviado em, recebido em, quantidades, motivo, divergências, recusas), devolução, avarias/perdas e baixas – sempre com data/hora, usuário e selfies/fotos quando houver.
- Telas de consulta:
  - por MATERIAL: com quem está hoje (e quantidade) e linha do tempo de todas as movimentações;
  - por CORRETOR: o que está em posse dele agora e o histórico de tudo o que já retirou, enviou e recebeu;
  - geral: filtros por material, categoria, corretor, tipo de movimentação, local/plantão e período, com exportação em Excel/PDF.
- O histórico não pode ser apagado nem editado (somente o Administrador pode incluir uma observação de correção, também registrada).
PAINEL
- O "Painel" passa a ter filtro por tipo (Chaves / Materiais / Todos). Para MATERIAIS: estoque disponível por material, materiais em posse dos corretores (por corretor), transferências em trânsito, divergências, avariados/perdidos e abaixo do estoque mínimo (sem indicadores de atraso).
CONFIGURAÇÃO
- Em Configurações → "Controle de chaves" (renomear para "Controle de chaves e materiais"), acrescentar para MATERIAIS: categorias, selfie no recebimento de transferência (sim/não), cargos responsáveis pelo controle (no momento: SDR; podendo escolher outros ou o cargo criado para o controle) e os modelos de mensagem de confirmação de retirada e de aviso de transferência (com os campos automáticos [nome], [materiais e quantidades], [link de confirmação], [nome da imobiliária]).
- As configurações de prazos, lembretes, cobranças e escalonamento continuam valendo SOMENTE para CHAVES.
PERMISSÕES
- Corretor: retira materiais, transfere os que estão com ele, confirma/recusa recebimentos e vê o próprio histórico.
- SDR (e o cargo de controle, se criado): controla tudo, registra devoluções, analisa divergências e cadastra materiais.
- Gerente, Gerente Administrativo e Administrador: veem tudo e configuram.
Testes:
- Item 1: provas das etapas 1 e 3; com o parâmetro "não permitir o mesmo corretor nos dois plantões do mesmo dia" LIGADO e DESLIGADO → em ambos, 2 corretores diferentes por turno; com ligado, nenhum corretor na manhã e na tarde do mesmo dia.
- Item 2: abrir o Meu CRM com várias colunas → barra horizontal aparece entre o resumo e os títulos das colunas; arrastar a barra de cima → colunas rolam; rolar pelas colunas → barra de cima acompanha; barra de baixo continua funcionando.
- Item 3: botão aparece como "Importar Planilha", no mesmo padrão dos demais, e a importação funciona como antes.
- Item 4: lead de TESTE sem orçamento → "Orçar"; criar um orçamento → troca para "Ver orçamento", que abre o orçamento; criar o segundo → "Ver orçamento" abre a lista com os dois e o botão "Novo orçamento"; excluir os dois → volta "Orçar".
- Item 5: cadastrar materiais de TESTE (2 placas e 1 tablet retornáveis, 500 folders consumíveis); corretor A retira 1 placa, o tablet e 100 folders com selfie → link de confirmação; sem prazo nem cobrança; estoque atualizado (folders baixados). Corretor A transfere a placa e o tablet para o corretor B → "em trânsito", B recebe notificação e confirma → posse com B e A avisado; transferência com recebimento parcial → divergência registrada; transferência recusada → posse volta para A. B devolve a placa em bom estado e o tablet avariado → baixa e registro. Conferir a linha do tempo completa da placa (retirada → transferência → devolução) e as telas por material e por corretor, e a exportação. Conferir que a retirada de CHAVES continua funcionando exatamente como antes (inclusive prazos, cobranças e senhas).
- Conferir que a roleta (distribuição, rodadas, ordem) e as demais rotinas continuam funcionando exatamente como antes.
FINALIZAÇÃO
- Incluir nos perfis de acesso: relatório de conformidade da escala (Gerente, Gerente Administrativo, Administrador e Supervisor que monta escala); barra de rolagem superior e links "Orçar"/"Ver orçamento" para todos os perfis que usam o Meu CRM; materiais (retirada, transferência entre corretores, recebimento, devolução e histórico) conforme as permissões descritas no item 5; e manter os planos do sistema atualizados.
- Ao terminar, apague todos os dados criados para teste durante a implementação (cópias de escala, leads, orçamentos, materiais, retiradas, transferências, devoluções, selfies, mensagens e registros de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe, os locais e as escalas reais, os kits de chaves reais e os demais dados reais já cadastrados.
