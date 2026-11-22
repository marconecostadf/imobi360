# Rodada: Botânico com provas (PRIORIDADE) + Importação de planilha + Termômetro + Validação da roleta só para marcados + Campo maior no CRM
Contexto importante:
- O construtor NÃO acessa a produção. Preview e produção têm bancos separados. A "cópia da configuração real do Botânico" só pode ser a do preview, mais as variações que a produção possa ter. Se o usuário enviar prints/valores da produção (Diagnóstico da geração, grade do local), eles serão adicionados aqui.
- Rodada anterior: criado "Diagnóstico da geração", grade mostrando o valor real gravado, aviso "grade abaixo das vagas" e botão "Limpar grade". O usuário publicou e o erro CONTINUA, e agora a Roleta do Plantão também mostra só 1 corretor. Investigar também GRAVAÇÃO, EXIBIÇÃO e LEITURA pela Roleta do Plantão, não só a geração.
- Item 4: muda SOMENTE a validação da tela de criação/edição da roleta. Distribuição, rodada, ordem e participação ficam iguais.
- Item 1 primeiro: enviar ao root a Etapa 1 (provas) antes de corrigir.

Pedido do usuário (literal):

No sistema Imobi360, faça os seguintes ajustes (alterar SOMENTE o que está descrito abaixo; não mexer em nenhuma outra rotina, principalmente nas regras de distribuição da roleta). Comece pelo item 1, que é prioridade.
1. ERRO PERSISTENTE – BOTÂNICO GERA SOMENTE 1 CORRETOR POR PLANTÃO (CONFIGURADO PARA 2)
Situação atual:
- O local/plantão do BOTÂNICO está configurado com 2 VAGAS, mas a geração da escala continua colocando SOMENTE 1 corretor, e a escala e a Roleta do Plantão do Botânico mostram somente 1 corretor. O erro CONTINUA depois da última correção; desta vez, quero a investigação com PROVAS (dados reais e rastreamento passo a passo), antes e depois da correção.
ETAPA 1 – INVESTIGAÇÃO COM PROVAS (sem alterar dados reais)
Faça uma CÓPIA de teste da configuração real do Botânico (mesmo local, mesmos turnos, mesma quantidade, mesmas exceções, mesmos corretores e regras) e gere a escala de teste para o mesmo período. Me mostre:
a) A configuração REAL lida pelo gerador no momento da geração: valor exato da quantidade de corretores por dia/turno, de onde ele foi lido (tabela/campo) e se é por dia ou por turno. Mostre também o valor gravado no banco e o valor exibido na tela de configuração – se forem diferentes, aponte.
b) RASTREAMENTO DE UM DIA COMPLETO (ex.: um sábado e uma terça), para cada turno:
   - quantidade de vagas que o gerador considerou;
   - lista de TODOS os corretores vinculados ao Botânico e, para cada um, se ficou APTO ou foi DESCARTADO, e a regra exata que o descartou;
   - por que a 2ª vaga não foi preenchida (qual linha/condição do código encerrou o preenchimento do turno).
c) O que foi GRAVADO na escala gerada (quantos corretores por dia/turno estão salvos no banco) × o que a TELA da escala mostra × o que a Roleta do Plantão lê – para descobrir se o problema está na GERAÇÃO, na GRAVAÇÃO, na EXIBIÇÃO ou na LEITURA da roleta.
d) Comparar com outro local que gere 2 ou mais corretores corretamente: qual diferença de configuração ou de código faz o Botânico gerar só 1.
e) O que a correção anterior alterou e por que não resolveu.
ETAPA 2 – CORREÇÃO
- Corrigir a causa encontrada (configuração, gravação, geração, exibição ou leitura).
- Regras que devem valer (já definidas):
  - preencher a quantidade CONFIGURADA no local (2 vagas) em cada dia/turno, usando sempre a configuração ATUAL do local;
  - regras de "evitar" (dias consecutivos, mesma dupla, variação de duplas, preferência/percentual de turno) são PREFERÊNCIAS: se impedirem completar as vagas, quebrar a regra o mínimo possível, preencher e INFORMAR a regra quebrada e o motivo;
  - só deixar vaga sem corretor quando NÃO houver corretor apto pelas regras OBRIGATÓRIAS (indisponibilidade, escala de maior prioridade, não vende o produto, parâmetro obrigatório do local), mostrando "VAGA ABERTA – PREENCHER MANUALMENTE" com o motivo;
  - a tela da escala e a Roleta do Plantão devem mostrar TODOS os corretores gravados no turno.
