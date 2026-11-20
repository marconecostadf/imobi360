# Rodada — Escala: percentual Manhã/Tarde, "Restrição"→"Preferência", inversão manhã/tarde, regras quebradas com motivo, plantões vagos, "+ REGRA" com indisponibilidade por dias da semana
(web/PWA E app Android Expo. Versão 1.0.15.)
Notas do orquestrador:
- NÃO mexer na roleta (`git diff f348cce` nos arquivos da roleta deve continuar vazio).
- Já existe "Preferência de turno" com percentuais Manhã/Tarde (rodada impressão/escala) e as Indisponibilidades (round_indisponibilidades.md, round_indisp_restricoes_individuais.md). Integrar o item 1 ao que já existe, sem criar cadastro paralelo; manter os dados reais existentes valendo.
- Item 6 remove o botão "+ Indisponibilidade" da linha do corretor criado na rodada anterior, levando-o para dentro de "+ REGRA" (mesma base escala_restricoes). A regra antiga "+ regra › Folga/indisponível (De/Até)" (base separada) — unificar com a Indisponibilidade da base nova dentro de "+ REGRA", sem perder dados existentes.

Texto do usuário, literal:

No sistema Imobi360, faça os seguintes ajustes (alterar SOMENTE o que está descrito abaixo; não mexer em nenhuma outra rotina, principalmente na roleta):
1. MONTAGEM DA ESCALA – PERÍODO (MANHÃ/TARDE) COM PERCENTUAL
SITUAÇÃO ATUAL
- Nas regras individuais do corretor, na montagem da escala, ao escolher o PERÍODO (ex.: "Manhã"), hoje não há como definir quanto dos plantões dele deve ficar nesse período.
O QUE FAZER
- Ao escolher o período (Manhã ou Tarde), abrir ao lado o campo "PERCENTUAL DOS PLANTÕES NESTE PERÍODO", de 1% até 100% (padrão: 100%).
- CÁLCULO:
  - PLANTÕES NO PERÍODO ESCOLHIDO = total de plantões do corretor no período da escala × percentual, ARREDONDADO PARA BAIXO (sem casas decimais, pois plantão é número inteiro);
  - PLANTÕES NO OUTRO PERÍODO = total de plantões − plantões no período escolhido.
  - Exemplos:
    - 80% Manhã, 10 plantões → 10 × 80% = 8 → 8 pela manhã e 2 à tarde;
    - 75% Manhã, 10 plantões → 7,5 → arredonda para baixo = 7 → 7 pela manhã e 3 à tarde;
    - 100% Manhã → todos pela manhã;
    - 50% Tarde, 9 plantões → 4,5 → 4 à tarde e 5 pela manhã.
- Ao lado do campo, mostrar a prévia: "Com [N] plantões: [X] manhã / [Y] tarde" (atualizada conforme a escala é gerada ou montada).
- O gerador automático distribui os plantões do corretor seguindo essas quantidades; na montagem manual e no VALIDAR, mostrar o realizado × previsto (ex.: "Manhã 7/8 – Tarde 3/2") e alertar quando estiver diferente.
- Os percentuais já cadastrados continuam valendo; onde não houver percentual, considerar 100% no período escolhido.
2. TROCAR O TEXTO "RESTRIÇÃO" POR "PREFERÊNCIA" (SOMENTE O TEXTO)
- Nessa seção da montagem da escala (período Manhã/Tarde por corretor), trocar a palavra "RESTRIÇÃO" por "PREFERÊNCIA" em títulos, botões, rótulos, mensagens, avisos, VALIDAR e histórico (ex.: "Restrição de período" → "Preferência de período").
- É SOMENTE TROCA DE TEXTO: NÃO mudar a regra, a forma de cálculo nem o comportamento atual (o que hoje é obrigatório continua obrigatório; o que hoje é tratado como alerta continua alerta).
- Não alterar o texto das INDISPONIBILIDADES (dias da semana, período de datas, data específica), que continuam com o nome atual.
3. MESMOS CORRETORES EM DIAS SEGUIDOS – INVERTER MANHÃ E TARDE
- Quando for necessário repetir os MESMOS corretores em dias seguidos, divididos entre os plantões da manhã e da tarde, o sistema deve INVERTER os turnos deles no dia seguinte:
  - Ex.: SEGUNDA: PAULA pela manhã e JACY à tarde → TERÇA: JACY pela manhã e PAULA à tarde.
  - Se a repetição continuar (3 dias ou mais), seguir alternando a cada dia (quarta: PAULA manhã e JACY tarde; e assim por diante).
