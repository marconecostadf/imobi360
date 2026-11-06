# Requirements: Central de Vendas – LUH IMÓVEIS

Decisões tomadas com o usuário:
- Plataforma: sistema web responsivo instalável (PWA com push) — construído como web app (React + FastAPI + Mongo).
- Implementar em fases, testando cada uma: (1) acesso, perfis e cadastros base; (2) loteamentos, tabelas e espelho; (3) motor de cálculo, orçamento e reservas; (4) proposta, contratos e envio; (5) imóveis de terceiros e proprietários; (6) notificações e painéis.
- IA: Claude (Anthropic). Usar a chave universal Emergent como padrão até o ADMINISTRADOR configurar a própria chave da Anthropic na tela de configuração.
- E-mail: Resend (gerenciado pela Emergent).
- Modelos Word do Botânico e planilhas da Reserva do Vale ainda não foram enviados pelo usuário; até chegarem, usar layout padrão com os mesmos campos.

## Especificação completa do usuário (verbatim)

PROMPT – CENTRAL DE VENDAS (SISTEMA DA IMOBILIÁRIA)

Crie um sistema web responsivo e instalável no celular (PWA, com notificações push) chamado "Central de Vendas", para a imobiliária LUH IMÓVEIS. O sistema apoia corretores na venda de lotes de loteamentos parceiros e de imóveis de terceiros captados pela equipe. Interface em português do Brasil, valores em R$, datas dd/mm/aaaa, aparência moderna de CRM.

1. PERFIS E USUÁRIOS
1.1 Perfis
ADMINISTRADOR – Configura tudo: loteamentos, tabelas, regras, usuários, percentuais, modelos – Vê tudo
GERENTE – Aprova reservas extras, descontos acima do limite, contratos e cadastros de imóveis; acompanha a equipe – Toda a sua equipe
SUPERVISOR – Acompanha e apoia os corretores do seu grupo; redistribui leads – Corretores do seu grupo
CORRETOR – Atende, orça, reserva, emite proposta/contrato, capta imóveis – Apenas os próprios clientes, orçamentos, reservas e propostas
SDR – Recebe e qualifica leads, agenda atendimentos e encaminha ao corretor; não orça nem emite contrato – Os leads que recebeu
Hierarquia: SDR → Corretor → Supervisor → Gerente. Cada usuário fica vinculado ao seu superior.
Permissões configuráveis por perfil (cada tela e ação pode ser liberada/bloqueada na tela de configuração).
1.2 Cadastro de usuários/corretores (feito pelo ADMINISTRADOR)
Nome completo, CPF (máscara, validação, sem duplicidade), CRECI (sem duplicidade), telefone/WhatsApp (máscara), e-mail (login, sem duplicidade), data de nascimento, região de atuação (lista configurável), perfil, superior imediato, status ativo/inativo, foto.
Ao cadastrar, cria o acesso e envia senha provisória por e-mail, exigindo troca no primeiro acesso.
Usuário inativo não loga; histórico preservado; gerente pode transferir os clientes/leads dele.
"Meu perfil": o usuário edita só telefone e foto.
Nome, CRECI e telefone do corretor e do gerente saem automaticamente nos documentos.
Painel do gestor mostra os aniversariantes do mês.

2. BASE DE PESSOAS (CLIENTES E PROPRIETÁRIOS)
Uma base única de pessoas; cada cadastro pode ser marcado como Cliente, Proprietário ou ambos (o CPF nunca se repete). Nas telas, menus separados "Clientes" e "Proprietários".
2.1 Campos (união de todos os formulários de proposta)
Proponente: nome, CPF/CNPJ, RG, órgão expedidor, data de nascimento, sexo, nacionalidade, naturalidade (cidade e UF), estado civil, regime de casamento, profissão, renda, e-mail, WhatsApp, telefone fixo, telefones de recado 1 e 2 (nome + número), captação/origem do cliente, motivo da compra (uso próprio, investimento etc.).
Cônjuge / 2º proponente: nome, CPF, RG, órgão expedidor, data de nascimento, sexo, nacionalidade, naturalidade (cidade e UF), estado civil, profissão, renda, e-mail, WhatsApp, regime de casamento.
Endereço: CEP com preenchimento automático (ViaCEP) de logradouro, bairro, cidade e UF; o usuário completa número e complemento.
Proprietário (adicional): dados bancários / chave Pix para repasse.
2.2 Regras
Estado civil Casado ou União estável torna obrigatório o bloco do cônjuge/2º proponente, inclusive regime de casamento. Para os demais estados civis, o 2º proponente é opcional.
Cada loteamento usa apenas os campos que o seu formulário de proposta exige; o sistema alerta campos faltantes antes de gerar a proposta.
2.3 Documentos da pessoa com leitura por IA
Upload de foto/PDF (pelo celular, pode tirar a foto na hora): RG/CNH, CPF, comprovante de residência, certidão de casamento, comprovante de renda.
A IA (API da Anthropic – Claude) lê o documento e preenche o cadastro: RG/CNH → nome, CPF, RG, órgão expedidor, nascimento, naturalidade; comprovante → endereço e CEP; certidão de casamento → cônjuge e regime.
Tela de conferência: dados extraídos lado a lado com a imagem; nada é salvo sem confirmação do usuário.
Checklist de documentos por pessoa.