ETAPA 3 – PROVA DA CORREÇÃO
- Gerar de novo a cópia de teste do Botânico e me mostrar uma tabela com TODOS os dias/turnos do período: vagas configuradas × corretores escalados (nomes) × vagas abertas (com motivo) × regras quebradas (com motivo).
- Mostrar a Roleta do Plantão de teste de um turno do Botânico com os 2 corretores.
- Só considerar resolvido se todos os turnos tiverem 2 corretores ou "vaga aberta" com motivo.
- Repetir a geração de teste em outro local com 2 vagas → 2 corretores por turno.
- NÃO alterar a escala publicada real do Botânico: depois da prova, me avisar que ela pode ser regerada (eu decido quando regerar).
2. IMPORTAÇÃO DE LEADS POR PLANILHA EXCEL – PELO CORRETOR
ONDE FICA
- Na tela do corretor (Meu CRM / Meus leads), incluir o botão "IMPORTAR PLANILHA".
- Aceitar arquivos Excel (.xlsx e .xls) e também .csv, até 1.000 linhas por importação (parâmetro editável em Configurações).
PASSO 1 – ENVIAR O ARQUIVO
- O corretor seleciona o arquivo; se houver mais de uma aba, escolhe a aba; o sistema identifica a linha de cabeçalho e mostra uma prévia das primeiras 10 linhas.
PASSO 2 – ASSOCIAR AS COLUNAS DA PLANILHA COM OS CAMPOS DO SISTEMA
- Tela de associação: para cada campo do sistema, o corretor escolhe a coluna da planilha correspondente (lista com os títulos das colunas), com sugestão automática pelo nome do cabeçalho (ex.: "Nome", "Cliente" → Nome; "Telefone", "Celular", "WhatsApp" → Telefone):
  - NOME (obrigatório);
  - TELEFONE (obrigatório);
  - DATA DE CADASTRO (opcional – se vazia, usar a data da importação);
  - ANOTAÇÃO (opcional – entra como a primeira anotação/acompanhamento do lead);
  - TERMÔMETRO (opcional – aceita "frio", "morno", "quente"; item 3).
- Colunas não associadas são ignoradas. Mostrar a prévia de como os dados vão entrar, já formatados.
PASSO 3 – ESCOLHER O PRODUTO
- Campo "PRODUTO" obrigatório: escolher na tela o produto para o qual os leads vão entrar; a lista mostra SOMENTE os produtos que o corretor participa/vende ("Produtos que vende" do cadastro dele) e que estejam ativos.
PASSO 4 – VALIDAR E IMPORTAR
- Todos os leads importados entram como NOVOS: na primeira fileira do fluxo ("Novo lead"), com o produto de interesse escolhido, atribuídos ao PRÓPRIO CORRETOR (sem passar pela roleta e sem contar como vez na roleta) e com a origem "Importação de planilha" (incluir essa origem na tabela de origens, se não existir).
- Validações linha a linha:
  - telefone: limpar caracteres, aceitar com ou sem DDD/DDI (sem DDI, considerar +55), validar e gravar em E.164; telefone inválido → linha rejeitada;
  - nome vazio → linha rejeitada;
  - data em formatos comuns (dd/mm/aaaa, dd/mm/aa, data do Excel); data inválida → usar a data da importação e avisar;
  - linhas repetidas dentro da própria planilha → importar uma só.
- DUPLICIDADE com leads já existentes (pelo telefone), seguindo as regras já existentes de lead que entra novamente:
  - lead já é do próprio corretor → não duplicar; registrar a nova entrada no histórico e marcar como "Já existente";
  - lead pertence a OUTRO corretor → NÃO importar e informar apenas "Lead já cadastrado no sistema" (sem mostrar o nome do outro corretor); avisar o Gerente da equipe (painel) com a lista desses casos.