- A inversão é feita automaticamente pelo gerador e também sugerida na montagem manual (botão "Inverter manhã/tarde" no dia, e alerta no VALIDAR quando os mesmos corretores se repetirem em dias seguidos sem a inversão).
- A inversão não pode descumprir indisponibilidades, preferências obrigatórias nem a regra "não permitir o mesmo corretor nos dois plantões do mesmo dia"; se a inversão atrapalhar o percentual do item 1, o gerador compensa nos outros dias para fechar as quantidades do período; se não for possível inverter, aplicar o item 4.
- Não alterar a ordem dos corretores dentro do mesmo plantão nem nada na roleta.
4. QUEBRA DE REGRA DA ESCALA – PERMITIDA QUANDO NECESSÁRIA, MAS SEMPRE INFORMADA COM O MOTIVO
- Quando não for possível cumprir uma regra da escala (ex.: falta de corretores disponíveis, indisponibilidades, conflito com outra escala, quantidade de vagas maior que o número de corretores), o gerador PODE QUEBRAR a regra o mínimo possível para completar a escala, mas deve SEMPRE INFORMAR:
  - QUAL regra foi quebrada;
  - ONDE (data, turno, local) e QUEM (corretor/corretores envolvidos);
  - POR QUE foi quebrada (motivo concreto calculado pelo sistema).
  - Ex.: "Terça 09/12 – Manhã – Botânico: dupla PAULA e JACY repetida de segunda. Motivo: só 2 corretores disponíveis nesse turno (IRENE e EVANDRO indisponíveis; IURY escalado no Garden, prioridade 1)."
  - Ex.: "JACY – percentual de manhã previsto 8/10, realizado 6/10. Motivo: manhãs de 15 a 18/12 sem vaga disponível para ela (vagas ocupadas por corretores com preferência obrigatória de manhã)."
- Regras que entram nessa rotina: percentual de período (item 1), inversão de manhã/tarde (item 3), preferência de turno, evitar duplas consecutivas, evitar dias consecutivos, equilíbrio de plantões entre os corretores, quantidade de corretores por plantão e "não permitir o mesmo corretor nos dois plantões do mesmo dia".
- As regras OBRIGATÓRIAS de indisponibilidade do corretor e de conflito com escala de MAIOR prioridade continuam não sendo quebradas automaticamente: o gerador deixa a vaga em aberto (item 5) e informa o motivo; só o Gerente/Administrador pode abrir exceção manualmente (registrada com o motivo).
- ONDE A INFORMAÇÃO APARECE:
  - no RESUMO DA GERAÇÃO: "Escala gerada com [X] regras quebradas", com a lista completa (regra, onde, quem, motivo);
  - na GRADE da escala: ícone de alerta na célula do dia/turno, mostrando a regra e o motivo ao passar o mouse/tocar;
  - no VALIDAR: lista de "Regras quebradas" com o motivo, separada dos erros e alertas comuns;
  - na PUBLICAÇÃO: o resumo das regras quebradas é mostrado para o Gerente confirmar antes de publicar;
  - no HISTÓRICO da escala: registro permanente de cada regra quebrada, com motivo, data/hora e se foi pelo gerador automático ou por alteração manual (com o nome de quem fez).
- Na montagem/edição manual: quando o Gerente fizer uma alteração que quebra uma regra, pedir o MOTIVO (campo obrigatório, com sugestões) antes de confirmar, e registrar da mesma forma.
5. PLANTÃO VAGO – MOSTRAR O DIA E ABRIR A VAGA PARA PREENCHIMENTO MANUAL
- Quando o gerador precisar deixar um período/plantão (ou parte das vagas dele) SEM CORRETOR, ele NÃO pode simplesmente deixar em branco: deve APRESENTAR o dia e ABRIR A VAGA para preenchimento manual.
- No RESUMO DA GERAÇÃO, mostrar a seção "PLANTÕES VAGOS – PREENCHER MANUALMENTE", com cada vaga: data, dia da semana, turno, local, quantidade de vagas em aberto (ex.: "1 de 2") e o MOTIVO (ex.: "todos os corretores aptos indisponíveis ou já escalados"), com o botão "PREENCHER".
- Na GRADE da escala, a célula com vaga fica destacada em vermelho, com o selo "VAGA ABERTA" e um espaço "+ Preencher vaga".
- Ao clicar em "PREENCHER" (no resumo ou na célula), abrir a lista de corretores para escolher, separada em:
  - "DISPONÍVEIS" (podem ser colocados sem quebrar nenhuma regra);
  - "DISPONÍVEIS COM QUEBRA DE REGRA" (mostrando qual regra seria quebrada e por quê – ex.: "dias consecutivos", "dupla repetida", "percentual de manhã");
  - "INDISPONÍVEIS" (mostrando o motivo – indisponibilidade, outra escala de maior prioridade, folga/férias), que só podem ser escolhidos pelo Gerente/Administrador como exceção, com motivo obrigatório.
