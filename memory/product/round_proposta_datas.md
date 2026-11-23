# Rodada: Emissão da proposta – datas do plano de pagamento (todas preenchidas, mesmo dia em todas e editáveis)
Contexto: a proposta, o pré-contrato do Botânico, o contrato de intermediação e os boletos (Asaas) já existem. Os dias de vencimento por produto já estão cadastrados. Não mudar valores nem cálculos. Não tocar na roleta. Boletos só em sandbox nos testes.
Pedido do usuário (literal):

No sistema Imobi360, faça o seguinte ajuste (alterar SOMENTE o que está descrito abaixo; não mexer em nenhuma outra rotina, principalmente nos cálculos dos valores):
1. EMISSÃO DA PROPOSTA – DATAS DO PLANO DE PAGAMENTO (TODAS PREENCHIDAS, MESMO DIA EM TODAS E EDITÁVEIS)
DATAS PREENCHIDAS AUTOMATICAMENTE
- Ao abrir o preenchimento do plano de pagamento na emissão da proposta, TODAS as datas de vencimento já devem vir PREENCHIDAS:
  - se a proposta vier de um orçamento/cenário, usar as datas do orçamento;
  - se não houver datas no orçamento, sugerir: ato na data da proposta e as parcelas seguintes mês a mês no primeiro dia de vencimento permitido do produto depois da data da proposta (respeitando os dias de vencimento cadastrados no produto – ex.: Botânico 05, 10, 18, 24; Unique 06, 09, 15, 25; Reserva do Vale livre); anuais/intermediárias ano a ano no mesmo dia.
- As datas aparecem preenchidas nas DUAS caixas: na caixa da CONSTRUTORA/LOTEADORA (parcelas da entrada da loteadora e financiamento) e na caixa da IMOBILIÁRIA (parcelas da comissão/intermediação).
CAMPO "DIA DE VENCIMENTO" – REPETIR O MESMO DIA EM TODAS
- No topo do plano de pagamento, incluir o campo "DIA DE VENCIMENTO" (com os dias permitidos do produto).
- Ao escolher o dia nesse campo (ou ao escolher a data da 1ª parcela após o ato), o sistema preenche automaticamente TODAS as datas das parcelas com esse MESMO DIA, mês a mês (anuais ano a ano), nas DUAS caixas:
  - caixa da CONSTRUTORA/LOTEADORA;
  - caixa da IMOBILIÁRIA (as parcelas da imobiliária acompanham as mesmas datas das parcelas da entrada da loteadora, como já é a regra do parcelamento junto).
- Em meses que não têm o dia escolhido (ex.: 31), usar o último dia do mês.
- Mostrar o aviso discreto "Datas atualizadas com o dia [DD] em todas as parcelas".
TODAS AS DATAS EDITÁVEIS (PARTICULARIDADES)
- Todas as datas continuam EDITÁVEIS individualmente, direto no campo de cada parcela (digitando ou pelo calendário), para atender a alguma particularidade do cliente.
- Editar a data de UMA parcela altera SOMENTE aquela parcela; ela fica marcada como "ajustada manualmente" (ícone) e não é sobrescrita se o "Dia de vencimento" for alterado depois – a não ser que o usuário clique em "Reaplicar o mesmo dia em todas" (que pergunta se deve sobrescrever também as ajustadas manualmente).
- Validações que continuam valendo: nenhuma data anterior à data da proposta; cada vencimento posterior ao anterior; nas parcelas que seguem a regra do produto, somente os dias permitidos (a primeira data continua livre); se o usuário digitar um dia não permitido, mostrar "Dia não permitido para este produto – dias permitidos: [lista]".
PROPAGAÇÃO
- As datas da proposta (inclusive as ajustadas manualmente) seguem para o PDF da proposta/pré-contrato, os boletos/cobranças gerados a partir da proposta e o contrato de intermediação.
Testes (com propostas de TESTE):
- Emitir proposta a partir de um orçamento → todas as datas do orçamento já preenchidas nas duas caixas.
- Emitir proposta sem datas no orçamento → todas as datas sugeridas pelos dias permitidos do produto, nas duas caixas.
- Botânico: escolher o dia 18 no campo "Dia de vencimento" → todas as parcelas da loteadora e da imobiliária com dia 18; financiamento e anuais seguindo o mesmo dia.
- Editar a data de uma parcela específica → só ela muda e fica "ajustada manualmente"; mudar o "Dia de vencimento" → as demais mudam e a ajustada permanece; "Reaplicar o mesmo dia em todas" → pergunta e sobrescreve, se confirmado.
- Unique: tentar o dia 20 → aviso de dia não permitido. Escolher dia 31 → meses curtos com o último dia do mês.
- Conferir que as datas aparecem corretas no PDF da proposta/pré-contrato, no contrato de intermediação e nos boletos (sandbox), e que os valores não mudaram.
FINALIZAÇÃO
- Inclua o ajuste nos perfis de acesso (todos os perfis que emitem proposta) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (propostas, boletos de sandbox e PDFs de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe e os demais dados reais já cadastrados.
