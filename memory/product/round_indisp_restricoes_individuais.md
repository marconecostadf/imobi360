# Rodada — Escala: Indisponibilidade nas "Restrições individuais do corretor" (tela de cadastramento da escala)
(Regra contínua: web/PWA E app Android Expo. Versão continua 1.0.15.)
Notas do orquestrador: usar a MESMA base das Indisponibilidades já implementadas (/app/memory/product/round_indisponibilidades.md; coleção escala_restricoes). NÃO mexer na roleta: `git diff f348cce` nos arquivos da roleta deve continuar vazio.

Texto do usuário, literal:

No sistema Imobi360, faça o seguinte ajuste (alterar SOMENTE o que está descrito abaixo; não mexer em nenhuma outra rotina, principalmente na roleta):
1. CADASTRAMENTO DA ESCALA – INDISPONIBILIDADE NAS RESTRIÇÕES INDIVIDUAIS DO CORRETOR
ANTES DE IMPLEMENTAR
- Verifique como estão hoje as "Restrições individuais do corretor" na tela de cadastramento/montagem da escala e a rotina de "INDISPONIBILIDADES" já implementada (cadastro do corretor e regras da escala). A nova opção deve usar o MESMO cadastro de indisponibilidades (uma única base de dados), sem criar um cadastro paralelo: o que for incluído na escala aparece no cadastro do corretor e vice-versa.
O QUE INCLUIR
- Na seção "Restrições individuais do corretor" da tela de cadastramento da escala, para cada corretor, incluir a opção "+ Indisponibilidade", com os tipos:
  a) DIAS DA SEMANA (recorrente): seleção MÚLTIPLA (Dom, Seg, Ter, Qua, Qui, Sex, Sáb), com período de validade opcional (data inicial e final);
  b) PERÍODO: data inicial e data final (indisponível em todos os dias do intervalo);
  c) DATA ESPECÍFICA: uma ou várias datas avulsas (seleção no calendário).
- Para todos os tipos: turno ("Dia todo", "Somente manhã" ou "Somente tarde"), abrangência e motivo (opcional).
- ABRANGÊNCIA:
  - quando a indisponibilidade é cadastrada a partir da tela da escala, o padrão é "SOMENTE ESTA ESCALA/LOCAL";
  - opção para marcar "TODAS AS ESCALAS".
- Mostrar, na mesma seção, as indisponibilidades que o corretor já tem (inclusive as cadastradas no cadastro do corretor e as aprovadas a pedido dele), com tipo, dias/datas, turno, abrangência e motivo, e os botões editar e excluir.
- Na lista de corretores da escala, mostrar ao lado do nome um ícone quando ele tiver indisponibilidade no período da escala (ao passar o mouse/tocar, lista os dias).
COMO A ESCALA USA
- As mesmas regras já definidas para indisponibilidade valem aqui: é regra OBRIGATÓRIA (o gerador nunca escala o corretor nos dias/turnos indisponíveis; vaga em aberto se faltar corretor; na montagem manual e nas trocas, aviso e exceção só pelo Gerente/Administrador; VALIDAR lista como ERRO).
- Ao incluir uma indisponibilidade em uma escala que já tem o corretor escalado nesses dias: avisar "[Corretor] está escalado em [datas] – retirar e sugerir substituto?", sem retirar automaticamente sem a confirmação do Gerente.
PERMISSÕES
- Incluir/editar/excluir indisponibilidade pela tela da escala: Gerente e Administrador (e Supervisor, se já tiver permissão de montar escala).
- Registrar no histórico quem incluiu/alterou e quando.
Testes (em escalas e corretores de TESTE):
- Na tela da escala, incluir para um corretor: indisponibilidade por dias da semana (Ter e Qui), por período (15 a 20 do mês) e por data específica → gerar a escala → ele não aparece nesses dias; conferir que as três aparecem também no cadastro do corretor.
- Indisponibilidade "somente esta escala" → o corretor continua disponível nas outras escalas; "todas as escalas" → indisponível em todas.
- Indisponibilidade já cadastrada no cadastro do corretor → aparece na seção da escala.
- Incluir indisponibilidade em dia em que ele já está escalado → aviso com sugestão de substituto.
- VALIDAR mostra erro se ele for colocado manualmente num dia indisponível.
- Conferir que a roleta e as demais rotinas continuam funcionando exatamente como antes.
FINALIZAÇÃO
- Inclua a nova função nos perfis de acesso (indisponibilidade nas restrições individuais da escala para Gerente e Administrador, e Supervisor se já monta escala) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (escalas, indisponibilidades e notificações de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe (com as indisponibilidades e restrições reais já cadastradas), as escalas reais e os demais dados reais já cadastrados.