- Também é possível arrastar o corretor do painel lateral para a célula, como na montagem manual.
- Ao preencher, a vaga sai da lista de "Plantões vagos", e a quebra de regra, se houver, é registrada conforme o item 4.
- Botão "MANTER VAGO" (com motivo), para quando o Gerente decidir deixar o plantão realmente sem corretor; a célula fica marcada como "Vago (confirmado)".
- No VALIDAR e na PUBLICAÇÃO: listar as vagas em aberto que ainda não foram preenchidas nem confirmadas como vagas, pedindo para preencher ou confirmar antes de publicar.
- Depois de publicada, se a escala tiver plantão vago (inclusive por exclusão ou indisponibilidade posterior de um corretor), avisar o Gerente (painel) com o link "Preencher vaga".
6. TELA "PARTICIPANTES DA ESCALA" – INDISPONIBILIDADE POR DIAS DA SEMANA DENTRO DO LINK "+ REGRA" (SOMENTE MUDANÇA DE LOCAL)
- Na tela "Participantes da escala", ao lado do nome de cada corretor, existe o link "+ REGRA", que tem a opção "INDISPONIBILIDADE".
- Dentro dessa opção "INDISPONIBILIDADE" do link "+ REGRA", incluir a indisponibilidade por DIAS DA SEMANA (seleção múltipla: Dom, Seg, Ter, Qua, Qui, Sex, Sáb, com período de validade, turno, abrangência e motivo), junto com os demais tipos de indisponibilidade que já estiverem ali (período e data específica).
- RETIRAR o outro link/botão de indisponibilidade que hoje aparece na MESMA LINHA, ao lado do nome do corretor, fora do "+ REGRA". Na linha do corretor deve ficar somente o link "+ REGRA".
- É SOMENTE MUDANÇA DE LOCALIZAÇÃO NA TELA: NÃO mudar nenhuma regra, cálculo, validação ou comportamento da indisponibilidade; continua usando o MESMO cadastro de indisponibilidades (as já cadastradas continuam aparecendo e valendo, no cadastro do corretor e na escala).
- Aplicar no computador, no celular (PWA) e no app Android.
Testes (em escalas e corretores de TESTE):
- Corretor com 10 plantões e "Manhã 80%" → gerar → 8 manhã e 2 tarde; com "Manhã 75%" → 7 manhã e 3 tarde; com 9 plantões e "Tarde 50%" → 4 tarde e 5 manhã; prévia mostrando as quantidades.
- Conferir que todos os textos da seção mudaram de "Restrição" para "Preferência" e que o comportamento é exatamente o mesmo de antes.
- Forçar poucos corretores para repetir a mesma dupla em dias seguidos → segunda PAULA manhã / JACY tarde → terça JACY manhã / PAULA tarde → quarta PAULA manhã / JACY tarde, sem quebrar indisponibilidades e com o percentual fechado no período.
- Montagem manual com repetição sem inversão → alerta no VALIDAR e o botão "Inverter manhã/tarde" funciona.
- Gerar uma escala com poucos corretores e várias indisponibilidades → o resumo, a grade, o VALIDAR e o histórico mostram cada regra quebrada com onde, quem e o motivo; indisponibilidades nunca são quebradas automaticamente.
- Na mesma escala, conferir a seção "Plantões vagos" com data, turno, local, vagas e motivo; clicar "Preencher" → lista com disponíveis, disponíveis com quebra de regra e indisponíveis (com motivos); preencher uma vaga → sai da lista; "Manter vago" outra → célula "Vago (confirmado)"; tentar publicar com vaga pendente → pede para preencher ou confirmar.
- Escala publicada com corretor que fica indisponível depois → Gerente avisado com o link "Preencher vaga".
- Alteração manual que quebra uma regra → pede o motivo e registra no histórico com o nome de quem fez.
- Participantes da escala: na linha do corretor aparece somente "+ REGRA"; em "+ REGRA" → "Indisponibilidade" aparece a opção por dias da semana (e os demais tipos); cadastrar Seg e Qua → funciona exatamente como antes; as indisponibilidades já cadastradas continuam aparecendo.
- Conferir que a roleta e as demais rotinas continuam funcionando exatamente como antes.
FINALIZAÇÃO
- Inclua os ajustes nos perfis de acesso (percentual de período, preferência, inversão de manhã/tarde, relatório de regras quebradas, preenchimento/confirmação de plantões vagos e indisponibilidade em "+ REGRA" na montagem da escala para Gerente e Administrador, e Supervisor se já monta escala) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (escalas, preferências, percentuais, vagas, indisponibilidades e registros de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe (com as preferências e indisponibilidades reais já cadastradas), as escalas reais e os demais dados reais já cadastrados.