- Antes de gravar, mostrar o resumo: "X leads novos serão importados, Y já existentes, Z com erro" e o botão "CONFIRMAR IMPORTAÇÃO".
- Depois de importar, mostrar o relatório final com a lista de cada linha (importada / já existente / rejeitada e o motivo) e o botão "Baixar relatório" (Excel com os erros, para corrigir e importar de novo).
- "DESFAZER IMPORTAÇÃO": até 24 horas depois, o corretor (ou o Gerente) pode desfazer a importação inteira, removendo somente os leads criados por ela que ainda não tiveram movimentação.
- Os leads importados seguem as rotinas já existentes (follow-up padrão, kanban, agenda); para não gerar muitos follow-ups no mesmo dia, distribuir o início da sequência de follow-up dos leads importados ao longo dos próximos dias úteis (máximo de 20 por dia – parâmetro editável).
- Registrar no histórico: quem importou, data/hora, arquivo, produto e quantidades.
- Os perfis acima do corretor (Supervisor, Gerente, Gerente Administrativo, Diretor e Administrador) também podem usar a importação escolhendo para qual corretor os leads vão.
3. TERMÔMETRO DO CLIENTE (FRIO / MORNO / QUENTE)
- Criar no lead o campo "TERMÔMETRO", com as opções:
  - FRIO (azul, ícone ❄);
  - MORNO (laranja/amarelo, ícone ☀);
  - QUENTE (vermelho, ícone 🔥);
  - padrão para leads novos e antigos: "NÃO AVALIADO" (cinza).
- O termômetro é alimentado pelo CORRETOR no dia a dia:
  - alteração rápida direto no card do kanban/CRM (tocar no ícone e escolher), na lista e dentro do lead;
  - cada alteração fica no histórico do lead (data/hora, de → para, quem alterou e observação opcional).
- Mostrar o termômetro como selo/ícone no card do lead (sem mudar a cor do card, para não conflitar com as cores do kanban e os alertas em vermelho).
- Lembrete de atualização: se o termômetro de um lead ativo não for atualizado há X dias (parâmetro em Configurações, padrão 3 dias), o card mostra "Atualizar termômetro" e o corretor recebe um lembrete diário único no painel com a lista desses leads.
- Filtros por termômetro no CRM (inclusive na coluna "TODOS" dos gestores), na lista de leads e nas extrações.
- Dashboard/relatório: quantidade de leads por termômetro, por corretor e por produto, e a evolução no período (ex.: quantos passaram de morno para quente).
- Na importação por planilha (item 2), a coluna associada ao termômetro preenche o campo (valores não reconhecidos → "Não avaliado").
- Quem altera: o corretor responsável pelo lead e a cadeia superior (Supervisor, Gerente, Gerente Administrativo, Diretor e Administrador). Os demais só visualizam.
4. CRIAÇÃO/EDIÇÃO DE ROLETA – NÃO CRITICAR CORRETOR QUE NÃO ESTÁ PARTICIPANDO
Situação atual: na criação/edição da roleta, o sistema critica (mostra erro/alerta ou impede salvar) por causa de regras de corretores (ex.: indisponibilidade, restrição/preferência, notificações desligadas, cadastro incompleto, não vende o produto, conflito de escala), mesmo quando esse corretor NÃO está participando da roleta (checkbox de participação DESMARCADO).
Comportamento correto:
- Na criação e na edição de qualquer roleta, as validações/críticas de regras de corretor devem considerar SOMENTE os corretores com o checkbox de participação MARCADO.
- Corretor com o checkbox DESMARCADO é DESCONSIDERADO: nenhuma crítica, alerta, erro ou bloqueio por causa das regras dele; a roleta salva normalmente.
- Se o corretor for MARCADO depois, as críticas das regras dele passam a valer normalmente (como hoje).
- Na lista de corretores da tela da roleta, o corretor desmarcado pode continuar mostrando o ícone informativo das regras dele (sem alerta), apenas para consulta.
- Não alterar nenhuma regra de distribuição, rodada, ordem ou participação da roleta: somente a validação na tela de criação/edição.
5. MEU CRM – CAMPO MAIOR PARA DIGITAR O QUE FOI CONVERSADO / OBSERVAÇÕES
- No "Meu CRM" (no card/lead, no registro de acompanhamento/conversa, nas observações e na conclusão de follow-up), aumentar o campo de texto onde o corretor digita o que foi conversado ou alguma observação:
  - altura inicial de, no mínimo, 6 linhas visíveis;
  - o campo cresce automaticamente conforme o texto é digitado, até 15 linhas; acima disso, rolagem dentro do campo;
  - botão "Expandir" (tela cheia) para escrever textos longos, com "Salvar" e "Cancelar";
  - limite de caracteres de pelo menos 5.000 por registro, com contador discreto (ex.: "320/5000");
  - manter as quebras de linha ao salvar e ao exibir no histórico.
