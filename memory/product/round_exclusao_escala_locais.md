# Rodada — Escala: rotina de exclusão + lixeira; Locais: parâmetro "mesmo corretor não ocupa os dois plantões do dia"
(Regra contínua: web/PWA E app Android Expo. Versão continua 1.0.15.)
Notas do orquestrador:
- NÃO mexer na roleta: ao final, `git diff f348cce` nos arquivos da roleta deve continuar vazio. A Roleta do Plantão só deixa de ter participantes vindos dos plantões excluídos (consequência natural de os plantões não existirem mais), sem alterar código da roleta.
- Integrar com a exclusão de escala que já existe (rodada "Excluir escalas já geradas" e regra anterior "somente GERENTE_ADM exclui/altera escala publicada"). O pedido abaixo é o mais recente e define as permissões: siga-o; GERENTE_ADM, como gerente administrativo, também entra onde diz "Gerente".
- Não há pedido de confirmação de presença no sistema hoje (foi revertido); ignorar essa parte do impacto se não existir.
- Migração: locais existentes recebem o parâmetro DESLIGADO de forma segura e idempotente (vale também na produção ao publicar).

Texto do usuário, literal:

No sistema Imobi360, faça os seguintes ajustes (alterar SOMENTE o que está descrito abaixo; não mexer em nenhuma outra rotina, principalmente na roleta):
1. ESCALA – ROTINA DE EXCLUSÃO
ONDE FICA
- Na lista "Escalas salvas" (tela de montagem) e na tela da escala, incluir o botão "EXCLUIR ESCALA" (ícone de lixeira), para escalas em RASCUNHO e PUBLICADAS.
EXCLUIR ESCALA EM RASCUNHO
- Confirmação simples: "Excluir o rascunho [nome da escala – período]?" com "Excluir" e "Cancelar".
- Como o rascunho não foi publicado, não há aviso a corretores.
EXCLUIR ESCALA PUBLICADA
- Antes de excluir, mostrar uma janela de confirmação com o IMPACTO:
  - período e local da escala;
  - quantidade de plantões FUTUROS e quais corretores estão escalados neles;
  - trocas de plantão pendentes, confirmações de presença e alterações pendentes ligadas à escala;
  - se hoje há turno em andamento usando essa escala na Roleta do Plantão.
- Opções de exclusão:
  a) "EXCLUIR SOMENTE OS DIAS FUTUROS" (padrão quando a escala já começou): apaga os plantões de hoje em diante (ou de amanhã em diante, se houver turno em andamento) e mantém os dias que já passaram, para preservar o histórico do que aconteceu; o período da escala passa a terminar no último dia mantido;
  b) "EXCLUIR A ESCALA INTEIRA": somente para escala que ainda não começou, ou, se já começou, somente pelo ADMINISTRADOR, com motivo obrigatório.
- Para confirmar a exclusão de escala publicada, exigir o motivo (lista: "Escala montada errada", "Plantão cancelado", "Substituída por outra escala", "Outro" – com texto) e digitar a palavra EXCLUIR.
- Ao excluir:
  - os plantões excluídos saem da Escala Geral, da lista de plantões dos corretores e da Roleta do Plantão (a Roleta do Plantão simplesmente deixa de ter participantes vindos dessa escala nesses dias, sem nenhuma outra alteração na roleta);
  - trocas de plantão pendentes e pedidos de confirmação de presença ligados aos dias excluídos são cancelados;
  - os corretores que tinham plantões futuros recebem a notificação (push + painel): "A escala [nome] foi cancelada a partir de [data]. Seus plantões de [datas] foram removidos.";
  - o Gerente responsável pela escala é avisado (painel), quando quem excluiu foi outra pessoa;
  - o período fica livre para criar uma nova escala do mesmo local.
LIXEIRA E RESTAURAÇÃO
- A escala excluída (rascunho ou publicada) vai para a "Lixeira de escalas" por 30 dias (parâmetro editável), com: nome, local, período, situação antes da exclusão, quem excluiu, quando e motivo.
- Botão "RESTAURAR": volta a escala como estava (rascunho volta como rascunho; publicada volta como RASCUNHO, para o gestor revisar e publicar de novo), desde que o período não esteja ocupado por outra escala do mesmo local – se estiver, avisar e não restaurar.
- Botão "EXCLUIR DEFINITIVAMENTE" (somente Administrador). Após 30 dias, a exclusão definitiva é automática.
PERMISSÕES E HISTÓRICO
- Excluir rascunho: Gerente, Administrador e Supervisor (somente os rascunhos que ele mesmo criou).
- Excluir escala publicada (dias futuros): Gerente e Administrador.
- Excluir escala publicada inteira já iniciada, restaurar da lixeira e excluir definitivamente: Administrador (restaurar também Gerente).
- Registrar no log de auditoria toda exclusão, restauração e exclusão definitiva: quem, quando, motivo, escala, período e quantidade de plantões removidos.
- Corretor não vê o botão de exclusão.
2. CADASTRO DE LOCAIS – PARÂMETRO OPCIONAL: MESMO CORRETOR NÃO OCUPA OS DOIS PLANTÕES DO DIA
CADASTRO
- No cadastro de LOCAIS (parâmetros da escala de cada local), incluir o parâmetro OPCIONAL, do tipo liga/desliga:
  "Não permitir o mesmo corretor nos dois plantões do mesmo dia" (Ligado / Desligado).