3. LOTEAMENTOS
3.1 Cadastro do loteamento
Nome, loteadora/proprietária, coligada, cidade/UF, endereço, localização no mapa, descrição, diferenciais, infraestrutura, área total, quadras/lotes, registro/matrícula, previsão de entrega, contatos da loteadora, status.
Subdivisões (condomínios, conjuntos ou etapas), cada uma com proprietária, tabela e modelo de proposta próprios.
Regras comerciais parametrizáveis (ver seção 5): índice de correção e periodicidade, taxas por prazo, planos, opções de entrada, divisão da entrada/intermediação, descontos, prazo de reserva, limite de reservas, limite de desconto do corretor.
Arquivos (pastas): fotos e vídeos (com foto principal), mapa/implantação, tabelas de preços (PDF original de cada versão), modelos de proposta (mala direta) e formulários em branco para impressão/preenchimento manual, memorial, book de vendas, regulamento.
3.2 Loteamentos e estrutura inicial
Residencial Horizontal Botânico (Valparaíso de Goiás/GO) – loteadora GRUPOCAP / Brasal Incorporações. Organização: Quadra + Lote.
Reserva do Vale (Valparaíso de Goiás/GO) – subdivisões:
- Mirante do Vale – proprietária na proposta: MIRANTE DO VALE EMPREENDIMENTOS IMOBILIÁRIOS SPE LTDA
- Brisas do Vale – proprietária: GRAN PACAEMBU ADMINISTRAÇÃO LTDA (sem lotes disponíveis no momento; cadastrar sem tabela vigente)
- Vista do Vale – proprietária: GRAN PACAEMBU ADMINISTRAÇÃO LTDA
Condomínio Unique Club Residence One – loteadora URBA. Organização: Conjunto (01 a 07) + Lote.
Vale do Sol – cadastrar estrutura; regras e tabela serão enviadas depois.
3.3 Card de apresentação
Card com foto principal, descrição curta, destaques e "a partir de R$ …" / entrada e parcela mínimas (calculados da tabela vigente).
Mensagem pronta, editável por loteamento, com variáveis: nome do cliente, nome e telefone do corretor, valores mínimos.
Botões: enviar por WhatsApp (abre a conversa com o texto), copiar mensagem, baixar imagem do card.
A mensagem leva o link de uma página pública do loteamento (galeria, mapa, condições e contato do corretor que enviou), com prévia da foto no WhatsApp.
Cada envio fica registrado no histórico do cliente.

4. TABELAS DE PREÇOS (ROTINA DE UPLOAD)
Upload a qualquer momento (normalmente no início do mês), por loteamento/subdivisão. A tabela publicada passa a valer imediatamente; guardar histórico de versões com vigência.
Importação do PDF da loteadora com leitura por IA (Claude) ou por planilha (modelo para download). A IA extrai: identificação do lote (quadra/conjunto + lote), área, valor de tabela, desconto da tabela, valor final e os valores dos planos impressos.
O sistema recalcula todos os planos pelas regras do loteamento e compara com os valores do PDF, apontando divergências.
Atualização de disponibilidade (a tabela só lista lotes à venda):
- Lote presente na tabela → Disponível com o valor novo (se estiver reservado/com contrato na imobiliária, mantém o status e atualiza o valor).
- Lote que estava disponível e sumiu da tabela → Indisponível (loteadora).
- Lote novo → criado como Disponível. Lote que voltou → Disponível.
Tela de pré-visualização antes de publicar: quantos lotes mudaram de valor, saíram, entraram, e alertas (ex.: lote com contrato nosso que sumiu da tabela). Só publica após confirmação do ADMINISTRADOR.
Orçamentos e reservas feitos com a tabela anterior permanecem válidos até o vencimento, com aviso de que a tabela mudou.

