# Rodada: Importação de planilha – correção/complemento do telefone e edição dos campos inválidos
Contexto:
- O item 1 (datas da proposta) JÁ foi construído e testado de ponta a ponta (ver round_proposta_datas.md). Só conferir que continua certo, sem refazer.
- Na rodada da importação, o campo principal do telefone ficou no formato antigo (só dígitos com DDD) e o E.164 num campo próprio. Agora o pedido é gravar em E.164 "como já é feito no sistema" e fazer a duplicidade usar o telefone CORRIGIDO. Fazer a busca de duplicados funcionar com o telefone corrigido sem quebrar os leads atuais. Explicar ao root como ficou.
- Não tocar na roleta nem nos cálculos.
Pedido do usuário (literal, item 2):

2. IMPORTAÇÃO DE PLANILHA – CORREÇÃO E COMPLEMENTO DO TELEFONE E EDIÇÃO DOS CAMPOS INVÁLIDOS
NA TELA DE IMPORTAÇÃO (PASSO DE ASSOCIAÇÃO DAS COLUNAS)
- Incluir o bloco "COMPLEMENTO DO TELEFONE", com:
  - PAÍS (lista de países com o código; padrão: Brasil +55) – usado quando o número da planilha vier SEM o código do país;
  - DDD PADRÃO (2 dígitos; padrão: DDD da imobiliária cadastrado em Configurações, ex.: 61) – usado quando o número vier SEM DDD;
  - "INCLUIR O 9 INICIAL EM CELULARES" (marcado por padrão) – para números de celular brasileiros que vierem com 8 dígitos (formato antigo), acrescentar o 9 na frente.
REGRAS DE CORREÇÃO (APLICADAS A CADA LINHA)
- Limpar o número: retirar espaços, parênteses, traços, pontos, "+" e o zero de operadora/longa distância no início (ex.: "0 61", "061", "0XX61").
- Se o número já vier com o código do país (ex.: começando com 55 e com o tamanho correto), manter.
- Brasil:
  - 8 dígitos → número sem DDD: acrescentar o DDD padrão; se for celular (começa com 6, 7, 8 ou 9) e a opção do 9 estiver marcada, acrescentar o 9 → DDD + 9 + número;
  - 9 dígitos começando com 9 → celular sem DDD: acrescentar o DDD padrão;
  - 10 dígitos (DDD + 8 dígitos) → se for celular (o número após o DDD começa com 6, 7, 8 ou 9) e a opção do 9 estiver marcada, acrescentar o 9 após o DDD; se for fixo (começa com 2, 3, 4 ou 5), manter sem o 9;
  - 11 dígitos (DDD + 9 + 8 dígitos) → correto, manter;
  - validar o DDD (lista de DDDs válidos do Brasil).
- Outros países: aplicar o código do país escolhido e validar pelo formato do país.
- Gravar sempre no formato internacional E.164 (ex.: +5561999998888), como já é feito no sistema, e exibir no formato do país (ex.: +55 (61) 99999-8888).
CRÍTICA COM EDIÇÃO DOS CAMPOS INVÁLIDOS (ANTES DE IMPORTAR)
- Na tela de prévia/crítica, as linhas com problema aparecem destacadas, e o CAMPO considerado INVÁLIDO (telefone, nome, data ou termômetro) fica EDITÁVEL ali mesmo, na própria linha, com a mensagem do problema ao lado (ex.: "Telefone inválido", "DDD inexistente", "Nome em branco", "Data inválida").
- Ao editar o campo, o sistema VALIDA na hora de novo (aplicando as mesmas regras de correção do telefone); se ficar válido, a linha passa automaticamente de "Com erro" para "Pronta para importar".
- Permitir também:
  - "Ignorar esta linha" (não importar);
  - filtro "Mostrar só as linhas com erro";
  - contador atualizado ("X prontas, Y com erro, Z ignoradas").
- A importação só considera as linhas prontas; as linhas que continuarem com erro e não forem ignoradas aparecem no aviso antes de confirmar: "Y linhas ainda com erro não serão importadas. Deseja continuar?".
- Os valores editados ficam registrados no histórico da importação (valor original × valor corrigido e quem corrigiu).
- Depois da importação, no relatório final, as linhas rejeitadas também podem ser corrigidas na mesma tela e importadas com o botão "Corrigir e importar as rejeitadas", sem precisar subir a planilha de novo.
PRÉVIA E RELATÓRIO
- Na prévia, mostrar a coluna "Telefone original" ao lado de "Telefone corrigido", destacando os que foram ajustados (ex.: "DDD incluído", "9 incluído", "código do país incluído").
- No relatório final, informar quantos telefones foram corrigidos automaticamente, quantos campos foram editados manualmente na crítica, quantas linhas foram ignoradas e quantas rejeitadas.
- A verificação de duplicidade (lead já existente) passa a usar o telefone CORRIGIDO (inclusive após a edição manual).
TELEFONES JÁ IMPORTADOS
- Incluir, na tela de importação, a opção "Corrigir telefones de importações anteriores": aplica as mesmas regras aos leads criados por importações anteriores (do próprio corretor; os gestores podem escolher o corretor), mostrando antes a prévia "original × corrigido" (com edição manual dos que continuarem inválidos) para confirmar; registrar a correção no histórico do lead. Se a correção gerar um telefone igual ao de outro lead já existente, não alterar e listar o caso para análise.
Testes (com planilhas e leads de TESTE):
- Importar planilha com telefones: "99998888" (8 dígitos), "999998888", "(61) 9999-8888", "61 99999-8888", "061 3333-4444" (fixo), "+55 61 99999-8888", "5561999998888" e um número inválido, com País = Brasil, DDD padrão = 61 e "incluir 9" marcado → corrigidos para +5561999998888 (celulares) e +556133334444 (fixo); prévia mostrando original × corrigido.
- Na crítica: o telefone inválido, uma linha sem nome e uma data inválida aparecem com o campo editável; corrigir o telefone e o nome → linhas passam para "Pronta para importar"; ignorar a linha da data → não importada; contador atualizado; histórico da importação com original × corrigido.
- Após importar com uma linha ainda com erro → "Corrigir e importar as rejeitadas" funciona sem subir a planilha de novo.
- Desmarcar "incluir 9" → celulares de 8 dígitos ficam sem o 9.
- "Corrigir telefones de importações anteriores" → prévia com edição, confirmação e histórico; caso de telefone igual a outro lead → não altera e lista.
- Conferir que a roleta e as demais rotinas continuam funcionando exatamente como antes.
FINALIZAÇÃO
- Inclua os ajustes nos perfis de acesso (complemento e correção de telefone e edição dos campos inválidos na importação para todos os perfis que importam planilha; correção de importações anteriores – própria para o Corretor e de qualquer corretor para Supervisor, Gerente, Gerente Administrativo, Diretor e Administrador) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (planilhas, leads importados e registros de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe e os demais dados reais já cadastrados.
