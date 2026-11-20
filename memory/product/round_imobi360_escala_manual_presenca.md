# Rodada — Nome Imobi360 (varredura final) + Escala manual (arrastar), sem plantão, VALIDAR + Confirmação de presença + Roletas "Exige presença"
(Regra contínua: web/PWA E app Android Expo.)
Notas do orquestrador:
- Item 1 (nome Imobi360 e ícone) JÁ foi feito numa rodada anterior: agora é fazer a varredura final para que não sobre nenhuma ocorrência visível de "Central de Vendas" (inclusive Sobre, manifest/nome curto do PWA, splash, label do APK, e-mails, WhatsApp, push, links públicos, ajudas e passo a passo). Manter package com.emergent.luhimoveis.rrafk1, assinatura, google-services.json; não tocar eas.json.
- Versão: o último APK gerado pelo usuário foi 1.0.14; o código está em 1.0.15 (ainda não houve build 1.0.15 informado). Manter 1.0.15, seguindo o controle de versão existente.
- Já existe a confirmação "Estou no plantão" (Roleta do Plantão, só quem confirma entra na roleta). Integrar os itens 3 e 4 com ela, sem criar duas confirmações paralelas confusas para o corretor; roletas existentes ficam com "Exige presença" = Não, conforme pedido.

Texto do usuário, literal:

No sistema Imobi360 (antigo "Central de Vendas"), faça o seguinte:
1. NOVO NOME DO SISTEMA: IMOBI360
- O sistema passa a se chamar "Imobi360". Trocar o nome "Central de Vendas" por "Imobi360" em todos os lugares onde ele aparece:
  - tela de login, tela de abertura (splash), cabeçalho/menu e título das páginas (aba do navegador);
  - botão "Sobre" (nome do sistema, versão e data de publicação);
  - PWA: nome e nome curto no manifest (nome que aparece no ícone instalado na tela inicial do celular);
  - app Android (.apk): nome exibido do aplicativo (label), mantendo o MESMO package e a MESMA assinatura, para que a nova versão instale por cima da atual sem desinstalar;
  - e-mails, mensagens de WhatsApp, notificações push, links públicos (autocadastro, orçamento enviado ao cliente) e rodapés onde o nome do sistema aparece;
  - textos de ajuda, mensagens do sistema e passo a passo enviados aos corretores.
- NÃO alterar: dados da imobiliária (LUH Imóveis), textos dos contratos/pré-contratos, dados cadastrados, rotas internas, URLs/domínio atuais (se for trocar o domínio, será um pedido separado) e nenhuma regra de cálculo.
- Gerar a nova versão do app (web/PWA e .apk) seguindo o controle de versão já existente, com o aviso de atualização no celular.
2. ESCALA – MONTAGEM MANUAL PELO GESTOR (ARRASTAR CORRETORES), DIAS SEM PLANTÃO E BOTÃO VALIDAR
MODO DE MONTAGEM
- Na tela de montagem da escala, ao criar ou abrir uma escala, oferecer dois modos: "GERAR AUTOMATICAMENTE" (como hoje) e "MONTAR MANUALMENTE".
- O modo manual usa a CONFIGURAÇÃO DO PLANTÃO/ESCALA já cadastrada: local, período (data inicial e final), dias da semana em que funciona, turnos e horários, quantidade de corretores por dia/turno (número ou "Todos") e as exceções por período.
- É possível alternar: gerar automaticamente e depois ajustar manualmente, ou montar manualmente e pedir para o sistema "Completar vagas em aberto" automaticamente.
- Valem as regras já existentes de rascunho, salvamento automático, lista de escalas salvas, publicação, Escala Geral e alteração depois de publicada.
GRADE DA ESCALA (DIAS EM COLUNAS)
- Exibir a escala em grade:
  - COLUNAS = os dias do período configurado (um dia por coluna, com data e dia da semana, ex.: "Sex 05/12"), na ordem do período; com rolagem horizontal quando o período for longo e opção de ver por semana;
  - LINHAS = os turnos/horários do plantão (ex.: Manhã 08h–13h, Tarde 13h–18h);
  - cada célula (dia × turno) mostra as vagas: os corretores já colocados e o contador "preenchido/necessário" (ex.: "1/2"), com cores (verde completo, amarelo incompleto, vermelho vazio, azul acima da quantidade).