5. MOTOR DE CÁLCULO (POR LOTEAMENTO)
Princípios gerais:
Fórmula Price: parcela = saldo × i ÷ (1 − (1 + i)^−n).
Planos com balões/anuais combinam série mensal e série anual; com desconto, recalcular pelo mesmo critério (as parcelas são lineares no saldo, então podem ser recalculadas proporcionalmente ao novo saldo quando a estrutura do plano se mantém).
Todo cálculo deve ter memória de cálculo exibível na tela e no orçamento.
Desconto: sempre que houver desconto, todos os planos são recalculados em dois lugares: no orçamento e no preenchimento da proposta.
Limite de desconto do corretor parametrizável por loteamento; acima dele, exige aprovação do gerente.
Projeção de correção (índice estimado) apenas informativa, com taxa editável pelo ADMINISTRADOR; o valor contratado é o principal.
5.1 Botânico (GRUPOCAP)
Valor do lote → desconto de campanha (atual: Black Friday, R$ 35.000,00 fixo, com validade) → valor promocional.
Entrada informada pelo corretor no momento do orçamento, em valor (R$) ou percentual sobre o valor promocional. As opções 6% e 8% da tabela aparecem como atalhos, mas qualquer valor pode ser digitado, respeitando a entrada mínima parametrizável do loteamento.
Saldo = valor promocional − entrada informada; todos os planos são recalculados na hora para o saldo resultante. Planos: 60x, 190x e 228x – Price 0,60% a.m.; 18 anuais + 216 mensais (anuais ≈ 2,017% do valor promocional, mensais pagam o restante a 0,60% a.m.; validar contra a tabela e usar os valores da tabela quando não houver desconto).
Correção: INCC anual.
Divisão da entrada (8%): 3,5% GRUPOCAP + 4,5% intermediação imobiliária. Intermediação dividida em: corretor 2,5%, imobiliária 1,5%, gerente 0,5%. Para qualquer valor de entrada informado: intermediação = 4,5% do valor promocional e GRUPOCAP = entrada − intermediação. Percentuais parametrizáveis pelo ADMINISTRADOR.
Entrada GRUPOCAP parcelável em até 6 parcelas; intermediação em até 8 parcelas, cada uma com valor, vencimento e tipo (boleto, Pix etc.).
Valores por extenso automáticos (entrada e intermediação).
5.2 Reserva do Vale (Mirante, Brisas, Vista)
Preço à vista do lote. No Vista do Vale (pré-lançamento) há desconto de pré-venda de 10% e os planos são calculados sobre o preço com desconto. Descontos de campanha parametrizáveis por subdivisão.
Entrada = 10% = intermediação, dividida 50% IDEAL (empresa de gestão) / 50% LUH IMÓVEIS, cada parte com suas parcelas, periodicidade, vencimento e tipo. A divisão da parte da LUH entre corretor e gerente é parametrizável.
Entrada maior que 10% (valor ou percentual) pode ser informada no orçamento: a intermediação continua em 10% do valor do lote e o excedente é pago ao proprietário, abatendo o saldo.
Saldo = valor − entrada (90% no padrão), direto com o proprietário via boleto:
- 12x sem juros (saldo ÷ 12)
- 24, 36, 48, 60, 84, 120, 180 ou 240x – Price 0,50% a.m.
- 20 balões anuais + 220 mensais – 0,50% a.m. (balões a cada 12 meses)
Correção: IPCA anual.
5.3 Unique Club Residence One (URBA)
Regra (validada contra o simulador e as tabelas da Urba):
Valor de tabela = valor final que consta na tabela da Urba (se o lote já tem desconto impresso, a base é o valor antes desse desconto).
Entrada da Urba (sinal) = (entrada% − 5%) × valor de tabela. Ato mínimo Urba 2% da tabela; entrada mínima 8%.
Desconto de negociação aplicado após o cálculo da entrada da Urba, conforme faixa de entrada (parametrizável). Faixas iniciais: 9% → 4%, 10% → 5%, 15% → 10%; entrada de 8% sem desconto.
Comissão da imobiliária (comissão apartada) = 5% × (valor de tabela − desconto).
Ato do cliente = entrada da Urba + comissão da imobiliária.
Financiamento = valor de tabela − desconto − entrada da Urba − comissão da imobiliária − parcelas de entrada − intermediárias.
Taxa por prazo: até 36x 0%; 37 a 48x 0,50%; 49 a 180x 0,60%; Plano Fácil 0,65%. Prazo máximo 180.
Entrada parcelada: acrescenta 0,5% do valor de tabela, dividido no número de parcelas escolhido (até 3 faixas de parcelas). A comissão da imobiliária não muda.
Plano Fácil: 24 × R$ 1.299,00 após as parcelas da entrada; financiamento em 156x a 0,65%.
Durante o período da entrada, o saldo é capitalizado mês a mês à taxa do plano; a Price é calculada sobre o saldo capitalizado.
Intermediárias (anuais/semestrais, 0,50% a.m.): total máximo 30% do valor; cada uma até 6× a parcela mensal; até 6 intermediárias se prazo ≥ 72 meses, até 4 se menor; todas dentro do período das mensais.
Cliente não pode ultrapassar 80 anos ao fim do financiamento.
Dia de vencimento escolhido pelo cliente.
Correção: IPCA mensal.
Validações com mensagens claras, iguais às do simulador da Urba (inclusive aceitar 0,65% como taxa válida do Plano Fácil).
As tabelas da Urba trazem lista de operações CRI (parcelamento máximo e % mínimo para escrituração): exibir como informação ao corretor.
Casos de teste obrigatórios (devem bater exatamente):
- Conjunto 01 Lote 17, tabela R$ 299.990,00, entrada 8%, 180x: entrada Urba R$ 8.999,70; comissão R$ 14.999,50; ato R$ 23.999,20; financiamento R$ 275.990,80; 180 × R$ 2.511,65.
- Tabela R$ 210.390,00, entrada 15% (desconto 10%), entrada parcelada 2x + Plano Fácil: valor com desconto R$ 189.351,00; comissão R$ 9.467,55; entrada Urba R$ 21.039,00; 2 × R$ 525,98; 24 × R$ 1.299,00; 156 × R$ 1.531,35.

6. ESPELHO / DISPONIBILIDADE (TELA PRINCIPAL)
Visual de CRM em cards, agrupados por quadra/conjunto/condomínio. Cada card: quadra, lote, área (m²) e valor.
Cores translúcidas: verde disponível, amarelo reservado, vermelho vendido, cinza bloqueado/indisponível.
Reservas no amarelo diferenciadas por ícone e texto: "vence em 18h", "contrato emitido", "aguardando gerente".
Filtros: loteamento, subdivisão, quadra, status, faixa de valor, área. Contador por status.
Clique abre o detalhe com ações: Orçar, Reservar, Emitir proposta.
Loteamento sem tabela vigente mostra "sem lotes disponíveis no momento".

