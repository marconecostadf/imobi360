# Rodada: Orçamento impresso/PDF/enviado – layout simplificado
Contexto (o pedido NOVO prevalece sobre rodadas anteriores):
- Antes, o usuário mandou retirar do orçamento impresso as palavras de correção/índice e "Price". Agora ele pede para MOSTRAR a linha "índice de correção" (ex.: "IPCA mensal", "INCC anual") no plano de financiamento. Seguir o pedido novo: mostrar o índice nessa linha. Não voltar a palavra "Price".
- A linha "ATO URBA" do comparativo (rodada anterior) sai do impresso, conforme o pedido novo.
- A TELA do orçamento não muda. Nenhum cálculo muda.
Pedido do usuário (literal):

No sistema Imobi360, faça o seguinte ajuste (alterar SOMENTE o que está descrito abaixo; não mexer em nenhuma outra rotina, principalmente nos cálculos do orçamento):
1. ORÇAMENTO IMPRESSO/PDF/ENVIADO – LAYOUT SIMPLIFICADO
- Simplificar a impressão, o PDF e o envio (WhatsApp/e-mail/link) do ORÇAMENTO (1 cenário) e do COMPARATIVO (2 a 4 cenários lado a lado), mostrando no corpo SOMENTE:
  1) VALOR DO LOTE (valor de tabela);
  2) VALOR DO DESCONTO (em R$; quando não houver desconto, "—");
  3) VALOR DO LOTE COM DESCONTO;
  4) PLANO DE PARCELAMENTO (ENTRADA):
     - ato/sinal: valor total e data;
     - parcelas da entrada (quando houver): quantidade × valor total de cada parcela e datas de vencimento;
     - total da entrada;
  5) PLANO DE FINANCIAMENTO:
     - parcelas mensais: quantidade × valor e data do 1º vencimento;
     - anuais/intermediárias (quando houver): quantidade × valor e data do 1º vencimento;
     - Plano Fácil (Unique, quando houver): quantidade × valor;
     - índice de correção (ex.: "IPCA mensal", "INCC anual").
- MANTER o cabeçalho e a identificação já existentes: logo e nome da imobiliária, nome do orçamento, cliente, produto e endereço do lote em destaque (negrito, 2 pontos maior), data, validade do orçamento e nome de guerra do corretor com contato.
- RETIRAR do corpo impresso tudo o que não está na lista acima (ex.: quadro "Composição dos pagamentos" loteadora × imobiliária, linha separada de Ato Urba, detalhamentos de comissão/intermediação, memória de cálculo, totais gerais e demais linhas técnicas).
- Nos valores do plano de parcelamento, mostrar o VALOR TOTAL que o cliente paga em cada parcela (Urba/loteadora + imobiliária somados), sem a divisão.
- COMPARATIVO: as mesmas linhas, uma coluna por cenário, alinhadas, com "—" quando a linha não se aplicar e destaque (negrito) nos valores que mudam entre os cenários.
- Somente a impressão/PDF/envio: a TELA do orçamento continua como está (com a composição e os detalhes), e nenhum cálculo muda.
Testes (com orçamentos de TESTE):
- Orçamento do Unique com desconto, ato, entrada em 3x, Plano Fácil e financiamento → PDF só com valor do lote, desconto, valor com desconto, plano de parcelamento (totais por parcela) e plano de financiamento, mais o cabeçalho.
- Orçamento do Botânico sem desconto → desconto "—"; mensais e anuais no financiamento.
- Comparativo com 3 cenários → mesmas linhas alinhadas, "—" onde não se aplica e destaque nas diferenças.
- Conferir que os valores impressos são iguais aos da tela e que a tela do orçamento não mudou.
FINALIZAÇÃO
- Inclua o ajuste nos perfis de acesso (todos os perfis que imprimem/enviam orçamento) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (orçamentos, cenários e PDFs de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe e os demais dados reais já cadastrados.