- Dias em que a escala não funciona (pela configuração) aparecem cinza, bloqueados.
ARRASTAR OS CORRETORES
- Painel lateral "Corretores disponíveis" (força de trabalho da escala), com foto, nome, quantidade de plantões já colocados no período, e ícones de restrições/preferências/folgas; busca e filtro por equipe e produto.
- ARRASTAR o corretor do painel para a célula (dia × turno) para escalá-lo; arrastar de uma célula para outra para mudar; arrastar para fora (ou "x" no nome) para retirar.
- Permitir selecionar várias células (ex.: todas as sextas da manhã) e soltar o corretor em todas de uma vez.
- No celular: tocar no corretor e depois na(s) célula(s) para colocá-lo (alternativa ao arrastar).
- Ao soltar, mostrar na hora um alerta visual na célula se houver problema (ex.: corretor com restrição naquele dia, já escalado em outra escala no mesmo dia, dias consecutivos), sem bloquear o arrastar – a checagem completa é feita no botão VALIDAR.
MARCAR PERÍODO SEM PLANTÃO
- Permitir marcar dias/turnos em que NÃO haverá plantão (ex.: feriado, evento, manutenção do stand):
  - selecionar um dia, um turno, várias células ou um intervalo de datas → botão "Marcar sem plantão", com motivo (ex.: "Feriado – Natal");
  - as células marcadas ficam hachuradas/cinza com o motivo, não recebem corretores, não entram na Roleta do Plantão nem nos avisos de plantão;
  - botão "Desmarcar" para voltar a ter plantão.
- Se a célula já tinha corretores, perguntar "Remover os corretores escalados e marcar sem plantão?".
BOTÃO "VALIDAR"
- Incluir o botão "VALIDAR" na tela de montagem (manual e automática), que verifica TODA a escala e lista as inconsistências, divididas em:
  - ERROS (impedem publicar): corretor em dois turnos sobrepostos no mesmo horário; corretor escalado em outra escala de MAIOR prioridade no mesmo dia; corretor com restrição de dia da semana ou preferência de turno "Obrigatória" violada; corretor inativo, com cadastro incompleto ou que não vende o produto da escala; corretor de folga/férias/indisponível; corretor em célula marcada "sem plantão";
  - ALERTAS (permitem publicar com confirmação): vagas incompletas ou acima da quantidade configurada; dupla repetida em plantões consecutivos; corretor em dias consecutivos; preferência de turno não atendida; distribuição desequilibrada de plantões entre os corretores (ex.: fins de semana concentrados).
- Resultado em lista, agrupado por dia, com o tipo, o corretor, a célula e o motivo; clicar no item leva direto à célula com o problema (destacada).
- Mostrar "Escala validada sem inconsistências" quando estiver tudo certo.
- Ao clicar em "Publicar" ou "Salvar e atualizar a escala publicada", rodar a validação automaticamente: com ERROS, bloquear; só com ALERTAS, pedir confirmação.
3. CONFIRMAÇÃO DE PRESENÇA DO CORRETOR NO PLANTÃO
CONFIGURAÇÃO NA ESCALA
- Na montagem da escala, incluir o campo "Corretores devem confirmar presença" (Sim/Não – padrão: Não), com:
  - momento do pedido de confirmação: no início do turno ou X minutos antes (parâmetro; padrão: 15 minutos antes do início do turno);
  - reenvio do lembrete a cada X minutos enquanto não confirmar (padrão: 15 minutos), até o fim do turno.