7. ORÇAMENTO
Seleciona cliente (lista), loteamento, lote (só disponíveis ou reservados pelo próprio corretor) e plano.
Em todos os loteamentos e imóveis, o corretor pode informar uma entrada maior que a da tabela, em valor (R$) ou percentual. A entrada da tabela vem como padrão e não pode ser reduzida abaixo do mínimo do loteamento. O valor excedente abate o saldo a financiar e todos os planos são recalculados na hora.
Permite também: desconto (dentro do limite), parcelas e datas de entrada/intermediação, intermediárias.
Mostra memória de cálculo, quadro de parcelas e comparação de até 3 cenários.
PDF do orçamento no modelo de cada loteamento.
Validade do orçamento parametrizável por loteamento.

8. RESERVAS
Reserva simples (com prazo): prazo parametrizável por loteamento (ex.: 24/48/72h). Ao vencer, o lote volta a Disponível automaticamente e o corretor é avisado (também avisar algumas horas antes). Só o gerente prorroga.
Limite de reservas simultâneas por corretor parametrizável (geral, com opção por loteamento). Ao atingir o limite, o corretor pode solicitar reserva extra: o lote fica "pendente de autorização" (bloqueado para os demais), o gerente aprova ou recusa; prazo de resposta parametrizável, após o qual a solicitação cai e o lote é liberado.
Reserva por contrato (sem prazo): ao emitir a proposta/contrato, o lote vai para "Reservado – contrato emitido", sem vencimento, e não conta no limite. Sai só quando o gerente marcar Vendido ou cancelar (com motivo).
Toda reserva registra quem fez, quem autorizou e quando.

9. PROPOSTA, CONTRATOS E ENVIO
9.1 Preenchimento
Tudo por seleção: cliente (lista; o cônjuge vem do cadastro), loteamento/subdivisão, quadra e lote (do espelho).
Plano de pagamento vem da tabela vigente; se houver orçamento salvo para esse cliente e lote, o corretor seleciona o orçamento e o sistema traz todas as condições.
Antes de gerar, valida: tabela vigente, lote disponível/reservado pelo corretor, desconto dentro do limite, campos obrigatórios do formulário.
9.2 Modelos por loteamento
Botânico: usar o Word enviado (Pré-contrato + Contrato de Prestação de Serviço de Corretagem/recibo), que já possui campos de mala direta. Preencher com docx-mailmerge e converter para PDF (LibreOffice), mantendo o layout. Campos: LOCAL, DATA_CONTRATO, LOTEAMENTO, QUADRA, LOTE, AREA, CORRETOR, CORRETOR_GERENTE, CLIENTE, CPF_CLIENTE, NASC_CLIENTE, PROFISSAO_CLIENTE, CELULAR_CLIENTE, ESTADO_CIVIL_CLIENTE, EMAIL_CLIENTE, CAPTACAO, CONJUGE, CPF_CONJUGE, NASC_CONJUGE, PROFISSAO_CONJUGE, CELULAR_CONJUGE, ESTADO_CIVIL_CONJUGE, EMAIL_CONJUGE, REGIME_CASAMENTO, ENDERECO, BAIRRO, CIDADE, UF, CEP, TOTAL_ENTRADA, TOTAL_ENTRADA_EXTENSO, TOTAL_GRUPOCAP, CAP_P1..P6_VALOR/VENC, FIN_QTD_PARCELAS, FIN_VALOR_PARCELA, FIN_1_VENC, ANUAL_QTD, ANUAL_VALOR, ANUAL_1_VENC, TOTAL_INTERMEDIACAO, INTERMEDIACAO_EXTENSO, VALOR_IMOB, VALOR_CORRETOR, VALOR_GERENTE, INT_P1..P8_VALOR/VENC/TIPO. Valores monetários "R$ 0.000,00", datas dd/mm/aaaa, campos vazios como "-".
Reserva do Vale (Mirante, Brisas, Vista): recriar fielmente o layout "PROPOSTA DE COMPRA" das planilhas enviadas como modelo com campos (proponente e cônjuge completos, telefones de recado, imobiliária, proprietário, empreendimento, logradouro, área, quadra, lote, valor de venda, valor da intermediação, saldo a financiar, forma de pagamento da intermediação com linhas IDEAL e LUH IMÓVEIS, saldo a financiar via boleto – mensais e anuais/balões, índice, juros, motivo da compra, observações, corretor/gerente com CRECI e telefone, local e data). Proprietário e empreendimento variam por subdivisão.
Unique: modelo a ser enviado; até lá, gerar proposta em layout padrão com os mesmos dados.
ADMINISTRADOR pode subir/substituir modelos por loteamento.
9.3 Emissão e envio
Ao emitir: gerar PDFs, colocar o lote em "Reservado – contrato emitido", registrar no histórico.
Envio automático ao cliente cadastrado: por e-mail (PDFs anexos) e botão de WhatsApp com mensagem e link dos PDFs. Enviar também ao cônjuge/2º proponente quando houver contato, e cópia ao corretor e ao gerente.
Assinatura eletrônica na tela (link enviado ao cliente): adquirente, cônjuge e corretor assinam; o status mostra quem já assinou.
Gerente marca a proposta como aprovada pela loteadora (lote → Vendido) ou cancelada (lote → Disponível).