- No histórico do lead, mostrar o texto completo de cada anotação (com "ver mais/ver menos" para textos longos), com data/hora e autor.
- Aplicar no computador, no celular (PWA) e no app Android (no celular, o campo ocupa a largura toda e o teclado não pode esconder o botão "Salvar").
- Somente aumento do campo: não alterar as regras de acompanhamento, follow-up, kanban ou histórico.
Testes (com corretores, produtos, planilhas, roletas, escalas e leads de TESTE):
- Item 1: provas das etapas 1 e 3 conforme descrito (tabela completa do período do Botânico de teste com 2 corretores por turno ou vaga aberta com motivo, e Roleta do Plantão de teste com os 2 corretores).
- Importar uma planilha com colunas "Cliente", "Celular", "Data", "Obs" e "Temperatura" → sugestões automáticas corretas, associação ajustável, prévia formatada; lista de produtos só com os que o corretor vende; confirmar → leads como "Novo lead", do próprio corretor, com produto, origem "Importação de planilha", anotação e termômetro.
- Planilha com telefones em formatos variados, linha sem nome, telefone inválido, data inválida e linhas repetidas → validações e relatório com o motivo; "Baixar relatório" funciona.
- Telefone de lead já do corretor → "Já existente" sem duplicar; de outro corretor → não importado, sem mostrar o nome, e Gerente avisado.
- "Desfazer importação" dentro de 24 horas → remove só os leads sem movimentação.
- Importação de 100 leads → follow-ups distribuídos no máximo 20 por dia útil.
- Gerente importa escolhendo o corretor de destino → leads no corretor escolhido.
- Termômetro: alterar no card (Frio → Morno → Quente) → selo atualizado e histórico registrado; lead sem atualização há 3 dias (simular) → aviso "Atualizar termômetro" e lembrete; filtros e dashboard por termômetro corretos.
- Roleta: criar uma roleta com um corretor que tem indisponibilidade/cadastro incompleto e está DESMARCADO → salva sem nenhuma crítica; marcar esse corretor → a crítica aparece como hoje; desmarcar de novo → crítica some.
- Meu CRM: abrir o registro de acompanhamento → campo com 6 linhas, crescendo até 15; "Expandir" em tela cheia; digitar um texto de 3.000 caracteres com quebras de linha → salva e aparece completo no histórico com "ver mais"; no celular, o botão "Salvar" continua visível com o teclado aberto.
- Conferir que a distribuição da roleta e as demais rotinas continuam funcionando exatamente como antes.
FINALIZAÇÃO
- Inclua as novas funções nos perfis de acesso (importação de planilha para o Corretor – para si – e para Supervisor, Gerente, Gerente Administrativo, Diretor e Administrador – escolhendo o corretor; termômetro alterado pelo corretor responsável e pela cadeia superior, visível para todos os perfis do CRM; parâmetros de importação e do lembrete do termômetro em Configurações para Gerente e Gerente Administrativo; validação da roleta só para participantes marcados, para quem cria/edita roletas; campo maior de anotações para todos os perfis do CRM; escala mantém os perfis atuais) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (cópias de configuração, escalas, roletas, leads importados, planilhas, relatórios, anotações, históricos e notificações de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe, os locais, escalas e roletas reais e os demais dados reais já cadastrados.