COMO FUNCIONA
- No momento definido, cada corretor escalado naquele turno recebe a notificação (push + dashboard/painel): "Confirme sua presença no plantão [local] – [data] – [turno]", com o botão "CONFIRMAR PRESENÇA".
- No dashboard do corretor, enquanto não confirmar, fica um card em destaque com o botão "Confirmar presença".
- Enquanto NÃO confirmar a presença, o corretor NÃO participa da roleta de distribuição de leads que exige presença (item 4), e recebe o aviso: "Você não está recebendo leads porque ainda não confirmou sua presença no plantão. Confirme para entrar na roleta."
- Ao confirmar, ele entra automaticamente na roleta (na rodada atual, como "ainda não recebeu"), e o card some.
- Registrar data/hora da confirmação.
- O Gerente/Supervisor/SDR vê, na tela da escala, na Roleta do Plantão e na Escala Geral, o status de cada corretor do turno: "Presença confirmada (hh:mm)" / "Aguardando confirmação" / "Não confirmou"; e recebe um aviso no painel quando um corretor não confirmar até X minutos após o início do turno (padrão: 30 minutos).
- O Gerente pode confirmar a presença no lugar do corretor (ex.: corretor sem celular), com motivo registrado no histórico.
- O pedido de confirmação dos participantes pelo SDR/Gerente (já existente na Roleta do Plantão) continua funcionando; a presença confirmada pelo corretor é uma verificação a mais.
4. ROLETAS – ATRIBUTO "OBRIGATORIEDADE DE PRESENÇA"
- Na criação e na edição de qualquer roleta (inclusive a Roleta do Plantão), incluir o atributo "Exige presença confirmada do corretor" (Sim/Não).
- Com "Sim": só recebem leads dessa roleta os corretores com presença CONFIRMADA no turno atual (item 3); os demais ficam na coluna/situação "Fora – presença não confirmada" no painel da roleta (fila e caixinhas), sem contar como vez na rodada, e entram automaticamente quando confirmarem.
- Quando a roleta exige presença, o pedido de confirmação (item 3) é enviado aos corretores da roleta mesmo que a escala não tenha o campo marcado.
- Com "Não": a roleta funciona como hoje, sem exigir confirmação de presença.
- Para as roletas já existentes, definir "Não" como padrão (o gestor liga quando quiser).
- Mostrar o atributo na lista de roletas e no painel da roleta (ícone "Presença obrigatória").
Testes:
- Conferir o nome "Imobi360" no login, menu, aba do navegador, "Sobre", ícone do PWA instalado, nome do app Android após atualizar por cima, e-mails, WhatsApp, push e links públicos; procurar o texto "Central de Vendas" e confirmar que não sobrou nenhuma ocorrência visível; o app Android atualiza por cima sem desinstalar.
- Montagem manual (escala de TESTE): abrir uma escala com período de 2 semanas, 2 turnos e quantidades diferentes por dia → grade com os dias em colunas e os turnos em linhas; arrastar corretores para as células (computador) e tocar/colocar (celular); selecionar várias sextas e soltar um corretor em todas; mover e retirar corretores.
- Marcar um feriado e um turno específico como "sem plantão" → células cinza com motivo, sem corretores e fora da roleta; desmarcar.
- VALIDAR com: corretor com restrição de dia, corretor em escala de maior prioridade no mesmo dia, vaga incompleta e dias consecutivos → lista com erros e alertas, clique leva à célula; tentar publicar com erro → bloqueado; corrigir os erros → publica com confirmação dos alertas.
- Presença (escala e roleta de TESTE): escala com "Corretores devem confirmar presença" = Sim → no horário configurado o corretor recebe push e card no dashboard; sem confirmar, não recebe leads da roleta com presença obrigatória e vê o aviso; confirmar → entra na roleta na rodada atual; gerente vê os status e é avisado de quem não confirmou; gerente confirma no lugar do corretor com motivo.
- Roleta com "Exige presença" = Não → distribui normalmente sem confirmação; roletas existentes ficam com "Não".
FINALIZAÇÃO
- Inclua as novas funções nos perfis de acesso (novo nome para todos os perfis; montagem manual, marcar sem plantão, validar e configurar confirmação de presença na escala para Gerente e Administrador, e Supervisor conforme as regras já existentes; confirmar a própria presença para o Corretor; acompanhar presenças para SDR, Supervisor, Gerente, Diretor e Administrador; confirmar presença no lugar do corretor para Gerente e Administrador; atributo "Exige presença confirmada" na roleta para quem cria/edita roletas) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (escalas, roletas, presenças, leads e notificações de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe, as escalas e roletas reais (roletas com "Exige presença" = Não) e os demais dados reais já cadastrados.