10. IMÓVEIS DE TERCEIROS (CARTEIRA)
Qualquer corretor cadastra; quem cadastra fica como captador (só o gerente transfere). Todos os corretores veem e podem vender. Publicação na carteira após aprovação do gerente (parametrizável).
Tipos (lista editável): casa em condomínio, apartamento em condomínio, lote em condomínio, casa de rua, apartamento de rua, lote em loteamento aberto, sala comercial, loja, chácara.
Campos dinâmicos por tipo: condomínio (nome, valor, portaria, lazer); casas/aptos (quartos, suítes, banheiros, vagas, área construída; apto: andar, elevador); lotes (área, frente, fundo, esquina/meio, topografia); sala/loja (área útil, banheiros, vagas, shopping/galeria); chácara (área em m²/ha, água, energia, benfeitorias).
Endereço completo com CEP automático, quadra/lote/conjunto, condomínio, bloco/unidade.
Situação: Quitado (valor de venda, IPTU, condomínio quando houver) ou Ágio (valor do ágio, valor da parcela, valor pago até a captação, saldo devedor, parcelas pagas e restantes, banco/loteadora credora, índice de correção, condomínio, IPTU). Mostrar valor total do negócio (ágio + saldo devedor).
Proprietário(s): escolhidos da base de pessoas; permitir mais de um, com percentual.
Comissão por imóvel: percentual ou valor fixo, dividida entre captador, vendedor e imobiliária (percentuais padrão parametrizáveis, ajustáveis pelo gerente). Mesmo corretor captador e vendedor recebe as duas partes.
Documentos do imóvel (aba própria, com checklist): certidão de matrícula, certidão de ônus, contrato de exclusividade assinado, boleto da parcela do financiamento. Alertas de vencimento da certidão de ônus e da exclusividade. IA lê o boleto e preenche valor da parcela e credor.
Galeria de fotos, card de envio e página pública como nos loteamentos.
Status: disponível, reservado, vendido, suspenso (mesmas cores dos cards).

11. NOTIFICAÇÕES E PAINÉIS
Eventos: lote reservado (simples, extra, por contrato), contrato emitido, cliente cadastrado, imóvel cadastrado, solicitações de aprovação (reserva extra, desconto acima do limite, publicação de imóvel), reservas vencendo, documentos vencendo, tabela publicada.
Cada evento aparece no painel da imobiliária (feed de atividades com filtros e sino com contador) e gera push para o gerente da equipe e o ADMINISTRADOR. Aprovações sempre via push.
Painel ADMINISTRADOR/GERENTE: lotes por status por loteamento, reservas ativas e vencendo, propostas pendentes, vendas do mês por corretor/equipe, funil de clientes, comissões previstas, aniversariantes.
Painel CORRETOR: seus clientes, retornos do dia, reservas, propostas, comissões.

12. DIRETRIZES TÉCNICAS
Arquivos (fotos, PDFs, documentos) em armazenamento externo padrão S3, separado do banco, com endereço configurável (para migrar depois a um servidor próprio sem reescrever o sistema).
Chave da API da Anthropic (Claude) configurável pelo ADMINISTRADOR para as funções de IA (leitura de documentos, boletos e tabelas).
Log de auditoria de reservas, propostas, status de lotes, descontos, aprovações e publicações de tabela.
Todos os percentuais, prazos, limites, taxas e faixas de desconto citados devem ser parâmetros editáveis por loteamento/subdivisão, nunca fixos no código.
Configurações da imobiliária (razão social, CNPJ, e-mail, foro, logotipo) em tela própria.

FINALIZAÇÃO
Inclua todas as telas, rotinas e funções novas criadas nesta implementação nos perfis de acesso (Administrador, Gerente, Supervisor, Corretor e SDR, com as permissões descritas acima) e nos planos do sistema.
Ao terminar, apague todos os dados criados para teste durante a implementação (usuários, pessoas, loteamentos, lotes, tabelas, orçamentos, reservas, propostas, imóveis, documentos e notificações de teste), mantendo apenas o usuário ADMINISTRADOR principal e a estrutura do sistema.

## Próxima rodada (fases 4, 5 e 6) – pedido do usuário
- "Propostas e Contratos: Gere os PDFs do Botânico e da Reserva do Vale, com envio e assinatura na tela" (seção 9 acima). Modelos ainda não enviados: usar layout padrão com os mesmos campos até o administrador subir os modelos.
- "Imóveis de Terceiros: Adicione a carteira de imóveis captados, com proprietários, comissões e documentos" (seção 10 acima).
- "Notificações Push: Ligue os avisos no celular para reservas vencendo e aprovações do gerente" (seção 11 acima).
- Correção Urba (palavras do usuário): "O PLANO MAXIMO PARA A URBA É 180 MESES NO PLANO DIRETO E NO PLANO FACIL 24 X E MAIS 156 X; LEMBRANDO QUE NO PLANO DIRETO PODEMOS TER OUTROS PRAZO QUE SÃO FLEXIVEIS E CALCULADOS NA HORA QUANDO SE INFORMA O PRAZO NA TELA"