- O parâmetro PODE OU NÃO SER LIGADO, local por local, pelo Gerente/Administrador.
- Valor padrão: DESLIGADO para todos os locais já cadastrados e para os novos (a escala continua funcionando como hoje até o parâmetro ser ligado).
- O parâmetro só tem efeito nos dias em que o local tiver MAIS DE UM plantão/turno (ex.: Manhã e Tarde); nos dias com um único plantão, não se aplica.
COMO A ESCALA USA O PARÂMETRO (somente quando LIGADO)
- É REGRA OBRIGATÓRIA: o mesmo corretor NÃO pode ser escalado nos dois plantões (manhã e tarde) do mesmo dia naquele local.
- Geração automática: o gerador nunca coloca o mesmo corretor nos dois plantões do dia; se faltar corretor para completar as vagas, deixa a vaga em aberto ("Vaga sem corretor disponível") e informa no resumo da geração.
- Dias com quantidade "Todos" nos dois plantões: cada corretor apto entra em apenas UM dos plantões do dia, distribuindo os corretores entre manhã e tarde (respeitando a preferência de turno de cada um, quando houver).
- Montagem/edição manual e trocas de plantão: ao tentar colocar o corretor no segundo plantão do mesmo dia, mostrar "[Corretor] já está no plantão da [manhã/tarde] deste dia neste local"; somente o Gerente/Administrador pode confirmar como exceção (registrada no histórico); para o Corretor, a troca é bloqueada.
- Validação da escala / verificação de conflitos: listar como ERRO o corretor escalado nos dois plantões do mesmo dia em local com o parâmetro LIGADO (exceto as exceções confirmadas pelo Gerente, que aparecem como ALERTA).
- Ao LIGAR o parâmetro em um local que já tem escala publicada: rodar a verificação e listar para o Gerente os dias em que algum corretor já está nos dois plantões, com sugestão de substituto (sem alterar automaticamente).
- Com o parâmetro DESLIGADO: o mesmo corretor pode ficar nos dois plantões do dia, como hoje.
Testes (em escalas e locais de TESTE):
- Excluir um rascunho → sai da lista e vai para a lixeira; restaurar → volta como rascunho.
- Excluir uma escala publicada que ainda não começou ("escala inteira") → sai da Escala Geral, corretores escalados avisados, período liberado para nova escala.
- Excluir só os dias futuros de uma escala já iniciada → dias passados mantidos, futuros removidos, Roleta do Plantão sem participantes dessa escala nos dias removidos, trocas pendentes canceladas e corretores avisados.
- Tentar excluir a escala inteira já iniciada como Gerente → não permitido; como Administrador → permitido com motivo.
- Restaurar uma publicada → volta como rascunho; tentar restaurar com o período ocupado por outra escala do mesmo local → bloqueado com aviso.
- Conferir que todos os locais começam com o parâmetro DESLIGADO e a escala funciona como hoje.
- Ligar o parâmetro num local de teste com 2 plantões por dia → gerar o mês → nenhum corretor nos dois plantões do mesmo dia; com poucos corretores → vagas em aberto no resumo; dia com "Todos" nos dois plantões → cada corretor em só um turno.
- Com o parâmetro ligado, colocar manualmente o mesmo corretor nos dois plantões → aviso; Gerente confirma como exceção; troca pelo Corretor → bloqueada; VALIDAR mostra o erro (ou alerta, se exceção confirmada).
- Desligar de novo → volta a permitir o mesmo corretor nos dois plantões.
- Conferir o log de auditoria e que a roleta e as demais rotinas continuam funcionando exatamente como antes.
FINALIZAÇÃO
- Inclua as novas funções nos perfis de acesso (exclusão de rascunho para Gerente, Administrador e Supervisor – só os próprios; exclusão de escala publicada para Gerente e Administrador; exclusão total de escala iniciada, exclusão definitiva e lixeira para Administrador; restauração para Gerente e Administrador; ligar/desligar o parâmetro "mesmo corretor nos dois plantões" no cadastro de locais para Gerente e Administrador) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (escalas, locais, itens da lixeira, notificações e logs de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe, os locais reais (com o novo parâmetro DESLIGADO), as escalas reais já publicadas e os demais dados reais já cadastrados.
