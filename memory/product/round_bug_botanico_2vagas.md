# Bug: Escala do Botânico colocando só 1 corretor por dia com 2 vagas configuradas
Contexto: o construtor NÃO acessa a produção. No diagnóstico anterior, o Botânico do preview tinha 1 período "dia" 09:00–18:00 com 2 vagas, sem turno, e a geração de dez/2026 deu 54 plantões (2 por dia). Reproduzir com o Botânico do preview e com cópias de TESTE em configurações que a produção possa ter (ex.: 2 turnos, quantidade por dia × por turno, cópia antiga de parâmetros na escala, mínima × ideal, exceções). DIAGNÓSTICO PRIMEIRO, mostrar ao root antes de corrigir. Não tocar na roleta.
Pedido do usuário (literal):

No sistema Imobi360, verifique e corrija o seguinte erro (alterar SOMENTE o que for necessário para corrigir; não mexer em nenhuma outra rotina, principalmente na roleta):
1. ERRO – ESCALA DO BOTÂNICO COLOCANDO SÓ 1 CORRETOR POR DIA, COM 2 VAGAS CONFIGURADAS
Situação atual: no local/plantão do BOTÂNICO, a quantidade de corretores está configurada com 2 VAGAS, mas o gerador da escala está colocando SOMENTE 1 corretor por dia.
Antes de corrigir, diagnostique e me mostre, com os dados reais do Botânico:
1. CONFIGURAÇÃO GRAVADA
   - a grade "Quantidade de corretores por plantão" do Botânico como está gravada no banco (por dia da semana e por turno), e se o valor 2 está salvo por TURNO ou por DIA;
   - se existe exceção por período, data de exclusão ou "sem plantão" que esteja reduzindo a quantidade;
   - se os campos "quantidade mínima" e "quantidade ideal" estão preenchidos e se o gerador está usando a mínima (1) no lugar da ideal/configurada (2);
   - se a escala (rascunho/publicada) guardou uma cópia antiga dos parâmetros (com 1 vaga) e está usando essa cópia em vez da configuração atual do local.
2. CORRETORES DISPONÍVEIS
   - quantos corretores aptos o gerador encontrou para o Botânico em cada dia/turno, e por que cada corretor foi descartado (não vende o produto, indisponibilidade, restrição/preferência obrigatória, escala de maior prioridade no mesmo dia, cadastro incompleto, inativo, parâmetro "mesmo corretor nos dois plantões do dia", regras de evitar dias consecutivos/duplas).
3. REGRAS DO GERADOR
   - se alguma regra de "evitar" (dias consecutivos, mesma dupla, variação de duplas, preferência/percentual de turno) está sendo tratada como OBRIGATÓRIA e fazendo o gerador deixar a 2ª vaga vazia, em vez de quebrar a regra e informar o motivo;
   - se a 2ª vaga está ficando vazia SEM aparecer como "VAGA ABERTA" no resumo da geração e na grade (o que também seria erro).
4. Mostrar o resumo de uma geração de TESTE do Botânico (mesmo período) com, para cada dia/turno: vagas configuradas, vagas preenchidas e o motivo da vaga não preenchida.
Correção:
- O gerador deve preencher a quantidade CONFIGURADA no local (2 vagas) em cada dia/turno do Botânico, usando a configuração ATUAL do local (e as exceções vigentes), nunca uma cópia antiga.
- As regras de "evitar" (dias consecutivos, mesma dupla, variação de duplas, preferência/percentual de turno) são PREFERÊNCIAS: se impedirem completar as 2 vagas, o gerador deve quebrar a regra o mínimo possível, preencher a vaga e INFORMAR a regra quebrada e o motivo (rotina já existente).
- Só deixar vaga sem corretor quando NÃO houver nenhum corretor apto pelas regras OBRIGATÓRIAS (indisponibilidade, escala de maior prioridade, "não vende o produto", parâmetro obrigatório do local); nesse caso, mostrar como "VAGA ABERTA – PREENCHER MANUALMENTE", com o motivo, no resumo e na grade.
- Se o problema estiver na configuração gravada (ex.: valor salvo como 1, ou por dia em vez de por turno), corrigir a gravação na tela de configuração e me informar o que foi ajustado nos dados do Botânico (sem alterar outros locais sem me avisar).
- Verificar se o mesmo erro acontece nos outros locais e me informar.
Testes:
- Gerar uma escala de TESTE do Botânico para o mês com 2 vagas → cada dia/turno com 2 corretores (ou "VAGA ABERTA" com motivo quando não houver corretor apto).
- Com poucos corretores → as regras de "evitar" são quebradas com o motivo informado, e as 2 vagas são preenchidas.
- Conferir que a escala publicada real do Botânico NÃO foi alterada pelo teste (apenas informar se ela precisa ser regerada).
- Conferir que a roleta e as demais rotinas continuam funcionando exatamente como antes.
FINALIZAÇÃO
- Manter os perfis de acesso e os planos do sistema como já estão para a escala.
- Ao terminar, apague todos os dados criados para teste durante a correção (escalas e registros de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe, os locais e as escalas reais e os demais dados reais já cadastrados.