## Próxima rodada após fases 4-6
- Esqueci a senha (palavras do usuário): "colocar na tela de login o link esqueci a senha, e no caso enviar o no email depois da confirmação do e-mail mais a data de nascimento, pode enviar por email e na tela"
- Intermediação (palavras do usuário): "a intermedição vai sair para qualquer proposta de qualquer construtora de loteamento" — o documento de Intermediação LUH Imóveis / Contrato de Corretagem é gerado em toda proposta, de todos os loteamentos.
- Casas do Vale (palavras do usuário): "casas do vale é um projeto independente dentro do reserva do vale e tem regras proprias vou mandar aqui a planilha de la" — nova subdivisão/projeto da Reserva do Vale com regras próprias; aguardando planilha de regras do usuário. Modelo de proposta: PROPOSTA - CASAS DO VALE - VISTA.xlsx (já enviado).
- Casas do Vale – planilha de regras enviada pelo usuário: "na aba casas do vale estão as formulas de calculo": https://customer-assets-7cd3h4nn.emergentagent.net/job_luh-imoveis--9k4ochv6/artifacts/5899835d5deea9d1_CALCULAR_PLANOS_PRODUTOS_NOVOOOO.xlsx (aba "CASAS DO VALE"). Cadastrar Casas do Vale como projeto independente dentro da Reserva do Vale, com motor de cálculo conforme essas fórmulas (parametrizável) e proposta no modelo PROPOSTA - CASAS DO VALE - VISTA.xlsx.
- Esqueci a senha – decisão do usuário: "pensei em uma senha provisoria quando confimasse os dados e aparecesse na tela para copiar e entrar no app assim pedir para trocar a senha de imediato;criar rotina aonde o gerente reseta a senha e manda a senha provisõria pelo whatsapp do corretor" — após confirmar e-mail + data de nascimento, gerar senha provisória exibida na tela (com botão copiar) e também enviada por e-mail; no login com ela, troca obrigatória imediata. Gerente pode resetar a senha de um usuário da sua equipe e enviar a senha provisória pelo WhatsApp do corretor (botão que abre a conversa com a mensagem).
- Limpeza pendente: ainda há dados de teste (loteamentos TEST_*, clientes, propostas, 228 notificações). Apagar ao final conforme "FINALIZAÇÃO".

## Rodada atual
- Arredondamento Urba – decisão do usuário: "R$ 525,98" (arredondar para cima/normal as parcelas da entrada; aceitar que o caso 3 passe a mostrar 2 × R$ 499,98).
- Recibo Botânico – decisão do usuário: "Manter os dois; preencher os dois e enviar em separado" (pré-contrato com recibo e intermediação LUH, como PDFs separados).
- Construir também os itens já anotados acima: Esqueci a senha + reset pelo gerente via WhatsApp; Casas do Vale; limpeza dos dados de teste.

## Próxima rodada (após a atual)
- Autocadastro (palavras do usuário): "na tela de login, deve ter um link criar a sua conta, o proprio usuario de cadastra, e gera uma notificação para o gerente aprovar" — conta criada pelo próprio usuário fica pendente até aprovação do gerente (complementa o cadastro feito pelo ADMINISTRADOR).
- Autocadastro – aprovação (palavras do usuário): "o aviso vai para o gerente master" — o pedido de nova conta vai para o gerente master (gerente principal, definido nas Configurações), que aprova e define o superior/perfil do novo usuário.
- Gerente master = o próprio dono (usuário ADMINISTRADOR principal, palavras: "eu"). Pedidos de autocadastro vão para o administrador principal, que aprova.

## Rodada atual (nova)
- "Criar Sua Conta: Adicione o autocadastro na tela de login, com aprovação sua como gerente master" (ver itens de autocadastro e gerente master acima).
- "Aviso de Tabela: Mostre aos corretores quais lotes mudaram de preço a cada tabela nova publicada"

## Rodada atual (Unique – modelo)
- Usuário enviou o modelo da Unique ("ficha de cadastro da urba unique"): https://customer-assets-7cd3h4nn.emergentagent.net/job_luh-imoveis--9k4ochv6/artifacts/d811262344a0ee75_Ficha_Fluxo_Pagamento_DIGITAVEL_v3.pdf — este é o modelo de proposta da Unique (seção 9.2: "Unique: modelo a ser enviado"). Gerar a proposta da Unique preenchida neste layout, mantendo a intermediação LUH junto.
- Uso da ficha Unique (palavras do usuário): "somente preencher para entrega na mesa para cadastro no sistema" — a ficha só é preenchida para entrega na mesa da Urba, para cadastro no sistema deles; não enviar cópia para a Urba.

## Rodada: aplicativo móvel
- Pedido do usuário: "Continue with building a mobile app" — app Expo (em /app/mobile) espelhando o sistema web já construído, usando o mesmo backend, mesmo login e mesmos perfis/permissões. Interface pt-BR, R$, dd/mm/aaaa.

## Rodada: ajustes (pedido do usuário, verbatim)
1. TELA DE LOGIN – MOSTRAR/OCULTAR SENHA
- Adicione no campo de senha o ícone de olho para mostrar/ocultar a senha (clicou mostra, clicou de novo oculta).
- Aplique o mesmo ícone em todos os campos de senha do sistema: login, troca de senha no primeiro acesso, redefinição de senha e cadastro de usuário.
2. ORÇAMENTO – REINÍCIO DOS CAMPOS FINANCEIROS
- Sempre que o corretor alterar o campo ENTRADA (valor ou percentual) ou o campo DESCONTO, o sistema deve reiniciar todos os demais campos financeiros que dependem deles: plano selecionado, valores das parcelas, parcelas da entrada, parcelas da intermediação, intermediárias/balões, saldo a financiar, composição dos pagamentos e memória de cálculo.
- Após reiniciar, recalcular tudo automaticamente com a nova entrada/desconto, voltando para o padrão do loteamento. Nenhum valor calculado com a entrada ou o desconto anterior pode permanecer na tela.
- Exibir um aviso discreto: "Condições recalculadas com a nova entrada/desconto".
- A mesma regra vale no preenchimento da proposta.
3. DIAS DE VENCIMENTO DOS BOLETOS (POR LOTEAMENTO)
- Transforme os dias de vencimento em parâmetro do cadastro de cada loteamento, com lista de dias permitidos editável pelo ADMINISTRADOR.
- Valores iniciais: Residencial Botânico: dias 05, 10, 18 e 24; Unique Club Residence One: dias 05, 06, 09 e 25; Reserva do Vale (Mirante, Brisas e Vista do Vale): livre, qualquer dia de 01 a 31
- PRIMEIRO VENCIMENTO: data livre, qualquer dia pode ser escolhido.
- DEMAIS VENCIMENTOS: obrigatoriamente em um dos dias pré-determinados do loteamento. O corretor escolhe um desses dias e o sistema gera todas as parcelas seguintes (entrada, intermediação, mensais e anuais/balões) nesse dia, mês a mês ou ano a ano.
- Em meses que não têm o dia escolhido (ex.: 31), usar o último dia do mês.
4. CAMPOS DE DATA COM CALENDÁRIO
- Em todos os campos de data da tela de orçamento, adicione o ícone de calendário ao lado do campo. Ao clicar, abre um calendário para selecionar a data. O campo continua aceitando digitação no formato dd/mm/aaaa.
- No primeiro vencimento, o calendário permite qualquer dia.
- Nos demais vencimentos, o calendário deixa selecionáveis apenas os dias permitidos do loteamento; os demais aparecem desabilitados.
- Não permitir datas anteriores à data do orçamento, e cada vencimento deve ser posterior ao anterior.
- Aplicar o mesmo padrão no preenchimento da proposta e nos demais campos de data do sistema.
5. ORÇAMENTO – VALORES SEPARADOS: LOTEADORA/CONSTRUTORA × IMOBILIÁRIA
- Exiba um quadro "Composição dos pagamentos" mostrando separadamente o que o cliente paga à LOTEADORA/CONSTRUTORA e o que paga à IMOBILIÁRIA, com subtotal de cada um e o total geral.
- Para cada lado, mostrar: valor à vista/ato, parcelas (quantidade × valor), vencimentos e total.
- O quadro é recalculado sempre que entrada, desconto ou plano mudarem.
Por loteamento:
- Botânico — Loteadora (GRUPOCAP): parte da entrada da GRUPOCAP (parcelas e vencimentos) + financiamento (mensais e anuais). Imobiliária: intermediação (4,5% do valor promocional), com parcelas e vencimentos.
- Unique — Loteadora (URBA): entrada da Urba (sinal) + parcelas da entrada parcelada + Plano Fácil (quando houver) + financiamento + intermediárias. Imobiliária: comissão apartada (5% do valor final, após desconto).
- Reserva do Vale (Mirante, Brisas, Vista) — Proprietária (Mirante do Vale SPE ou Gran Pacaembu): saldo a financiar (mensais e anuais/balões) + excedente de entrada, quando houver. Imobiliária: intermediação de 10%, mostrando a divisão IDEAL (50%) e LUH IMÓVEIS (50%), cada uma com parcelas e vencimentos.
- A divisão interna da comissão (corretor, gerente e imobiliária) aparece apenas para os perfis internos, na tela; NÃO sai no PDF do orçamento enviado ao cliente. No PDF do cliente aparecem só os dois blocos: loteadora/construtora e intermediação imobiliária.
- Os mesmos valores separados devem ser levados para o preenchimento da proposta e dos contratos.
6. CORREÇÃO – SALDO A FINANCIAR DO UNIQUE (URBA)
O cálculo atual está ERRADO: valor base − desconto = valor final − entrada = saldo a financiar
O cálculo correto é, nesta ordem:
1. VALOR DE TABELA (valor base da tabela da Urba)
2. ENTRADA DA URBA (sinal) = (entrada % − 5%) × VALOR DE TABELA → sempre sobre o valor de tabela, ANTES do desconto
3. DESCONTO = conforme a faixa de entrada, sobre o valor de tabela
4. VALOR FINAL = VALOR DE TABELA − DESCONTO
5. COMISSÃO DA IMOBILIÁRIA = 5% × VALOR FINAL → DEPOIS do desconto
6. ATO DO CLIENTE = ENTRADA DA URBA + COMISSÃO DA IMOBILIÁRIA
7. SALDO A FINANCIAR = VALOR DE TABELA − DESCONTO − ENTRADA DA URBA − COMISSÃO DA IMOBILIÁRIA (− parcelas da entrada parcelada, − Plano Fácil e − intermediárias, quando houver)
A entrada NÃO é um percentual aplicado sobre o valor final: é a soma da entrada da Urba (sobre o valor de tabela) com a comissão da imobiliária (sobre o valor final).
Caso 1 – sem desconto (Conjunto 01 Lote 17, entrada 8%, 180x a 0,60%): tabela R$ 299.990,00; Entrada Urba (3%) R$ 8.999,70; Desconto R$ 0,00; Comissão (5%) R$ 14.999,50; Ato R$ 23.999,20; Saldo R$ 275.990,80; 180 × R$ 2.511,65
Caso 2 – com desconto (entrada 15%, desconto 10%, entrada parcelada 2x + Plano Fácil): tabela R$ 210.390,00; Entrada Urba (10%) R$ 21.039,00; Desconto (10%) R$ 21.039,00; Valor final R$ 189.351,00; Comissão (5% do valor final) R$ 9.467,55; Ato R$ 30.506,55; Entrada parcelada 2 × R$ 525,98; Plano Fácil 24 × R$ 1.299,00; Saldo a financiar R$ 126.616,49 (antes da capitalização); 156 × R$ 1.531,35 (0,65% a.m., saldo capitalizado durante os 26 meses)
- Mostrar essa sequência na memória de cálculo do orçamento, linha a linha.
- Aplicar a mesma correção no preenchimento da proposta.
- Rodar os dois casos de teste e mostrar o resultado antes de concluir.
FINALIZAÇÃO
- Inclua todos os ajustes e o novo parâmetro de dias de vencimento nos perfis de acesso (ADMINISTRADOR edita os dias permitidos; demais perfis apenas selecionam; composição interna da comissão visível só para perfis internos) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação, mantendo apenas o usuário ADMINISTRADOR principal e os dados reais já cadastrados.
- Observação: existe também o app Expo em /app/mobile; estes ajustes serão espelhados nele depois, numa etapa separada.

## Próxima rodada: ajustes de acesso (pedido do usuário, verbatim)
1. MANTER CONECTADO
- Na tela de login, adicione a opção "Manter conectado" (caixa de seleção, marcada por padrão no celular).
- Marcada: o usuário continua logado ao fechar e reabrir o app/navegador, sem digitar e-mail e senha de novo, até sair manualmente ou a sessão expirar (prazo parametrizável pelo ADMINISTRADOR, padrão 30 dias).
- Desmarcada: a sessão termina ao fechar o app/navegador.
- Use token de atualização seguro (refresh token) armazenado de forma segura; nunca guardar a senha no dispositivo.
- Se o usuário for desativado ou tiver a senha redefinida pelo ADMINISTRADOR, todas as sessões "mantidas" dele são encerradas imediatamente.
2. LOGIN POR BIOMETRIA
- Habilite login por biometria (digital ou reconhecimento facial) usando WebAuthn / passkeys, compatível com o app instalado no celular (PWA) e navegadores Android, iPhone e computador com biometria.
- Após o primeiro login com e-mail e senha, o sistema oferece: "Deseja entrar com biometria nas próximas vezes?". Se aceitar, registra a biometria daquele dispositivo.
- Nos próximos acessos, a tela de login mostra o botão "Entrar com biometria"; o login por e-mail e senha continua disponível.
- A biometria é registrada por dispositivo; o usuário pode ter mais de um dispositivo cadastrado.
- Se a biometria falhar 3 vezes, pedir e-mail e senha.
3. SAIR SEM CONFIRMAR BIOMETRIA
- Ao clicar em "Sair", o sistema encerra a sessão direto, sem pedir confirmação da biometria.
- Sair não remove a biometria cadastrada: no próximo acesso, o botão "Entrar com biometria" continua disponível.
4. CONFIGURAÇÃO DA BIOMETRIA
- Em "Configurações" (ou "Meu perfil"), adicione o botão liga/desliga "Entrar com biometria". Ligado: registra a biometria do dispositivo atual (se ainda não registrada). Desligado: remove a biometria do dispositivo atual; o login volta a ser só por e-mail e senha.
- Mostrar a lista de dispositivos com biometria cadastrada (nome do dispositivo e data do cadastro), com opção de remover cada um.
- O ADMINISTRADOR pode, no cadastro do usuário, remover todas as biometrias e encerrar todas as sessões dele (ex.: celular perdido).
FINALIZAÇÃO
- Inclua as novas funções nos perfis de acesso (todos os perfis podem usar "manter conectado" e biometria e gerenciar seus próprios dispositivos; só o ADMINISTRADOR define o prazo da sessão e remove biometrias/sessões de outros usuários) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (sessões, dispositivos e biometrias de teste), mantendo apenas o usuário ADMINISTRADOR principal e os dados reais já cadastrados.
- Unique desconto impresso – decisão do usuário: "O valor já com o desconto impresso" é a base da entrada Urba.

## Rodada: levar ajustes ao app de celular
- Pedido do usuário: "como implementar no mobile" — espelhar no app Expo (/app/mobile) as rodadas "ajustes" (olho na senha, reinício do orçamento, dias de vencimento por loteamento, calendário, composição dos pagamentos, Unique 1–7 com desconto impresso como base) e "ajustes de acesso" (manter conectado, biometria, sair sem biometria, configuração de dispositivos, admin remove biometrias/sessões).

## Rodada: ordenação do espelho
- Pedido do usuário: "quando implementar já faça nas duas plataformas o espelho de lotes as quadras devem estar ordenados por quadra" — no espelho (web e app de celular), quadras/conjuntos em ordem crescente (ordem numérica natural, ex.: 1, 2, 10; 92A, 92B, 92D), e lotes dentro de cada quadra também em ordem.
- Regra permanente: toda mudança deve ser feita nas duas plataformas (web e app de celular).
