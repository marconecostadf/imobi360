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

## Rodada: Unique definitivo, Botânico, equipe, leads e agenda (pedido do usuário, verbatim)
Regra permanente: fazer no web E no app de celular (o app será espelhado logo depois, pelo especialista mobile).

1. CORREÇÃO DEFINITIVA – SALDO A FINANCIAR DO UNIQUE (URBA)
ATENÇÃO: esta regra de cálculo (entrada da Urba, desconto vinculado à entrada à vista e comissão apartada sobre o valor final) vale SOMENTE para o loteamento UNIQUE CLUB RESIDENCE ONE (URBA). Não alterar o cálculo do Residencial Botânico nem do Reserva do Vale (Mirante, Brisas e Vista do Vale), que continuam com as regras próprias já implementadas. Após a correção, rodar também um orçamento do Botânico e um do Reserva do Vale e confirmar que os valores não mudaram.
O saldo a financiar do Unique continua calculando errado. Antes de alterar, mostre a fórmula que está implementada hoje e a memória de cálculo de um orçamento do Unique, para identificarmos a diferença. Depois corrija para a regra abaixo, sem exceção, no orçamento E na proposta:
1) VALOR DE TABELA = valor base do lote na tabela da Urba
2) ENTRADA DA URBA (sinal) = (entrada % − 5%) × VALOR DE TABELA (antes do desconto)
3) DESCONTO: concedido somente quando a ENTRADA DA URBA é paga À VISTA (no ato).
   - O desconto é igual ao valor da entrada da Urba paga à vista: desconto % = entrada % − 5% (8% = 3%; 9% = 4%; 10% = 5%; 15% = 10%), sempre sobre o VALOR DE TABELA.
   - O desconto nunca pode ser maior que o valor da entrada da Urba efetivamente paga à vista.
   - Se parte da entrada da Urba for parcelada, o desconto cai para o valor da parte paga à vista.
   - Sem entrada da Urba à vista, não há desconto: vale o valor de tabela (igual à tabela da Urba).
   - O acréscimo de 0,5% da entrada parcelada não interfere no desconto.
   - Faixas e regra parametrizáveis pelo ADMINISTRADOR.
4) VALOR FINAL = VALOR DE TABELA − DESCONTO
5) COMISSÃO DA IMOBILIÁRIA = 5% × VALOR FINAL (depois do desconto)
6) ATO DO CLIENTE = ENTRADA DA URBA + COMISSÃO DA IMOBILIÁRIA
7) SALDO A FINANCIAR = VALOR DE TABELA − DESCONTO − ENTRADA DA URBA − COMISSÃO DA IMOBILIÁRIA − parcelas da entrada parcelada − Plano Fácil − intermediárias (quando houver)
8) Parcela = Price sobre o saldo (taxa por prazo: até 36x 0%; 37–48x 0,50%; 49–180x 0,60%; Plano Fácil 0,65%). Na entrada parcelada e no Plano Fácil, o saldo é capitalizado durante o período da entrada antes da Price.
Erros proibidos: aplicar o % de entrada sobre o valor final; calcular a comissão sobre o valor de tabela quando houver desconto; descontar o ato inteiro E também a comissão (descontar duas vezes); deixar de descontar o desconto.
Casos de teste obrigatórios (devem bater ao centavo; rodar e mostrar o resultado antes de concluir):
- Caso 1 – tabela R$ 299.990,00, entrada 8% à vista (desconto 3%), 180x: entrada Urba R$ 8.999,70; desconto R$ 8.999,70; valor final R$ 290.990,30; comissão R$ 14.549,52; ato R$ 23.549,22; saldo R$ 267.441,08; parcela 180 × R$ 2.433,84.
- Caso 1-A – mesmo lote, sem entrada da Urba à vista (sem desconto): comissão R$ 14.999,50; saldo R$ 275.990,80; parcela 180 × R$ 2.511,65 (igual à tabela da Urba).
- Caso 2 – tabela R$ 299.990,00, entrada 10% à vista (desconto 5%), 180x: entrada Urba R$ 14.999,50; desconto R$ 14.999,50; valor final R$ 284.990,50; comissão R$ 14.249,53; ato R$ 29.249,03; saldo R$ 255.741,47; parcela 180 × R$ 2.327,37.
- Caso 3 – tabela R$ 210.390,00, entrada 15% (entrada da Urba de 10% à vista, desconto 10%), entrada parcelada 2x + Plano Fácil: entrada Urba R$ 21.039,00; desconto R$ 21.039,00; valor final R$ 189.351,00; comissão R$ 9.467,55; ato R$ 30.506,55; entrada 2 × R$ 525,98; Plano Fácil 24 × R$ 1.299,00; saldo R$ 126.616,49 (antes da capitalização); parcela 156 × R$ 1.531,35.
- Exibir a memória de cálculo do orçamento exatamente nessa sequência, linha a linha.
(Nota do E1: decisão anterior do usuário — nos lotes com desconto impresso na tabela, o "valor de tabela" é o valor já com o desconto impresso. Se houver conflito com a regra nova, reportar.)

2. BOTÂNICO – APRESENTAÇÃO E ORDENAÇÃO DOS LOTES
- A tela de lotes do Botânico deve usar o MESMO modelo de apresentação do Unique (mesmos cards, layout, cores por status, filtros e detalhe ao clicar), agrupando por QUADRA no lugar de conjunto.
- Ordenação: primeiro por QUADRA e, dentro de cada quadra, pelos LOTES em ordem numérica crescente. Usar ordenação numérica, não alfabética (lote 2 antes do lote 10; quadra 3 antes da quadra 12). Se houver quadra com letra, ordenar pelo número e depois pela letra.
- Aplicar a mesma ordenação em todos os loteamentos, listas, filtros e relatórios.

3. MINHA EQUIPE – ATUALIZAÇÃO DE CORRETORES
- Em "Minha Equipe", criar a rotina de cadastro/atualização dos corretores com os campos: nome, CPF (máscara e validação, sem duplicidade), data de nascimento, endereço com CEP automático (ViaCEP preenche logradouro, bairro, cidade e UF; o usuário completa número e complemento), CRECI e PRODUTO.
- PRODUTO: opções "Todos" ou "Focado". Se "Focado", abrir a seleção de quais produtos ele atende (um ou mais: cada loteamento cadastrado — Botânico, Unique, Reserva do Vale, Vale do Sol — e/ou Imóveis de terceiros).
- Gerente e ADMINISTRADOR editam os corretores da equipe; o corretor vê os próprios dados em "Meu perfil".

4. CRIAR A SUA CONTA (AUTOCADASTRO)
- Na tela de login, o link "Criar a sua conta" pede apenas: nome, e-mail e senha.
- No PRIMEIRO acesso, o sistema obriga a completar o cadastro (todos os campos do item 3) e a alterar a senha antes de liberar qualquer tela.
- Ao salvar, a conta fica com status "Aguardando aprovação" e é enviada notificação no painel e por push ao GERENTE MASTER (ADMINISTRADOR) para aprovar ou recusar, definindo perfil e superior imediato.
- Enquanto não aprovado, o usuário só vê a tela "Cadastro em análise". Aprovado ou recusado, ele recebe notificação no app, por push e por e-mail.

5. CADASTRO DE LEADS
- Campos: nome, e-mail, telefone/WhatsApp (máscara), PRODUTO de interesse (seleção: um dos loteamentos cadastrados ou "Imóvel" — neste caso, permitir escolher o imóvel da carteira ou deixar genérico), origem do lead e data de entrada (automática).
- Status do lead: Novo, Atribuído, Em atendimento, Agendado, Convertido em cliente, Perdido (com motivo).
- Botão "Converter em cliente": leva os dados para o cadastro de clientes, sem redigitar.

6. CONSULTA E ATRIBUIÇÃO DE LEADS
- Tela "Consulta de Leads" (ADMINISTRADOR, GERENTE, SUPERVISOR e SDR) com filtros por status, produto, origem, período e corretor, para cadastrar e ATRIBUIR leads a um corretor.
- Ao atribuir, o sistema verifica o PRODUTO do corretor: Corretor "Todos": não critica. Corretor "Focado" e o produto do lead está entre os dele: atribui normalmente. Corretor "Focado" e o produto do lead NÃO está entre os dele: exibe a crítica "Este corretor não atende o produto X" e só permite atribuir se o usuário confirmar a exceção (registrar quem confirmou).
- Permitir atribuição em lote (vários leads para um corretor) e reatribuição.
- Ao atribuir, enviar notificação ao corretor no app (painel/sino) e por push.

7. LEADS NA TELA DO CORRETOR
- Apresentar os leads ao corretor no mesmo formato dos lotes: cards tipo janela, com nome, telefone, produto, status e data de entrada; cor do card por status; lead novo com destaque.
- Ao clicar no card, abre o detalhe com: Botões de ligar e WhatsApp. Campo de OBSERVAÇÕES (histórico de anotações com data, hora e autor). AGENDAMENTO: data e horário (com calendário e seletor de hora), tipo (ligação, visita ao loteamento, reunião, retorno) e descrição.
- Alertas do agendamento: aviso no painel e por push no horário e com antecedência (padrão 1 dia antes e 30 minutos antes, parametrizável).
- O corretor vê apenas os leads atribuídos a ele.

8. AGENDA EM CALENDÁRIO
- Criar a tela "Agenda" com visualização em calendário (dia, semana e mês) e em lista.
- CORRETOR: vê apenas os próprios agendamentos.
- IMOBILIÁRIA (ADMINISTRADOR e GERENTE veem todos; SUPERVISOR vê os do seu grupo): vê os agendamentos de todos os corretores, com filtro por corretor e por status, e cor diferente por corretor.
- Clicar no agendamento abre o lead/cliente vinculado. Permitir criar, remarcar (arrastando no calendário ou editando) e atualizar o status (item 9).
- Agendamentos do dia aparecem no painel de cada corretor.

9. STATUS DO AGENDAMENTO DO LEAD
- Todo agendamento de lead tem status, atualizado pelo corretor no detalhe do lead ou direto na agenda: AGENDADO (status inicial); CONFIRMADO (o cliente confirmou que vai comparecer); VISITOU (o cliente compareceu — registrar data/hora real e observação do atendimento); NO SHOW (não compareceu — registrar observação); REMARCOU (abre na hora o campo de nova data e horário; o agendamento original fica no histórico como "Remarcado" e o novo é criado como "Agendado", vinculado ao mesmo lead).
- Cada status tem cor própria no calendário e nos cards (Agendado azul, Confirmado verde-claro, Visitou verde, No show vermelho, Remarcou laranja).
- O status aparece na AGENDA DO CORRETOR (só os dele) e na AGENDA DA IMOBILIÁRIA (ADMINISTRADOR e GERENTE veem todos; SUPERVISOR vê os do seu grupo).
- O status do agendamento atualiza o status do lead (ex.: Visitou → lead "Em atendimento"; No show → lead continua ativo com alerta para novo contato).
- Notificações no painel e por push: ao confirmar, visitou, no show ou remarcou, avisar o gerente da equipe; agendamento que passou do horário sem status atualizado gera alerta ao corretor e ao gerente.
- O histórico do lead mostra todos os agendamentos e mudanças de status (data, hora e quem alterou).
- Painel da imobiliária: indicadores por corretor e por período — agendados, confirmados, visitas realizadas, no shows e remarcações, com taxa de comparecimento (visitou ÷ agendamentos com data vencida).

FINALIZAÇÃO
- Inclua todas as telas e funções novas nos perfis de acesso (ADMINISTRADOR/gerente master aprova contas, define faixas de desconto e vê tudo; GERENTE e SUPERVISOR atribuem leads e veem a agenda e os indicadores da equipe; SDR cadastra e atribui leads; CORRETOR vê só os próprios leads, a própria agenda e atualiza o status dos seus agendamentos) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (usuários, contas aguardando aprovação, corretores, leads, observações, agendamentos, status, orçamentos e notificações de teste), mantendo apenas o usuário ADMINISTRADOR principal e os dados reais já cadastrados.

## Próxima rodada: SDR, roleta, estrutura hierárquica e solicitação de orçamento (pedido do usuário, verbatim)
Regra permanente: web E app de celular.
1. PERFIL SDR – ACESSO PRÓPRIO
- O SDR tem login próprio no sistema.
- Quem cadastra os SDRs são os GERENTES (e o ADMINISTRADOR), em "Minha Equipe", com os campos: nome, CPF, data de nascimento, telefone/WhatsApp, e-mail (login), endereço com CEP automático, produto (Todos ou Focado, como nos corretores) e gerente responsável.
- Ao cadastrar, o sistema cria o acesso com senha provisória enviada por e-mail, exigindo troca no primeiro acesso.
- Além do e-mail, a senha provisória também deve ser enviada por WhatsApp:
  - Após salvar o cadastro, exibir o botão "Enviar acesso por WhatsApp".
  - Ao clicar, abre o WhatsApp (app no celular ou WhatsApp Web no computador) já na conversa com o número do usuário cadastrado e com a mensagem pronta; quem cadastrou só precisa clicar em enviar.
  - Mensagem padrão (editável pelo ADMINISTRADOR em Configurações):
    "Olá, {NOME}! Seu acesso à Central de Vendas da LUH Imóveis foi criado.
    Acesse: {LINK_DO_SISTEMA}
    Login: {EMAIL}
    Senha provisória: {SENHA_PROVISORIA}
    No primeiro acesso você deverá trocar a senha. Dica: instale o app na tela inicial do celular para receber as notificações."
  - Usar o link wa.me com o número no formato internacional (55 + DDD + número) e o texto codificado.
  - Registrar no histórico do usuário que o acesso foi enviado por WhatsApp (data, hora e quem enviou).
- A senha provisória expira em 48 horas (parametrizável) se não for usada; o gerente pode gerar uma nova e reenviar pelo mesmo botão.
- Aplicar o mesmo envio por WhatsApp em todos os cadastros de usuários (corretores, supervisores, gerentes e SDRs) e na redefinição de senha feita pelo gerente ou ADMINISTRADOR.
- O SDR acessa: cadastro e consulta de leads, montagem e gestão da roleta, atribuição de leads, agenda dos leads que ele distribuiu e a tela de ORÇAMENTO (para montar e enviar orçamentos – item 4). Não acessa propostas, contratos nem comissões; no orçamento, não vê a divisão interna da comissão (só os blocos loteadora/construtora e intermediação imobiliária).
2. ROLETA DE LEADS ENTRE CORRETORES
- Criar a tela "Roleta", montada e gerida pelo SDR (GERENTE e ADMINISTRADOR também podem).
- Montagem da roleta (tela de arrastar e soltar):
  1. Primeiro o SDR informa o nome da roleta e escolhe o PRODUTO a que ela pertence (um loteamento, imóveis ou "Todos"). Enquanto o produto não for escolhido, a área de montagem fica bloqueada.
  2. Escolhido o produto, a tela se divide em duas áreas:
     - À esquerda, "Corretores disponíveis": um botão para cada corretor ativo, com foto, nome e produto (Todos ou Focado). Só aparecem os corretores que atendem o produto escolhido (Todos ou Focado nesse produto). Os corretores que não atendem o produto ficam listados à parte, desabilitados, com o aviso "não atende este produto"; se o SDR arrastar um deles, o sistema exibe a crítica e só inclui após confirmação, registrando quem confirmou.
     - À direita, a "Área da Roleta": o SDR arrasta os botões dos corretores para dentro dela.
  3. Dentro da Área da Roleta, a ordem dos botões é a ordem do rodízio; o SDR reorganiza arrastando. Cada botão mostra a posição na fila e a quantidade de leads por vez daquele corretor (ver regra de distribuição).
  4. Para tirar um corretor da roleta, basta arrastar o botão de volta para "Corretores disponíveis" (ou clicar no X do botão).
  5. Um mesmo corretor pode participar de mais de uma roleta (produtos diferentes).
  6. Na tela de celular, além de arrastar, permitir tocar no botão do corretor e escolher "Adicionar à roleta".
  - Definir também os dias e horários de funcionamento (ex.: seg a sáb, 08h às 20h) e o status: ativa ou pausada.
  - Com a roleta em funcionamento, o botão do corretor da vez fica destacado na Área da Roleta, e o corretor ausente aparece esmaecido.
- Regra de distribuição (configurável em cada roleta):
  - QUANTIDADE POR VEZ (padrão da roleta): quantos leads cada corretor recebe quando chega a sua vez, antes de passar ao próximo. Opções: 1 a 1, 2 a 2 ou outro número informado pelo SDR. Exemplo 1 a 1: A recebe 1, B 1, C 1, volta para A. Exemplo 2 a 2: A recebe 2 seguidos, B 2, C 2, volta para A.
  - QUANTIDADE INDIVIDUAL (exceção por corretor): no botão de cada corretor dentro da Área da Roleta, o SDR pode definir uma quantidade diferente do padrão. Exemplo: padrão 1 a 1, mas o Corretor A configurado com 3 → a cada volta: A recebe 3, B 1, C 1.
  - O botão do corretor mostra a quantidade dele por vez (ex.: "x1", "x2", "x3"); quando for diferente do padrão, aparece destacado.
  - Se o corretor não aceitar um lead no prazo, aquele lead vai para o próximo da fila; se ele ainda tinha leads a receber naquela vez, eles também passam adiante (ele perde a vez daquela volta), conforme parâmetro.
  - Alterações na regra de distribuição passam a valer a partir da próxima volta e ficam registradas no histórico da roleta (quem alterou e quando).
- Funcionamento:
  - Cada lead novo do produto da roleta é distribuído automaticamente ao corretor da vez, seguindo a regra de distribuição. O SDR também pode mandar um lead manualmente para a roleta.
  - O corretor da vez recebe notificação no app e por push e tem um PRAZO PARA ACEITAR o lead (parametrizável, padrão 15 minutos). Se não aceitar no prazo, o lead passa automaticamente ao próximo da fila e fica registrado como "não atendido" para aquele corretor.
  - Corretor pode ser marcado como ausente (folga, férias, pausa) e é pulado sem perder a vez.
  - Fora do horário de funcionamento, os leads ficam na fila e são distribuídos no início do próximo período (ou vão para o SDR, conforme parâmetro).
- Painel da roleta: posição atual da fila, corretor da vez, por corretor a quantidade configurada, leads recebidos na volta atual, total no dia e no período, aceitos, recusados/expirados e tempo médio de aceite.
- Histórico completo: cada lead mostra por quais corretores passou, horários e quem aceitou.
- Notificações ao SDR e ao gerente: lead expirado sem aceite, roleta sem corretores disponíveis.
3. ESTRUTURA HIERÁRQUICA PARAMETRIZÁVEL
- Criar em Configurações a "Estrutura da Equipe", onde o ADMINISTRADOR define quais níveis a imobiliária usa: GERENTE usa/não usa; SUPERVISOR usa/não usa; SDR usa/não usa; CORRETOR sempre ativo.
- Exemplos de estrutura possível: só Corretores; Gerente + Corretores; Gerente + Supervisor + Corretores; com ou sem SDR.
- O sistema se adapta à estrutura escolhida:
  - Níveis não usados somem dos cadastros, menus, filtros, relatórios e documentos.
  - As aprovações sobem para o próximo nível existente (ex.: sem supervisor, vai ao gerente; sem gerente, vai ao ADMINISTRADOR).
  - A visibilidade segue a hierarquia ativa (cada nível vê o seu e os abaixo).
  - Notificações vão para o nível superior existente.
  - Sem SDR ativo, a montagem da roleta, a distribuição de leads e as solicitações de orçamento ficam com o nível superior existente.
- Permitir mais de um gerente e mais de um supervisor, cada um com sua equipe; o vínculo é feito no cadastro (corretor → supervisor → gerente, conforme os níveis ativos).
- Comissões por nível (corretor, supervisor, gerente, imobiliária) parametrizáveis por produto; nível desativado não recebe comissão e sua parte volta para a imobiliária (parametrizável).
- Ao mudar a estrutura com equipe já cadastrada, o sistema pede para reatribuir os vínculos afetados antes de salvar.
4. SOLICITAÇÃO DE ORÇAMENTO DO CORRETOR AO SDR
- Solicitação pelo corretor:
  - No detalhe do lead/cliente ou no espelho de lotes, o corretor clica em "Solicitar orçamento ao SDR".
  - Informa: cliente/lead, loteamento e um ou mais LOTES (selecionados do espelho, só disponíveis ou reservados por ele), plano ou condição desejada (entrada, prazo, observações) e prazo de retorno desejado.
  - Escolhe o SDR (ou envia para a fila de SDRs da sua equipe).
  - O SDR recebe notificação no painel e por push.
- Fila de solicitações do SDR:
  - Tela "Solicitações de Orçamento" com cards por status: Nova, Em elaboração, Enviada, Cancelada; filtro por corretor, loteamento e data.
  - O SDR abre a solicitação e o sistema já carrega o orçamento com cliente, loteamento e lotes indicados. Quando houver mais de um lote, gerar um orçamento por lote ou um comparativo dos lotes lado a lado.
  - O SDR ajusta as condições dentro das regras do loteamento (descontos acima do limite seguem para aprovação, como para o corretor) e gera o PDF.
- Envio por WhatsApp:
  - Botão "Enviar por WhatsApp": abre a conversa com o número do cliente/lead e mensagem pronta (editável), com o link do PDF do orçamento; o SDR só clica em enviar.
  - Mensagem padrão (editável pelo ADMINISTRADOR): "Olá, {NOME_CLIENTE}! Conforme solicitado por {NOME_CORRETOR}, segue o orçamento do lote {QUADRA}/{LOTE} no {LOTEAMENTO}: {LINK_DO_ORCAMENTO}. Qualquer dúvida, fale com {NOME_CORRETOR} pelo {TELEFONE_CORRETOR}."
  - Opção de enviar também ao corretor solicitante (mesmo botão, para o número dele).
  - O orçamento fica salvo no cadastro do cliente/lead e na carteira do CORRETOR solicitante (o corretor continua sendo o responsável pelo atendimento e pode usar o orçamento para emitir a proposta).
  - Registrar no histórico: quem solicitou, quem montou, quando foi enviado e para qual número.
  - Ao enviar, o corretor recebe notificação no app e por push ("Orçamento enviado ao cliente").
- Painel: quantidade de solicitações por SDR e por corretor, tempo médio de atendimento e solicitações pendentes fora do prazo (com alerta ao SDR e ao gerente).
FINALIZAÇÃO
- Inclua todas as telas e funções novas nos perfis de acesso (ADMINISTRADOR define a estrutura da equipe e edita as mensagens de WhatsApp; GERENTE cadastra SDRs e corretores da sua equipe, envia acessos e gerencia roletas; SDR monta e gerencia roletas, define a regra de distribuição, distribui leads, monta e envia orçamentos, sem acesso a propostas, contratos e comissões; CORRETOR recebe e aceita leads da roleta e solicita orçamentos ao SDR) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (SDRs, corretores, roletas, regras de distribuição, leads, distribuições, solicitações de orçamento, orçamentos, envios de acesso e notificações de teste), mantendo apenas o usuário ADMINISTRADOR principal e os dados reais já cadastrados.
- Roleta: usuário pretende usar uma roleta por loteamento (palavras: "uma por loteamento"). Não criar roletas automaticamente; apenas informação de uso.

## Rodada: lead pelo WhatsApp com IA, aviso de orçamento aberto e timer de atendimento (pedido do usuário, verbatim)
Regra permanente: web E app de celular (o app será espelhado depois pelo especialista mobile).
1. LEAD PELO WHATSAPP – PREENCHIMENTO AUTOMÁTICO POR IA
- Na tela de cadastro de leads, adicionar o botão "Criar lead a partir do WhatsApp".
- O SDR (e também corretor, gerente e ADMINISTRADOR) pode: colar o texto da conversa copiado do WhatsApp; ou enviar o arquivo da conversa exportada do WhatsApp (.txt ou .zip); ou enviar prints da conversa (imagens).
- A IA (API da Anthropic – Claude, com a chave já configurada no sistema) lê a conversa e preenche o lead:
  - Nome, telefone/WhatsApp (formato 55 + DDD + número), e-mail (se houver).
  - Produto de interesse (associar a um dos loteamentos cadastrados ou a "Imóvel"; se citar quadra/lote, conjunto ou imóvel específico, preencher também).
  - Informações comerciais citadas: faixa de valor, entrada disponível, parcela desejada, forma de pagamento, prazo de compra, finalidade (morar/investir).
  - Origem: "WhatsApp" (ou a origem citada na conversa, ex.: anúncio do Instagram).
  - Resumo da conversa em poucas linhas, gravado nas OBSERVAÇÕES do lead.
  - Próximo passo sugerido (ex.: "agendar visita sábado de manhã"), com opção de já criar o agendamento.
- Tela de CONFERÊNCIA antes de salvar: dados extraídos à esquerda e conversa à direita, com os campos em que a IA não teve certeza destacados em amarelo. Nada é salvo sem confirmação do usuário.
- Antes de salvar, o sistema verifica duplicidade pelo telefone e pelo e-mail; se o lead já existir, oferece atualizar o lead existente (acrescentando o novo resumo às observações) em vez de criar outro.
- Após salvar, o lead segue o fluxo normal: atribuição manual ou entrada na roleta do produto.
- A conversa original fica anexada ao lead (visível só para quem tem acesso ao lead).
- Registrar no histórico: quem criou, data/hora e "criado por IA a partir do WhatsApp".
- A função pode ser ligada/desligada pelo ADMINISTRADOR em Configurações.
2. AVISO DE ORÇAMENTO ABERTO
- Todo orçamento enviado ao cliente (por WhatsApp, e-mail ou cópia de link, pelo corretor ou pelo SDR) passa a ter um LINK RASTREÁVEL ÚNICO por envio.
- Quando o cliente abrir o link:
  - O CORRETOR responsável recebe notificação no painel e por push: "{NOME_CLIENTE} abriu o orçamento do lote {QUADRA}/{LOTE} – {LOTEAMENTO} agora", com botões "Ligar" e "WhatsApp".
  - Se o orçamento foi enviado pelo SDR, o SDR também é notificado.
  - Registrar data e hora da primeira abertura, quantidade de aberturas e data/hora da última.
- Só notificar por push na PRIMEIRA abertura e em reaberturas após um intervalo (parametrizável, padrão 24 horas), para não incomodar o corretor a cada clique; todas as aberturas ficam no histórico.
- IMPORTANTE – evitar falso aviso: o WhatsApp, o e-mail e outros aplicativos acessam o link automaticamente para gerar a prévia (miniatura). Esses acessos NÃO podem contar como abertura. Ignorar robôs de prévia (ex.: WhatsApp, facebookexternalhit, Telegram, Slack, Google e outros crawlers) e só registrar a abertura quando a página do orçamento for realmente carregada no navegador do cliente (confirmação via script da página).
- O acesso de quem enviou (corretor/SDR) não conta como abertura quando a pessoa está logada no sistema.
- Status do orçamento: Enviado, Aberto (com quantidade de aberturas), Sem abertura.
- Alerta de orçamento NÃO aberto: se o cliente não abrir em X horas (parametrizável, padrão 24 horas), avisar o corretor para fazer contato.
- Exibir o status de abertura nos cards do lead/cliente, na lista de orçamentos e no painel (taxa de abertura por corretor e por SDR).
- O link do orçamento expira junto com a validade do orçamento; após expirar, a página mostra "Orçamento vencido – fale com seu corretor" com o contato do corretor.
3. TIMER DE ATENDIMENTO NO CARD DO LEAD
- Todo lead atribuído a um corretor (manualmente ou pela roleta) exibe no seu card um TIMER DECRESCENTE (contagem regressiva), mostrando o tempo restante para o corretor atender (ex.: "02:45:10").
- O tempo do timer é PARAMETRIZÁVEL pelo ADMINISTRADOR em Configurações: valor padrão geral e, opcionalmente, um tempo diferente por produto (loteamento/imóveis) ou por roleta. Padrão inicial: 2 horas.
- Este timer é independente do prazo de aceite da roleta: na roleta, o corretor primeiro aceita o lead (prazo de aceite) e, ao aceitar, começa o timer de atendimento.
- Contagem:
  - O timer começa no momento da atribuição do lead ao corretor (ou do aceite, quando vier da roleta).
  - O timer PARA (lead atendido) quando o corretor registra o primeiro atendimento: observação, ligação ou WhatsApp registrado pelos botões do card, ou agendamento.
  - Opção parametrizável: contar só dentro do horário de funcionamento da roleta/imobiliária (pausa fora do horário) ou contar corrido.
- Cores do card conforme o tempo restante: verde (mais de 50%), amarelo (entre 50% e 20%), vermelho piscando (menos de 20%).
- Avisos ao corretor no painel e por push quando faltar 20% do tempo (parametrizável).
- FIM DO TIMER:
  - Se o timer zerar sem atendimento, o lead passa automaticamente para o status VENCIDO.
  - O card do lead vencido fica em vermelho com a etiqueta "Vencido" e continua visível para o corretor, que ainda pode atendê-lo até ser reatribuído.
  - O SDR e o gerente da equipe recebem notificação no painel e por push: "Lead {NOME} vencido com {CORRETOR}".
  - Registrar no histórico do lead e nos indicadores do corretor (leads vencidos).
- REATRIBUIÇÃO PELO SDR:
  - Na tela "Consulta de Leads", o SDR (e também GERENTE e ADMINISTRADOR) pode, A QUALQUER MOMENTO, filtrar os leads por corretor e por status (inclusive Vencido e com timer em andamento) e SELECIONAR um ou vários leads (caixa de seleção em cada card + "selecionar todos") para ATRIBUIR A OUTRO CORRETOR.
  - Ao reatribuir, aplicar a mesma crítica de produto (corretor Focado que não atende o produto exige confirmação).
  - Ao reatribuir, o TIMER REINICIA do zero com o tempo completo para o novo corretor, e o status volta para "Atribuído".
  - O novo corretor recebe notificação no app e por push; o corretor anterior recebe aviso de que o lead foi transferido e deixa de vê-lo.
  - Opcional: ao reatribuir, enviar o lead de volta para a roleta do produto, em vez de escolher um corretor (o timer reinicia com o próximo da vez).
  - Registrar no histórico: de qual corretor saiu, para qual foi, quem reatribuiu, data/hora e motivo (opcional).
- Painel: por corretor, leads com timer em andamento, atendidos no prazo, vencidos, tempo médio até o primeiro atendimento e quantidade de leads reatribuídos.
FINALIZAÇÃO
- Inclua todas as funções novas nos perfis de acesso (SDR, CORRETOR, GERENTE e ADMINISTRADOR podem criar lead pelo WhatsApp; ADMINISTRADOR liga/desliga a função de IA e define os tempos e regras do timer e dos avisos; SDR, GERENTE e ADMINISTRADOR selecionam e reatribuem leads; CORRETOR vê o timer dos seus leads e recebe os avisos de timer e de abertura dos seus orçamentos; SDR recebe os avisos de abertura dos orçamentos que enviou; GERENTE vê os indicadores da equipe) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (leads, conversas anexadas, orçamentos, links rastreáveis, registros de abertura, timers, reatribuições, históricos e notificações de teste), mantendo apenas o usuário ADMINISTRADOR principal e os dados reais já cadastrados.

## Rodada: correções reportadas (usuário, iPhone, app Expo Go, preview e publicado)
- "o link ativar avisos no celular não está funcionando" — no app Expo Go no iPhone, tocar em "Ativar avisos" não faz nada (preview e publicado).
- "na tela solicitações orçamento na tela do app está cortada, quebrar em duas linhas o titulo"
- "no checklist faltou comprovante estado civil" — regra do usuário: "casado, união estável e divorciado, nascimento para unique, vale do sol e reserva do vale; casado, união estável e divorciado para botanico". Ou seja: comprovante de estado civil no checklist da pessoa — casado/união estável (certidão de casamento/declaração) e divorciado (certidão com averbação) em todos os loteamentos; solteiro → certidão de nascimento exigida apenas para Unique, Vale do Sol e Reserva do Vale (no Botânico, solteiro não exige).
- "crie alguns leads para testarmos" — criar alguns leads de exemplo (dados fictícios, claramente de teste) no preview, para o usuário testar; NÃO apagar estes na limpeza.

## Rodada: CORREÇÃO DO MOTOR DE CÁLCULO – TODOS OS LOTEAMENTOS + TAXAS NAS CONFIGURAÇÕES (pedido do usuário, verbatim; substitui a versão anterior "só Unique", que o usuário pausou)
Regra permanente: web E app de celular. Esta especificação PREVALECE sobre regras de cálculo anteriores deste documento quando houver conflito.

Antes de alterar, mostre a fórmula implementada hoje para cada loteamento (Botânico, Reserva do Vale, Vale do Sol e Unique). Depois aplique as regras abaixo no ORÇAMENTO e no PREENCHIMENTO DA PROPOSTA.
Cada loteamento tem a SUA regra. Não misturar as regras entre loteamentos.
Todas as taxas, prazos e percentuais devem ser LIDOS DA TELA DE CONFIGURAÇÕES de cada loteamento (parte F), nunca fixos no código.
A. REGRAS GERAIS (todos os loteamentos)
1) Parcelas pela Tabela Price: PARCELA = SALDO × i ÷ (1 − (1 + i)^−n). Quando a taxa for 0%, PARCELA = SALDO ÷ n (não usar a fórmula Price, que divide por zero).
2) DESCONTO pode ser informado em % ou em valor (R$), à escolha do corretor.
3) A entrada pode ser maior que a padrão (em % ou R$), nunca menor que o mínimo do loteamento.
4) Arredondar cada valor monetário a 2 casas decimais na etapa em que é calculado.
5) Mostrar a memória de cálculo linha a linha, na mesma sequência das regras de cada loteamento.
6) Índices de correção (INCC/IPCA) são aplicados às parcelas conforme a periodicidade de cada loteamento; NÃO entram no cálculo da parcela contratada nem na capitalização.
B. RESIDENCIAL BOTÂNICO (GRUPOCAP)
B1. Plano direto (60, 190 ou 228 meses, ou outro prazo até o máximo)
- VALOR APURADO = VALOR DO LOTE − DESCONTO (% sobre o valor do lote ou R$)
- ENTRADA = VALOR APURADO × % entrada escolhido
- VALOR A FINANCIAR = VALOR APURADO − ENTRADA
- PARCELA = Price(VALOR A FINANCIAR; taxa mensal 0,6% a.m.; prazo)
B2. Plano com anuais (até 216 mensais + 18 anuais)
- VALOR APURADO = VALOR DO LOTE − DESCONTO
- ENTRADA = VALOR APURADO × % entrada escolhido
- VALOR DAS ANUAIS = VALOR APURADO × % anual (20%) — no Botânico, o % anual incide sobre o VALOR APURADO
- VALOR A FINANCIAR (MENSAIS) = VALOR APURADO − VALOR DAS ANUAIS − ENTRADA
- PARCELA MENSAL = Price(VALOR A FINANCIAR; 0,6% a.m.; nº de mensais)
- PARCELA ANUAL = Price(VALOR DAS ANUAIS; 7,20% a.a.; nº de anuais)
B3. Divisão da entrada: intermediação imobiliária = 4,5% do valor apurado; GRUPOCAP = entrada − intermediação.
B4. Casos de teste – Botânico
- Plano direto: lote R$ 149.963,48; desconto R$ 35.000,00; entrada 8% → valor apurado R$ 114.963,48; entrada R$ 9.197,08; a financiar R$ 105.766,40; 228 × R$ 852,56.
- Plano com anuais: mesmo lote → entrada R$ 9.197,08; anuais R$ 22.992,70; a financiar R$ 82.773,70; 216 × R$ 684,73 + 18 × R$ 2.318,87.
- Validação com a tabela da GRUPOCAP (valor apurado R$ 183.702,73):
  - Entrada 6%: 60 × R$ 3.435,60; 190 × R$ 1.525,69; 228 × R$ 1.391,95; 216 × R$ 1.124,53 + 18 × R$ 3.705,37.
  - Entrada 8%: 60 × R$ 3.362,50; 190 × R$ 1.493,23; 228 × R$ 1.362,33; 216 × R$ 1.094,14 + 18 × R$ 3.705,37.
C. RESERVA DO VALE (Mirante do Vale, Vista do Vale e Brisas do Vale)
A ENTRADA é a intermediação, dividida 50% IDEAL / 50% LUH IMÓVEIS.
C1. Plano sem juros (12x): VALOR APURADO = VALOR DO LOTE − DESCONTO; ENTRADA = VALOR APURADO × % entrada escolhido; VALOR A FINANCIAR = VALOR APURADO − ENTRADA; PARCELA = VALOR A FINANCIAR ÷ 12
C2. Plano direto (24, 36, 48, 60, 84, 120, 180 ou 240 meses): VALOR APURADO = VALOR DO LOTE − DESCONTO; ENTRADA = VALOR APURADO × % entrada escolhido; VALOR A FINANCIAR = VALOR APURADO − ENTRADA; PARCELA = Price(VALOR A FINANCIAR; 0,5% a.m.; prazo)
C3. Plano com anuais (até 220 mensais + 20 anuais)
- VALOR APURADO = VALOR DO LOTE − DESCONTO
- ENTRADA = VALOR APURADO × % entrada escolhido
- SALDO APÓS A ENTRADA = VALOR APURADO − ENTRADA
- VALOR DAS ANUAIS = SALDO APÓS A ENTRADA × % anual (28%) — ATENÇÃO: no Reserva do Vale, o % anual incide sobre o SALDO APÓS A ENTRADA, e NÃO sobre o valor apurado (diferente do Botânico)
- VALOR A FINANCIAR (MENSAIS) = SALDO APÓS A ENTRADA − VALOR DAS ANUAIS
- PARCELA MENSAL = Price(VALOR A FINANCIAR; 0,5% a.m.; nº de mensais)
- PARCELA ANUAL = Price(VALOR DAS ANUAIS; 6,16778% a.a.; nº de anuais)
C4. Casos de teste – Reserva do Vale
- Plano direto: lote R$ 294.370,89; sem desconto; entrada 10% → entrada R$ 29.437,09; a financiar R$ 264.933,80; 240 × R$ 1.898,07.
- Plano com anuais: mesmo lote → saldo após a entrada R$ 264.933,80; anuais R$ 74.181,46; a financiar R$ 190.752,34; 220 × R$ 1.431,61 + 20 × R$ 6.555,85.
- Validação com a tabela da loteadora (Vista do Vale, saldo após a entrada R$ 161.100,00): 12 × R$ 13.425,00; 24 × R$ 7.140,05; 240 × R$ 1.154,17; 220 × R$ 870,53 + 20 × R$ 3.986,46.
D. VALE DO SOL
- VALOR APURADO = VALOR DO LOTE − DESCONTO; ENTRADA = VALOR APURADO × % entrada escolhido; VALOR A FINANCIAR = VALOR APURADO − ENTRADA; PARCELA = Price(VALOR A FINANCIAR; taxa; prazo). Com taxa 0%: PARCELA = VALOR A FINANCIAR ÷ PRAZO.
D1. Caso de teste – Vale do Sol: Lote R$ 215.160,00; sem desconto; entrada 5% → entrada R$ 10.758,00; a financiar R$ 204.402,00; 300 × R$ 681,34.
E. UNIQUE CLUB RESIDENCE ONE (URBA)
E1. Sequência do cálculo
1) VALOR DO LOTE SEM DESCONTO = valor da tabela vigente da Urba.
2) ENTRADA DA URBA = VALOR DO LOTE SEM DESCONTO × % ENTRADA URBA (padrão 3%). Calculada SEMPRE sobre o valor sem desconto; o desconto não altera a entrada da Urba. O corretor pode informar % ou valor maior.
3) DESCONTO = % (sobre o valor do lote sem desconto) ou R$, limitado pela faixa de desconto (E2).
4) VALOR COM DESCONTO = VALOR DO LOTE SEM DESCONTO − DESCONTO.
5) COMISSÃO DA IMOBILIÁRIA = VALOR COM DESCONTO × % COMISSÃO (5%). Calculada DEPOIS do desconto.
6) ATO DO CLIENTE = ENTRADA DA URBA + COMISSÃO DA IMOBILIÁRIA.
7) ENTRADA PARCELADA (opcional) = VALOR DO LOTE SEM DESCONTO × % ACRÉSCIMO DA ENTRADA PARCELADA (0,5%) ÷ nº de parcelas escolhido. É um acréscimo; não altera a comissão nem a entrada da Urba.
8) PLANO FÁCIL (opcional) = 24 × R$ 1.299,00 (parâmetros).
9) SALDO A FINANCIAR = VALOR DO LOTE SEM DESCONTO − DESCONTO − ENTRADA DA URBA − COMISSÃO DA IMOBILIÁRIA − total da ENTRADA PARCELADA − total do PLANO FÁCIL − total das INTERMEDIÁRIAS.
10) CAPITALIZAÇÃO: quando houver entrada parcelada e/ou Plano Fácil, o saldo é capitalizado MENSALMENTE, com juros compostos, à TAXA MENSAL DO PLANO escolhido, durante todo o período da entrada (nº de parcelas da entrada parcelada + nº de parcelas do Plano Fácil): SALDO CAPITALIZADO = SALDO A FINANCIAR × (1 + taxa mensal)^(meses do período da entrada). Ex.: Plano Fácil com entrada em 3x → 27 meses a 0,65% a.m. → fator 1,0065^27 = 1,191165.
11) PARCELA DO FINANCIAMENTO = Price(SALDO CAPITALIZADO; taxa mensal do plano; nº de parcelas do financiamento). Sem entrada parcelada nem Plano Fácil, usar o SALDO A FINANCIAR sem capitalização.
12) Ordem das parcelas para o cliente: ato → parcelas da entrada → Plano Fácil → financiamento (com intermediárias, se houver).
13) Correção: IPCA MENSAL sobre as parcelas (projeção com IPCA estimado, apenas informativa). O IPCA NÃO entra na capitalização.
E2. Faixas de desconto
- O desconto só é concedido quando a ENTRADA DA URBA é paga À VISTA (no ato) e nunca pode ser maior que o percentual da entrada da Urba paga à vista.
- Faixas iniciais (parametrizáveis): entrada da Urba 3% → desconto até 3%; 4% → até 4%; 5% → até 5%; 10% → até 10%.
- Sem entrada da Urba à vista, não há desconto.
E3. Taxa de juros conforme o plano/prazo do financiamento: Até 36 meses: 0,00% a.m.; 37 a 48 meses: 0,50% a.m.; 49 a 180 meses: 0,60% a.m.; Plano Fácil: 0,65% a.m. (financiamento em 156 meses após as 24 parcelas do Plano Fácil). A mesma taxa do plano é usada na capitalização (E1, item 10) e na Price (E1, item 11). Prazo máximo do financiamento: 180 meses.
E4. Intermediárias: Periodicidade anual ou semestral; taxa 0,50% a.m.; total máximo 30% do valor de venda; cada uma até 6× a parcela mensal; até 6 intermediárias (financiamento ≥ 72 meses) ou 4 (< 72 meses); todas dentro do período das mensais.
E5. Validações: Entrada mínima: 8% (entrada da Urba + comissão). Ato mínimo da Urba: 1% do valor sem desconto. Idade do cliente no fim do financiamento: no máximo 80 anos. Mensagens de erro claras, bloqueando o orçamento/proposta fora da política (aceitar 0,65% como taxa válida do Plano Fácil).
E6. Casos de teste – Unique
- Caso 1 – lote R$ 199.990,00; sem desconto; Plano Fácil; entrada à vista: entrada Urba R$ 5.999,70; comissão R$ 9.999,50; ato R$ 15.999,20; Plano Fácil 24 × R$ 1.299,00; saldo R$ 152.814,80; capitalização 24 meses (fator 1,168236) R$ 25.709,00; saldo capitalizado R$ 178.523,80; parcela 156 × R$ 1.824,41.
- Caso 2 – lote R$ 199.990,00; sem desconto; entrada parcelada 3x + Plano Fácil: ato R$ 15.999,20; entrada 3 × R$ 333,32; Plano Fácil 24 × R$ 1.299,00; saldo R$ 151.814,84; capitalização 27 meses (fator 1,191165) R$ 29.021,73; saldo capitalizado R$ 180.836,57; parcela 156 × R$ 1.848,05.
- Caso 3 – lote R$ 199.990,00; desconto 3%; entrada parcelada 3x + Plano Fácil: entrada Urba R$ 5.999,70; desconto R$ 5.999,70; valor com desconto R$ 193.990,30; comissão R$ 9.699,52; ato R$ 15.699,22; entrada 3 × R$ 333,32; Plano Fácil 24 × R$ 1.299,00; saldo R$ 146.115,12; capitalização 27 meses R$ 27.932,14; saldo capitalizado R$ 174.047,26; parcela 156 × R$ 1.778,67.
- Caso 4 – lote R$ 299.990,00; sem desconto; plano direto 180x; entrada à vista: entrada Urba R$ 8.999,70; comissão R$ 14.999,50; ato R$ 23.999,20; saldo R$ 275.990,80; parcela 180 × R$ 2.511,65 (igual à tabela da Urba).
- Caso 5 – lote R$ 299.990,00; desconto 3%; plano direto 180x; entrada à vista: entrada Urba R$ 8.999,70; desconto R$ 8.999,70; valor com desconto R$ 290.990,30; comissão R$ 14.549,52; ato R$ 23.549,22; saldo R$ 267.441,08; parcela 180 × R$ 2.433,84.
- Caso 6 – lote R$ 210.390,00; entrada da Urba 10% à vista; desconto 10%; entrada parcelada 2x + Plano Fácil: entrada Urba R$ 21.039,00; desconto R$ 21.039,00; valor com desconto R$ 189.351,00; comissão R$ 9.467,55; ato R$ 30.506,55; entrada 2 × R$ 525,98; Plano Fácil 24 × R$ 1.299,00; saldo R$ 126.616,49; capitalização 26 meses; parcela 156 × R$ 1.531,35.
F. TELA DE CONFIGURAÇÕES – CADASTRAR TODAS AS TAXAS E PERCENTUAIS POR LOTEAMENTO
Cadastrar JÁ PREENCHIDOS na base de configurações os parâmetros abaixo, editáveis pelo ADMINISTRADOR, para que o motor de cálculo de cada loteamento leia daqui.
F1. RESIDENCIAL BOTÂNICO (GRUPOCAP): Taxa de juros mensal 0,6% a.m.; Taxa de juros anual 7,20% a.a.; % anual 20%; base do % anual: VALOR APURADO; % de entrada padrão 8% (atalhos 6% e 8%); entrada mínima 6%; Plano direto: prazos 60, 190 e 228 meses; máximo 228 meses; Plano com anuais: até 216 mensais + 18 anuais; Intermediação imobiliária: 4,5% do valor apurado (corretor 2,5%; imobiliária 1,5%; gerente 0,5%); GRUPOCAP = entrada − intermediação; Índice de correção: INCC, anual; Dias de vencimento: 05, 10, 18 e 24
F2. RESERVA DO VALE – Mirante do Vale, Vista do Vale e Brisas do Vale (cadastrar em cada subdivisão): Taxa de juros mensal 0,5% a.m.; Taxa de juros anual 6,16778% a.a.; % anual 28%; base do % anual: SALDO APÓS A ENTRADA; % de entrada padrão 10%; entrada mínima 10%; Plano sem juros: 12 parcelas; Plano direto: prazos 24, 36, 48, 60, 84, 120, 180 e 240 meses; máximo 240 meses; Plano com anuais: até 220 mensais + 20 anuais; Intermediação: igual à entrada, dividida 50% IDEAL / 50% LUH IMÓVEIS; Índice de correção: IPCA, anual; Dias de vencimento: livre; Vista do Vale: desconto de pré-venda de 10% (campanha parametrizável)
F3. VALE DO SOL: Taxa de juros mensal 0,0% a.m.; % de entrada padrão 5%; entrada mínima 5%; Plano direto: máximo 300 meses; Índice de correção, divisão da entrada e dias de vencimento: campos criados e em branco, para preencher depois
F4. UNIQUE CLUB RESIDENCE ONE (URBA): % entrada da Urba (padrão) 3% (sobre o valor sem desconto); % comissão da imobiliária 5% (sobre o valor com desconto); Entrada mínima 8%; Ato mínimo da Urba 1% do valor sem desconto; Faixas de desconto: Urba 3% → 3%; 4% → 4%; 5% → 5%; 10% → 10%; % acréscimo da entrada parcelada 0,5% do valor sem desconto; Taxas por prazo: até 36 meses 0,00% a.m.; 37 a 48 meses 0,50% a.m.; 49 a 180 meses 0,60% a.m.; Plano Fácil: 24 parcelas de R$ 1.299,00; taxa 0,65% a.m.; financiamento em 156 meses; Capitalização: mensal, juros compostos, à taxa do plano escolhido; Prazo máximo do financiamento 180 meses; Intermediárias: anual ou semestral; taxa 0,50% a.m.; máximo 30% do valor; até 6× a parcela mensal; até 6 (prazo ≥ 72) ou 4 (prazo < 72); Idade máxima no fim do financiamento 80 anos; Índice de correção: IPCA, mensal; IPCA estimado para projeção 0,3634623% a.m.; Dias de vencimento: 06, 09, 15 e 25
F5. Campos da tela (por loteamento/subdivisão): Taxa de juros mensal; taxas por faixa de prazo; taxa de juros anual; % anual e base do % anual (VALOR APURADO ou SALDO APÓS A ENTRADA); % de entrada padrão e mínimo; % entrada da loteadora (Urba); % comissão da imobiliária e base (valor com ou sem desconto); faixas de desconto; ato mínimo; % acréscimo da entrada parcelada; Plano Fácil (nº de parcelas, valor, taxa, prazo do financiamento); tipo de capitalização; prazos permitidos e prazo máximo; quantidade máxima de mensais e anuais; plano sem juros; regras das intermediárias; idade máxima do cliente; divisão da entrada/intermediação; índice, periodicidade e estimativa de correção; dias de vencimento.
- Toda alteração de parâmetro fica registrada no histórico (valor anterior, valor novo, quem alterou e quando).
- Alterações valem para novos orçamentos; orçamentos e propostas já emitidos mantêm os parâmetros da época.
G. VALIDAÇÃO OBRIGATÓRIA
- Rodar TODOS os casos de teste (B4, C4, D1 e E6) e mostrar uma tabela com valor esperado × valor calculado, por loteamento. Todos devem bater ao centavo antes de concluir.
FINALIZAÇÃO
- Inclua as alterações e todos os parâmetros nos perfis de acesso (ADMINISTRADOR edita as taxas e percentuais de cada loteamento; demais perfis apenas usam no orçamento e na proposta) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (orçamentos, simulações e propostas de teste), mantendo apenas o usuário ADMINISTRADOR principal e os dados reais já cadastrados. Manter os 8 leads "TESTE –" de demonstração.

## Rodada: tabelas do Vale do Sol
- Pedido do usuário: "Tabela do Vale do Sol: Importe a tabela do Vale do Sol para orçar os lotes com as regras novas; servem também como disponibilidade"
- Arquivos (outubro/2026):
  - OUTUBRO VALE DO SOL - ETAPA 1.pdf: https://customer-assets-7cd3h4nn.emergentagent.net/job_luh-imoveis--9k4ochv6/artifacts/71cd5fb480a48991_OUTUBRO%20VALE%20DO%20SOL%20-%20ETAPA%201.pdf
  - OUTUBRO VALE DO SOL - ETAPA 1 COM ANUAL.pdf: https://customer-assets-7cd3h4nn.emergentagent.net/job_luh-imoveis--9k4ochv6/artifacts/ba830d788d7001f3_OUTUBRO%20VALE%20DO%20SOL%20-%20ETAPA%201%20COM%20ANUAL.pdf
  - ETAPA 2 - QD 05, 06, 08, 09, 16 E 17 (JUROS 6%A.A + IPCA a cada 12 MESES) - PRAZO DE ENTREGA 24 MESES - OUTUBRO 2026.pdf: https://customer-assets-7cd3h4nn.emergentagent.net/job_luh-imoveis--9k4ochv6/artifacts/726ec2c71b93388c_ETAPA%202%20-%20QD%2005%2C%2006%2C%2008%2C%2009%2C%2016%20E%2017%20%20%20%28JUROS%206%25A.A%20%2B%20IPCA%20a%20cada%2012%20MESES%29%20-%20PRAZO%20DE%20ENTREGA%2024%20MESES%20-%202%20ANOS%20OUTUBRO%202026.pdf
  - ETAPA 2 ... OUTUBRO.pdf: https://customer-assets-7cd3h4nn.emergentagent.net/job_luh-imoveis--9k4ochv6/artifacts/5ddde04029957e69_ETAPA%202%20-%20QD%2005%2C%2006%2C%2008%2C%2009%2C%2016%20E%2017%20%20%20%28JUROS%206%25A.A%20%2B%20IPCA%20a%20cada%2012%20MESES%29%20-%20PRAZO%20DE%20ENTREGA%2024%20MESES%20-%202%20ANOS%20OUTUBRO.pdf
- Observação do E1: os nomes indicam Etapa 1 (com e sem anual) e Etapa 2 (quadras 05, 06, 08, 09, 16 e 17; juros 6% a.a. + IPCA a cada 12 meses; entrega em 24 meses), possivelmente com regras diferentes das já configuradas (0% a.m., 5%, 300x). Se a tabela mostrar regras diferentes, cadastrar as etapas como subdivisões com regras próprias lidas das tabelas (parametrizáveis), sem alterar os outros loteamentos, e reportar ao usuário o que foi deduzido. Comparar planos impressos × motor e reportar divergências.

## Rodada: escala de plantões, ordem alfabética e nova tabela Botânico (pedido do usuário, verbatim)
Regra permanente: web E app de celular.
- Nova tabela do Botânico enviada pelo usuário ("arquivo com os valores do botanico e com desconto de tabela"): https://customer-assets-7cd3h4nn.emergentagent.net/job_luh-imoveis--9k4ochv6/artifacts/849d6adecab81c6d_2026.11%20-%20Tabela%20Bot%C3%A2nico%208%25%20-%20BlackFriday.pdf — importar como nova versão (pré-visualização, comparar com o motor, reportar divergências e como o desconto de tabela aparece; não aplicar desconto duas vezes com a campanha Black Friday).
- Pendente de confirmação do usuário: lotes do Vale do Sol destacados em vermelho/laranja nos PDFs (E2 QD05 L3 e L4, QD08 L3; E1 QD18 L01 e L38) — continuam disponíveis até o usuário confirmar.

ESCALA DE PLANTÕES DOS CORRETORES
1. LOCAIS DE PLANTÃO (cadastro)
- Os locais de plantão são os EMPREENDIMENTOS cadastrados no sistema: loteamentos (Botânico, Unique, Reserva do Vale, Vale do Sol) e condomínios/edifícios (ex.: GARDEN – condomínio de apartamentos de alto padrão), além de locais avulsos (stand, escritório), se necessário.
- Cadastrar o GARDEN como empreendimento do tipo "Condomínio de apartamentos – alto padrão", para que ele apareça como local de plantão, como produto na roleta, nos leads e no produto dos corretores (Todos/Focado).
- Para cada local: dias da semana em que há plantão, PERÍODOS do dia (um ou dois períodos, ex.: Manhã 08h–13h e Tarde 13h–18h, com horários editáveis) e quantidade de corretores por período (vagas). Lista editável pelo ADMINISTRADOR/GERENTE.
2. MONTAGEM DA ESCALA (GERENTE e ADMINISTRADOR)
- Escolher o PERÍODO a montar (data inicial e final, ex.: semana, quinzena ou mês).
- Escolher UM ou MAIS locais de plantão.
- Escolher os corretores participantes: TODOS ou corretores específicos (por local; o sistema mostra o produto de cada corretor, Todos ou Focado, e critica corretor Focado em local que ele não atende, permitindo confirmar a exceção).
- MODO DE DISTRIBUIÇÃO: IGUALITÁRIO: o sistema distribui os plantões de forma equilibrada entre os participantes. PERSONALIZADO: permite dar MAIS (ou menos) plantões a um corretor específico, informando a quantidade ou o peso dele no período.
- REGRAS DE PARTICIPAÇÃO POR CORRETOR (opcionais, várias regras por corretor):
  - Plantão FIXO: dia da semana + local + período (ex.: Dionélia, toda terça no Botânico).
  - Plantão ADICIONAL LIVRE: quantidade de plantões extras em qualquer outro dia/local (ex.: + 1 plantão por semana em qualquer outro dia).
  - Plantão RECORRENTE: dia da semana + local + frequência (semanal, a cada 15 dias, mensal) (ex.: Garden na sexta, a cada 15 dias).
  - Restrição de PERÍODO: só manhã, só tarde ou ambos (quando o local tiver dois períodos).
  - INDISPONIBILIDADE: dias/períodos em que o corretor não pode (folga, férias, compromisso).
  - Limite máximo de plantões no período e por semana.
- Botão "Gerar escala": o sistema monta a escala automaticamente respeitando primeiro os plantões fixos e recorrentes, depois as restrições e indisponibilidades, e por fim distribui as vagas restantes conforme o modo (igualitário ou personalizado). Vagas que não puderam ser preenchidas ficam destacadas.
- Após gerar, o GERENTE pode ajustar manualmente (arrastar o corretor para outro dia/período ou trocar nomes) antes de PUBLICAR.
- Ao publicar, cada corretor recebe notificação no app e por push: "Sua escala de {período} foi publicada".
- Salvar modelos de regras para reutilizar nos próximos períodos.
3. VISUALIZAÇÃO
- MINHA ESCALA (corretor): mostra os seus plantões em caixinhas (cards por dia, com local, período e horário) ou em lista, à escolha do usuário; destaque para o próximo plantão.
- ESCALA GERAL: grade por dia × local × período com os nomes dos corretores, filtro por local, corretor e período; visualização semanal e mensal. Todos os corretores podem ver a escala geral (para saber com quem trocar); só o GERENTE e o ADMINISTRADOR editam.
- Exportar/compartilhar a escala geral em PDF e imagem (para enviar no grupo).
4. TROCA E CESSÃO DE PLANTÕES
- O corretor pode, em um plantão seu: TROCAR com um colega (escolhe o colega e o plantão dele que deseja receber em troca; o colega recebe notificação e aceita ou recusa); CEDER a um colega (o colega recebe notificação e aceita ou recusa); ou oferecer o plantão a todos os elegíveis (o primeiro que aceitar fica com ele).
- O sistema só permite troca/cessão com corretores elegíveis para aquele local e período (produto e restrições).
- Toda troca ou cessão concluída é NOTIFICADA à CADEIA ACIMA (supervisor e gerente, conforme a estrutura da equipe ativa), no painel e por push, informando quem trocou/cedeu, com quem, local, data e período.
- Parâmetro: trocas/cessões apenas notificam a cadeia acima (padrão) ou exigem aprovação do gerente antes de valer.
- Histórico de trocas e cessões por corretor.
5. LEMBRETE E AUSÊNCIA
- No DIA ANTERIOR ao plantão, o corretor recebe notificação no app e por push (horário parametrizável, padrão 18h): "Amanhã você está de plantão no {local}, período {período} ({horário})".
- Botão "Não poderei comparecer" em cada plantão: o corretor informa o motivo; a CADEIA ACIMA é notificada no painel e por push; o plantão fica como VAGO (destacado em vermelho na escala geral).
- Ao ficar vago, o sistema pode oferecer a vaga aos colegas elegíveis (parametrizável) e o gerente pode designar um substituto.
- Registrar a ausência no histórico do corretor (com aviso antecipado ou não, conforme o horário em que avisou).
6. SOLICITAÇÃO DE ALTERAÇÃO NA ESCALA PELO CORRETOR
- Botão "Solicitar alteração" na Minha Escala e em cada plantão, disponível antes e depois da publicação da escala.
- Tipos de solicitação: Mudar o dia e/ou o período de um plantão (indicando a preferência); Mudar o local de um plantão; Folga/indisponibilidade em uma data ou período; Plantão extra (pedir mais plantões em um dia, local ou período); Alterar uma regra fixa ou recorrente para os próximos períodos; Outro (texto livre).
- O corretor informa o motivo/observação; a solicitação vai para a CADEIA ACIMA (supervisor e/ou gerente, conforme a estrutura ativa), com notificação no painel e por push.
- O GERENTE (ou ADMINISTRADOR) analisa e decide: ATENDIDA (o sistema aplica a alteração na escala, mostrando antes quem é afetado) ou NÃO ATENDIDA (com justificativa obrigatória). Também pode atender parcialmente, ajustando a sugestão.
- O corretor recebe notificação no app e por push com a decisão e a justificativa; os colegas afetados por uma alteração atendida também são notificados.
- Status da solicitação: Pendente, Atendida, Atendida parcialmente, Não atendida, Cancelada (o corretor pode cancelar enquanto estiver pendente).
- Tela "Solicitações de escala" para o gerente, com filtro por status, corretor, local e período; solicitações pendentes aparecem destacadas no painel do gerente.
- Histórico das solicitações por corretor.
7. ALTERAÇÕES PELO GERENTE
- O GERENTE (e o ADMINISTRADOR) pode alterar a escala a qualquer momento, conforme a necessidade: incluir, remover, mover ou substituir corretores.
- Os corretores afetados por qualquer alteração recebem notificação no app e por push.
- Toda alteração fica registrada (quem alterou, o que mudou e quando).
8. PAINEL
- Por corretor e por período: plantões escalados, realizados, trocados, cedidos, ausências, solicitações de alteração (atendidas e não atendidas) e vagas não preenchidas.
9. CONSULTA DE LOTEAMENTOS – ORDEM ALFABÉTICA
- Na tela de consulta de loteamentos/empreendimentos, exibir a lista em ordem alfabética pelo nome (A → Z), ignorando maiúsculas/minúsculas e acentos.
- Subdivisões (ex.: Mirante do Vale, Brisas do Vale e Vista do Vale, dentro do Reserva do Vale) também em ordem alfabética dentro do empreendimento.
- Aplicar a mesma ordem alfabética em todas as listas de seleção de loteamento/empreendimento do sistema (orçamento, proposta, leads, roleta, escala, filtros e relatórios).
- A ordenação dos lotes dentro de cada loteamento continua como está (quadra/conjunto e lote em ordem numérica).
FINALIZAÇÃO
- Inclua todas as telas e funções novas nos perfis de acesso (ADMINISTRADOR e GERENTE cadastram locais, montam, publicam e alteram escalas e decidem as solicitações de alteração; SUPERVISOR vê a escala e recebe as notificações e solicitações do seu grupo; CORRETOR vê a sua escala e a geral, troca, cede, avisa ausência e solicita alterações) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (locais, escalas, regras, trocas, cessões, ausências, solicitações de alteração e notificações de teste), mantendo apenas o usuário ADMINISTRADOR principal e os dados reais já cadastrados.
- Decisões do usuário: tabela Botânico repetida (rascunho v2) → "Descartar". Campanha Black Friday R$ 35.000 válida até 30/11/2026.

## Correção (bug) – troca de produto no orçamento não carrega os dados (pedido do usuário, verbatim)
Problema: na tela de orçamento, ao mudar o produto (loteamento/empreendimento/subdivisão), a tela não carrega os dados do novo produto e continua com as informações do anterior.
Corrigir para que, ao trocar o produto, o sistema:
- LIMPE todos os campos dependentes do produto anterior: lote selecionado, valor do lote, desconto, entrada (% e valor), entrada parcelada, Plano Fácil, plano/prazo, intermediárias/anuais, dias de vencimento, datas, quadro de entrada, composição dos pagamentos, quadro de parcelas e memória de cálculo.
- CARREGUE do zero os dados do NOVO produto: lista de lotes/unidades disponíveis (espelho da tabela vigente), na ordem correta; parâmetros de cálculo das Configurações do novo produto (taxas, % de entrada padrão e mínimo, faixas de desconto, planos e prazos permitidos, % anual e base, regras de entrada parcelada/Plano Fácil, divisão da entrada); planos disponíveis do novo produto (ex.: Botânico 60/190/228 e anuais; Reserva do Vale 12x, prazos e anuais; Unique taxas por prazo e Plano Fácil; Vale do Sol até 300x); dias de vencimento permitidos; regra de cálculo própria do novo produto (não reaproveitar a regra do produto anterior).
- Ao selecionar o lote do novo produto, recalcular tudo com os parâmetros dele.
- Manter apenas os dados do cliente/lead, que não dependem do produto.
- Se já houver valores preenchidos, exibir antes o aviso "Ao trocar o produto, as condições do orçamento serão reiniciadas. Deseja continuar?".
- Corrigir também o mesmo comportamento na troca de subdivisão (ex.: de Mirante do Vale para Vista do Vale), na troca de lote e no preenchimento da proposta.
- Garantir que não haja dados em cache do produto anterior (recarregar do servidor ao trocar).
Teste obrigatório: abrir um orçamento do Botânico com lote e plano preenchidos, trocar para o Unique, depois para o Reserva do Vale (Vista do Vale) e depois para o Vale do Sol, confirmando a cada troca que lotes, parâmetros, planos, dias de vencimento e cálculos são os do novo produto, e que nenhum valor do produto anterior permaneceu.

## Próxima rodada: quadro de entrada com 3 linhas (pedido do usuário, verbatim)
1. NOVO ORÇAMENTO – INCLUIR A ENTRADA DA LOTEADORA
- A tela de novo orçamento já mostra os valores da entrada. Falta a informação da ENTRADA DA LOTEADORA.
- O quadro de entrada deve ficar com estas três linhas, nesta ordem: ENTRADA TOTAL (LOTEADORA + IMOBILIÁRIA); ENTRADA DA LOTEADORA; ENTRADA DA IMOBILIÁRIA
- Manter os valores que já estão na tela; apenas incluir a linha da entrada da loteadora e ajustar o rótulo da entrada total.
- Os três valores são recalculados na hora sempre que mudarem o produto, o lote, o desconto, o % ou valor da entrada, a entrada parcelada ou o plano.
- Quando a entrada for parcelada, mostrar abaixo de cada valor a forma de pagamento (à vista no ato e/ou nº de parcelas × valor).
Composição por loteamento (usar os parâmetros já cadastrados em Configurações):
- RESIDENCIAL BOTÂNICO: Entrada da imobiliária = intermediação (4,5% do valor apurado). Entrada da loteadora (GRUPOCAP) = entrada total − entrada da imobiliária. Entrada total = valor apurado × % de entrada escolhido (ou valor informado).
- RESERVA DO VALE (Mirante, Brisas e Vista do Vale): Entrada da imobiliária = intermediação (10% do valor apurado), mostrando abaixo a divisão IDEAL (50%) e LUH IMÓVEIS (50%). Entrada da loteadora (proprietária) = entrada total − entrada da imobiliária (R$ 0,00 quando a entrada for de 10%; aparece valor só quando a entrada for maior que 10%). Entrada total = valor apurado × % de entrada escolhido (ou valor informado).
- UNIQUE (URBA): Entrada da loteadora = entrada da Urba (% Urba sobre o valor sem desconto) + parcelas da entrada parcelada, quando houver. Entrada da imobiliária = comissão da imobiliária (5% sobre o valor com desconto). Entrada total = entrada da loteadora + entrada da imobiliária. O Plano Fácil NÃO entra no quadro de entrada (aparece no plano de pagamento).
- VALE DO SOL: Entrada total = valor apurado × % de entrada escolhido. Entrada da loteadora e da imobiliária conforme a divisão cadastrada em Configurações; enquanto a divisão não estiver cadastrada, mostrar o total e o aviso "divisão da entrada não configurada".
- A soma ENTRADA DA LOTEADORA + ENTRADA DA IMOBILIÁRIA deve ser sempre igual à ENTRADA TOTAL; se houver diferença de arredondamento, ajustar o centavo na entrada da loteadora.
- Levar as três linhas para o preenchimento da proposta e para o PDF do orçamento (no PDF do cliente, sem a divisão interna de comissão entre corretor, gerente e imobiliária).
Casos de teste:
- Botânico: lote R$ 149.963,48; desconto R$ 35.000,00; entrada 8% → total R$ 9.197,08; loteadora R$ 4.023,72; imobiliária R$ 5.173,36.
- Reserva do Vale: lote R$ 294.370,89; entrada 10% → total R$ 29.437,09; loteadora R$ 0,00; imobiliária R$ 29.437,09 (IDEAL R$ 14.718,54 / LUH R$ 14.718,55).
- Unique: lote R$ 199.990,00; desconto 3%; entrada parcelada 3x → total R$ 16.699,18; loteadora R$ 6.999,66 (R$ 5.999,70 no ato + 3 × R$ 333,32); imobiliária R$ 9.699,52.
FINALIZAÇÃO
- Inclua os ajustes nos perfis de acesso (todos os perfis com acesso ao orçamento veem as três linhas de entrada e usam a troca de produto corrigida) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (orçamentos e propostas de teste), mantendo apenas o usuário ADMINISTRADOR principal e os dados reais já cadastrados.

## Ajuste – quadro de entrada (pedido do usuário, verbatim)
"a tela novo orçamento as informações "Entrada da loteadora (GRUPOCAP)R$ 4.023,72 / R$ 4.023,72 à vista no ato / GRUPOCAP R$ 4.023,72 / Entrada da imobiliáriaR$ 5.173,36 / R$ 5.173,36 à vista no ato / Divisão interna: corretor R$ 2.874,09 · imobiliaria R$ 1.724,45 · gerente R$ 574,82" devem sair e a que vai ficar deve ter o mesmo padrão de letras que estão na tela"
Interpretação do E1: o quadro de entrada fica só com as 3 linhas (Entrada total, Entrada da loteadora, Entrada da imobiliária) e seus valores, no mesmo padrão de fonte/tamanho das demais linhas da tela. Remover do quadro: a linha repetida da parte (ex.: "GRUPOCAP R$ …"), o texto "à vista no ato" quando a entrada for à vista, e a "Divisão interna" (corretor/imobiliária/gerente). A forma de pagamento só aparece quando a entrada for parcelada (ex.: "R$ 5.999,70 no ato + 3 × R$ 333,32"). Na Reserva do Vale, manter a divisão IDEAL/LUH abaixo da imobiliária (pedido anterior), no mesmo padrão de letra. Aplicar no orçamento e na proposta, web e celular.
- Ajuste 2 (palavras do usuário): "estas linhas no novo orçamento deve sair da tela, estão repetidas "Entrada da loteadora (URBA)R$ 5.999,70 / Entrada da imobiliáriaR$ 9.699,52"" — remover os blocos das partes da entrada que ficam logo abaixo do quadro de entrada (repetem as linhas do quadro), incluindo a linha verde de divisão corretor/gerente. Fica só o quadro de 3 linhas. Orçamento e proposta, web e celular. Não mexer no quadro "Composição dos pagamentos" nem no PDF.

## Rodada: Unique – Ato Urba, Desconto Urba, À VISTA e rótulo do prazo (pedido do usuário, verbatim; só Unique)
Regra permanente: web E app de celular. Para o Unique, o item 3 abaixo (itens do quadro de entrada) prevalece sobre o "Ajuste – quadro de entrada" anterior.
Faça os seguintes ajustes na tela NOVO ORÇAMENTO do UNIQUE (URBA). Não alterar os demais loteamentos.
1. CAMPO "ATO URBA"
- Renomear o campo "Entrada da Urba (padrão 3% do valor sem desconto)" para "ATO URBA".
- O campo aceita percentual a partir de 1% (1%, 2%, 3%, 4%, 5%... sem limite superior), sempre calculado sobre o VALOR DO LOTE SEM DESCONTO. Também aceita valor em R$, convertido em %.
- Valor padrão ao abrir o orçamento: 3%.
- ATO URBA MENOR QUE 3%: a diferença até 3% é PARCELADA junto com a entrada, no mesmo número de parcelas do parcelamento da entrada:
  - Diferença = (3% − % do Ato Urba) × valor do lote sem desconto.
  - Cada parcela da entrada recebe: diferença ÷ nº de parcelas da entrada (ajuste de centavos na última).
  - Se o Ato Urba for menor que 3% e não houver parcelamento da entrada, exigir que o corretor informe o nº de parcelas da entrada.
  - O total pago à Urba continua sendo de no mínimo 3% (ato + parcelas da diferença).
- O saldo a financiar desconta o Ato Urba e as parcelas da diferença (regra do saldo já implementada).
2. CAMPO "DESCONTO URBA"
- Renomear o campo "Desconto (só com entrada da Urba à vista)" para "DESCONTO URBA".
- Usar o botão liga/desliga JÁ EXISTENTE "Entrada da Urba paga à vista (dá o desconto)" (não criar um novo botão) e renomeá-lo para "À VISTA":
  - O botão só pode ser LIGADO se o Ato Urba for igual ou maior que 3%. Com Ato Urba de 1% ou 2%, o botão fica desabilitado, com a dica "Desconto disponível a partir de 3% de Ato Urba à vista".
  - O campo DESCONTO URBA só aparece quando o botão À VISTA estiver LIGADO. Desligado, o desconto é R$ 0,00 e o campo fica oculto.
- O DESCONTO URBA só pode assumir os percentuais 3%, 4%, 5% ou 10% (sobre o valor do lote sem desconto). Não existem outros percentuais de desconto.
- Correlação automática entre Ato Urba e Desconto Urba (com o botão ligado) – vale a MAIOR faixa de desconto que o Ato Urba alcança: Ato Urba 1% ou 2% → Desconto Urba 0% (botão desabilitado); Ato Urba de 3% até menos de 4% → 3%; de 4% até menos de 5% → 4%; de 5% até menos de 10% → 5%; de 10% ou mais → 10%.
- Correspondência com a ENTRADA TOTAL (Ato Urba + 5% de comissão da imobiliária): entrada total 8% = Ato Urba 3% → desconto 3%; 9% = Ato Urba 4% → 4%; 10% = Ato Urba 5% → 5%; 15% = Ato Urba 10% → 10%. Exibir na tela, ao lado do Ato Urba, a entrada total equivalente (ex.: "Ato Urba 10% = entrada total 15%").
- DESCONTO MÁXIMO: 10%. Entrada total acima de 15% (Ato Urba acima de 10%), informada em percentual ou em valor (R$), continua com Desconto Urba de 10%; o valor excedente apenas reduz o saldo a financiar.
- Faixas parametrizáveis em Configurações (tabela Ato Urba mínimo % → Desconto Urba %), já cadastradas com os valores acima.
- O Desconto Urba é preenchido automaticamente ao informar o Ato Urba e ligar o botão, sem edição manual de outro percentual. Ao mudar o Ato Urba, o desconto é recalculado conforme a faixa; se o Ato Urba cair abaixo de 3%, o botão desliga sozinho e o desconto volta a zero.
- A comissão da imobiliária continua calculada sobre o valor com desconto (5%), e todos os planos são recalculados (regra de reinício já existente).
3. QUADRO DE ENTRADA E DOCUMENTOS
- No quadro de entrada, mostrar: Ato Urba (valor e %), entrada total equivalente, parcelas da diferença até 3% (quando houver), parcelas da entrada parcelada, Desconto Urba (quando ligado), Comissão da imobiliária, Entrada total, Entrada da loteadora e Entrada da imobiliária.
- Usar os novos nomes "Ato Urba", "Desconto Urba" e "À VISTA" também na memória de cálculo, no preenchimento da proposta e no PDF do orçamento.
4. RÓTULO DO PRAZO
- Na tela de novo orçamento do Unique, trocar o texto "Prazo do financiamento (até 180 meses)" por "Prazo Máximo 180".
- Usar o mesmo rótulo no preenchimento da proposta.
- O número exibido no rótulo deve vir do parâmetro de prazo máximo cadastrado em Configurações (se o prazo máximo mudar, o rótulo muda junto, ex.: "Prazo Máximo 200").
Casos de teste (lote R$ 199.990,00):
- Ato Urba 2% → botão À VISTA desabilitado; Desconto Urba R$ 0,00; ato R$ 3.999,80; diferença de 1% (R$ 1.999,90) dividida nas parcelas da entrada.
- Ato Urba 3% (entrada total 8%) + À VISTA ligado → Desconto Urba 3% (R$ 5.999,70); comissão R$ 9.699,52.
- Ato Urba 4% (entrada total 9%) + À VISTA ligado → Desconto Urba 4% (R$ 7.999,60).
- Ato Urba 7% (entrada total 12%) + À VISTA ligado → Desconto Urba 5% (R$ 9.999,50).
- Ato Urba 10% (entrada total 15%) + À VISTA ligado → Desconto Urba 10% (R$ 19.999,00).
- Ato Urba 12% (entrada total 17%) + À VISTA ligado → Desconto Urba 10% (R$ 19.999,00), desconto máximo.
- Ato Urba 5% com À VISTA desligado → Desconto Urba R$ 0,00 e campo oculto.
- Rótulo do prazo exibido como "Prazo Máximo 180".
FINALIZAÇÃO
- Inclua os ajustes e a tabela de faixas Ato Urba → Desconto Urba nos perfis de acesso (ADMINISTRADOR edita as faixas e o prazo máximo; demais perfis usam no orçamento e na proposta) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (orçamentos e propostas de teste), mantendo apenas o usuário ADMINISTRADOR principal e os dados reais já cadastrados.

## Rodada: ajustes Unique (quadro/botões), troca de loteamento via espelho e rótulo Botânico (pedido do usuário, verbatim)
Regra permanente: web E app de celular.
1. QUADRO "ENTRADA — COMPOSIÇÃO E PARCELAS" (UNIQUE)
- Remover a linha "Entrada total equivalente" do quadro.
- Posicionar a linha "Desconto Urba (À VISTA)" logo ABAIXO da linha "Ato Urba".
- Ordem final das linhas do quadro (Unique): 1. Ato Urba; 2. Desconto Urba (À VISTA) — só aparece com o botão À VISTA ligado; 3. Parcelas da diferença até 3% (quando houver); 4. Parcelas da entrada parcelada (quando houver); 5. Comissão da imobiliária; 6. Entrada total (loteadora + imobiliária); 7. Entrada da loteadora; 8. Entrada da imobiliária.
- Aplicar a mesma ordem na memória de cálculo, no preenchimento da proposta e no PDF do orçamento.
2. DESCRIÇÃO DOS BOTÕES (UNIQUE)
- Botão "À VISTA (dá o Desconto Urba)" → descrição somente "À VISTA".
- Botão "Plano Fácil (24 × R$ 1.299,00)" → descrição somente "Plano Fácil".
- As condições (ex.: 24 × R$ 1.299,00) podem aparecer como dica ao passar o mouse/tocar no botão, mas não no texto do botão.
3. ESTADO DOS BOTÕES "À VISTA" E "PLANO FÁCIL" (UNIQUE)
- Uma vez LIGADOS pelo operador, os botões À VISTA e Plano Fácil devem PERMANECER LIGADOS quando a tela recalcular ou atualizar por mudança de plano, prazo, entrada, desconto, entrada parcelada, datas ou qualquer outro campo.
- A regra de reinício dos campos financeiros (ao mudar entrada ou desconto) NÃO deve desligar esses botões; ela recalcula os valores mantendo os botões no estado em que estão.
- Os botões só voltam a ficar DESLIGADOS quando: o operador desligar manualmente; ou o operador sair e entrar novamente na tela de novo orçamento (abre com os botões no padrão, desligados); ou o operador trocar de loteamento (item 4).
- Exceção de regra do À VISTA: se o Ato Urba for alterado para menos de 3%, o botão À VISTA é desligado e desabilitado (não há desconto abaixo de 3%), com o aviso "À VISTA desligado: Ato Urba abaixo de 3%". Ao voltar o Ato Urba para 3% ou mais, o botão fica habilitado, mas só religa pelo operador.
- Guardar o estado dos botões no orçamento salvo: ao reabrir um orçamento salvo para edição, os botões vêm no estado em que foram salvos.
4. TROCA DE LOTEAMENTO NO NOVO ORÇAMENTO → VOLTAR AO ESPELHO DE LOTES
- Na tela de novo orçamento, ao selecionar/mudar o campo "Loteamento / subdivisão", o sistema deve levar o usuário de volta para a tela "ESPELHO DE LOTES", já com o loteamento/subdivisão escolhido selecionado no filtro.
- No espelho, o usuário escolhe o lote; ao clicar em "Orçar" no card do lote, volta para a tela de novo orçamento com o novo loteamento e o lote já carregados, e todos os parâmetros, planos e dias de vencimento do novo loteamento (regra de troca de produto já implementada).
- Os dados do cliente/lead já preenchidos no orçamento são mantidos ao voltar.
- Se já houver condições preenchidas, exibir antes o aviso "Ao trocar o loteamento, as condições do orçamento serão reiniciadas e você escolherá o lote no espelho. Deseja continuar?". Se cancelar, permanece no orçamento atual sem alterações.
- No espelho aberto por esse caminho, mostrar um aviso no topo "Escolha o lote para o orçamento de {NOME DO CLIENTE}" e um botão "Voltar ao orçamento" (que retorna sem trocar o loteamento).
- Aplicar o mesmo comportamento no preenchimento da proposta.
5. RÓTULO DO CAMPO ENTRADA (BOTÂNICO)
- Na tela de novo orçamento do Botânico, trocar a descrição do campo "Entrada (padrão 8%, mínimo 6%)" para somente "Entrada".
- Os valores padrão e mínimo continuam valendo pelas Configurações; podem aparecer como dica ao passar o mouse/tocar no campo, mas não no rótulo.
- Aplicar o mesmo rótulo no preenchimento da proposta.
Testes:
- Ligar À VISTA e Plano Fácil, trocar o prazo e o plano várias vezes → os dois continuam ligados e os valores são recalculados.
- Alterar o Ato Urba de 3% para 5% → À VISTA continua ligado e o Desconto Urba passa de 3% para 5%.
- Alterar o Ato Urba para 2% → À VISTA desliga e fica desabilitado, com o aviso.
- Sair da tela e abrir um novo orçamento → botões desligados.
- Conferir que a linha "Entrada total equivalente" não aparece mais e que "Desconto Urba (À VISTA)" está logo abaixo de "Ato Urba".
- Em um orçamento do Unique com cliente preenchido, trocar o loteamento para Vista do Vale → abre o espelho filtrado no Vista do Vale; escolher um lote e clicar em Orçar → volta ao orçamento com o Vista do Vale, o lote escolhido e o mesmo cliente.
- No Botânico, o campo de entrada aparece apenas como "Entrada".
FINALIZAÇÃO
- Inclua os ajustes nos perfis de acesso (todos os perfis com acesso ao orçamento, ao espelho e à proposta) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (orçamentos e propostas de teste), mantendo apenas o usuário ADMINISTRADOR principal e os dados reais já cadastrados.

## Rodada: editar o mesmo orçamento e outro prazo na Unique (pedido do usuário, verbatim)
Regra permanente: web E app de celular.
- "Editar o Mesmo Orçamento: Deixe o "Editar" atualizar o orçamento salvo, mantendo o mesmo número"
- "colocar na tela no orcamento do unique o campo Outro prazo do plano direto (até 180 meses)" — na tela de orçamento da Unique, incluir o campo "Outro prazo do plano direto" (como já existe nos outros loteamentos), limitado ao prazo máximo das Configurações (180), calculado na hora com a taxa da faixa de prazo.

## Rodada: Unique – Plano Fácil só no 24+156, correção das parcelas da entrada com Ato Urba < 3%, prazo único (pedido do usuário, verbatim; só Unique)
Regra permanente: web E app de celular. Prevalece sobre a rodada anterior "outro prazo na Unique" (o campo sai).
1. PLANO FÁCIL – SÓ NO PLANO 24 + 156
- O Plano Fácil só existe no plano de 24 parcelas do Plano Fácil + 156 parcelas do financiamento (taxa 0,65% a.m.).
- Ao ligar o botão "Plano Fácil", SOMENTE o plano 24 + 156 deve ter os valores alterados/calculados com o Plano Fácil. Os demais planos e prazos (até 36x, 48x, 180x ou qualquer prazo informado) NÃO podem sofrer nenhuma alteração de valor e continuam calculados sem o Plano Fácil, cada um com a sua taxa.
- Na lista/quadro de planos, o Plano Fácil aparece como uma opção própria ("Plano Fácil – 24 + 156"), visível/ativa apenas quando o botão estiver ligado.
- Com o Plano Fácil ligado e outro plano selecionado, o orçamento usa o plano selecionado sem Plano Fácil.
2. CORREÇÃO – ATO URBA MENOR QUE 3% COM PARCELAMENTO DA ENTRADA
Problema: na tela de novo orçamento, quando o Ato Urba é de 2% (abaixo de 3%) e o parcelamento da entrada é de 3 parcelas ou mais, o cálculo está diminuindo 1 parcela (ex.: informado 3x, calcula 2; informado 4x, calcula 3; informado 6x, calcula 5), o que também altera os valores das parcelas, do saldo e do financiamento. Com 1 ou 2 parcelas, conferir se o mesmo erro ocorre.
Provável causa: a regra do "sinal com valor e data próprios" está tratando a primeira parcela como sinal e consumindo uma das parcelas. No Unique, o SINAL é o próprio ATO URBA, pago no ato; as parcelas da entrada são SEPARADAS e devem ser exatamente na quantidade informada.
Corrigir para que:
- O número de parcelas da entrada exibidas e calculadas seja EXATAMENTE o informado (3x = 3 parcelas; 4x = 4 parcelas), além do Ato Urba no ato.
- A diferença até 3% [(3% − % do Ato Urba) × valor do lote sem desconto] seja dividida igualmente por TODAS as parcelas informadas, com ajuste de centavos na última.
- O acréscimo da entrada parcelada, quando aplicado, também seja dividido pelo mesmo número de parcelas informado.
- O saldo a financiar e a capitalização considerem o número correto de parcelas (meses do período da entrada = nº de parcelas informado + 24, quando houver Plano Fácil).
- A soma de todas as parcelas da entrada bata exatamente com o total calculado.
Testes (lote R$ 199.990,00; Ato Urba 2% = R$ 3.999,80; diferença de 1% = R$ 1.999,90):
- Entrada em 2x → 2 parcelas; diferença em 2 × R$ 999,95.
- Entrada em 3x → 3 parcelas; diferença em 2 × R$ 666,63 + 1 × R$ 666,64.
- Entrada em 4x → 4 parcelas; diferença em 3 × R$ 499,98 + 1 × R$ 499,96.
- Entrada em 6x → 6 parcelas; diferença em 5 × R$ 333,32 + 1 × R$ 333,30.
- Em todos os casos: a quantidade de parcelas exibidas e usadas no cálculo é igual à informada; o período de capitalização usa a quantidade informada; o mesmo teste com Ato Urba de 3% dá a mesma quantidade de parcelas.
3. PRAZO – REMOVER "OUTRO PRAZO DO PLANO DIRETO"
- Retirar o campo "Outro prazo do plano direto (até 180 meses)".
- Qualquer cálculo com prazo diferente de 180 meses deve usar o campo "Prazo Máximo 180": ele passa a ser o campo onde o corretor informa o prazo do plano direto (padrão 180; aceita qualquer prazo de 1 até o prazo máximo das Configurações).
- O rótulo continua "Prazo Máximo 180" (número vindo das Configurações).
- A taxa de juros é aplicada conforme a faixa do prazo informado: até 36 meses 0%; 37 a 48 meses 0,50%; 49 a 180 meses 0,60%.
- Bloquear prazo acima do máximo, com aviso.
Testes:
- Lote R$ 299.990,00; Ato Urba 3%; sem desconto; Prazo 180 → 180 × R$ 2.511,65 (com o Plano Fácil desligado ou ligado, este valor NÃO muda).
- Mesmo lote; ligar o Plano Fácil → só o plano 24 + 156 é calculado com Plano Fácil; o plano de 180x continua 180 × R$ 2.511,65.
- Informar 48 no campo "Prazo Máximo 180" → cálculo em 48x a 0,50% a.m.; informar 36 → 36x sem juros.
- O campo "Outro prazo do plano direto" não aparece mais.
FINALIZAÇÃO
- Inclua os ajustes nos perfis de acesso (todos os perfis com acesso ao orçamento e à proposta) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (orçamentos e propostas de teste), mantendo apenas o usuário ADMINISTRADOR principal e os dados reais já cadastrados.
- Regra dos 8% (Unique) confirmada pelo usuário: "a diferença vai para o parcelamento da entrada" — Ato Urba 1% ou 2% aceito com a diferença até 3% nas parcelas da entrada (já implementado).
- Regra do plantão fixo confirmada pelo usuário: "fixos mais os adicionais" — quem tem plantão fixo/recorrente recebe os fixos + a cota adicional, sem entrar na divisão automática (já implementado).

## Rodada: entrada e desconto pré-preenchidos, sem taxa de juros, imprimir, validade e correção de refresh (pedido do usuário, verbatim; TODOS os produtos)
Regra permanente: web E app de celular.
1. LOTE/UNIDADE ESCOLHIDO NA DISPONIBILIDADE → ENTRADA JÁ PREENCHIDA (QUALQUER PRODUTO)
- Ao escolher o lote/unidade/imóvel na tela de disponibilidade (espelho) ou na carteira e abrir o novo orçamento, trazer JÁ PREENCHIDO o percentual de entrada com o qual foi calculado o plano apresentado no card/detalhe (o mesmo da tabela vigente).
- Vale para QUALQUER produto: todos os loteamentos e subdivisões, condomínios/empreendimentos (ex.: Garden) e imóveis de terceiros, além de qualquer produto cadastrado no futuro.
- Exemplos: Botânico → % de entrada do plano apresentado (6% ou 8%, conforme a tabela exibida); Reserva do Vale → 10%; Vale do Sol → 5%; Unique → Ato Urba 3% (entrada total 8%).
- Se o card não indicar o %, usar o % de entrada padrão das Configurações do produto.
- O corretor pode alterar a entrada depois, seguindo as regras de cada produto.
2. DESCONTO DA TABELA PRÉ-PREENCHIDO E COM NOME
- Quando a tabela vigente já trouxer desconto para o lote (ex.: Botânico neste mês – desconto Black Friday de R$ 35.000,00; descontos por lote da Urba; pré-venda do Vista do Vale), trazer o desconto JÁ PREENCHIDO na tela de novo orçamento, na seção "Entrada — composição e parcelas".
- O nome da linha do desconto deve trazer o nome do desconto/campanha da tabela (ex.: "Desconto Black Friday – R$ 35.000,00", "Desconto da tabela", "Desconto pré-venda 10%").
- Na rotina de upload da tabela, gravar o nome do desconto/campanha e a validade junto com o valor (a IA extrai do PDF; o ADMINISTRADOR pode editar).
- Sem desconto na tabela, a linha não aparece.
- O desconto da tabela também aparece com o nome no PDF do orçamento e na proposta.
3. QUADRO DE COMPARAÇÃO E MEMÓRIA DE CÁLCULO – RETIRAR A TAXA DE JUROS
- No quadro de comparação de planos da tela de novo orçamento, retirar a coluna/linha da taxa de juros.
- Retirar também a taxa de juros da memória de cálculo (os valores continuam calculados com as taxas das Configurações; apenas não são exibidas).
- Retirar a taxa de juros do PDF do orçamento enviado ao cliente.
- As taxas continuam visíveis e editáveis apenas na tela de Configurações (ADMINISTRADOR).
4. BOTÃO IMPRIMIR
- Incluir o botão "Imprimir" na tela de novo orçamento (e no orçamento salvo), que abre a versão para impressão do orçamento em layout A4, com logotipo, dados do cliente, lote, entrada (total, loteadora e imobiliária), plano de pagamento, parcelas, vencimentos e validade do orçamento, sem taxa de juros e sem a divisão interna da comissão.
5. VALIDADE DO ORÇAMENTO
- Incluir o campo "Validade do orçamento" na tela de novo orçamento, preenchido automaticamente com a data do orçamento + o prazo de validade definido nas Configurações; o corretor pode reduzir a data, mas não ultrapassar o prazo máximo.
- Em Configurações (parâmetros de cada produto), incluir o campo "Prazo de validade do orçamento (dias)", com padrão de 7 dias, editável pelo ADMINISTRADOR.
- A validade aparece no PDF, na impressão e no link enviado ao cliente; após vencer, o orçamento fica com status "Vencido", o link mostra "Orçamento vencido – fale com seu corretor" e, para gerar proposta, o sistema pede para recalcular com a tabela vigente.
6. CORREÇÃO – REFRESH E TRAVAMENTO AO MUDAR OS PARÂMETROS DOS PLANOS
Problema: na tela de novo orçamento, ao mudar os parâmetros dos planos (painel à direita), a tela inteira dá refresh; e ao clicar duas vezes no mesmo percentual, a tela trava e o conteúdo some.
Corrigir para que:
- A tela NÃO recarregue nem redesenhe por inteiro ao mudar qualquer parâmetro (percentual de entrada, Ato Urba, desconto, prazo, plano, botões À VISTA e Plano Fácil, parcelamento da entrada, datas). A tela permanece como está e SÓ OS VALORES são atualizados nos campos e quadros afetados.
- Manter a posição de rolagem, os campos preenchidos, os botões ligados e o foco do campo em que o usuário está.
- Clicar novamente no MESMO percentual/opção já selecionado não deve disparar novo cálculo nem recarregar a tela (ação sem efeito).
- Cliques repetidos ou rápidos: ignorar [mensagem do usuário cortada aqui]
- Complemento do item 6 (usuário): "Cliques repetidos ou rápidos: ignorar cliques enquanto um cálculo estiver em andamento e usar apenas o último valor escolhido (debounce), sem cálculos simultâneos. Durante o recálculo, mostrar só um indicador discreto de "calculando" nos valores que vão mudar, sem esconder o conteúdo. Se ocorrer algum erro no cálculo, manter a tela e os valores anteriores e exibir a mensagem de erro, nunca deixar a tela em branco. Aplicar a mesma correção no preenchimento da proposta."

## Próxima rodada (itens 7–10 do mesmo pedido do usuário; texto do usuário, condensado sem perder regras)
Regra permanente: web E app de celular.
7. CHECKLIST DE DOCUMENTOS POR LOTEAMENTO
- No CADASTRO DO CLIENTE, campo "Loteamento/Produto de interesse" (um ou mais). O checklist é montado conforme o(s) produto(s); com mais de um, junta as exigências. Ao gerar orçamento/proposta de um produto, o checklist daquele produto é aplicado automaticamente mesmo sem estar marcado no cadastro.
- No CADASTRO DO LOTEAMENTO/PRODUTO, seção "Documentos exigidos": para cada documento, marcações NECESSÁRIO (aparece no checklist) e OBRIGATÓRIO (bloqueia a emissão da proposta enquanto não anexado), e CONDIÇÃO por estado civil quando houver. Opção por documento "exigir também do cônjuge/2º proponente" (padrão sim para documentos pessoais).
- Lista (editável pelo ADMINISTRADOR, podendo incluir outros): CNH ou RG (a CNH dispensa o RG); CPF (dispensado quando CNH/RG trazem o CPF); Comprovante de endereço; Comprovante de estado civil (solteiro: certidão de nascimento; casado: certidão de casamento; divorciado: certidão de casamento com averbação do divórcio; viúvo: certidão de óbito do cônjuge; união estável: declaração ou escritura de união estável); Comprovante de renda.
- Configuração inicial: BOTÂNICO: CNH/RG + CPF (necessário e obrigatório); endereço (necessário e obrigatório); estado civil (necessário e obrigatório SOMENTE se casado, divorciado ou união estável); renda (na lista, desmarcado). RESERVA DO VALE (Mirante, Brisas, Vista), UNIQUE e VALE DO SOL: CNH/RG + CPF e endereço (necessário e obrigatório); estado civil necessário e obrigatório para TODOS os estados civis (solteiro, casado, divorciado, viúvo, união estável); renda (na lista, desmarcado). (Isto substitui a regra anterior do comprovante de estado civil.)
- Aba de documentos do cliente: checklist com status (Pendente, Anexado, Dispensado), tipo de comprovante de estado civil esperado, leitura por IA ao anexar; ao mudar o estado civil o checklist atualiza na hora. Na emissão da proposta: falta de OBRIGATÓRIO bloqueia e lista o que falta; NECESSÁRIO só avisa.
8. CADASTRO ÚNICO DE CLIENTES E PROPRIETÁRIOS
- Unificar "Clientes" e "Proprietários" em um único menu "Clientes e Proprietários". Na tela, botões "Cliente" e "Proprietário" funcionam como ABAS (só uma selecionada por vez). Aba Cliente: produto de interesse, checklist, orçamentos, propostas, histórico de compra. Aba Proprietário: dados bancários/Pix, imóveis vinculados e documentos dos imóveis. Dados pessoais (nome, CPF, contatos, endereço, estado civil, cônjuge, documentos pessoais) no topo, comuns.
- A mesma pessoa pode ter os dois papéis: marcação "Ativo como Cliente" / "Ativo como Proprietário" em cada aba; pelo menos um papel ativo para salvar.
- CPF sem duplicidade: ao digitar CPF já cadastrado, abre o cadastro existente e oferece ativar o outro papel.
- Lista com filtro por papel (Todos, Clientes, Proprietários, Ambos), busca por nome/CPF/telefone e etiquetas de papel. Escolha de cliente (orçamento, proposta, leads) mostra ativos como Cliente; escolha de proprietário (imóveis) mostra ativos como Proprietário.
- Migrar registros existentes sem perder dados nem vínculos; mesma pessoa duplicada com o mesmo CPF → unificar com os dois papéis.
9. CRM DO CORRETOR ("Meu CRM", kanban)
- Colunas iniciais (editáveis pelo ADMINISTRADOR): Novo → Em contato → Visita agendada → Visitou → Em negociação → Proposta → Vendido. Arrastar caixinha muda a situação (no celular, tocar e escolher); cada mudança vai ao histórico.
- Caixinha: nome, telefone, produto/perfil de interesse, situação, data do último contato, próximo follow-up (verde no prazo, amarelo vence hoje, vermelho atrasado) e timer de atendimento quando houver.
- Ao abrir: ANOTAÇÕES (data, hora, texto; perfil do cliente: renda aproximada, entrada disponível, tipo de imóvel buscado, região, finalidade; observações livres). AGENDAR VISITA (data, horário, local/produto; usa os status Agendado/Confirmado/Visitou/No show/Remarcou; aparece na agenda): ao salvar, notificar a imobiliária no painel e por push (GERENTE da equipe e ADMINISTRADOR; SUPERVISOR do grupo se a estrutura usar): "{CORRETOR} agendou visita de {CLIENTE} no {PRODUTO} em {DATA} às {HORA}". Lembretes ao corretor E à imobiliária: no dia anterior (padrão 18h) e 2 horas antes. Ao remarcar/cancelar, lembretes refeitos/cancelados e imobiliária notificada. Antecedências parametrizáveis (padrão 1 dia e 2 horas), valendo para visitas no lugar do padrão geral. FOLLOW-UP: registrar contato (ligação, WhatsApp, e-mail, visita) e agendar o próximo; botões ligar e WhatsApp. Atalhos: novo orçamento, solicitar orçamento ao SDR, converter em cliente.
- Corretor vê só os seus; GERENTE e SUPERVISOR veem o CRM da equipe com filtro por corretor.
- PRAZOS DE FOLLOW-UP por situação definidos pelo ADMINISTRADOR (ex.: Novo 1 dia; Em contato 2; Visitou 1; Em negociação 3; Proposta 2). Ao entrar numa situação ou registrar contato, agenda automaticamente o próximo; corretor pode ajustar.
- AVISOS: painel e push no dia do follow-up e quando atrasado. Integração com a escala: no aviso de início do plantão, lista "Follow-ups para fazer hoje no plantão" (do dia e atrasados), e sugerir concentrar no plantão os follow-ups dos dias próximos (parametrizável: antecipar até X dias). Atrasado além de X dias (parametrizável) avisa também o gerente.
- ENCERRAMENTO: corretor encerra com MOTIVO obrigatório (lista editável): Sem perfil; Minha Casa Minha Vida; Comprou com terceiros; Sem renda/crédito; Não atende/sem contato; Desistiu da compra; Comprou outro produto da imobiliária; Duplicado; Outro (texto obrigatório). Lead sai do CRM do corretor e vai para a base de encerrados (motivo, data, quem). SDR, GERENTE e ADMINISTRADOR consultam, filtram por motivo e REATIVAM (atribuindo a corretor ou roleta). Painel de motivos por corretor e período.
- PERFIL DE ATENDIMENTO: no corretor, "Perfil de atendimento" (múltipla): Loteamento, Apartamento, Casa, Usados, Chácara, Fazenda ou Todos. No lead, "Tipo de imóvel de interesse" com as mesmas opções. Atribuição manual, roleta e reatribuição só sugerem/distribuem para corretor cujo perfil inclua o tipo (ou Todos); fora do perfil, crítica + confirmação. Complementa o Produto (Todos/Focado): o lead precisa atender aos dois.
10. EQUIPE REAL DE CORRETORES – SUBSTITUIR OS DE TESTE
- Remover todos os corretores de teste e cadastrar a EQUIPE REAL (perfil CORRETOR): 1 DIONELIA – Todos; 2 IRENE – Focado; 3 POLLYANNA – Focado; 4 JACY – Todos; 5 PAULA – Todos; 6 PRISCILA – Focado; 7 EVANDRO – Todos; 8 KLESIA – Focado; 9 JONES – Todos; 10 NAIARA – Focado; 11 IURY – Todos.
- Focados: seleção de produtos em aberto para GERENTE/ADMINISTRADOR marcar; até lá, aviso "produtos do corretor focado não definidos" e não elegíveis para roleta e atribuição automática.
- Perfil de atendimento: "Todos" até o gerente ajustar.
- Demais dados (nome completo, CPF, CRECI, telefone/WhatsApp, e-mail, nascimento, endereço) com status "Cadastro incompleto"; acesso (login e senha provisória por e-mail e WhatsApp) só gerado quando e-mail e telefone forem preenchidos. Destacar em "Minha Equipe" com botão "Completar cadastro".
- Antes de remover os de teste, verificar se algum tem registros vinculados que NÃO sejam de teste; se houver, NÃO apagar e listar para o ADMINISTRADOR decidir a transferência.
- Retirar os de teste de roletas, escalas e equipes (ficam para remontar com a equipe real).
- Esses 11 corretores são DADOS REAIS e NÃO devem ser apagados em nenhuma limpeza de teste.
Testes do usuário: solteiro no Botânico → sem comprovante de estado civil; mesmo cliente na Reserva → obrigatório (certidão de nascimento); casado → certidão de casamento + documentos do cônjuge; proposta sem comprovante de endereço → bloqueia e lista; abas Cliente/Proprietário exclusivas; dois papéis no mesmo CPF aparecem nas duas escolhas; CPF de proprietário existente ao criar cliente → abre e oferece ativar; CRM arrastar "Em contato"→"Visita agendada" registra e agenda follow-up; visita amanhã 15h → imobiliária notificada na hora, lembretes hoje 18h e amanhã 13h, remarcar refaz e avisa; plantão amanhã lista follow-ups; encerrar com "Minha Casa Minha Vida" → some do CRM e vai aos encerrados; lead "Chácara" na roleta só para perfil Chácara ou Todos; "Minha Equipe" com só os 11 reais (Irene, Pollyanna, Priscila, Klesia e Naiara Focados; todos "Cadastro incompleto").
FINALIZAÇÃO: incluir tudo nos perfis de acesso (ADMINISTRADOR edita documentos exigidos, colunas do CRM, prazos de follow-up, antecedências, motivos; GERENTE e SUPERVISOR veem CRM da equipe, recebem avisos e completam cadastros; SDR consulta/reativa encerrados; CORRETOR usa o Meu CRM). Limpar dados de teste mantendo ADMINISTRADOR, os 11 corretores reais e dados reais.

## Nova rodada: Logotipo no PDF
Pedido do usuário: "Logotipo no PDF: Crie uma tela para enviar o logotipo da LUH e colocá-lo nos orçamentos e propostas impressos"
- Regra permanente: fazer nas duas plataformas (web e app mobile).

## Nova rodada: Resumo do Dia
Pedido do usuário: "Resumo do Dia: Mostre a cada corretor, ao abrir o Meu CRM, os follow-ups, as visitas e os atrasados do dia"
- Regra permanente: fazer nas duas plataformas (web e app mobile).

## Nova rodada: Painel do Gestor e Meta do Dia
Pedidos do usuário:
- "Painel do Gestor: Mostre ao gerente ou supervisor os atrasados de cada corretor da equipe, lado a lado, num só painel"
- "Meta do Dia: Mostre a cada corretor quantos follow-ups ele concluiu hoje em relação aos previstos"
- Contexto: quem cobra a equipe no dia a dia é um gerente ou supervisor, que já está entre os 11 corretores cadastrados.
- Regra permanente: fazer nas duas plataformas (web e app mobile).

## Próxima rodada: Resumo do dia às 8h
Pedido do usuário: "Resumo no WhatsApp: Envie a cada corretor, todo dia às 8h, o resumo do dia dele pelo WhatsApp"
- Decisão do usuário: enviar como aviso no celular pelo app (notificação push), sem WhatsApp e sem custo.
- Regra permanente: fazer nas duas plataformas (web e app mobile).

## Nova rodada: Resumo do Gestor e Ranking Semanal
Pedidos do usuário:
- "Resumo do Gestor: Envie ao gerente, às 8h, um resumo dos atrasados e das visitas de toda a equipe"
- "Ranking Semanal: Mostre no Painel do Gestor o ranking semanal de follow-ups concluídos por corretor"
- Contexto: o resumo das 8h é enviado como aviso no celular pelo app (push), sem WhatsApp. O gestor (gerente/supervisor) está entre os 11 corretores, mas ainda não foi definido quem é.
- Regra permanente: fazer nas duas plataformas (web e app mobile).

## Nova rodada: Limpar filtros, Percentual mínimo de entrada e regra Ato x entrada mínima (Unique)
Pedido do usuário (verbatim):
1. Botão "Limpar filtros" nas telas de pesquisa
Em todas as telas de pesquisa ou listagem que têm filtros (lotes, clientes/leads, imóveis, proprietários, corretores, orçamentos, propostas, reservas etc.), incluir um botão "Limpar filtros" ao lado dos filtros. Ao clicar:
todos os campos de filtro voltam ao valor padrão (vazio ou "Todos");
a lista é recarregada sem filtro;
se a tela guarda os filtros na sessão ou na URL, essa memória também é apagada.
2. Novo campo no cadastro de Loteamentos: "Percentual mínimo de entrada (%)"
Campo numérico com 2 casas decimais, editável pelo gerente.
Já cadastrar o Residencial Unique com 3,00%.
Nos outros loteamentos, deixar em branco até ser preenchido.
3. Tela Novo Orçamento: regra do Ato x entrada mínima (Residencial Unique)
A regra vale somente quando o loteamento selecionado for o Residencial Unique. Nesse caso, usar o percentual mínimo de entrada do cadastro do Unique (3%) e calcular automaticamente o percentual do Ato sobre o valor do lote (já com o desconto, se houver). Esse cálculo roda sempre que mudar o valor do Ato, o lote, o desconto ou o plano.
Ato ≥ percentual mínimo: ligar automaticamente o botão "Entrada à vista". Não há diferença a parcelar.
Ato < percentual mínimo:
desligar automaticamente o botão "Entrada à vista";
calcular a diferença: (valor do lote × % mínimo) − valor do Ato;
dividir essa diferença pelo número de vezes informado no campo da tela (nº de parcelas da entrada) e mostrar o valor de cada parcela da entrada;
se o nº de vezes não estiver preenchido, pedir o preenchimento antes de gerar o orçamento;
mostrar um aviso discreto, por exemplo: "Ato abaixo de 3% – diferença de R$ X parcelada em N vezes de R$ Y".
Recalcular o saldo a financiar e os planos já considerando o Ato e as parcelas da entrada.
Levar a mesma regra para o preenchimento da proposta do Unique a partir do orçamento, para os valores saírem iguais no PDF.
Nos demais loteamentos, essa regra não se aplica. O orçamento continua funcionando como hoje.
4. Perfis e planos
Incluir as funções novas nos perfis de acesso (Gerente, Supervisor, Corretor e SDR) e nos planos:
edição do "Percentual mínimo de entrada": só Gerente;
"Limpar filtros" e a regra de entrada do orçamento: todos os perfis que já acessam essas telas.
5. Limpeza
Ao terminar, apagar todos os dados criados para teste durante esta implementação (loteamentos, orçamentos, clientes, propostas e quaisquer registros de teste), mantendo só os dados reais.

Decisões do usuário (substituem o texto acima onde houver conflito):
- Base do % do Ato: MANTER sobre o valor do lote SEM desconto, como hoje (não "com desconto").
- Ato ≥ % mínimo: o botão À VISTA liga sozinho, e o corretor pode desligar manualmente.
- Edição do "Percentual mínimo de entrada": Gerente E Administrador.
- O % mínimo do cadastro do Unique (3%) deve ser a mesma referência já usada hoje pela regra do Ato Urba (não criar duas regras divergentes).
- Regra permanente: fazer nas duas plataformas (web e app mobile).

## Nova rodada: Unique – sem acréscimo de 0,5% no parcelamento da diferença do Ato
Pedido do usuário (verbatim):
1. Acréscimo de 0,5% no parcelamento da entrada
Na tela Novo Orçamento e no preenchimento da proposta, quando o loteamento for o Residencial Unique:
Ato abaixo do percentual mínimo de entrada (3%): não aplicar o acréscimo de 0,5% no parcelamento da entrada. A diferença (valor do lote × 3% − valor do Ato) é dividida em partes iguais pelo número de vezes informado na tela, sem nenhum acréscimo.
Ato igual ou acima de 3%: a regra dos 0,5% continua como está hoje, nos casos em que já era aplicada.
O saldo a financiar, os planos e o resumo do orçamento devem refletir o valor sem o acréscimo.
O PDF da proposta deve sair com os mesmos valores do orçamento.
Nos demais loteamentos, nada muda.
2. Perfis e planos
Se esse ajuste criar alguma função ou parâmetro novo, incluir nos perfis de acesso (Gerente, Supervisor, Corretor e SDR) e nos planos, seguindo as mesmas permissões que a tela Novo Orçamento já tem.
3. Limpeza
Ao terminar, apagar todos os dados criados para teste durante esta implementação (orçamentos, clientes, propostas e quaisquer registros de teste), mantendo só os dados reais.
Observação do usuário: "Escrevi o item 1 entendendo que a regra dos 0,5% continua valendo quando o Ato for de 3% ou mais."
- Contexto: a base do % do Ato continua sendo o valor do lote SEM desconto (o "valor do lote × 3%" segue essa base já decidida).
- Regra permanente: fazer nas duas plataformas (web e app mobile).

## Nova rodada: Unique – parcelamento da entrada sempre "quantidade × valor único"
Pedido do usuário (verbatim):
Faça o seguinte ajuste na tela NOVO ORÇAMENTO do UNIQUE (URBA). Não alterar os demais loteamentos.
1. PARCELAMENTO DA DIFERENÇA ATÉ 3% – EXIBIR "QUANTIDADE × VALOR"
Problema: quando há parcelamento da entrada e o Ato Urba é menor que 3%, o parcelamento da diferença até 3% aparece dividido em duas linhas (ex.: "3 × R$ 499,98 + 1 × R$ 499,96"). O correto é aparecer a QUANTIDADE DE PARCELAS INFORMADA NO CAMPO × UM ÚNICO VALOR (ex.: "4 × R$ 499,98").
Corrigir para que:
- Todas as parcelas da diferença até 3% tenham o MESMO valor: valor da parcela = diferença ÷ nº de parcelas informado, arredondado a 2 casas decimais.
- A exibição seja sempre "{nº de parcelas do campo} × {valor da parcela}", em uma única linha, na tela, na memória de cálculo, no PDF, na impressão e na proposta.
- NÃO criar parcela com valor diferente para ajustar centavos. A pequena diferença de arredondamento (nº de parcelas × valor da parcela − diferença) é compensada no SALDO A FINANCIAR, que é calculado com o total efetivamente parcelado (nº de parcelas × valor da parcela).
- A mesma regra vale para as parcelas do acréscimo da entrada parcelada (0,5%) e para qualquer outro parcelamento da entrada do Unique: sempre "quantidade × valor único".
- Na lista de vencimentos, cada parcela aparece com o mesmo valor e a sua data.
Testes (lote R$ 199.990,00; Ato Urba 2%; diferença de 1% = R$ 1.999,90):
- Entrada em 2x → "2 × R$ 999,95".
- Entrada em 3x → "3 × R$ 666,63".
- Entrada em 4x → "4 × R$ 499,98".
- Entrada em 6x → "6 × R$ 333,32".
- Em todos os casos, a quantidade exibida é igual à do campo, há uma única linha e o saldo a financiar considera o total efetivamente parcelado (ex.: em 4x, R$ 1.999,92).
FINALIZAÇÃO
- Inclua o ajuste nos perfis de acesso (todos os perfis com acesso ao orçamento e à proposta) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (orçamentos e propostas de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe e os demais dados reais já cadastrados.
- Regra permanente: fazer nas duas plataformas (web e app mobile) — verificar também a exibição no app.

## Nova rodada: Nota dos 0,5% (Unique) e Reserva com/sem cliente (todos os loteamentos)
Pedido do usuário: "Explicar no Orçamento: Adicione no orçamento uma nota curta explicando por que os 0,5% não se aplicam abaixo de 3%"

Item 1 do pedido (parcelas "quantidade × valor único" no Unique) JÁ FOI ENTREGUE na rodada anterior; apenas confirmar com os testes abaixo que continua correto (2x → 2 × R$ 999,95; 3x → 3 × R$ 666,63; 4x → 4 × R$ 499,98 com total parcelado R$ 1.999,92; 6x → 6 × R$ 333,32).

Pedido do usuário (verbatim):
2. RESERVA DE LOTE COM OU SEM CLIENTE – PRAZOS DIFERENTES (TODOS OS LOTEAMENTOS)
- Ao reservar um lote (reserva simples, com prazo), o corretor pode:
  - RESERVAR SEM CLIENTE: sem informar o nome do cliente; ou
  - RESERVAR COM CLIENTE: escolhendo um cliente já cadastrado (lista do cadastro único, ativos como Cliente).
- Cada tipo tem um PRAZO DIFERENTE, parametrizável em Configurações (por loteamento/subdivisão), substituindo o prazo único de reserva simples:
  - Prazo da reserva SEM cliente: padrão 30 minutos.
  - Prazo da reserva COM cliente cadastrado: padrão 2 horas.
  - Os prazos podem ser informados em minutos ou horas.
- Durante uma reserva SEM cliente, o corretor pode VINCULAR um cliente cadastrado ao lote; a reserva passa a ser COM cliente e o prazo é recalculado para o prazo com cliente, contado a partir do momento da vinculação.
- Ao vencer o prazo, o lote volta automaticamente para Disponível (regra já existente) e o corretor é avisado; avisar também antes de vencer (padrão: 10 minutos antes na reserva sem cliente e 30 minutos antes na reserva com cliente, parametrizável).
- No card do lote no espelho (amarelo), mostrar o tipo e o tempo restante: "Reservado sem cliente – vence em 25 min" ou "Reservado – {NOME DO CLIENTE} – vence em 1h40".
- Se o contrato for emitido dentro do prazo, a reserva vira "Reservado – contrato emitido" (sem prazo), como já ocorre; para emitir contrato, o cliente é obrigatório.
- As duas reservas contam no limite de reservas simultâneas do corretor (regra já existente, com reserva extra mediante autorização do gerente).
- Só o GERENTE pode prorrogar uma reserva (regra já existente).
- Registrar no histórico do lote e da reserva: tipo (com ou sem cliente), cliente vinculado, horário de início, vinculação e vencimento.
Testes:
- Reservar um lote sem cliente → card mostra "Reservado sem cliente" com contagem de 30 minutos; ao vencer, o lote volta a Disponível.
- Reservar um lote com cliente cadastrado → card mostra o nome do cliente e prazo de 2 horas.
- Reservar sem cliente e, aos 10 minutos, vincular um cliente → o prazo passa a ser de 2 horas a partir da vinculação.
- Alterar em Configurações os prazos para 45 minutos e 3 horas → novas reservas usam os novos prazos.
FINALIZAÇÃO
- Inclua os ajustes e os novos parâmetros de prazo de reserva nos perfis de acesso (ADMINISTRADOR define os prazos de reserva com e sem cliente e os avisos; GERENTE prorroga reservas; CORRETOR reserva com ou sem cliente e vincula cliente à reserva; todos os perfis com acesso ao orçamento e à proposta veem o parcelamento corrigido) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (orçamentos, propostas e reservas de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe e os demais dados reais já cadastrados.
- Regra permanente: fazer nas duas plataformas (web e app mobile).
- Reforço do usuário: "os prazos de vencimento da reserva devem ser parametrizaveis" (já contemplado acima: prazos com e sem cliente e antecedência dos avisos editáveis em Configurações, por loteamento/subdivisão, em minutos ou horas; nada fixo no código).
- Regras adicionais do usuário (verbatim): "se houver mudança dos parametros dos prazos, isso não impacta nas reservas que já estão rodando, a reserva de um mesmo lote para o mesmo corretor só pode ser renovada com a justificativa ao gerente que pode aprovar ou não"
  - Ou seja: reservas em andamento mantêm o prazo com que foram criadas (ou vinculadas); a nova configuração vale só para reservas novas.
  - Quando a reserva vence (ou termina), o MESMO corretor só pode reservar de novo o MESMO lote enviando uma justificativa ao gerente, que aprova ou recusa. Registrar no histórico.

## Nova rodada: Painel de Reservas e Plano Fácil parametrizado em qualquer prazo (Unique)
Pedido do usuário: "Painel de Reservas: Mostre ao gerente as reservas que estão vencendo, por corretor, com o tempo restante"

Pedido do usuário (verbatim):
Faça o seguinte ajuste na tela NOVO ORÇAMENTO do UNIQUE (URBA). Não alterar os demais loteamentos.
1. PLANO FÁCIL PARAMETRIZADO
- Em Configurações do Unique, os dados do Plano Fácil devem ser PARÂMETROS editáveis pelo ADMINISTRADOR (já cadastrar com os valores atuais):
  - Quantidade de parcelas do Plano Fácil: 24
  - Valor da parcela do Plano Fácil: R$ 1.299,00
  - Taxa do Plano Fácil: 0,65% a.m.
- O sistema não pode ter esses valores fixos no código: todos os cálculos, textos da tela, quadro de planos, memória de cálculo, PDF, impressão e proposta devem ler os parâmetros (ex.: se o valor mudar para R$ 1.399,00, tudo passa a mostrar e calcular "24 × R$ 1.399,00").
- Toda alteração dos parâmetros fica no histórico (valor anterior, valor novo, quem alterou e quando); orçamentos e propostas já emitidos mantêm os valores da época.
2. PLANO FÁCIL EM QUALQUER PLANO/PRAZO
- Esta regra SUBSTITUI a anterior ("Plano Fácil só no plano 24 + 156").
- Com a chave "Plano Fácil" LIGADA, o Plano Fácil passa a valer para QUALQUER plano/prazo do Unique (36, 48, 60, 120, 156, 180 ou o prazo informado no campo "Prazo Máximo 180"), e TODOS os planos do quadro/lista devem aparecer calculados com o Plano Fácil.
- Com a chave DESLIGADA, todos os planos aparecem sem Plano Fácil (como hoje).
- Cálculo com Plano Fácil ligado, para cada plano:
  1) Saldo a financiar = (regra do saldo já implementada) − total do Plano Fácil (quantidade de parcelas × valor da parcela, dos parâmetros).
  2) Capitalização mensal do saldo durante o período da entrada (nº de parcelas da entrada parcelada + quantidade de parcelas do Plano Fácil), à taxa do Plano Fácil.
  3) Financiamento: o PRAZO DO PLANO escolhido é o número de parcelas do financiamento após as parcelas do Plano Fácil (ex.: plano 36 → 24 × R$ 1.299,00 + 36 parcelas do financiamento).
  4) Taxa do financiamento com Plano Fácil ligado: a taxa do Plano Fácil (parâmetro, atual 0,65% a.m.) em qualquer prazo.
- O quadro de planos mostra, para cada plano: "{qtd} × {valor do Plano Fácil} + {prazo} × {valor da parcela}".
- A chave continua mantendo o estado ao recalcular (regra já implementada).
Testes (lote R$ 199.990,00; sem desconto; Ato Urba 3% à vista; sem entrada parcelada; Plano Fácil ligado; parâmetros atuais):
- Plano 156 → 24 × R$ 1.299,00 + 156 × R$ 1.824,41 (valor já validado).
- Plano 36 → 24 × R$ 1.299,00 + 36 × R$ 5.577,83.
- Plano 48 → 24 × R$ 1.299,00 + 48 × R$ 4.341,55.
- Desligar a chave → todos os planos voltam a ser calculados sem Plano Fácil, cada um com a taxa da sua faixa de prazo.
- Alterar o valor da parcela do Plano Fácil em Configurações → novos orçamentos mostram e calculam com o novo valor.
FINALIZAÇÃO
- Inclua os ajustes e os parâmetros do Plano Fácil nos perfis de acesso (ADMINISTRADOR edita quantidade, valor e taxa do Plano Fácil; todos os perfis com acesso ao orçamento e à proposta usam a chave) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (orçamentos e propostas de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe e os demais dados reais já cadastrados.
- Regra permanente: fazer nas duas plataformas (web e app mobile). Se os valores de teste esperados não baterem com a regra descrita, reportar a diferença em vez de forçar.
- CORREÇÃO do usuário (verbatim, substitui o item 2.4 acima): "a taxa do plano facil deve ser a mesma que aplicada pelo prazo de financiamento"
  - Ou seja: com Plano Fácil ligado, a taxa do financiamento de cada plano é a da faixa de prazo já configurada (hoje 1–36: 0%; 37–48: 0,5%; 49–180: 0,6%), e não 0,65% fixo.
  - Assumido até o usuário dizer o contrário: a capitalização do saldo durante o período da entrada + Plano Fácil usa essa mesma taxa da faixa do plano.
  - Com isso, os valores esperados dos testes (156/36/48) podem mudar: reportar os novos valores calculados em vez de forçar os antigos.
  - CONFIRMADO pelo usuário (resposta A): durante as parcelas do Plano Fácil (e da entrada parcelada), o saldo é capitalizado pela mesma taxa da faixa de prazo do plano.
  - DECISÃO do usuário: "Manter 0,65% só no 24 + 156, igual à tabela da Urba". Ou seja: com Plano Fácil ligado, o plano 24 + 156 usa a "Taxa do Plano Fácil" (parâmetro, 0,65%) no financiamento e na capitalização, batendo com a tabela impressa (lote 01/14 → 156 × R$ 1.824,41). Todos os outros prazos com Plano Fácil usam a taxa da faixa de prazo. O campo "Taxa do Plano Fácil" volta a ser usado (só no 156).

## Nova rodada: Prazo na aprovação, Aviso ao gerente e Filtros nas listas
Pedidos do usuário (verbatim):
- "Prazo na Aprovação: Deixe o gerente escolher um prazo menor ao aprovar a renovação de uma reserva"
- "Aviso ao Gerente: Avise o gerente no celular quando uma reserva da equipe estiver prestes a vencer"
- "Filtros nas Listas: Adicione filtros de situação e período, com "Limpar filtros", em Orçamentos, Propostas e Reservas"
- Contexto: hoje a renovação aprovada começa com o prazo cheio; o aviso no celular é push (no iPhone pelo app depende do Expo Project ID, ainda não fornecido); o botão "Limpar filtros" já existe nas outras listas.
- Regra permanente: fazer nas duas plataformas (web e app mobile). Apagar os dados de teste ao final, mantendo o ADMINISTRADOR, os 11 corretores reais e os dados reais.

## Correção: taxa do Plano Fácil igual ao simulador da Urba (Unique)
Referência: print do simulador da Urba enviado pelo usuário (lote R$ 199.990,00; valor proposta R$ 179.991,00 = desconto 10%; entrada 10% = R$ 19.999,00; Valor do sinal (Ato) R$ 21.039; comissão 5% = R$ 8.999,55; Plano Fácil 24 × R$ 1.299,00; Valor financiamento R$ 118.776,45; 36 parcelas; taxa 0,65%; fórmula =SE(H31="Plano Fácil";0,65%;…); resultado: parcelas 26 em diante = R$ 4.335,41).
DECISÃO do usuário: "Igual ao simulador da Urba: 0,65% em todos os prazos" + "mas essa informação deve ser parametrizavel".
- Com Plano Fácil ligado, TODOS os prazos usam a "Taxa do Plano Fácil" (parâmetro, hoje 0,65%) na capitalização do saldo durante a entrada + Plano Fácil e nas parcelas do financiamento. Substitui a regra anterior (taxa da faixa; 0,65% só no 156).
- Tudo parametrizável pelo ADMINISTRADOR em Configurações do Unique (taxa do Plano Fácil e a forma de aplicar), com histórico; nada fixo no código.
- Teste obrigatório: reproduzir o simulador com Ato R$ 21.039,00 → saldo R$ 118.776,45 → 24 × R$ 1.299,00 + 36 × R$ 4.335,41. O 24 + 156 do lote 01/14 deve continuar batendo com a tabela impressa (156 × R$ 1.824,41).
- Fazer nas duas plataformas; apagar dados de teste.

## Nova rodada: Entrada pretendida pelo cliente – abater ou não a comissão (Unique)
Pedido do usuário (verbatim):
1. ENTRADA PRETENDIDA PELO CLIENTE – ABATER OU NÃO A COMISSÃO DA IMOBILIÁRIA
- REGRA: a comissão da imobiliária NÃO faz parte do valor da Urba; é sempre uma cobrança SEPARADA (5% × valor com desconto), paga à imobiliária.
- Incluir o campo "Entrada pretendida pelo cliente (R$)", para o corretor informar o valor que o cliente quer dar de entrada (ex.: R$ 19.999,00), maior que a entrada predefinida.
- Ao lado do campo, incluir o botão liga/desliga "Abater a comissão da imobiliária deste valor", que define como o valor informado é lido:
  DESLIGADO (PADRÃO) – o valor informado é SOMENTE da Urba:
  - Ato Urba = entrada pretendida.
  - Comissão da imobiliária cobrada SEPARADAMENTE, além do valor informado.
  - Total que o cliente paga no ato = Ato Urba + comissão da imobiliária (pagamentos separados).
  LIGADO – o valor informado é o TOTAL que o cliente tem para dar, e a comissão da imobiliária sai de dentro dele:
  - Comissão da imobiliária = 5% × valor com desconto (continua cobrada separadamente, apenas sai deste total).
  - Ato Urba = entrada pretendida − comissão da imobiliária.
  - Como o desconto depende da faixa do Ato Urba e a comissão depende do desconto, calcular de forma iterativa: testar a faixa de desconto, calcular a comissão e o Ato Urba, e confirmar que o Ato Urba cai na mesma faixa; se não cair, repetir com a faixa correta.
  - Total que o cliente paga no ato = valor informado (dividido em Ato Urba + comissão, pagos separadamente).
- Em qualquer posição do botão, o quadro mostra a Urba e a imobiliária em linhas separadas, cada uma com seu valor e forma de pagamento.
- Os campos Ato Urba (% e R$), Desconto Urba (faixas 3%, 4%, 5% e 10%, só com À VISTA ligado), comissão, entrada total, entrada da loteadora, entrada da imobiliária, saldo a financiar e planos são recalculados na hora ao mudar o valor ou a posição do botão, sem recarregar a tela (regra já implementada).
- O botão mantém o estado ao recalcular e só muda pelo operador ou ao entrar novamente na tela (mesma regra dos botões À VISTA e Plano Fácil).
- Mostrar no quadro "Entrada — composição e parcelas" a indicação "Entrada pretendida: R$ X (somente Urba)" ou "(comissão abatida deste valor)".
- Levar a informação para a memória de cálculo, o PDF, a impressão e a proposta.
Testes (lote R$ 199.990,00; À VISTA ligado; entrada pretendida R$ 19.999,00):
- Botão DESLIGADO (padrão) → Ato Urba R$ 19.999,00 (10%) → Desconto Urba 10% (R$ 19.999,00); comissão da imobiliária R$ 8.999,55 cobrada à parte; total no ato R$ 28.998,55.
- Botão LIGADO → Ato Urba R$ 10.499,47 (5,25%) → Desconto Urba 5% (R$ 9.999,50); comissão da imobiliária R$ 9.499,53; total no ato R$ 19.999,00.
- Alternar o botão várias vezes → os valores mudam na hora, sem recarregar a tela.
- Contexto: só Unique; demais loteamentos não mudam. Regra permanente: web e app mobile; incluir nos perfis de acesso (todos que acessam orçamento/proposta); apagar dados de teste ao final mantendo ADMINISTRADOR, 11 corretores reais e dados reais.

## Correção: entrada pretendida pelo próprio campo Ato Urba (Unique)
Pedido do usuário (verbatim): "o valor deve ser informado no campo ato urba que pode ser % ou valor, não é necessario criar outro campo para entrar com o valor e a chave sobre a comissão deve ficar abaixo do ato urba"
- Remover o campo separado "Entrada pretendida pelo cliente (R$)". O valor é digitado no próprio campo Ato Urba, em % ou em R$, como já funciona hoje.
- A chave "Abater a comissão da imobiliária deste valor" fica logo abaixo do campo Ato Urba.
- Chave DESLIGADA (padrão): o valor digitado no Ato Urba é só da Urba; comissão cobrada à parte (como hoje).
- Chave LIGADA: o valor digitado no Ato Urba é o total que o cliente tem; a comissão sai de dentro dele e o Ato Urba efetivo = valor digitado − comissão, com o cálculo iterativo das faixas de desconto já feito.
- O campo Ato Urba deixa de ser bloqueado (não há mais campo separado).
- Mantém-se tudo o mais da rodada anterior: quadro com a indicação "(somente Urba)" / "(comissão abatida deste valor)", memória, PDF, impressão, proposta, chave mantendo o estado.
- Mesmos testes da rodada anterior, digitando R$ 19.999,00 no Ato Urba: desligada → Ato R$ 19.999,00, comissão R$ 8.999,55 à parte, total R$ 28.998,55; ligada → Ato R$ 10.499,47 (5,25%), desconto 5%, comissão R$ 9.499,53, total R$ 19.999,00. Testar também digitando em %.
- Web e app mobile; apagar dados de teste.

## Nova rodada: título dos planos com Plano Fácil ligado (Unique)
Pedido do usuário (verbatim):
Faça o seguinte ajuste na tela NOVO ORÇAMENTO do UNIQUE (URBA). Não alterar os demais loteamentos.
1. TÍTULO DOS PLANOS COM O PLANO FÁCIL LIGADO
- O título de cada plano continua sempre o mesmo, só com o prazo: "24x", "36x", "48x", "60x", "120x", "156x", "180x" (e o prazo informado no campo "Prazo Máximo 180").
- Com a chave "Plano Fácil" LIGADA, NÃO alterar o título: apenas acrescentar, logo ABAIXO do título de cada plano, a linha "+ Plano Fácil".
- Com a chave DESLIGADA, a linha "+ Plano Fácil" não aparece.
- Retirar do título o texto "{qtd} × {valor do Plano Fácil} + {prazo} × {valor}". O detalhamento do Plano Fácil (quantidade × valor da parcela) e das parcelas do financiamento continua aparecendo no corpo/detalhe do plano, abaixo do título.
- Aplicar o mesmo padrão no quadro de comparação de planos, na memória de cálculo, no PDF, na impressão e na proposta.
Exemplo com a chave ligada:
  36x
  + Plano Fácil
  (detalhe: 24 × R$ 1.299,00 + 36 × R$ 5.577,83)
Teste:
- Ligar o Plano Fácil → todos os planos mantêm o título ("36x", "48x"...) e mostram "+ Plano Fácil" logo abaixo; desligar → a linha some.
FINALIZAÇÃO
- Inclua o ajuste nos perfis de acesso (todos os perfis com acesso ao orçamento e à proposta) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (orçamentos e propostas de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe e os demais dados reais já cadastrados.
- Observação: o valor do exemplo (R$ 5.577,83) é só ilustrativo; os valores das parcelas continuam vindo do cálculo atual (0,65% em todos os prazos com Plano Fácil). Não alterar cálculos.
- Regra permanente: web e app mobile.

## Nova rodada: quando a chave "Abater a comissão" pode ser ligada (Unique)
Pedido do usuário (verbatim):
1. BOTÃO "ABATER A COMISSÃO DA IMOBILIÁRIA DESTE VALOR" – QUANDO PODE SER LIGADO
- O botão só fica DISPONÍVEL para ser ligado quando as duas condições forem atendidas:
  1) o campo "Entrada pretendida pelo cliente (R$)" estiver preenchido com valor; e
  2) o valor informado for MAIOR que a maior entrada por percentual, que é 10% do valor do lote sem desconto (faixa máxima do Ato Urba).
     Ex.: lote R$ 199.990,00 → o botão só habilita com entrada pretendida acima de R$ 19.999,00.
- Fora dessas condições, o botão fica DESLIGADO e DESABILITADO (acinzentado), com a dica "Disponível quando a entrada pretendida for maior que 10% do valor do lote (R$ X)".
- Se o botão estiver ligado e o valor for apagado ou reduzido para 10% ou menos, o botão desliga e desabilita sozinho e os valores são recalculados com a comissão cobrada à parte.
- O limite de 10% vem da faixa máxima de Ato Urba cadastrada em Configurações (se a faixa máxima mudar, o limite muda junto).
Testes (lote R$ 199.990,00):
- Campo de entrada pretendida vazio → botão desabilitado.
- Entrada pretendida R$ 19.999,00 (igual a 10%) → botão desabilitado.
- Entrada pretendida R$ 25.000,00 (acima de 10%) → botão habilitado; ligar → a comissão é abatida do valor.
- Com o botão ligado, alterar a entrada pretendida para R$ 15.000,00 → o botão desliga e desabilita sozinho e os valores são recalculados.
FINALIZAÇÃO
- Inclua o ajuste nos perfis de acesso (todos os perfis com acesso ao orçamento e à proposta) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (orçamentos e propostas de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe e os demais dados reais já cadastrados.
Interpretação (decisão anterior do usuário: "o valor deve ser informado no campo ato urba que pode ser % ou valor, não é necessario criar outro campo"): NÃO recriar o campo separado. "Entrada pretendida" = valor digitado no campo Ato Urba (em R$ ou %, convertido para R$ sobre o valor do lote sem desconto). A chave (abaixo do Ato Urba) só habilita quando esse valor for > 10% (faixa máxima) do valor do lote sem desconto; dica com "Ato Urba" no lugar de "entrada pretendida" se fizer mais sentido na tela. Isso substitui o teste anterior "R$ 19.999,00 com a chave ligada" (agora fica desabilitado). Web e app mobile.

## Ajuste: quadro de parcelas sem o total no app mobile
Pedido do usuário (verbatim): "no quadro de parcelas não incluir o valor total do financiamento na versão mobile"
- Só no app mobile: retirar do quadro de parcelas (lista de planos) o valor total do financiamento/plano. A web continua como está.

## Nova rodada (ETAPA 1 de 2): Unique 180x/limpeza, Chave Pix, Mensagens para Equipe, Mensagens para Clientes, Extração
Contexto: o app já está publicado em produção (https://luh-imoveis.emergent.host); trabalhamos no preview. Regra permanente: web e app mobile. Apagar dados de teste ao final mantendo ADMINISTRADOR, os 11 corretores reais, a gerente real LUCIANA ALENCAR VENANCIO e os dados reais.
Itens desta etapa (verbatim do usuário): 7, 9, 10, 11 e 12. Os itens 1–6 e 8 (Integrações/Asaas/boletos/comissões/contas a pagar) ficam para a ETAPA 2 — NÃO construir agora.

7. CHAVE PIX NO CADASTRO DO CORRETOR
- No cadastro do corretor (e de supervisor, gerente e SDR que recebem comissão), incluir os campos: tipo da chave Pix (CPF, CNPJ, e-mail, telefone, aleatória) e chave Pix, com nome do titular.
- Validar o formato conforme o tipo; o titular deve ser o próprio corretor (CPF/CNPJ do cadastro).
- Só o próprio corretor (em Meu perfil) e o GERENTE MASTER podem alterar a chave; toda alteração gera notificação ao gerente e fica no histórico.

9. ROTINA DE ENVIO DE MENSAGENS PARA OS CORRETORES
- Criar a tela "Mensagens para a Equipe" (GERENTE MASTER/ADMINISTRADOR e GERENTE), para cadastrar mensagens automáticas enviadas aos corretores no app (painel/sino) e por push.
- Cada mensagem tem:
  - Título e texto (com variáveis: {NOME}, {PRIMEIRO_NOME}, {DATA}, {EQUIPE}) e uma ou mais FOTOS/imagens.
  - DESTINATÁRIOS: todos os corretores; corretores específicos (seleção de um ou mais); ou por equipe/gerente/supervisor/perfil (Corretor, SDR, Supervisor, Gerente).
  - HORÁRIO de envio.
  - TIPO DE AGENDAMENTO:
    - ANIVERSÁRIO: enviada automaticamente no dia do aniversário de cada corretor, pela data de nascimento do cadastro (só para o aniversariante; opção de avisar também a equipe "Hoje é aniversário de {NOME}").
    - DATAS MARCADAS NO CALENDÁRIO: o usuário marca um ou mais dias em um calendário (ex.: 05/12, 20/12, 31/12).
    - DIA DO MÊS: todo mês no(s) dia(s) escolhido(s) (ex.: todo dia 1 e 15). Se o mês não tiver o dia (ex.: 31), enviar no último dia do mês.
    - DIA DA SEMANA: toda semana no(s) dia(s) marcado(s) (ex.: toda segunda-feira).
    - ÚNICA: uma data e hora específicas, ou "enviar agora".
  - Período de vigência (data de início e, opcionalmente, de fim) e status ativa/pausada.
- Modelos já cadastrados e ativos (editáveis, com espaço para foto):
  - Aniversário: "Feliz aniversário, {PRIMEIRO_NOME}! Toda a equipe da LUH Imóveis deseja um ano de muitas conquistas e vendas!"
  - Natal (24/12) e Ano Novo (31/12) para toda a equipe.
- Botão "Pré-visualizar" e "Enviar teste para mim".
- Opção de enviar também por WhatsApp: gera a lista de envio com a mensagem e a foto prontas para cada destinatário (o gerente clica para abrir cada conversa), sem envio automático.
- Histórico de envios: mensagem, destinatários, data/hora, entregue e lida por cada corretor.
- Corretor inativo ou sem data de nascimento não recebe; o cadastro sem data de nascimento aparece com aviso na lista de aniversariantes.

10. ROTINA DE MENSAGENS PARA OS CLIENTES (PROMOÇÕES, ANIVERSÁRIO E DATAS COMEMORATIVAS)
- Criar a tela "Mensagens para Clientes", disponível para GERENTE MASTER/ADMINISTRADOR, GERENTE e também para os CORRETORES (cada corretor envia somente para os SEUS clientes; gerente e administrador podem enviar para todos).
- Cada mensagem tem:
  - TIPO: Promocional; Aniversário; Natal; Ano Novo; outras datas comemorativas (lista editável: Dia das Mães, Dia dos Pais etc.).
  - CONTEÚDO: texto (com variáveis {NOME_CLIENTE}, {PRIMEIRO_NOME}, {NOME_CORRETOR}, {TELEFONE_CORRETOR}, {LOTEAMENTO}) e uma ou mais FOTOS/imagens (upload ou da galeria dos empreendimentos), com link opcional (página pública do empreendimento ou do imóvel).
  - DESTINATÁRIOS: todos os clientes; clientes específicos; ou filtros (produto de interesse, situação no CRM, corretor responsável, cidade, leads encerrados por motivo, compradores de determinado loteamento).
  - AGENDAMENTO: as mesmas opções da rotina dos corretores (aniversário automático pela data de nascimento do cadastro; datas marcadas no calendário; dia do mês; dia da semana; única/enviar agora), com horário e vigência.
- Modelos já cadastrados e ativos (editáveis), com espaço para foto:
  - Aniversário: "Feliz aniversário, {PRIMEIRO_NOME}! A LUH Imóveis e {NOME_CORRETOR} desejam um ano cheio de realizações."
  - Natal: "{PRIMEIRO_NOME}, a LUH Imóveis deseja a você e sua família um Feliz Natal!" (envio em 24/12).
  - Ano Novo: "{PRIMEIRO_NOME}, que o novo ano traga muitas conquistas! Feliz Ano Novo da LUH Imóveis." (envio em 31/12).
- CANAIS:
  - E-mail: envio automático, com o texto e as fotos no corpo do e-mail.
  - WhatsApp: o sistema monta a lista de envio do dia com a mensagem pronta e a foto para cada cliente; o corretor/gerente clica para abrir cada conversa e enviar (sem envio automático). Deixar a estrutura preparada para, no futuro, conectar a API oficial do WhatsApp Business e enviar automaticamente.
  - Aviso no app ao corretor responsável: "Hoje é aniversário do seu cliente {NOME_CLIENTE}" com o botão para enviar a mensagem.
- CONSENTIMENTO (LGPD): no cadastro do cliente, incluir o campo "Aceita receber mensagens promocionais" (sim/não). Mensagens PROMOCIONAIS só vão para quem aceitou; aniversário e datas comemorativas seguem a mesma marcação. Toda mensagem tem a opção "não quero mais receber" (no e-mail, link de descadastro; no WhatsApp, texto final), que desmarca o consentimento automaticamente.
- Histórico de envios por mensagem e por cliente (data, canal, enviado por, entregue/aberto quando o canal permitir).

11. TELAS DE EXTRAÇÃO (EXPORTAÇÃO) – CLIENTES E LEADS
- Criar duas telas de extração: "Extração de Clientes" (cadastro único, ativos como Cliente e/ou Proprietário) e "Extração de Leads" (base de leads, inclusive encerrados).
- FILTROS:
  - Clientes: papel (Cliente, Proprietário, Ambos), produto de interesse, corretor responsável, cidade/bairro, estado civil, faixa de data de cadastro, mês de aniversário, situação de documentos (completo/pendente), comprou ou não (com produto e data), aceita mensagens promocionais.
  - Leads: status (Novo, Atribuído, Em atendimento, Agendado, Convertido, Perdido/Encerrado), motivo de encerramento, produto e tipo de imóvel de interesse, origem, corretor, SDR, roleta, situação no CRM, período de entrada, timer vencido ou não.
- COLUNAS: o usuário escolhe quais campos extrair (marcar/desmarcar) e a ordem; salvar modelos de extração para reutilizar.
- Pré-visualização na tela com total de registros antes de exportar.
- FORMATOS: Excel (.xlsx), CSV e PDF.
- PERMISSÕES:
  - GERENTE MASTER/ADMINISTRADOR: extrai toda a base.
  - GERENTE e SUPERVISOR: somente a base da sua equipe.
  - SDR: somente a base de leads (sem dados de clientes compradores).
  - CORRETOR: somente os próprios clientes e leads (parâmetro em Configurações: permitir ou não que corretores extraiam).
- PROTEÇÃO DE DADOS (LGPD):
  - Opção de mascarar CPF e documentos na extração (ex.: ***.456.789-**), ligada por padrão para quem não for GERENTE MASTER.
  - Registrar no histórico cada extração: quem extraiu, quando, filtros usados, quantidade de registros e formato.
  - Avisar o GERENTE MASTER (painel e push) quando houver extração acima de X registros (parametrizável, padrão 500).

12. TELA DE NOVO ORÇAMENTO DO UNIQUE – LIMPEZA E CORREÇÃO DO PLANO 180x
- Na seção "Entrada — composição e parcelas", retirar as duas últimas linhas: "Entrada da loteadora" e "Entrada da imobiliária".
- Retirar a informação de capitalização que aparece abaixo dos planos.
- Retirar da tela os blocos "Composição dos pagamentos", "Intermediação", "Total geral" e "Memória de cálculo".
- CORREÇÃO – PLANO 180x COM O PLANO FÁCIL: ao ligar o Plano Fácil, o plano 180x não aparece. Corrigir para que TODOS os planos continuem aparecendo com o Plano Fácil ligado, inclusive o 180x.
  - Com o Plano Fácil ligado, o prazo do plano passa a ser o PRAZO TOTAL: as parcelas do Plano Fácil (parâmetro, atual 24) mais as parcelas do financiamento, até completar o prazo do plano. Ex.: 180x + Plano Fácil = 24 × R$ 1.299,00 + 156 parcelas do financiamento; 120x + Plano Fácil = 24 + 96; 60x + Plano Fácil = 24 + 36.
  - Planos com prazo menor ou igual à quantidade de parcelas do Plano Fácil (ex.: 24x) não aparecem com o Plano Fácil ligado.
  - O prazo total nunca ultrapassa o Prazo Máximo das Configurações (180).
Notas do item 12: só Unique; "retirar da tela" = tela de Novo Orçamento (web e app); PDF/impressão/proposta não mudam salvo o novo prazo total. Este item SUBSTITUI a regra anterior em que o prazo do plano era o nº de parcelas do financiamento após o Plano Fácil. Taxa continua 0,65% em todos os prazos com Plano Fácil (parâmetro). Conferência esperada: 180x + Plano Fácil no lote 01/14 (Ato 3%, sem À VISTA) = 24 × R$ 1.299,00 + 156 × R$ 1.824,41 (tabela impressa).

## ETAPA 2 (aguardando — não construir ainda): Integrações, Asaas, Boletos, Webhook, Comissões, Contas a Pagar, Parâmetros, Área do corretor
Itens 1, 2, 3, 4, 5, 6 e 8 do pedido do usuário (texto completo a ser copiado quando a etapa começar).
- Decisões para a ETAPA 2: a LUH já tem conta ativa no Asaas; começar pelo ambiente Sandbox (testes).

## CORREÇÃO do usuário ao item 12 da ETAPA 1 (substitui a regra de "prazo total")
Pedido do usuário (verbatim):
1. CORREÇÃO – PRAZO DOS PLANOS COM O PLANO FÁCIL LIGADO
- A regra implementada (prazo do plano = prazo TOTAL, ex.: 180x = 24 + 156) está ERRADA e deve ser substituída.
- REGRA CORRETA: com o Plano Fácil ligado, o prazo do plano é o número de parcelas do FINANCIAMENTO, que vêm DEPOIS das parcelas do Plano Fácil:
  - 36x + Plano Fácil = 24 × R$ 1.299,00 + 36 parcelas do financiamento
  - 48x + Plano Fácil = 24 × R$ 1.299,00 + 48 parcelas
  - 156x + Plano Fácil = 24 × R$ 1.299,00 + 156 parcelas
  (quantidade e valor do Plano Fácil vêm dos parâmetros das Configurações)
- PRAZO MÁXIMO: o prazo total (parcelas do Plano Fácil + parcelas do financiamento) não pode passar do prazo máximo das Configurações (180). Com o Plano Fácil ligado:
  - aparecem somente os planos em que {qtd do Plano Fácil} + {prazo do plano} ≤ 180 (hoje, até 156x);
  - o plano 180x NÃO aparece (24 + 180 ultrapassa o máximo) – este comportamento está correto e deve ser mantido;
  - no campo "Prazo Máximo 180", com o Plano Fácil ligado, aceitar no máximo 180 − {qtd do Plano Fácil} (hoje, 156), com aviso.
- Exibição: título do plano só com o prazo ("36x", "156x") e a linha "+ Plano Fácil" abaixo (regra já implementada); no detalhe, "{qtd} × {valor do Plano Fácil} + {prazo} × {parcela}".
- Capitalização do saldo durante as parcelas da entrada parcelada + as parcelas do Plano Fácil, à taxa do Plano Fácil (regra já implementada); depois, Price no prazo do plano.
Testes (lote R$ 199.990,00; sem desconto; Ato Urba 3% à vista; sem entrada parcelada; Plano Fácil ligado):
- 36x → 24 × R$ 1.299,00 + 36 × R$ 5.577,83
- 156x → 24 × R$ 1.299,00 + 156 × R$ 1.824,41
- 180x → NÃO aparece.
- Informar 170 no campo "Prazo Máximo 180" com o Plano Fácil ligado → aviso de prazo acima do máximo (156).
- Desligar o Plano Fácil → todos os planos voltam a aparecer, inclusive o 180x, calculados sem Plano Fácil.
FINALIZAÇÃO
- Inclua a correção nos perfis de acesso (todos os perfis com acesso ao orçamento e à proposta) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (orçamentos e propostas de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe e os demais dados reais já cadastrados.
Nota: o resto do item 12 (retirar linhas/blocos da tela) continua valendo. Se o 36x não der R$ 5.577,83 com a regra atual de 0,65% (na rodada de títulos a tela mostrou 36 × R$ 5.369,79), NÃO forçar: reportar o valor calculado e a conta.
- ETAPA 2: chave do Asaas Sandbox já cadastrada como variável ASAAS_API_KEY (backend). Usar ambiente Sandbox (https://sandbox.asaas.com/api/v3). A tela de Integrações deve ler essa chave (mostrar mascarada/status); não pedir a chave em chat.

## Próxima rodada (depois da ETAPA 1): botões de foto, PDF e imagem só com ícone
Pedido do usuário (verbatim): "aonde tiver icone de foto, pdf e imagem, coloque so os icones sem descrição, centralizados e justificados"
- Regra permanente: web e app mobile.
- ETAPA 2 – pagamento de comissões (resposta do usuário, verbatim): "dia fixo e na sexta mas esse dia deve ser parametrizavel, e pagamento somente de apos 7 dias na proxima sexta"
  - Padrão: dia de pagamento = sexta-feira (parametrizável). Prazo de carência padrão = 7 dias (parametrizável): uma comissão liberada (cliente pagou) só entra no lote da primeira sexta que cair depois de completados 7 dias da liberação.
  - Confirmado pelo usuário (opção a): conta-se a carência a partir do pagamento do cliente e paga-se na sexta (dia configurado) SEGUINTE ao fim da carência. "o prazo para pagar que hoje é 7 dias deve ser parametrizavel tanbém" → carência em dias editável nas Configurações (padrão 7), assim como o dia da semana (padrão sexta).
  - Forma de pagamento (usuário, verbatim): "A e B, pode ser parametrizavel, para escolher o melhor momento para cada" → as duas formas disponíveis: manual com comprovante e Pix via Asaas (após aprovação do GERENTE MASTER); escolha parametrizável (padrão nas Configurações, podendo escolher no momento de pagar cada lote/corretor).
  - Desconto da nota (usuário, verbatim): "deve ser no pagamento o desconto do percentual da nota, percentual esse que deve ser parametrizavel também" → no pagamento da comissão, descontar o percentual da nota fiscal (padrão nas Configurações, editável); mostrar valor bruto, desconto da nota e valor líquido no lote, no extrato e no comprovante.
  - Percentual da nota: o MESMO para todos os corretores (um único parâmetro nas Configurações).
  - Momento da venda (usuário, verbatim): "no momento da emissão da proposta que é considerada a venda, já gerar os boletos da parte da imobiliaria conforme constante no contrato de intermediação, este contrato será emitido em todas as negociações para todos os produtos"
    → A venda = EMISSÃO da proposta (não esperar aprovação). Na emissão, gerar no Asaas os boletos da parte da imobiliária com os valores e vencimentos do contrato de intermediação LUH (que acompanha todas as propostas de todos os produtos). As fatias de comissão são geradas no mesmo momento, vinculadas a cada boleto.

## ETAPA 2 – TEXTO COMPLETO (construir somente depois da ETAPA 1 e da rodada dos ícones)
Ordem de precedência: o pedido B (mais recente, abaixo) SUBSTITUI o pedido A onde houver conflito. Em especial: boletos NÃO são gerados automaticamente na venda; a venda = APROVAÇÃO/EMISSÃO da proposta pelo gerente; o corretor NÃO solicita boleto (a função "Solicitar boleto" do item 8 do pedido A sai). Valem também as decisões já anotadas acima (Sandbox; ASAAS_API_KEY; sexta + carência 7 dias parametrizáveis, paga na sexta seguinte ao fim da carência; pagamento manual e Pix Asaas, escolha parametrizável; % da nota único e parametrizável descontado no pagamento).

### Pedido A (verbatim, itens 1–6 e 8 do pedido original)
1. ÁREA DE INTEGRAÇÕES (ACESSO SOMENTE DO GERENTE MASTER/ADMINISTRADOR)
- Criar no menu Configurações a área "Integrações", visível e acessível SOMENTE ao GERENTE MASTER (ADMINISTRADOR). Nenhum outro perfil vê ou acessa.
- PUSH: tela para configurar a integração das notificações push (chaves do serviço de push/Web Push, ativar/desativar, status da conexão) e botão "Enviar push de teste" para o próprio usuário.
- ASAAS: tela para configurar a conexão com o Asaas:
  - Ambiente: Sandbox (testes) ou Produção.
  - Chave de API do Asaas (armazenada criptografada; exibida mascarada após salvar).
  - URL do webhook gerada pelo sistema (para cadastrar no painel do Asaas) e token de autenticação do webhook.
  - Botão "Testar conexão" e status (conectado/erro), com data e hora do último retorno recebido.
- Log das integrações: chamadas ao Asaas e retornos do webhook (data, evento, cobrança, resultado), visível só nesta área.
2. BOLETOS DA ENTRADA DOS CLIENTES VIA ASAAS
- Ao concluir uma venda (proposta aprovada/emitida), o sistema gera no Asaas os boletos das parcelas da entrada que são pagas à IMOBILIÁRIA, conforme o plano da venda (valores e vencimentos já calculados):
  - Botânico: parcelas da intermediação.
  - Unique: comissão da imobiliária.
  - Reserva do Vale: parte da LUH IMÓVEIS na intermediação (a parte da IDEAL não é gerada pelo sistema, salvo configuração).
  - Vale do Sol e demais produtos: conforme a divisão da entrada da imobiliária nas Configurações.
- Em Configurações de cada produto, parâmetro "Gerar boletos no Asaas para": somente a parte da imobiliária (padrão) ou outras partes definidas pelo administrador.
- O cliente é criado/atualizado no Asaas com nome, CPF/CNPJ, e-mail, telefone e endereço do cadastro (sem duplicar se já existir).
- Boleto com opção de Pix no mesmo documento (boleto híbrido), multa e juros por atraso parametrizáveis em Configurações.
- Cada boleto fica vinculado à venda, à parcela, ao cliente e aos corretores da venda; aparece na ficha do cliente e da venda com status (Pendente, Pago, Vencido, Cancelado) e link do boleto.
- Envio ao cliente: por e-mail (pelo Asaas) e botão de WhatsApp com mensagem pronta e link do boleto.
- Cancelamento de venda/distrato cancela no Asaas os boletos ainda não pagos.
3. RETORNO DO ASAAS (WEBHOOK) – BAIXA DAS PARCELAS E LIBERAÇÃO DA COMISSÃO
- O sistema recebe os eventos do Asaas pelo webhook (com validação do token) e, para cada evento:
  - Pagamento recebido/confirmado → BAIXA automática da parcela (data e valor pagos), status "Pago", e LIBERA a comissão vinculada àquele boleto (item 4).
  - Pagamento vencido → marca a parcela como "Vencida" e avisa o corretor e o gerente (painel e push).
  - Estorno/chargeback/cancelamento → reverte a baixa e a comissão liberada (se a comissão ainda não foi paga, volta para "Prevista"; se já foi paga, gera um débito para desconto em comissão futura, com aviso ao gerente).
- Tratar eventos repetidos sem duplicar baixas (cada evento é processado uma única vez).
- O corretor e o gerente recebem notificação no painel e por push quando o cliente pagar ("{CLIENTE} pagou a parcela {N} – comissão liberada").
- Botão "Sincronizar com o Asaas" na área de integrações para buscar pagamentos que não chegaram pelo webhook.
4. COMISSÃO DOS CORRETORES GERADA PELAS VENDAS
- Ao concluir a venda, o sistema gera automaticamente os lançamentos de comissão de cada participante (corretor vendedor, corretor captador, supervisor e gerente, conforme os níveis ativos da estrutura da equipe), usando os percentuais/valores de comissão já parametrizados por produto.
- A comissão de cada participante é dividida na MESMA proporção das parcelas pagas pelo cliente à imobiliária: cada boleto gera a sua fatia de comissão, vinculada a ele.
- Uma fatia de comissão só é LIBERADA quando o boleto vinculado for pago pelo cliente (retorno do Asaas).
5. CONTAS A PAGAR – COMISSIONAMENTO DOS CORRETORES
- Criar a tela "Contas a Pagar – Comissões" (GERENTE MASTER/ADMINISTRADOR e financeiro), com os lançamentos por corretor e status:
  - Prevista: aguardando o pagamento do boleto pelo cliente.
  - Liberada: cliente pagou; entra no próximo dia de pagamento.
  - Agendada: incluída no lote do próximo dia de pagamento.
  - Paga: com data, forma de pagamento e comprovante anexado.
  - Cancelada/Estornada: com motivo.
- Filtros por corretor, venda, produto, status e período; totais por status; exportação para Excel/PDF.
- Lote de pagamento do dia: lista dos valores liberados por corretor, com a chave Pix de cada um, para conferência e aprovação do gerente.
- Pagamento: marcar como pago manualmente (anexando o comprovante) ou, opcionalmente, pagar via transferência Pix pelo Asaas para a chave Pix do corretor, somente após aprovação do GERENTE MASTER (parâmetro: pagamento manual ou via Asaas).
- Após o pagamento, o corretor recebe notificação (painel e push) com o valor e o comprovante.
6. PARÂMETROS DE PAGAMENTO DE COMISSÕES (CONFIGURAÇÕES)
- Dia(s) da semana para pagamento das comissões (ex.: toda sexta-feira).
- Data de corte: comissões liberadas até X dias/horas antes do dia de pagamento entram no lote; as demais vão para o lote seguinte.
- Valor mínimo para pagamento (abaixo disso, acumula para o próximo lote).
- Exigir aprovação do gerente para o lote (sim/não).
- Forma de pagamento padrão: manual ou Pix via Asaas.
- Retenções/descontos, se houver (ex.: impostos, débitos de estorno), parametrizáveis.
8. ÁREA DO CORRETOR – (substituído pelo pedido B: sem "Solicitar boleto"; mantém o EXTRATO DE COMISSÕES: previstas, liberadas, agendadas e pagas, com a venda e o boleto de origem, e a data prevista de pagamento; o corretor vê apenas os seus clientes, boletos e comissões.)

### Pedido B (verbatim, mais recente — prevalece)
Faça os seguintes ajustes no sistema Central de Vendas, válidos para TODOS os produtos:
1. FLUXO DA PROPOSTA: CORRETOR MONTA E ENVIA PARA APROVAÇÃO → APROVAÇÃO = VENDA
- O CORRETOR vai somente até a MONTAGEM DA PROPOSTA e o ENVIO PARA APROVAÇÃO:
  - Monta a proposta (cliente, lote, condições, parcelas da entrada editáveis – item 3, documentos) e clica em "Enviar para aprovação".
  - A proposta fica com status "Aguardando aprovação" e o lote em "Reservado – proposta em aprovação" (sem prazo, enquanto aguarda).
  - O corretor pode acompanhar o status, mas NÃO emite a proposta, NÃO gera parcelas, NÃO solicita nem gera boletos.
  - Enquanto estiver "Aguardando aprovação", o corretor pode cancelar o envio para corrigir; depois de aprovada, só o gerente altera.
- O GERENTE (ou GERENTE MASTER) recebe notificação no painel e por push, confere a proposta e:
  - APROVA → a proposta é EMITIDA (PDF/contratos gerados e enviados ao cliente pela rotina já existente) e a operação passa a ser VENDA (status "Venda – proposta emitida"); o lote vai para "Reservado – contrato emitido";
  - DEVOLVE para ajuste (com motivo) → volta ao corretor como "Em ajuste";
  - RECUSA (com motivo) → a proposta é cancelada e o lote volta a Disponível.
  - O corretor é notificado (painel e push) em cada decisão.
- Na APROVAÇÃO (emissão = venda), o sistema:
  - gera e grava TODAS as parcelas da venda (entrada da imobiliária, entrada da loteadora, plano de pagamento), com valores e vencimentos;
  - gera as comissões de cada participante como "Prevista" (itens 4 e 5);
  - NÃO gera boletos no Asaas neste momento. As parcelas da imobiliária ficam com status "Aguardando geração de boleto".
- Esta regra SUBSTITUI a anterior (boletos gerados automaticamente na conclusão da venda).
- A venda conta nos painéis e indicadores de vendas a partir da aprovação/emissão da proposta.
2. ROTINA DE APROVAÇÃO E GERAÇÃO DOS BOLETOS
- Criar a tela "Boletos a Gerar" (GERENTE MASTER/ADMINISTRADOR, GERENTE e financeiro), com as vendas/parcelas aguardando boleto, filtro por produto, corretor, data da venda e vencimento.
- Fluxo:
  1. Solicitação: o FINANCEIRO ou o GERENTE solicita a geração dos boletos de uma venda, escolhendo todas ou algumas parcelas. O CORRETOR não solicita boletos.
  2. Aprovação: o GERENTE (ou GERENTE MASTER) confere a venda e as parcelas e APROVA ou RECUSA (com motivo). Notificação no painel e por push a cada etapa.
  3. Geração: após a aprovação, o sistema gera os boletos no Asaas das parcelas aprovadas (regra de integração já existente) e envia o link ao corretor e ao cliente (e-mail e botão de WhatsApp).
- Opção em Configurações: gerar os boletos aprovados imediatamente ou X dias antes de cada vencimento (padrão: imediatamente).
- Parcelas editadas depois da aprovação voltam para "Aguardando aprovação".
- Histórico de cada parcela: quem solicitou, quem aprovou, quando o boleto foi gerado.
- A função "Solicitar boleto" da área do corretor é RETIRADA; o corretor passa a ACOMPANHAR os boletos das suas vendas pela tela "Minhas Vendas" (item 6) e o seu extrato de comissões.
3. PARCELAS DA ENTRADA DA IMOBILIÁRIA – EDITÁVEIS COM RECÁLCULO AUTOMÁTICO
- Ao informar a quantidade de parcelas da parte da imobiliária (ex.: 5x), o sistema divide igualmente, mas TODAS as parcelas são EDITÁVEIS (valor e data).
- Ao editar o valor de uma parcela, o sistema RECALCULA AUTOMATICAMENTE as parcelas SEGUINTES ainda não editadas, dividindo igualmente o saldo restante:
  - Ex.: parte da imobiliária R$ 4.500,00 em 5x → ao digitar R$ 500,00 na 1ª, as outras 4 ficam com R$ 1.000,00 cada.
  - Parcelas já editadas manualmente pelo usuário não são alteradas pelo recálculo (ficam destacadas); botão "Redistribuir igualmente" para desfazer as edições.
- CRÍTICA obrigatória: a SOMA de todas as parcelas deve ser exatamente igual ao valor da PARTE DA IMOBILIÁRIA. Enquanto não bater, mostrar a diferença (a mais ou a menos) em vermelho e bloquear salvar o orçamento e enviar a proposta para aprovação.
- Não permitir parcela com valor zero ou negativo; datas em ordem crescente, seguindo os dias de vencimento do produto (primeiro vencimento livre).
- Quando as parcelas forem iguais, exibir "{qtd} × {valor}"; quando forem diferentes, listar cada parcela com seu valor e data.
- Aplicar no orçamento, na proposta, nos contratos, no PDF e na impressão.
4. REGRAS DE COMISSÃO POR PRODUTO (CORRETOR, SUPERVISOR, GERENTE E DIRETOR)
- No cadastro de cada produto (loteamento/subdivisão/empreendimento e imóveis de terceiros), criar a seção "Regras de comissão", onde o GERENTE MASTER define a comissão de cada participante:
  - Corretor vendedor
  - Corretor captador (quando houver)
  - Supervisor
  - Gerente
  - Diretor
  - Imobiliária (o que resta)
- Para cada participante: tipo (percentual ou valor fixo) e base de cálculo (valor da venda, valor com desconto, valor da parte da imobiliária/intermediação ou valor efetivamente recebido).
- Validar que a soma das comissões dos participantes não ultrapasse a parte da imobiliária.
- Incluir o nível DIRETOR na estrutura hierárquica parametrizável (usa/não usa), acima do gerente, com cadastro, perfil de acesso e chave Pix, como os demais.
- Níveis não usados na estrutura ou não preenchidos na regra do produto não recebem comissão (a parte volta para a imobiliária).
- Já cadastrar a regra do BOTÂNICO: corretor 2,5%, gerente 0,5% e imobiliária 1,5% sobre o valor apurado (total da intermediação 4,5%); supervisor e diretor zerados até o GERENTE MASTER definir.
- Demais produtos: criar a seção em branco, para preencher.
- As comissões geradas na aprovação da proposta (item 1) e liberadas a cada boleto pago seguem a regra do produto da venda; venda já emitida mantém a regra da época.
5. CONTAS A PAGAR PARA TODOS OS PARTICIPANTES E PAGAMENTO EM LOTE
- Ao dividir as comissões da venda (item 4), gerar um lançamento em CONTAS A PAGAR para CADA participante que tiver comissão: corretor vendedor, corretor captador, supervisor, gerente e diretor (não só para o corretor).
- Cada lançamento segue o mesmo ciclo já existente: Prevista (aguardando o cliente pagar o boleto) → Liberada (boleto pago) → Agendada (no lote) → Paga; ou Cancelada/Estornada.
- Uma fatia de comissão de cada participante fica vinculada a cada boleto da imobiliária e só é liberada quando o cliente pagar aquele boleto.
- A tela "Contas a Pagar – Comissões" passa a mostrar todos os participantes, com filtro por função (Corretor, Captador, Supervisor, Gerente, Diretor), pessoa, venda, produto, status e período, e totais por função e por pessoa.
- ROTINA DE PAGAMENTO EM LOTE:
  - No dia de pagamento configurado (ou a qualquer momento, pelo GERENTE MASTER), o sistema monta o LOTE com todas as comissões LIBERADAS até a data de corte, de todos os participantes, agrupadas por pessoa (um valor total por pessoa, com o detalhe das vendas e boletos de origem).
  - O usuário pode marcar/desmarcar pessoas ou lançamentos antes de fechar o lote.
  - Aplicar no lote o valor mínimo, as retenções/descontos e os débitos de estorno parametrizados.
  - Aprovação do lote pelo GERENTE MASTER (conforme o parâmetro de aprovação já existente).
  - Pagamento do lote:
    - Manual: exportar o lote (Excel/PDF) com nome, função, chave Pix e valor de cada pessoa; depois anexar os comprovantes (por pessoa ou um único comprovante do lote) e marcar como pago.
    - Via Asaas (opcional): enviar as transferências Pix para as chaves de cada pessoa, somente após a aprovação; o retorno do Asaas marca cada pagamento como Pago ou com erro (pagamentos com erro voltam para Liberada).
  - Ao pagar, cada pessoa recebe notificação (painel e push) com o valor e o comprovante, e o extrato de comissões dela é atualizado.
  - Histórico dos lotes: número, data, quem aprovou, quem pagou, total, quantidade de pessoas e status de cada pagamento.
- Pessoa sem chave Pix cadastrada fica de fora do pagamento via Asaas, com aviso no lote para completar o cadastro.
- Supervisor, gerente e diretor também passam a ter a área "Meus Boletos e Comissões" com o seu extrato de comissões.
- VERIFICAÇÃO SEMANAL DE COMISSÕES PENDENTES (antes de cada pagamento):
  - Toda semana, no dia de pagamento (e sempre que um lote for montado), o sistema executa automaticamente a verificação "Comissões em atraso", ANTES de fechar o lote:
    1. Comissões LIBERADAS de semanas anteriores que ainda não foram pagas (não entraram em lote, foram desmarcadas ou ficaram de fora).
    2. Pagamentos de lotes anteriores com ERRO ou não confirmados.
    3. Pessoas com comissão liberada e sem chave Pix (que não puderam ser pagas).
    4. Boletos PAGOS no Asaas cuja comissão ainda está como "Prevista" (retorno do webhook não processado): o sistema sincroniza com o Asaas e libera essas comissões.
    5. Comissões abaixo do valor mínimo acumuladas há mais de X semanas (parametrizável).
  - Todas as pendências encontradas entram AUTOMATICAMENTE no lote da semana (marcadas com a etiqueta "Atrasada" e a data original de liberação), exceto as que dependem de ação (ex.: falta de chave Pix), que aparecem em destaque para resolver.
  - Exibir no topo do lote o quadro "Pendências de semanas anteriores", com quantidade, valor total e lista por pessoa; o lote só pode ser fechado depois que o usuário confirmar que revisou as pendências.
  - Enviar ao GERENTE MASTER (painel e push) o resumo da verificação: "X comissões em atraso, total R$ Y, de Z pessoas".
  - Relatório "Comissões em atraso" disponível a qualquer momento em Contas a Pagar, com filtro por pessoa, função e tempo de atraso.
6. PERFIL DO CORRETOR – MINHAS VENDAS
- Na área do corretor, criar a tela "Minhas Vendas", com TODAS as vendas dele (propostas aprovadas/emitidas), AGRUPADAS POR PRODUTO (Botânico, Unique, Reserva do Vale, Vale do Sol, imóveis etc.), com totais por produto (quantidade e valor vendido) e filtros por período e status.
- Cada venda aparece em card/linha com: cliente, produto, quadra/lote, data da venda, valor, status da venda e situação das parcelas da imobiliária (em dia, vencida, paga).
- Ao clicar, abre o DETALHE DA VENDA (somente leitura para o corretor): dados do cliente e do lote, plano de pagamento, parcelas, documentos e histórico.
- Ao lado do nome do cliente, ÍCONE DO WHATSAPP que abre a conversa com o cliente (número do cadastro), e ícone de ligação.
- PARCELAS DA PARTE DA IMOBILIÁRIA (somente estas; as parcelas da loteadora aparecem apenas para consulta, sem ações):
  - Para cada parcela com boleto JÁ GERADO e aprovado (rotina do item 2), o corretor pode:
    - Abrir/baixar o BOLETO (PDF) e a 2ª via;
    - Gerar o QR CODE PIX da cobrança;
    - Copiar o código PIX COPIA E COLA;
    - Copiar a linha digitável do boleto;
    - Enviar ao cliente pelo WhatsApp com mensagem pronta (link do boleto + Pix copia e cola) ou por e-mail.
  - Usar os dados da própria cobrança no Asaas (boleto, QR Code e copia e cola), sem criar nova cobrança.
  - Parcela ainda sem boleto: aparece como "Aguardando geração de boleto", sem ações (o corretor não solicita nem gera boletos).
  - Parcela paga: aparece como "Paga", com a data do pagamento, sem ações de cobrança.
- O corretor vê somente as SUAS vendas e os SEUS clientes.
- Registrar no histórico da parcela cada envio feito pelo corretor (data, canal).
Testes (integração com o Asaas no ambiente SANDBOX):
- Corretor monta a proposta e envia para aprovação → status "Aguardando aprovação"; o corretor não vê opção de emitir nem de solicitar boleto.
- Gerente devolve para ajuste → volta ao corretor como "Em ajuste", com o motivo; gerente recusa → lote volta a Disponível.
- Gerente aprova → proposta emitida, a venda aparece no painel, as parcelas são geradas com status "Aguardando geração de boleto" e nenhum boleto é criado no Asaas.
- Financeiro solicita os boletos da venda → gerente aprova → boletos gerados no Asaas (sandbox) e link enviado.
- Parte da imobiliária R$ 4.500,00 em 5x: digitar R$ 500,00 na 1ª → as demais ficam 4 × R$ 1.000,00; alterar a 2ª para R$ 1.500,00 → as 3 seguintes ficam R$ 833,33, R$ 833,33 e R$ 833,34.
- Digitar valores que somem R$ 4.400,00 → aparece a diferença de R$ 100,00 e não deixa salvar nem enviar para aprovação.
- Venda do Botânico aprovada → contas a pagar geradas para o corretor (2,5%) e para o gerente (0,5%), ambas "Previstas".
- Cliente paga um boleto no sandbox → as fatias de comissão do corretor e do gerente vinculadas a ele passam para "Liberada".
- No dia de pagamento, o lote reúne as comissões liberadas de corretores, gerentes e demais participantes, agrupadas por pessoa; aprovar e marcar como pago → cada um recebe a notificação e o extrato é atualizado.
- Deixar uma comissão liberada fora do lote de uma semana → no lote da semana seguinte ela aparece automaticamente com a etiqueta "Atrasada" e no quadro de pendências, e o gerente master recebe o resumo.
- Simular um boleto pago sem retorno do webhook → a verificação semanal sincroniza com o Asaas, libera a comissão e a inclui no lote.
- Corretor abre "Minhas Vendas" → vê só as suas vendas, agrupadas por produto, com totais.
- Clicar no ícone do WhatsApp ao lado do cliente → abre a conversa com o número do cliente.
- Em uma parcela da imobiliária com boleto gerado (sandbox) → baixar o boleto, gerar o QR Code Pix, copiar o Pix copia e cola e enviar pelo WhatsApp.
- Parcela da loteadora → aparece só para consulta, sem botões de boleto ou Pix.
- Parcela sem boleto gerado → aparece como "Aguardando geração de boleto", sem ações.
FINALIZAÇÃO
- Inclua todas as telas e funções novas nos perfis de acesso (GERENTE MASTER/ADMINISTRADOR: regras de comissão por produto, nível Diretor, aprovação de propostas, aprovação e geração de boletos, contas a pagar de todos os participantes, montagem, aprovação e pagamento dos lotes e relatório de comissões em atraso; GERENTE: aprova, devolve ou recusa propostas da sua equipe, aprova boletos e vê as comissões da equipe; DIRETOR: vê vendas e comissões de toda a estrutura abaixo dele e o próprio extrato; SUPERVISOR: vê o próprio extrato; financeiro: solicita e acompanha boletos e prepara os lotes; CORRETOR: monta a proposta, edita as parcelas da entrada, envia para aprovação, acompanha o status, acessa "Minhas Vendas" com WhatsApp do cliente e boleto, QR Code Pix e copia e cola dos boletos já gerados da parte da imobiliária, e vê o próprio extrato) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (propostas, vendas, parcelas, boletos no sandbox do Asaas, comissões, contas a pagar, lotes e notificações de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe e os demais dados reais já cadastrados.
- ETAPA 2 – perfil financeiro (usuário, verbatim): "criar perfil gerente administrativo financeiro"
  → Criar o perfil novo "GERENTE ADMINISTRATIVO FINANCEIRO", que faz o papel de "financeiro" em todo o pedido B (solicita e acompanha boletos, prepara os lotes, vê Contas a Pagar), com cadastro, perfil de acesso e chave Pix como os demais.
- ETAPA 2 – SUBSTITUI o item anterior do perfil financeiro (usuário, verbatim): "em vez de criar esse perfil, vamos criar o perfil gerente administrativo esse é superior a todos os demais como se fosse um master, pode tudo"
  → NÃO criar "Gerente Administrativo Financeiro". Criar o perfil "GERENTE ADMINISTRATIVO": acima de todos os demais perfis, com os mesmos poderes do GERENTE MASTER/ADMINISTRADOR (pode tudo), incluindo o papel de "financeiro" do pedido B e todas as aprovações (propostas, boletos, lotes, pagamentos). Cadastro, perfil de acesso e chave Pix como os demais. O ADMINISTRADOR principal continua existindo.
  - Quem terá o perfil GERENTE ADMINISTRATIVO no começo: somente o próprio usuário (dono). Não criar nenhum usuário novo com esse perfil; apenas disponibilizar o perfil para atribuição futura.

## Fechamento da ETAPA 1 (web) + rodada dos ícones (web)
Pendências reportadas da ETAPA 1 a concluir na WEB:
- Telas do histórico de extrações (quem extraiu, quando, filtros, quantidade, formato) e das configurações de extração (limite de alerta, padrão 500; permitir ou não que corretores extraiam).
- Datas em Mensagens e Extração com o mesmo calendário dd/mm/aaaa do resto do sistema.
- Filtros de corretor e de empreendimento nas Mensagens para Clientes: escolher em lista, não digitar código.
Mais a rodada "Próxima rodada (depois da ETAPA 1): botões de foto, PDF e imagem só com ícone" — nesta vez só na WEB (o app mobile é feito em paralelo por outro desenvolvedor; não editar /app/mobile).

## Nova rodada: parcelas editáveis da loteadora/construtora + botão "Aplicar desconto de tabela" (todos os produtos)
Pedido do usuário (verbatim):
Faça os seguintes ajustes no sistema Central de Vendas, válidos para TODOS os produtos:
1. PARCELAS DA ENTRADA DA LOTEADORA/CONSTRUTORA – MESMA REGRA DA PARTE DA IMOBILIÁRIA
- A regra já implementada para dividir a parte da IMOBILIÁRIA passa a valer também para a parte da LOTEADORA/CONSTRUTORA na entrada (quando ela for parcelada):
  - Ao informar a quantidade de parcelas, o sistema divide igualmente, mas TODAS as parcelas são EDITÁVEIS (valor e data).
  - Ao editar o valor de uma parcela, o sistema RECALCULA AUTOMATICAMENTE as parcelas SEGUINTES ainda não editadas, dividindo igualmente o saldo restante (ex.: R$ 4.500,00 em 5x → 1ª com R$ 500,00, as outras 4 com R$ 1.000,00).
  - Parcelas editadas manualmente ficam destacadas e não são alteradas pelo recálculo; botão "Redistribuir igualmente" para desfazer.
  - CRÍTICA obrigatória: a SOMA das parcelas deve ser exatamente igual ao valor da PARTE DA LOTEADORA/CONSTRUTORA. Enquanto não bater, mostrar a diferença em vermelho e bloquear salvar o orçamento e enviar a proposta para aprovação.
  - Não permitir parcela com valor zero ou negativo; datas em ordem crescente, seguindo os dias de vencimento do produto (primeiro vencimento livre).
  - Parcelas iguais exibidas como "{qtd} × {valor}"; diferentes, listadas uma a uma com valor e data.
- As duas divisões (imobiliária e loteadora/construtora) são independentes: cada uma tem a sua quantidade de parcelas, seus valores, suas datas e a sua própria crítica de soma.
- Onde se aplica:
  - Botânico: parcelas da entrada GRUPOCAP.
  - Reserva do Vale: parte da proprietária na entrada (quando a entrada for maior que a intermediação).
  - Unique: parcelas da entrada da Urba (diferença até 3% e acréscimo da entrada parcelada). Ao editar, o total parcelado continua o mesmo, então o saldo a financiar e a capitalização não mudam; a exibição "quantidade × valor único" continua quando as parcelas estiverem iguais.
  - Vale do Sol e demais produtos: parte da loteadora na entrada, conforme a divisão das Configurações.
- Aplicar no orçamento, na proposta, nos contratos, no PDF e na impressão.
2. OPÇÃO DE RETIRAR O DESCONTO DE TABELA E RECALCULAR
- Nos planos de pagamento do orçamento (e no preenchimento da proposta), quando o lote tiver DESCONTO DE TABELA (ex.: Black Friday do Botânico, desconto por lote da Urba, pré-venda do Vista do Vale), incluir o botão liga/desliga "Aplicar desconto de tabela", LIGADO por padrão.
- Ao DESLIGAR:
  - o desconto de tabela é retirado e o cálculo passa a usar o valor do lote SEM o desconto de tabela;
  - TODOS os planos são recalculados na hora (entrada, divisão loteadora/imobiliária, saldo a financiar, parcelas, anuais, Plano Fácil), seguindo a regra de cálculo de cada produto e sem recarregar a tela;
  - a linha do desconto de tabela (com o nome da campanha) aparece riscada/cinza com a indicação "não aplicado".
- Ao LIGAR de novo, o desconto volta e tudo é recalculado.
- O desconto de negociação (ex.: Desconto Urba pela entrada à vista) continua funcionando normalmente, independente deste botão.
- O botão mantém o estado ao recalcular e só muda pelo operador ou ao entrar novamente na tela (mesma regra dos botões À VISTA e Plano Fácil).
- O estado do botão é salvo no orçamento e levado à proposta, ao PDF e à impressão (sem desconto de tabela, a linha do desconto não aparece no documento do cliente).
- Lote sem desconto de tabela: o botão não aparece.
Testes:
- Botânico: entrada GRUPOCAP de R$ 4.500,00 em 5x → digitar R$ 500,00 na 1ª → as demais ficam 4 × R$ 1.000,00.
- Valores da parte da loteadora somando menos que o total → diferença em vermelho e bloqueio para salvar e enviar.
- Unique: entrada da Urba parcelada em 4x → editar a 1ª parcela → as seguintes recalculam e o saldo a financiar e a parcela do financiamento não mudam.
- Editar as parcelas da imobiliária não altera as parcelas da loteadora, e vice-versa.
- Botânico: lote R$ 149.963,48 com desconto Black Friday de R$ 35.000,00, entrada 8%, 228x → com o desconto: 228 × R$ 852,56; desligar "Aplicar desconto de tabela" → recalcula sobre R$ 149.963,48; ligar de novo → volta a 228 × R$ 852,56.
- Unique: lote com desconto de tabela → desligar o botão → recalcula sem o desconto de tabela, mantendo o Desconto Urba da entrada à vista.
- Lote sem desconto de tabela → o botão não aparece.
FINALIZAÇÃO
- Inclua os ajustes nos perfis de acesso (todos os perfis com acesso ao orçamento e à proposta) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (orçamentos e propostas de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe e os demais dados reais já cadastrados.
Notas: se um valor esperado não bater com a regra, reportar a conta em vez de forçar. Testar só no preview; nenhuma cobrança real no Asaas. Regra permanente: web e app mobile (o desenvolvedor mobile espelha depois; reportar mudanças de API).

## Nova rodada: Versões do App (.apk no Drive), Sobre, Faixa de boas-vindas, Identidade visual, Primeiro acesso obrigatório
Notas do orquestrador: o app já está em produção; testar só no preview. "SUPER ADMIN/GERENTE MASTER" = ADMINISTRADOR (e o perfil GERENTE ADMINISTRATIVO, que pode tudo). O perfil "Financeiro" citado na liberação por perfil não existe — usar GERENTE ADMINISTRATIVO no lugar (decisão anterior do usuário). Já existe "Logotipo da LUH" em Configurações → Imobiliária: a nova seção "Identidade visual" substitui/estende essa, mantendo a logo atual. Regra permanente: web e app mobile (o desenvolvedor mobile espelha depois; reportar mudanças de API). Se a verificação real de link do Google Drive não puder ser testada, dizer claramente.

Pedido do usuário (verbatim):
1. CONTROLE DE VERSÃO DO APP E DISTRIBUIÇÃO DO .APK PELO GOOGLE DRIVE
- Criar a tela "Versões do App", acessível somente ao SUPER ADMIN/GERENTE MASTER.
- CADASTRO DE NOVA VERSÃO:
  - Número da versão (ex.: 1.0.0, 1.1.0, 1.1.1), DATA DE PUBLICAÇÃO (preenchida automaticamente com a data e a hora em que a versão for publicada) e notas da versão (o que mudou).
  - LINK DO .APK NO GOOGLE DRIVE: o arquivo fica no Drive e o sistema distribui apenas o link. NÃO há upload do arquivo pelo app.
  - Tipo: Opcional ou Obrigatória; versão mínima permitida (abaixo dela, o acesso é bloqueado com a tela "Atualize o app para continuar").
  - LIBERAÇÃO POR PERFIL: escolher para quais perfis (Gerente Master, Diretor, Gerente, Supervisor, Corretor, SDR, Financeiro) a versão fica disponível. Usuários fora da liberação continuam na versão atual e não recebem aviso.
  - Status: Rascunho, Publicada, Suspensa.
- GARANTIA DE LINK ATIVO (DOWNLOAD DIRETO):
  - Ao salvar o link, o sistema extrai o ID do arquivo de qualquer formato de link do Drive (ex.: https://drive.google.com/file/d/ID/view?usp=sharing, https://drive.google.com/open?id=ID) e gera o LINK DE DOWNLOAD DIRETO.
  - Tratar a PÁGINA DE AVISO DE ANTIVÍRUS do Drive ("não foi possível verificar se há vírus", que aparece em arquivos grandes como o .apk): usar o endereço de download direto com confirmação (ex.: https://drive.usercontent.google.com/download?id=ID&export=download&confirm=t), para que o clique baixe o arquivo sem parar na página de aviso.
  - Botão "Testar link": o sistema acessa o link e confirma que retorna o arquivo para download (e não uma página HTML de aviso, de login ou de "acesso negado"). Mostrar o resultado: Link ativo / Arquivo não compartilhado publicamente / Arquivo não encontrado.
  - Bloquear a publicação enquanto o teste do link não estiver "Link ativo".
  - Orientação na tela: o arquivo no Drive deve estar compartilhado como "Qualquer pessoa com o link – Leitor".
  - Repetir o teste automaticamente uma vez por dia nas versões publicadas e avisar o SUPER ADMIN (painel e push) se o link deixar de funcionar.
- BOTÃO "AVISAR USUÁRIOS":
  - Na versão publicada, o botão "Avisar usuários" envia a todos os usuários ativos liberados para aquela versão (por perfil) a notificação no painel e por push: "Nova versão {número} disponível – publicada em {data de publicação}", com as notas e o botão "Baixar" (link de download direto).
  - Opção de enviar também por WhatsApp e e-mail (lista de envio com mensagem pronta, data de publicação e o link, WhatsApp assistido).
  - Ao abrir o app com versão antiga, o usuário vê o aviso com o número, a data de publicação, as notas e o botão "Baixar"; se a versão for opcional, também "Lembrar depois".
  - Botão "Reavisar pendentes": envia de novo só para quem ainda não atualizou.
- NÚMERO DE ATUALIZAÇÕES NA TELA DO SUPER ADMIN:
  - Registrar a versão do app que cada usuário usa (a cada login/abertura) e cada clique em "Baixar".
  - Exibir no painel do SUPER ADMIN e na tela "Versões do App":
    - versão atual publicada, com a data de publicação, e total de versões publicadas;
    - número de usuários já atualizados × pendentes, por versão (com percentual);
    - número de downloads (cliques em "Baixar") por versão;
    - lista de usuários por versão em uso, com filtro por perfil.
- Na versão web/PWA (sem .apk), o botão do aviso é "Atualizar agora", que recarrega o sistema com a nova versão.
- Histórico de todas as versões, com número, data de publicação, notas, link, liberação e números de atualização.
2. BOTÃO "SOBRE" COM AS INFORMAÇÕES DO APP
- Criar o botão "Sobre" no menu (também como caixinha no menu em caixinhas) e em "Meu perfil", disponível para TODOS os perfis.
- A tela "Sobre" mostra:
  - Nome e logotipo do app (Central de Vendas – LUH Imóveis), usando a logo das Configurações (item 4).
  - VERSÃO ATUAL instalada/em uso e a DATA DE PUBLICAÇÃO dessa versão (dd/mm/aaaa); quando houver versão mais nova, mostrar também o número e a data de publicação dela.
  - Situação: "App atualizado" ou "Nova versão {número} disponível", com o botão "Baixar" (link de download direto do Drive) ou "Atualizar agora" (web/PWA).
  - Notas da versão atual (o que mudou).
  - Plataforma em uso (Web/PWA ou Android).
  - Dados da imobiliária (razão social, CNPJ, CRECI jurídico, endereço) vindos das Configurações.
  - Contato de suporte (WhatsApp e e-mail, configuráveis), com botão de WhatsApp.
  - Links para Termos de Uso e Política de Privacidade (LGPD), editáveis em Configurações.
  - Usuário logado e perfil.
- O número da versão também aparece no rodapé.
3. DASHBOARD NO APP MOBILE – FAIXA DE BOAS-VINDAS NO TOPO
- Na tela da dashboard, na versão mobile (celular e app instalado), incluir no TOPO da tela uma faixa/bandeira de fundo (banner colorido nas cores do app, ocupando a largura da tela, atrás do conteúdo do topo), com a saudação ao usuário logado.
- Texto da saudação: "Olá, {primeiro nome do usuário}" e, logo abaixo, em letra menor, o perfil (ex.: "Administrador", "Gerente", "Corretor"). Para o usuário administrador sem nome cadastrado, mostrar "Olá, Administrador".
- Opcional na mesma faixa: a data de hoje e a logo da imobiliária (item 4) à direita.
- A faixa fica fixa no topo da dashboard (não sobrepõe os cards nem os contadores; o conteúdo começa logo abaixo dela) e respeita a área do entalhe/barra de status do celular.
- Na versão desktop, manter a saudação em uma faixa mais discreta no topo da dashboard.
4. CONFIGURAÇÕES – IDENTIDADE VISUAL (UPLOAD DA LOGO)
- Criar em Configurações a seção "Identidade visual" (somente GERENTE MASTER/ADMINISTRADOR), com o upload da logo da imobiliária:
  - LOGO PRINCIPAL (para fundo claro).
  - LOGO PARA FUNDO ESCURO (opcional; se não houver, usar a principal).
  - ÍCONE QUADRADO (opcional; usado como ícone do app instalado/PWA e no navegador). Se não for enviado, gerar a partir da logo principal.
- Formatos aceitos: PNG (de preferência com fundo transparente), JPG e SVG; tamanho máximo de 5 MB. Mostrar a pré-visualização em fundo claro e escuro antes de salvar, com opção de recortar/ajustar.
- Guardar os arquivos no armazenamento de arquivos já usado pelo sistema.
- A logo enviada passa a ser usada automaticamente em todo o sistema: tela de login, menu, faixa de boas-vindas da dashboard (item 3), tela Sobre (item 2), PDFs e impressão de orçamentos, propostas e contratos, e-mails enviados, mensagens para clientes, páginas públicas dos empreendimentos e cards de envio.
- Botão "Restaurar logo anterior" e histórico das logos enviadas (data e quem alterou).
5. PRIMEIRO ACESSO OBRIGATÓRIO: COMPLETAR OS DADOS + APROVAÇÃO DO GERENTE (TODOS OS USUÁRIOS)
- Garantir que, no PRIMEIRO ACESSO de QUALQUER usuário (criado pelo autocadastro "Criar a sua conta", cadastrado pelo gerente, importado ou migrado), o sistema:
  1. Exija a TROCA DA SENHA provisória.
  2. Exija COMPLETAR TODOS OS DADOS OBRIGATÓRIOS do cadastro antes de liberar qualquer tela:
     - nome completo, CPF (validado), data de nascimento, telefone/WhatsApp, e-mail, endereço completo com CEP automático, CRECI (para corretores, supervisores, gerentes e diretores), produto (Todos/Focado e quais), perfil de atendimento, tipo e chave Pix, foto (opcional) e aceite dos Termos de Uso e da Política de Privacidade.
     - Os campos já preenchidos pelo gerente vêm carregados; o usuário só completa o que falta e pode corrigir os seus dados.
  3. Ao salvar, a conta fica com status "Aguardando aprovação" e o usuário vê apenas a tela "Cadastro em análise" (com o botão "Sair" e o contato do gerente).
  4. O GERENTE responsável (e o GERENTE MASTER) recebe notificação no painel e por push, confere os dados e APROVA (definindo/confirmando perfil e superior imediato) ou DEVOLVE para correção (com motivo) ou RECUSA.
  5. Só após a APROVAÇÃO o acesso é liberado; o usuário recebe notificação no app, por push e por e-mail.
- Nenhuma tela, rota ou função do sistema pode ser acessada (nem por link direto) enquanto o cadastro estiver incompleto ou aguardando aprovação.
- Usuários que JÁ estão ativos, aprovados e com o cadastro completo NÃO são afetados.
- Usuários ativos com cadastro INCOMPLETO (ex.: corretores marcados "Cadastro incompleto"): no próximo acesso, são obrigados a completar os dados; após salvar, voltam a acessar normalmente e o gerente é notificado da atualização (parâmetro em Configurações: exigir ou não nova aprovação nesse caso; padrão: não exigir, pois já eram aprovados).
- O usuário ADMINISTRADOR principal não passa por aprovação.
- Tela "Aprovações de usuários" para o gerente, com os pendentes, os dados preenchidos e o histórico de quem aprovou e quando.
Testes:
- Cadastrar a versão 1.1.0 colando o link de compartilhamento do Drive → o sistema gera o link de download direto; "Testar link" mostra "Link ativo" e o clique baixa o .apk sem parar na página de aviso de antivírus.
- Colar o link de um arquivo não compartilhado → o teste acusa e não deixa publicar.
- Publicar a versão → a data de publicação é preenchida automaticamente e aparece no histórico, no aviso e na tela Sobre.
- Liberar a versão só para Corretores → só os corretores recebem o aviso ao clicar em "Avisar usuários".
- Tela do Super Admin mostra quantos usuários já atualizaram, quantos estão pendentes e o número de downloads.
- Abrir "Sobre" com o app na versão atual → mostra a versão, a data de publicação e "App atualizado"; com uma versão mais nova publicada → mostra "Nova versão disponível", com número e data, e o botão de baixar/atualizar.
- Abrir a dashboard no celular logado como administrador → a faixa aparece no topo com "Olá, {nome}" e o perfil "Administrador" abaixo; logado como corretor → mostra o nome do corretor e "Corretor".
- Enviar uma nova logo em Configurações → ela aparece na tela de login, no menu, na faixa da dashboard, na tela Sobre e no PDF do orçamento.
- Gerente cadastra um corretor novo → no primeiro acesso o corretor troca a senha, é obrigado a completar todos os dados obrigatórios e fica em "Cadastro em análise"; tentar abrir qualquer tela por link direto → bloqueado.
- Gerente aprova → o corretor recebe a notificação e passa a acessar o sistema.
- Gerente devolve para correção → o corretor vê o motivo, corrige e reenvia.
- Corretor já ativo com cadastro incompleto → no próximo acesso completa os dados e volta a usar o sistema; o gerente é notificado.
- Usuário ativo com cadastro completo → acessa normalmente, sem pedido de dados nem aprovação.
FINALIZAÇÃO
- Inclua as funções nos perfis de acesso (SUPER ADMIN/GERENTE MASTER cadastra, testa, libera, publica, avisa e acompanha as versões, edita os dados da tela Sobre, envia a logo em Identidade visual e aprova usuários; GERENTE aprova, devolve ou recusa os usuários da sua equipe; todos os perfis acessam a tela Sobre, veem a faixa de boas-vindas, recebem os avisos das versões liberadas para eles e passam pelo primeiro acesso obrigatório) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (versões, logos, usuários e notificações de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe, a logo oficial e os demais dados reais já cadastrados.

## Ajuste: corretor pode cadastrar lead à mão
Contexto: o usuário relatou "na tela consulta de leads, o botão novo leads não esta aparecendo em todos os celulares" (app Android, Samsung A35, perfil Corretor). Causa: o perfil CORRETOR não tem permissão de cadastrar lead manualmente (só vê "Meus leads" e "Criar lead a partir do WhatsApp").
Decisão do usuário (opção A): o CORRETOR passa a poder cadastrar lead à mão, com o lead já atribuído a ele e o timer começando na hora.
- Servidor: permitir o cadastro manual de lead pelo CORRETOR (atribuído ao próprio corretor, timer iniciado; mantém deduplicação por telefone/e-mail).
- Web e app mobile: botão "Novo lead" na tela "Meus leads" do corretor, usando o mesmo formulário.
- Incluir nos perfis de acesso. Testar com usuário corretor fictício e apagar os dados de teste (manter ADMINISTRADOR, 11 corretores, LUCIANA, lead real).

## Nova rodada (12 itens) — PARTE 1 agora: itens 5, 8, 10, 6, 3, 4, 9 (nessa ordem). PARTE 2 depois: itens 1, 2, 7, 11, 12.
Notas do orquestrador: app em produção; o imóvel do EVANDRO e o problema dos nomes podem existir só na base de PRODUÇÃO (sem acesso daqui). Verificar no preview; se o registro não existir aqui, reproduzir o fluxo com um corretor fictício, corrigir o código e entregar uma rotina segura de recuperação que rode sozinha na produção (ex.: na inicialização/migração idempotente) para corrigir status/vínculos de imóveis invisíveis e clientes sem nome/sem corretor, sem perder dados, e dizer claramente o que foi feito. Item 3 conflita com a rodada anterior (timer começava na hora): agora o padrão é NÃO aplicar timer ao lead próprio (parâmetro). Regra permanente: web e app mobile (o desenvolvedor mobile espelha; reportar mudanças de API). Apagar dados de teste ao final mantendo ADMINISTRADOR, 11 corretores, LUCIANA, lead MARCONE COSTA, imóvel real do Evandro e a logo oficial.

Pedido do usuário (verbatim):
1. CORRETOR TRANSFORMA LEAD EM CLIENTE (APROVEITANDO OS DADOS DO LEAD)
- O CORRETOR pode transformar os SEUS leads em clientes, de duas formas:
  a) No card/detalhe do lead (Meu CRM e Leads), botão "Transformar em cliente".
  b) Na tela de inclusão de cliente, opção "Buscar lead já cadastrado" (busca por nome, telefone ou e-mail; o corretor vê só os seus leads; SDR, supervisor, gerente e gerente master veem conforme a hierarquia; leads já convertidos aparecem desabilitados com a indicação "já é cliente").
- Nos dois casos, o cadastro do cliente vem PRÉ-PREENCHIDO com os dados do lead: nome, telefone/WhatsApp, e-mail, produto e tipo de imóvel de interesse, origem/captação, corretor responsável e observações; o corretor completa os demais dados obrigatórios (CPF, endereço, estado civil etc.) ou envia o link de autocadastro ao cliente (item 2).
- Ao salvar:
  - o cliente fica VINCULADO ao lead de origem;
  - o lead passa para o status "Convertido em cliente";
  - o histórico do lead (anotações, follow-ups, agendamentos, visitas, orçamentos, situação no CRM) passa a aparecer também na ficha do cliente;
  - no Meu CRM do corretor, o card continua o mesmo, agora identificado como cliente.
- Antes de salvar, verificar duplicidade por CPF, telefone e e-mail; se já existir cliente com esses dados, oferecer abrir o cadastro existente e vincular o lead a ele, em vez de criar outro.
- Também é possível incluir o cliente sem escolher lead (como hoje).
2. LINK DE AUTOCADASTRO DO CLIENTE PELO WHATSAPP
- No cadastro de cliente, no card do lead e na ficha do cliente, o corretor tem o botão "Enviar link de cadastro pelo WhatsApp".
- O sistema gera um LINK ÚNICO e seguro para aquele cliente/lead e abre o WhatsApp na conversa com o número do cliente, com a mensagem pronta (editável pelo ADMINISTRADOR em Configurações):
  "Olá, {PRIMEIRO_NOME}! Sou {NOME_CORRETOR}, da LUH Imóveis. Para agilizar o seu atendimento, preencha o seu cadastro neste link: {LINK}. É rápido e seguro."
- Ao abrir o link, o cliente vê um formulário simples (com a logo da imobiliária, adaptado ao celular), com os dados já conhecidos pré-preenchidos, e informa:
  - dados pessoais (nome, CPF, RG/CNH, data de nascimento, sexo, nacionalidade, naturalidade, estado civil, regime de casamento, profissão, renda, e-mail, WhatsApp, telefone de recado);
  - cônjuge/2º proponente (obrigatório se casado ou união estável);
  - endereço com CEP automático;
  - upload OPCIONAL dos documentos (vários de uma vez, conforme o item 7), com leitura por IA para conferir os dados;
  - aceite da Política de Privacidade (LGPD) e de receber mensagens.
- Ao enviar, o cliente vê "Cadastro enviado! Seu corretor vai conferir e entrar em contato".
- O CORRETOR recebe notificação no app e por push ("{CLIENTE} preencheu o cadastro"); o cadastro fica com status "Recebido – aguardando validação".
- O corretor CONFERE os dados e documentos (pode corrigir) e clica em "Validar e cadastrar": o cliente passa a ser cadastrado no sistema (cadastro único), vinculado ao corretor e ao lead de origem, se houver. Se faltar algo, o corretor pode "Devolver ao cliente" com o motivo (o link volta a ficar disponível e o cliente é avisado pelo WhatsApp).
- Segurança do link: válido por 7 dias (parametrizável), uso para um único cadastro, proteção contra robôs, limite de tamanho dos arquivos; após validado ou vencido, o link deixa de funcionar e mostra "Link expirado – fale com seu corretor". O corretor pode gerar um novo link.
- Duplicidade: se o CPF informado já existir, o cadastro enviado é vinculado ao cliente existente para o corretor decidir o que atualizar.
- Histórico: data do envio do link, data do preenchimento, quem validou e quando.
3. CADASTRO DE LEADS PELO CORRETOR (LEAD PRÓPRIO)
- O CORRETOR pode cadastrar leads (nome, telefone/WhatsApp, e-mail, produto e tipo de imóvel de interesse, origem, observações), inclusive pelo "Criar lead a partir do WhatsApp" com IA já existente.
- O lead cadastrado pelo corretor é DELE: fica com origem "Captação própria do corretor" (ou "Plantão – {local}", item 9), já atribuído a ele, e aparece no Meu CRM dele.
- Lead próprio do corretor NÃO entra na roleta de forma automática e não é distribuído para outros corretores.
- O timer de atendimento não se aplica ao lead próprio do corretor (parâmetro em Configurações: aplicar ou não; padrão: não aplicar).
- Antes de salvar, verificar duplicidade por telefone e e-mail; se o lead já existir com outro corretor, avisar e enviar a situação ao gerente, sem revelar os dados do lead ao corretor.
4. TRANSFERÊNCIA DE LEADS SOMENTE PELO GERENTE (UM A UM OU EM LOTE)
- Somente o GERENTE (e o GERENTE MASTER) pode transferir leads PRÓPRIOS DOS CORRETORES de um corretor para outro ou para a roleta.
- Na tela de leads do gerente: transferência UM A UM (no lead) ou EM LOTE (caixas de seleção + "selecionar todos" + escolha do corretor de destino ou da roleta), com a crítica de produto/perfil já existente.
- O corretor de origem e o de destino são notificados (painel e push); registrar no histórico quem transferiu, de quem, para quem, quando e o motivo.
- O CORRETOR não transfere leads; o SDR continua distribuindo apenas os leads da imobiliária (não os leads próprios dos corretores).
5. CORREÇÃO – IMÓVEL DE TERCEIROS CADASTRADO NÃO APARECE PARA APROVAR NEM NA LISTA
Problema: um imóvel de terceiros foi cadastrado, mas não apareceu para aprovação do gerente e também não aparece na lista de imóveis.
- O imóvel foi cadastrado pelo corretor EVANDRO (perfil Corretor). Começar a verificação pelos imóveis cadastrados por ele: localizar o registro, mostrar o status e os vínculos gravados, e garantir que, após a correção, o imóvel apareça em "Meus imóveis" do Evandro e em "Imóveis a aprovar" do gerente dele e do gerente master.
Antes de corrigir:
- Verificar no banco se o imóvel foi realmente gravado e mostrar: quem cadastrou (captador), data, status gravado, equipe/gerente vinculado e se houve erro ao salvar (inclusive no upload das fotos e documentos).
- Identificar a causa (ex.: status gravado diferente do esperado pelas telas, filtro de lista por status/equipe/captador, corretor sem gerente responsável vinculado, erro silencioso ao salvar, parâmetro de aprovação).
Corrigir o fluxo completo:
- Ao salvar um imóvel de terceiros:
  - se o parâmetro "Exigir aprovação do gerente para publicar imóvel" estiver LIGADO: o imóvel é gravado com status "Aguardando aprovação", aparece na tela "Imóveis a aprovar" do GERENTE da equipe do captador e do GERENTE MASTER, e eles recebem notificação no painel e por push (se o corretor não tiver gerente vinculado, vai para o GERENTE MASTER);
  - se estiver DESLIGADO: o imóvel vai direto para a carteira com status "Disponível".
- O imóvel SEMPRE aparece na lista do CAPTADOR ("Meus imóveis"), em qualquer status (Aguardando aprovação, Devolvido para ajuste, Disponível, Reservado, Vendido, Suspenso), com o status visível.
- Na lista geral de imóveis (carteira), aparecem os imóveis "Disponível", "Reservado" e "Vendido" para todos os corretores; os "Aguardando aprovação" aparecem só para o captador, o gerente e o gerente master, com filtro por status.
- Na aprovação, o gerente pode: APROVAR (vai para a carteira como "Disponível"), DEVOLVER PARA AJUSTE (com motivo, volta ao captador) ou RECUSAR (com motivo). O captador é notificado em cada decisão.
- Se o salvamento falhar (ex.: erro no upload de fotos), mostrar mensagem de erro clara ao usuário e não deixar o imóvel "sumido".
- RECUPERAR o(s) imóvel(is) já cadastrado(s) que ficaram invisíveis: corrigir o status/vínculo para que apareçam na aprovação do gerente e na lista do captador, sem perder fotos, documentos e dados.
6. CHECKLIST DE DOCUMENTOS NA PROPOSTA – SOMENTE LEMBRETE (UPLOAD OPCIONAL)
- Na montagem da proposta e no envio para aprovação, o checklist de documentos passa a ser SOMENTE UM LEMBRETE dos documentos a serem solicitados ao cliente.
- O UPLOAD dos documentos é OPCIONAL neste momento: o corretor pode anexar os que já tiver, mas a falta de documentos NÃO bloqueia salvar a proposta nem enviá-la para aprovação (inclusive os marcados como "obrigatório" no cadastro do produto).
- Esta regra SUBSTITUI a anterior, que bloqueava a emissão da proposta por falta de documento obrigatório.
- O checklist continua aparecendo na proposta, mostrando para cada documento: Anexado ou Pendente, conforme o produto e o estado civil (ex.: "Lembrete: solicitar comprovante de estado civil – certidão de casamento").
- Na tela de aprovação, o GERENTE vê a lista de documentos pendentes da proposta, apenas como informação.
- Os documentos podem ser anexados depois, na ficha do cliente ou da venda, a qualquer momento.
- O mesmo vale para o link de autocadastro do cliente: o envio de documentos pelo cliente é opcional.
7. NOVO CADASTRO – UPLOAD DE VÁRIOS DOCUMENTOS E ESCOLHA DO TIPO DEPOIS
- No novo cadastro (cliente/proprietário, ficha do cliente, link de autocadastro e proposta), permitir subir VÁRIOS documentos de uma só vez:
  - seleção múltipla de arquivos (PDF, JPG, PNG), arrastar e soltar no computador, e várias fotos seguidas pela câmera no celular.
- Após o upload, cada arquivo aparece em uma lista com miniatura e, ao lado, o campo "Tipo de documento" para escolher:
  - Habilitação (CNH), Identidade (RG), CPF, Comprovante de endereço, Certidão de nascimento, Certidão de casamento, Certidão de casamento com averbação de divórcio, Certidão de óbito do cônjuge, Declaração/escritura de união estável, Comprovante de renda, Outro (com descrição).
  - e o campo "De quem é": Titular ou Cônjuge/2º proponente.
- A IA (leitura de documentos já existente) SUGERE automaticamente o tipo e o titular de cada arquivo; o usuário confirma ou troca.
- Ao confirmar o tipo, o documento marca o item correspondente do checklist como "Anexado" e a leitura por IA preenche os dados do cadastro (com a conferência já existente).
- Permitir juntar várias imagens em um mesmo documento (ex.: frente e verso da CNH ou RG).
- Permitir trocar o tipo, substituir ou excluir um documento depois de enviado.
- Arquivos sem tipo escolhido ficam como "Tipo não informado" e não contam no checklist, com aviso para classificar.
8. CORREÇÃO – NOMES DOS CLIENTES NÃO APARECEM NA LISTA DA TELA DE EMISSÃO DE PROPOSTAS
Problema: na tela de emissão/montagem de propostas, a lista de seleção de cliente não está mostrando os nomes dos clientes.
Antes de corrigir:
- Verificar e mostrar a causa. Pontos prováveis:
  - após a unificação do cadastro de Clientes e Proprietários, a lista pode estar lendo um campo de nome diferente do gravado (ex.: "nome" × "nome_completo") ou a estrutura antiga de clientes;
  - filtro "ativo como Cliente" excluindo os registros convertidos/migrados para o cadastro único;
  - filtro de visibilidade (corretor só vê os seus clientes) sem o vínculo do corretor responsável preenchido;
  - erro na busca ou no carregamento da lista.
Corrigir para que:
- A lista de clientes da proposta mostre o NOME COMPLETO de cada cliente, com CPF parcialmente mascarado e telefone para diferenciar homônimos (ex.: "Maria da Silva – CPF ***.456.789-** – (61) 9****-1234").
- Apareçam todos os cadastros ATIVOS COMO CLIENTE do cadastro único (inclusive os convertidos de lead, os validados pelo link de autocadastro e os registros antigos), respeitando a visibilidade: corretor vê os seus clientes; gerente, supervisor e gerente master veem conforme a hierarquia.
- A lista tenha busca por nome, CPF ou telefone, com ordem alfabética.
- Ao escolher o cliente, o cônjuge/2º proponente venha junto, como já previsto.
- Botão "Novo cliente" na própria lista, que abre o cadastro (com opção de buscar lead) e, ao salvar, já seleciona o cliente na proposta.
- Aplicar a mesma correção em todas as listas de seleção de cliente (orçamento, reserva com cliente, proposta, solicitação de orçamento ao SDR, mensagens).
- Corrigir os registros de clientes que estiverem sem nome ou sem vínculo de corretor, sem perder dados.
9. CADASTRO DE LEAD DO PLANTÃO COM A VISITA NO MESMO FORMULÁRIO
- No cadastro de lead pelo corretor (lead próprio – item 3), incluir a opção "Lead do plantão".
- Ao marcar "Lead do plantão":
  - a ORIGEM é preenchida automaticamente como "Plantão – {local}" e o PRODUTO de interesse com o empreendimento do plantão, puxando o local e o período do plantão em que o corretor está escalado hoje (escala de plantões); se ele não estiver escalado, escolher o local manualmente;
  - aparece, no MESMO FORMULÁRIO, o bloco "Visita":
    - "Cliente visitou agora" (visita realizada no plantão): grava a visita com status VISITOU, data e hora atuais e o local do plantão;
    - ou "Agendar visita": data, horário (calendário e seletor de hora) e local, com status AGENDADO;
    - campo de observação da visita (ex.: lotes de interesse, perfil do cliente).
- Ao salvar, o sistema cria em uma só vez:
  - o lead (do corretor, sem roleta, conforme o item 3);
  - a visita vinculada ao lead, já na agenda do corretor e da imobiliária, com as notificações e lembretes já existentes (aviso à imobiliária, lembrete no dia anterior e 2 horas antes, quando for agendada);
  - a caixinha no Meu CRM, na coluna correspondente ("Visitou" ou "Visita agendada"), com o próximo follow-up agendado conforme o prazo das Configurações.
- O formulário de lead do plantão deve ser rápido no celular: só nome e telefone obrigatórios, demais campos opcionais, e botão "Salvar e cadastrar outro".
- Painel: leads e visitas por plantão (local, data e corretor), para a imobiliária acompanhar o resultado de cada plantão.
10. EXCLUIR A SEÇÃO "MEMÓRIA DE CÁLCULO" DA TELA DE NOVO ORÇAMENTO (UNIQUE E DEMAIS PRODUTOS)
Problema: a seção "Memória de cálculo" já saiu da tela de novo orçamento do BOTÂNICO, mas continua aparecendo pelo menos no UNIQUE.
- No UNIQUE: localizar e EXCLUIR definitivamente a seção "Memória de cálculo" da tela de novo orçamento, em qualquer formato em que ela apareça (bloco aberto, bloco recolhido/expansível, aba, rodapé dos planos ou botão/link "ver memória de cálculo"), inclusive com os botões À VISTA, Plano Fácil, desconto de tabela e abater comissão ligados ou desligados.
- CONFERIR os demais produtos e excluir onde ainda existir: Reserva do Vale (Mirante, Brisas e Vista do Vale), Vale do Sol, imóveis de terceiros e qualquer outro produto cadastrado.
- Excluir o componente da tela (não apenas ocultar), para que não volte a aparecer ao trocar de produto ou ao recalcular. Como o Unique tem tela/regra de cálculo própria, verificar especificamente o componente do Unique, que pode ser diferente do usado no Botânico.
- Conferir também o orçamento salvo, a edição do orçamento, o PDF e a impressão de cada produto.
- O Botânico deve continuar sem a seção.
- Os cálculos continuam sendo feitos normalmente, com as regras de cada produto; apenas a seção deixa de existir.
- Após a correção, mostrar a confirmação, produto por produto (Botânico, Unique, Mirante do Vale, Brisas do Vale, Vista do Vale, Vale do Sol e imóveis de terceiros), de que a seção não aparece mais.
11. LOGO DA LUH IMÓVEIS NOS E-MAILS, MENSAGENS E PÁGINAS PÚBLICAS
- Usar a logo cadastrada em Configurações → Identidade visual (logo principal e logo para fundo escuro) em todos os pontos abaixo. Se a logo for trocada nas Configurações, todos passam a usar a nova automaticamente.
- E-MAILS (todos os enviados pelo sistema): logo no cabeçalho, centralizada, e rodapé com nome da imobiliária, telefone, WhatsApp e endereço. Vale para: acesso/senha provisória, passo a passo do primeiro login, aprovação de cadastro, orçamento, proposta e contratos, link de autocadastro, boletos, mensagens para clientes (promoções, aniversário, Natal, Ano Novo), mensagens para a equipe e avisos de nova versão. A logo deve ser incorporada de forma que apareça nos principais leitores de e-mail (Gmail, Outlook, celular), com texto alternativo "LUH Imóveis".
- MENSAGENS:
  - Mensagens no app (painel/sino) e notificações push: usar o ícone/logo da LUH como imagem da notificação.
  - WhatsApp: como o WhatsApp não permite logo dentro do texto, garantir que todos os LINKS enviados (orçamento, página do empreendimento ou imóvel, autocadastro, boleto, nova versão, passo a passo) mostrem a LOGO na prévia (miniatura) do WhatsApp, configurando a imagem de prévia das páginas (og:image) com a logo ou com a foto do empreendimento acompanhada da logo.
  - Imagens geradas pelo sistema para envio (card do empreendimento/imóvel, comparativos, mensagens com foto): aplicar a logo da LUH em um canto da imagem.
- PÁGINAS PÚBLICAS (todas): página do empreendimento, página do imóvel de terceiros, link do orçamento, formulário de autocadastro do cliente, página do passo a passo do primeiro login, página de "orçamento vencido"/"link expirado" e página de download de nova versão: logo no topo da página e no rodapé, com os dados de contato da imobiliária; ícone da aba do navegador (favicon) com o ícone quadrado da LUH.
- PDFs e impressões (orçamento, proposta, contratos): manter a logo no cabeçalho, como já previsto.
12. ENVIO DO ACESSO E DO PASSO A PASSO DO PRIMEIRO LOGIN PARA CADA CORRETOR
- Em "Minha Equipe" (GERENTE MASTER/ADMINISTRADOR), criar o botão "Enviar acesso e passo a passo", individual (em cada corretor) e em lote ("Enviar para todos os que ainda não fizeram o primeiro acesso").
- Para cada corretor selecionado que ainda NÃO fez o primeiro acesso:
  - gerar uma nova senha provisória (válida por 48 horas, com troca obrigatória no primeiro acesso);
  - enviar por E-MAIL (com a logo da LUH) e pelo botão de WHATSAPP (lista de envio com a mensagem pronta para cada corretor; o gerente clica para abrir cada conversa) o acesso e o passo a passo.
- Corretores que já fizeram o primeiro acesso não recebem nova senha (o botão mostra "Acesso já ativo"); para eles, permitir apenas "Reenviar passo a passo" sem senha.
- MENSAGEM DE WHATSAPP (editável pelo ADMINISTRADOR):
  "Olá, {PRIMEIRO_NOME}! Seu acesso à Central de Vendas da LUH Imóveis está pronto.
  Link: {LINK_DO_SISTEMA}
  Login: {EMAIL}
  Senha provisória: {SENHA_PROVISORIA} (válida por 48h)
  Passo a passo do primeiro acesso: {LINK_DO_PASSO_A_PASSO}
  Qualquer dúvida, fale com {NOME_GERENTE}."
- E-MAIL: mesmo conteúdo, com o passo a passo completo no corpo do e-mail.
- PASSO A PASSO DO PRIMEIRO LOGIN (página pública com a logo da LUH, adaptada ao celular, e também em PDF para baixar):
  1. Abra o link da Central de Vendas no celular.
  2. Instale o app: Android – baixe o app pelo link da versão atual (ou adicione à tela inicial); iPhone – no Safari, toque em Compartilhar → "Adicionar à Tela de Início".
  3. Entre com o seu e-mail e a senha provisória.
  4. Crie a sua nova senha.
  5. Complete o seu cadastro (dados pessoais, endereço, CRECI, chave Pix) e aceite os termos.
  6. Aguarde a aprovação do seu gerente (você será avisado por notificação).
  7. Permita as notificações quando o app pedir, para receber leads, plantões e avisos.
  8. Opcional: ative "Manter conectado" e o login por biometria em Configurações.
  - Cada passo com uma imagem/ilustração simples da tela correspondente.
- Registrar para cada corretor: data e canal do envio, quem enviou e o status do primeiro acesso (Não enviado, Enviado, Primeiro acesso feito, Cadastro completo, Aprovado). Mostrar esse status em "Minha Equipe", com filtro.
- Se a senha provisória vencer sem uso, o status volta para "Enviado – senha vencida" e o gerente pode reenviar.
- Enviar automaticamente, ao GERENTE MASTER, o resumo após o envio em lote: quantos receberam, por e-mail e por WhatsApp, e quem ficou sem e-mail/telefone cadastrado.
(Testes e FINALIZAÇÃO: conforme enviados pelo usuário — cada item acima deve ser testado com os casos descritos nele; manter as permissões por perfil: CORRETOR cadastra leads próprios/plantão, transforma leads, envia/valida autocadastro, cadastra imóveis e acompanha "Meus imóveis", sobe vários documentos, escolhe seus clientes; GERENTE/MASTER transferem leads, aprovam/devolvem/recusam imóveis, veem pendentes na aprovação, clientes da equipe, painel por plantão, enviam acesso; SDR distribui só leads da imobiliária; ADMINISTRADOR edita mensagem/validade do autocadastro, mensagem de acesso, parâmetro do timer de lead próprio e de aprovação de imóveis.)
- Informação do usuário sobre os itens 5 e 8: aconteceram "no app" (app mobile usado pela equipe real, ou seja, ligado à base de PRODUÇÃO). Verificar também o código do app mobile: cadastro de imóvel de terceiros (gravação/status/upload de fotos) e lista de seleção de clientes da proposta no mobile.

## Nova rodada: Central de Notificações (push + dashboard) e correção do Controle de Versão
Notas do orquestrador (restrições confirmadas pelo suporte Emergent):
- App Android é compilado pelo Emergent (EAS gerenciado). Push no app Android usa expo-notifications/Expo push com a credencial do Firebase (service-account.json) que o USUÁRIO envia no formulário do build ("Publish → Publish to Play store → Generate new build → Upload .json file"). NÃO criar google-services.json, NÃO alterar eas.json, NÃO pedir chave FCM própria. O erro atual no app ("Default FirebaseApp is not initialized ... com.emergent.luhimoveis.rrafk1") só some com o novo build; o código deve tratar esse caso com mensagem clara em português e registrar o aparelho assim que possível.
- Web/PWA/iPhone: Web Push com VAPID e service worker (verificar o que já existe; já há sino, "Ativar avisos", resumo das 8h e várias notificações).
- Versão instalada deve vir do próprio build (constante no front-end e versão do app Expo), não do banco.
- App em produção; testar só no preview. Regra permanente: web e app mobile (o desenvolvedor mobile espelha; listar mudanças de API). Apagar dados de teste ao final mantendo ADMINISTRADOR, 11 corretores, LUCIANA, lead MARCONE COSTA e dados reais.

Pedido do usuário (verbatim):
Crie (ou complete, se já existir parcialmente) a CENTRAL DE NOTIFICAÇÕES do sistema Central de Vendas, com NOTIFICAÇÕES PUSH e NOTIFICAÇÕES NA DASHBOARD, e corrija o CONTROLE DE VERSÃO.
0. DIAGNÓSTICO ANTES DE IMPLEMENTAR
- Verificar e mostrar o que já existe hoje: se o push está realmente configurado e funcionando (chaves, service worker, inscrições dos aparelhos), se existe o sino/feed de notificações na dashboard, e quais eventos do sistema já geram notificação.
- Mostrar também como o app sabe hoje a própria versão instalada (item 6).
- A partir disso, completar o que faltar, sem duplicar o que já funciona.
1. NOTIFICAÇÕES PUSH (CELULAR E COMPUTADOR)
- Implementar o push para:
  - App web instalado (PWA) e navegador: Web Push com chaves VAPID e service worker.
  - App Android (.apk): Firebase Cloud Messaging (FCM).
  - iPhone: Web Push do app instalado na tela inicial (iOS 16.4 ou superior). Mostrar ao usuário de iPhone a orientação "Instale o app na tela inicial pelo Safari para receber notificações".
- Pedido de permissão: após o login (e no primeiro acesso), exibir uma tela explicando por que as notificações são importantes (leads, visitas, plantões, aprovações, comissões) com o botão "Ativar notificações", que abre o pedido de permissão do aparelho. Se o usuário recusar, mostrar como ativar depois nas configurações do aparelho.
- Inscrever CADA APARELHO do usuário (celular, computador, tablet); um usuário pode receber em vários aparelhos. Remover inscrições inválidas ou expiradas automaticamente.
- Ao tocar na notificação, abrir o app DIRETO na tela relacionada (ex.: o lead, a visita, a proposta a aprovar, o boleto, o plantão).
- Ícone da LUH na notificação, título curto e texto com a informação principal.
- Configuração na área de Integrações (somente GERENTE MASTER): chaves do push, status e botão "Enviar push de teste".
- Em "Meu perfil": status das notificações no aparelho atual (ativadas/bloqueadas), botão "Testar notificação neste aparelho" e lista dos aparelhos inscritos (com opção de remover).
2. NOTIFICAÇÕES NA DASHBOARD (DENTRO DO APP)
- Ícone de SINO no topo de todas as telas, com contador de não lidas.
- Ao clicar: painel com as notificações mais recentes (ícone, título, texto, data/hora, lida/não lida), botão "Marcar todas como lidas" e link "Ver todas".
- Tela "Notificações" com histórico completo, filtros por tipo (Leads, Agenda/Visitas, Plantões, Propostas e Vendas, Boletos e Comissões, Equipe/Aprovações, Mensagens, Sistema) e por período, e busca.
- Clique na notificação → abre a tela relacionada e marca como lida.
- Na dashboard, card "Avisos importantes" com as pendências que exigem ação (ex.: aprovações pendentes, timer de lead vencendo, visita em 2 horas, reserva vencendo, nova versão do app), que somem quando resolvidas.
- Toda notificação push também é gravada na dashboard (o usuário que estava sem internet ou com push bloqueado vê depois no sino).
3. EVENTOS QUE GERAM NOTIFICAÇÃO (PUSH + DASHBOARD)
Garantir que TODOS os eventos já definidos no projeto gerem notificação para as pessoas corretas:
- LEADS: lead novo atribuído (roleta, SDR ou gerente), prazo de aceite da roleta, timer de atendimento vencendo e vencido, lead transferido/reatribuído, lead encerrado (para o gerente, quando configurado), lead criado pelo WhatsApp/IA.
- AGENDA E VISITAS: visita agendada (para a imobiliária), lembrete no dia anterior e 2 horas antes, status alterado (confirmado, visitou, no show, remarcou), visita sem status após o horário.
- FOLLOW-UP: follow-up do dia, atrasado, e lista de follow-ups no aviso de plantão.
- PLANTÕES: escala publicada, lembrete no dia anterior, troca/cessão (cadeia acima), ausência informada, solicitação de alteração e decisão, alteração feita pelo gerente.
- RESERVAS: reserva feita, aviso antes de vencer, reserva vencida, pedido de reserva extra e decisão.
- ORÇAMENTOS: cliente abriu o orçamento, orçamento não aberto, solicitação de orçamento ao SDR e orçamento enviado.
- PROPOSTAS E VENDAS: proposta enviada para aprovação (gerente), aprovada, devolvida para ajuste ou recusada (corretor), venda emitida.
- CLIENTES: cliente preencheu o link de autocadastro, aniversário de cliente (corretor responsável).
- BOLETOS E COMISSÕES: solicitação e aprovação de boletos, boleto gerado, cliente pagou (comissão liberada), parcela vencida, estorno, lote de comissões montado/aprovado/pago, comissões em atraso (gerente master).
- EQUIPE E APROVAÇÕES: cadastro aguardando aprovação, cadastro aprovado/devolvido/recusado, imóvel aguardando aprovação e decisão, alteração de chave Pix, mensagens para a equipe, aniversariantes.
- SISTEMA: nova versão do app, link do .apk com problema, extração grande de dados, integrações com erro (Asaas/push).
4. PREFERÊNCIAS DE NOTIFICAÇÃO (POR USUÁRIO)
- Em "Meu perfil" → "Notificações": o usuário liga/desliga o PUSH por tipo de notificação (a dashboard sempre recebe tudo).
- Notificações críticas não podem ser desligadas (ex.: aprovação pendente para gerente, lead atribuído, visita em 2 horas, versão obrigatória do app).
- Horário de silêncio opcional (ex.: das 22h às 7h, os pushes não críticos ficam só na dashboard).
5. CONTROLE E ENTREGA
- Registro de cada notificação: destinatário, tipo, data/hora, canais (push/dashboard), entregue, lida.
- Fila de envio com nova tentativa automática em caso de falha.
- Tela de acompanhamento para o GERENTE MASTER: quantos usuários estão com push ativo × bloqueado × sem aparelho inscrito, com botão para reenviar o pedido de ativação a quem não ativou.
- Não enviar a mesma notificação repetida para o mesmo evento.
6. CORREÇÃO – CONTROLE DE VERSÃO NÃO VERIFICA A VERSÃO INSTALADA NEM LEVA PARA A NOVA INSTALAÇÃO
Problema: o controle de versão não está verificando a versão instalada no aparelho do usuário e não está levando o usuário para instalar a nova versão cadastrada em "Versões do App".
Antes de corrigir:
- Mostrar como o app sabe hoje a própria versão. Causa provável: a versão "instalada" está sendo lida do mesmo cadastro da versão publicada (banco), e por isso nunca há diferença. A versão instalada precisa estar GRAVADA NO PRÓPRIO APP (no código gerado/build), e não no banco.
Corrigir para que:
- VERSÃO INSTALADA: cada build do app tenha o número da versão embutido (ex.: constante APP_VERSION no front-end e, no Android, o versionName do .apk), além da plataforma (Android .apk, PWA instalado ou navegador). Ao gerar uma nova versão, o número embutido é atualizado no build e deve ser o mesmo cadastrado em "Versões do App".
- VERIFICAÇÃO: ao abrir o app, ao voltar do segundo plano e a cada 30 minutos (parametrizável), o app consulta o servidor (endpoint de versão) e compara a versão INSTALADA com a ÚLTIMA VERSÃO PUBLICADA liberada para o perfil do usuário e para a plataforma dele (comparação por número de versão: 1.2.10 > 1.2.9).
- O app envia ao servidor, a cada login/abertura, a versão instalada e a plataforma, alimentando os números de "atualizados × pendentes" da tela do Super Admin.
- VERSÃO DESATUALIZADA:
  - Versão OPCIONAL: janela "Nova versão {número} disponível – publicada em {data}" com as notas e os botões "Atualizar agora" e "Lembrar depois" (volta a avisar na próxima abertura).
  - Versão OBRIGATÓRIA ou instalada abaixo da versão mínima: tela de bloqueio "Atualize o app para continuar", sem acesso às demais telas, só com o botão de atualizar.
- LEVAR PARA A NOVA INSTALAÇÃO, conforme a plataforma:
  - ANDROID (.apk): o botão "Atualizar agora" abre DIRETO o link de download direto do .apk cadastrado em "Versões do App" (link do Drive já convertido, sem a página de aviso de antivírus). Após o download, mostrar a orientação: "Abra o arquivo baixado e toque em Instalar. Se o Android pedir, permita instalar apps desta fonte." O app novo deve instalar POR CIMA do atual (mesmo pacote e mesma assinatura do .apk, com o número de build maior), mantendo o login e os dados.
  - PWA / NAVEGADOR: o botão "Atualizar agora" ativa a nova versão do service worker (atualização forçada), limpa o cache antigo e recarrega o app já na versão nova, sem download.
  - iPhone (PWA na tela inicial): mesma regra do PWA.
- Após atualizar, ao abrir o app, ele confirma a versão nova, o aviso deixa de aparecer, e a tela Sobre e o rodapé mostram o número novo.
- Se a versão instalada for MAIOR ou IGUAL à publicada, nenhum aviso aparece.
(Testes e FINALIZAÇÃO conforme enviados pelo usuário: ativar notificações no Android e computador e testar com ícone da LUH; iPhone instalado recebe e Safari sem instalar mostra orientação; lead atribuído gera push e sino e abre o lead; proposta para aprovação gera push ao gerente e "Avisos importantes" que some após aprovar; desligar push de "Mensagens" mantém no sino; tela do master com ativos/bloqueados/sem aparelho; 1.0.0 → publicar 1.1.0 opcional mostra janela, Android baixa .apk do Drive, PWA recarrega na 1.1.0; versão obrigatória bloqueia; após atualizar, Sobre mostra a nova e o master conta como atualizado; versão mais nova → nenhum aviso. Perfis: todos recebem seus eventos, configuram preferências e recebem avisos de versão; GERENTE MASTER configura push em Integrações, acompanha ativação e versões. Apagar dados de teste.)

## Ajuste: número da versão 1.0.4 (obrigatória) no build
Decisão do usuário: o novo build (com push e o arquivo do Firebase) será a versão "1.0.4, igual ao rascunho", "Obrigatória".
- Ajustar o número embutido do app mobile (expo.version em /app/mobile/app.json = 1.0.4, com o número de build do Android maior que o atual, se configurado) e da web (APP_VERSION em frontend/src/version.js = 1.0.4).
- Manter o rascunho 1.0.4 em "Versões do App" como RASCUNHO (o usuário publica depois de instalar o novo .apk e cadastrar o link do Drive), obrigatória, mínima 1.0.4.
- Conferir que, com o app e a web em 1.0.4, publicar a 1.0.4 não bloqueia ninguém que já esteja nela; e que um app em 1.0.0 seria bloqueado. Não alterar eas.json; não criar google-services.json.

## Ajuste: alinhar a versão para 1.0.5
O formulário de build do Emergent exige "Nome da versão" 1.0.5 (deve aumentar a cada lançamento). Alinhar tudo a 1.0.5: expo.version em /app/mobile/app.json = 1.0.5; APP_VERSION em frontend/src/version.js = 1.0.5; o rascunho real em "Versões do App" passa de 1.0.4 para 1.0.5 (continua RASCUNHO, obrigatória, mínima 1.0.5). Não alterar eas.json; não criar google-services.json. Confirmar que 1.0.5 não é bloqueado e 1.0.4/1.0.0 são, sem publicar a versão real.

---
# NOVA RODADA — Mensagem de autocadastro (primeiro nome + cargo) e aviso de cadastro finalizado
Regra permanente do usuário: "quando implementar já faça nas duas plataformas" (web + app mobile Expo em /app/mobile).

Pedido do usuário (verbatim):

Faça os seguintes ajustes no sistema Central de Vendas:
1. MENSAGEM DE ENVIO DO LINK DE AUTOCADASTRO PARA O CLIENTE – PRIMEIRO NOME E CARGO
- Na mensagem de WhatsApp do link de autocadastro enviada ao cliente, identificar quem envia usando SOMENTE O PRIMEIRO NOME do usuário, seguido do CARGO conforme o perfil dele.
- Novas variáveis:
  - {PRIMEIRO_NOME_USUARIO}: só o primeiro nome de quem está enviando (ex.: "Dionelia", e não o nome completo).
  - {CARGO_USUARIO}: cargo conforme o perfil de quem envia: Corretor(a), Gerente, Supervisor(a), Diretor(a), SDR, Financeiro, Administrador.
- Nova mensagem padrão (continua editável pelo ADMINISTRADOR em Configurações):
  "Olá, {PRIMEIRO_NOME}! Sou {PRIMEIRO_NOME_USUARIO}, {CARGO_USUARIO} da LUH Imóveis. Para agilizar o seu atendimento, preencha o seu cadastro neste link: {LINK}. É rápido e seguro."
  Exemplo: "Olá, Carlos! Sou Dionelia, Corretora da LUH Imóveis. Para agilizar o seu atendimento, preencha o seu cadastro neste link: ..."
- O cargo deve respeitar o gênero quando houver essa informação no cadastro (Corretor/Corretora, Supervisor/Supervisora, Diretor/Diretora); sem a informação, usar a forma cadastrada como padrão.
- Aplicar o mesmo padrão (primeiro nome + cargo) nas demais mensagens enviadas aos CLIENTES que identificam o remetente: envio de orçamento, card do empreendimento/imóvel, boleto/Pix, mensagens de aniversário e promoções enviadas pelo corretor.
- Disponibilizar as variáveis {PRIMEIRO_NOME_USUARIO} e {CARGO_USUARIO} na edição de todos os modelos de mensagem.
2. AVISO AO CORRETOR QUANDO O CLIENTE FINALIZAR O CADASTRO PELO LINK
- Verificar e corrigir: quando o cliente ENVIAR o formulário do link de autocadastro, o sistema deve avisar na hora o usuário que enviou o link (corretor ou outro perfil), por:
  - NOTIFICAÇÃO NA DASHBOARD (sino e card "Avisos importantes"): "{NOME DO CLIENTE} finalizou o cadastro – confira e valide";
  - PUSH no celular/computador, com o mesmo texto e o ícone da LUH.
- Ao tocar no push ou clicar na notificação, abrir DIRETO a tela de conferência do cadastro enviado (dados e documentos), com os botões "Validar e cadastrar" e "Devolver ao cliente".
- O aviso fica em "Avisos importantes" até o corretor validar ou devolver o cadastro.
- Se o corretor não validar em 24 horas (parametrizável), enviar um lembrete ao corretor e avisar também o gerente dele.
- Quando o cliente reenviar o cadastro depois de uma devolução, avisar de novo da mesma forma ("{NOME DO CLIENTE} reenviou o cadastro").
- Registrar o aviso no histórico do cliente/lead (data e hora do envio pelo cliente e do aviso ao corretor).
- Esta notificação é CRÍTICA: não pode ser desligada nas preferências de notificação.
Testes:
- A corretora Dionelia envia o link de autocadastro → a mensagem sai "Olá, {cliente}! Sou Dionelia, Corretora da LUH Imóveis..."; um gerente envia → "Sou {primeiro nome}, Gerente da LUH Imóveis...".
- Corretor envia o link de autocadastro → o cliente preenche e envia → o corretor recebe na hora o push e a notificação no sino ("{cliente} finalizou o cadastro"); tocar no push abre a tela de conferência; após validar, o aviso some de "Avisos importantes".
- Corretor não valida em 24 horas → recebe o lembrete e o gerente dele é avisado.
FINALIZAÇÃO
- Inclua os ajustes nos perfis de acesso (todos os perfis que enviam mensagens e links a clientes recebem o aviso de cadastro finalizado; GERENTE recebe o aviso de cadastro não validado em 24 horas; ADMINISTRADOR edita os modelos com as novas variáveis e o prazo do lembrete) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (links de cadastro, cadastros enviados, mensagens e notificações de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe e os demais dados reais já cadastrados.

Contexto adicional do usuário (mesma conversa): "quando o botão de envio de link de cadastro de cliente fica habilitado para envio? porque ele não esta habilitado para o gerente administrativo" — o usuário relatou que o botão de enviar link de autocadastro não está habilitado para o perfil GERENTE ADMINISTRATIVO. Detalhes de tela/plataforma ainda não informados; verificar em web e app.
Observação: o perfil "Financeiro" foi substituído anteriormente por GERENTE ADMINISTRATIVO (poderes totais); cargo a exibir para esse perfil deve ser decidido pelo builder considerando essa substituição.

---
# PRÓXIMA RODADA (enviar após a rodada atual de autocadastro/nome+cargo terminar)
Regra permanente: fazer na web e no app mobile.
Pedido do usuário (verbatim):
"data de nascimento do autocadastro tem que ser formato dd/mm/aaaa; fazer campo de escolha para o sexo feminino, masculino, prefiro não informar; o numero do telefone fazer formatação, em todos os campos de telefone colocar pais; usar letras maiusculas no nome do cliente e demais campos; no novo orçamento antes do parcelamento da intermediação colocar campo de escolha de quantidade de parcelas até no maximo em 8x para botanico;"

---
# NOVA RODADA — Orçamento: nome do PDF, sem totais, quadro de entrada, botão desconto de tabela na web
Regra permanente: fazer na web e no app mobile. O app está publicado em produção; corrigimos no preview e o usuário republica.
Pedido do usuário (verbatim):

Faça os seguintes ajustes no ORÇAMENTO do sistema Central de Vendas (todos os produtos):
1. NOME DO ARQUIVO PDF COM QUADRA E LOTE
- O arquivo PDF gerado do orçamento deve ter no nome o empreendimento, a QUADRA (ou conjunto) e o LOTE, além do cliente e da data, no padrão:
  Orcamento_{EMPREENDIMENTO}_Q{QUADRA}_L{LOTE}_{PRIMEIRO_NOME_CLIENTE}_{DD-MM-AAAA}.pdf
  Ex.: Orcamento_Botanico_Q12_L07_Carlos_15-11-2026.pdf
  - Unique: usar o conjunto no lugar da quadra (ex.: Orcamento_Unique_C01_L14_Carlos_15-11-2026.pdf).
  - Reserva do Vale: usar o nome da subdivisão (ex.: Orcamento_VistaDoVale_Q03_L10_...).
  - Imóveis de terceiros: usar o código do imóvel no lugar de quadra e lote.
- Sem acentos, espaços ou caracteres especiais no nome do arquivo.
- Usar o mesmo nome no download, na impressão (salvar como PDF), no anexo do e-mail e no link enviado ao cliente.
2. RETIRAR OS CAMPOS DE TOTAIS DO PDF
- Retirar do PDF do orçamento os campos de TOTAIS (ex.: total geral, total pago no plano, totais por bloco), mantendo os valores das parcelas, da entrada e do plano de pagamento.
3. QUADRO DE ENTRADA DO PDF – RETIRAR "ENTRADA DA LOTEADORA" E "ENTRADA DA IMOBILIÁRIA"
- No quadro de entrada do PDF do orçamento, retirar as linhas "Entrada da loteadora" e "Entrada da imobiliária", como já foi feito na tela.
- Manter no quadro a entrada total e as parcelas/vencimentos da entrada.
- Aplicar os itens 2 e 3 também na impressão e no link do orçamento enviado ao cliente, deixando o PDF igual ao que aparece na tela de novo orçamento.
4. TELA DE ORÇAMENTO NA VERSÃO WEB – BOTÃO PARA RETIRAR O DESCONTO DE TABELA
- O botão liga/desliga "Aplicar desconto de tabela" já existe na versão MOBILE da tela de orçamento, mas NÃO aparece na versão WEB (computador). Incluir o mesmo botão na versão web, com o mesmo comportamento:
  - aparece somente quando o lote tem desconto de tabela (ex.: Black Friday do Botânico, desconto por lote da Urba, pré-venda do Vista do Vale), LIGADO por padrão;
  - ao DESLIGAR, retira o desconto de tabela e recalcula na hora todos os planos (entrada, parcelas, anuais, Plano Fácil), sem recarregar a tela; a linha do desconto aparece riscada com "não aplicado";
  - ao LIGAR de novo, o desconto volta e tudo é recalculado;
  - o Desconto Urba (entrada à vista) continua funcionando independente deste botão;
  - o estado do botão é salvo no orçamento e levado à proposta, ao PDF e à impressão.
- Usar o MESMO componente e a mesma regra da versão mobile, para as duas versões ficarem sempre iguais.
- Conferir se há outras diferenças de funcionalidade entre a tela de orçamento web e a mobile (botões À VISTA, Plano Fácil, abater comissão, entrada pretendida, parcelas editáveis) e igualar a versão web à mobile.
Testes:
- Gerar o PDF de um orçamento do Botânico (quadra 12, lote 7) → o arquivo baixa com o nome Orcamento_Botanico_Q12_L07_{cliente}_{data}.pdf; do Unique → com C{conjunto}_L{lote}.
- Abrir o PDF → não aparecem os campos de totais nem as linhas "Entrada da loteadora" e "Entrada da imobiliária"; as parcelas e a entrada total continuam corretas.
- No computador, abrir um orçamento do Botânico com desconto Black Friday → o botão "Aplicar desconto de tabela" aparece; desligar → recalcula sem o desconto (228 × R$ 1.112,12 no lote de R$ 149.963,48 com entrada de 8%); ligar → volta a 228 × R$ 852,56.
- Comparar a tela de orçamento no computador e no celular → os mesmos botões e funções aparecem nas duas versões.
FINALIZAÇÃO
- Inclua os ajustes nos perfis de acesso (todos os perfis que geram orçamentos, na versão web e mobile) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (orçamentos e PDFs de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe e os demais dados reais já cadastrados.

---
# NOVA RODADA — 11 ajustes (proprietário rápido, divisão de comissão, propostas, país/telefone, endereço imobiliária, cobrança de versão, sessão única, extrações com lista, edição de leads, instalação do app)
Regra permanente: fazer na web e no app mobile. O sistema está publicado em produção; trabalhamos no preview e o usuário republica. Nota: o APK 1.0.5 com Firebase já foi gerado e instalado pelo usuário.
Pedido do usuário (verbatim):

Faça os seguintes ajustes no sistema Central de Vendas:
1. CADASTRO RÁPIDO DE PROPRIETÁRIO NA TELA DE CAPTAÇÃO DE IMÓVEL
- Na tela de cadastro/captação de imóvel de terceiros, no campo de escolha do proprietário, incluir o botão "+ Cadastro rápido de proprietário".
- Ao clicar, abre uma janela (sem sair da tela de captação, mantendo tudo o que já foi preenchido no imóvel) com poucos campos:
  - Obrigatórios: nome completo e telefone/WhatsApp (com seletor de país e máscara – item 4).
  - Opcionais: CPF/CNPJ, e-mail e observação.
- Ao salvar:
  - o proprietário é criado no CADASTRO ÚNICO (Clientes e Proprietários), ativo como PROPRIETÁRIO, com status "Cadastro incompleto", vinculado ao corretor captador;
  - ele já fica SELECIONADO como proprietário do imóvel na captação, e o corretor continua o cadastro do imóvel de onde parou;
  - permitir adicionar mais de um proprietário pelo mesmo caminho (ex.: casal, herdeiros), com percentual de cada um.
- Antes de salvar, verificar duplicidade por CPF/CNPJ, telefone e e-mail; se a pessoa já existir no cadastro único (como cliente ou proprietário), oferecer usar o cadastro existente (ativando o papel de proprietário, se for o caso) em vez de criar outro.
- Completar depois:
  - o proprietário com "Cadastro incompleto" aparece destacado na ficha do imóvel e em "Meus imóveis" do captador, com o botão "Completar cadastro do proprietário" (abre o cadastro completo: dados pessoais, cônjuge, endereço, dados bancários/Pix e documentos);
  - opção de enviar ao proprietário o LINK DE AUTOCADASTRO pelo WhatsApp (mesma rotina já existente para clientes, com a mensagem adaptada: "Olá, {PRIMEIRO_NOME}! Sou {PRIMEIRO_NOME_USUARIO}, {CARGO_USUARIO} da LUH Imóveis. Para concluirmos a captação do seu imóvel, preencha o seu cadastro neste link: {LINK}"), com o mesmo aviso ao corretor quando o proprietário finalizar.
- O cadastro rápido NÃO impede salvar o imóvel nem enviá-lo para aprovação; o gerente vê na aprovação que o cadastro do proprietário está incompleto, apenas como informação.
2. CAPTAÇÃO – SÓ A COMISSÃO INICIAL; DIVISÃO DEFINIDA NAS CONFIGURAÇÕES
- Na tela de cadastro/captação do imóvel de terceiros, o corretor informa SOMENTE a COMISSÃO INICIAL (total) do imóvel: em percentual sobre o valor de venda (ex.: 5%) ou em valor fixo (R$).
- A DIVISÃO da comissão NÃO é mais digitada na captação. Ela fica cadastrada em Configurações → "Divisão da comissão – Imóveis de terceiros" (somente GERENTE MASTER/ADMINISTRADOR), como PERCENTUAL SOBRE A COMISSÃO:
  - % do Captador (ex.: 25%)
  - % do Vendedor (ex.: 50%)
  - % da Imobiliária (ex.: 25%)
  - (opcional, conforme a estrutura da equipe) % do Supervisor, % do Gerente e % do Diretor
  - A soma dos percentuais deve ser exatamente 100%; não deixar salvar se não bater.
  - Permitir divisão diferente por tipo de imóvel (casa, apartamento, lote, chácara etc.), com uma divisão padrão para todos.
- Na tela de captação, mostrar a divisão calculada na hora a partir da comissão inicial:
  - Captador: comissão × % do captador → ex.: 5% × 25% = 1,25% do valor de venda (R$ correspondente);
  - Vendedor: 5% × 50% = 2,50% (R$);
  - Imobiliária: 5% × 25% = 1,25% (R$);
  - e os demais níveis, quando configurados.
  - Com comissão em valor fixo, a mesma lógica em R$ (ex.: R$ 10.000,00 × 25% = R$ 2.500,00 para o captador).
- QUEM PODE ALTERAR NO CADASTRO DO IMÓVEL:
  - CORRETOR: vê a divisão SOMENTE PARA CONSULTA (sem edição).
  - GERENTE e GERENTE MASTER: podem ALTERAR, no cadastro de um imóvel específico, os percentuais da divisão ou os valores (R$) de cada participante, como exceção à regra das Configurações.
    - A soma dos percentuais deve continuar exatamente 100% (ou a soma dos valores igual à comissão total); não deixar salvar se não bater.
    - O imóvel passa a mostrar a etiqueta "Divisão personalizada", e o gerente tem o botão "Voltar ao padrão das Configurações".
    - Toda alteração fica no histórico do imóvel (valor anterior, valor novo, quem alterou e quando), e o captador é notificado (painel e push).
- Se o mesmo corretor for captador e vendedor, recebe as duas partes.
- Na venda do imóvel, as comissões de cada participante (e as contas a pagar) são geradas com a divisão do imóvel (padrão ou personalizada); a venda guarda a divisão vigente na data.
- Esta regra SUBSTITUI a anterior: a divisão padrão vem sempre das Configurações e só os gerentes podem personalizá-la por imóvel.
- Imóveis já cadastrados: manter a comissão inicial e passar a usar a divisão das Configurações.
3. LISTA DE PROPOSTAS – CLICAR NA LINHA ABRE A PROPOSTA ENVIADA
- Na lista de propostas, ao clicar em qualquer ponto de uma linha (não só em um ícone), abrir a PROPOSTA ENVIADA, exatamente como foi montada/enviada:
  - cabeçalho com número da proposta, status (Em montagem, Aguardando aprovação, Em ajuste, Aprovada/Venda, Recusada, Cancelada), data de envio, corretor e produto;
  - dados do cliente e do cônjuge/2º proponente, lote/unidade, valores, entrada (com as parcelas e vencimentos), plano de pagamento, descontos aplicados e observações;
  - checklist de documentos (anexados e pendentes) e documentos anexados;
  - botão "Ver PDF" que abre o documento da proposta (pré-contrato/contratos) gerado no envio, com opção de baixar e imprimir;
  - histórico da proposta (envio, devoluções com motivo, aprovação/recusa, quem fez e quando).
- Ações disponíveis conforme o perfil e o status:
  - CORRETOR: em "Em montagem" ou "Em ajuste", botão "Editar"; em "Aguardando aprovação", "Cancelar envio"; nas demais, somente visualização.
  - GERENTE/GERENTE MASTER: em "Aguardando aprovação", botões "Aprovar", "Devolver para ajuste" e "Recusar" direto nessa tela.
- Botão "Voltar à lista" mantendo os filtros, a busca e a posição da lista.
- Na versão mobile, tocar no card da proposta abre a mesma tela.
- Respeitar a visibilidade: o corretor só abre as suas propostas; gerente, supervisor e gerente master, conforme a hierarquia.
4. PAÍS E FORMATO DE TELEFONE EM TODO O APP (COM CONFIGURAÇÃO CENTRAL)
- CONFIGURAÇÕES (GERENTE MASTER/ADMINISTRADOR), seção "Regional / País e telefone":
  - País padrão do sistema (padrão: Brasil).
  - Código do país padrão para telefones (padrão: +55).
  - Formato/máscara de telefone por país (padrão Brasil: celular (00) 00000-0000 e fixo (00) 0000-0000), com a lista de países já cadastrada com o código (DDI) e a máscara de cada um (ex.: Portugal +351, Estados Unidos +1, Paraguai +595, Argentina +54), editável.
  - Exigir ou não DDD/código de área.
  - Os telefones e o endereço da própria imobiliária (dados da empresa nas Configurações – item 5) também passam a usar o país e o formato configurados.
- EM TODOS OS CAMPOS DE TELEFONE DO APP (cadastro único de clientes e proprietários, cônjuge, telefones de recado, leads, lead do plantão, cadastro rápido de proprietário, link de autocadastro, corretores e demais usuários, primeiro acesso, Minha Equipe, dados da imobiliária):
  - seletor de PAÍS com bandeira e código (DDI), já com o país padrão das Configurações selecionado;
  - máscara automática conforme o país escolhido e validação da quantidade de dígitos;
  - gravar o telefone no formato internacional padrão (ex.: +5561999998888), para que os links de WhatsApp (wa.me), as ligações e as integrações funcionem com qualquer país;
  - exibir o telefone formatado conforme o país (ex.: +55 (61) 99999-8888).
- CAMPO PAÍS NOS ENDEREÇOS:
  - incluir o campo "País" em todos os endereços (clientes, proprietários, corretores, imóveis e dados da imobiliária), com o país padrão das Configurações já selecionado;
  - quando o país for Brasil, manter o CEP automático (ViaCEP) e os campos atuais;
  - para outros países, mostrar campos de endereço livres (endereço, cidade, estado/província, código postal), sem a busca de CEP.
- Ajustar também a extração de dados, as mensagens de WhatsApp e a busca por telefone para o novo formato.
- Converter os telefones já cadastrados para o formato internacional, assumindo o Brasil (+55) para os que não tiverem código do país, sem perder dados.
5. CONFIGURAÇÕES – ENDEREÇO COMPLETO DA IMOBILIÁRIA COM CEP AUTOMÁTICO
- Em Configurações → "Dados da imobiliária" (GERENTE MASTER/ADMINISTRADOR), incluir o ENDEREÇO COMPLETO da imobiliária com CEP automático:
  - País (padrão Brasil, conforme o item 4)
  - CEP: ao digitar, preencher automaticamente logradouro, bairro, cidade e UF (ViaCEP); para outro país, campos livres
  - Logradouro, Número, Complemento, Bairro, Cidade, UF
- Manter nessa mesma seção os demais dados da empresa: razão social, nome fantasia (LUH Imóveis), CNPJ, CRECI jurídico, telefone e WhatsApp (com o seletor de país e máscara do item 4), e-mail e site.
- Esse endereço e esses dados passam a ser usados automaticamente em: tela Sobre, rodapé dos e-mails, páginas públicas, PDFs e impressões (orçamento, proposta e contratos), mensagens e no passo a passo do primeiro login.
- Toda alteração fica no histórico (quem alterou e quando).
6. VERIFICAÇÃO – COBRANÇA DA ATUALIZAÇÃO DO APP NO CELULAR DOS USUÁRIOS
- Verificar e mostrar se o controle de versão está realmente cobrando a atualização no MOBILE (Android .apk e PWA no celular/iPhone):
  - qual é a última versão publicada em "Versões do App" e se ela está liberada para os perfis corretos;
  - qual versão cada usuário tem instalada (informada pelo próprio app a cada abertura) e em qual plataforma;
  - se o aviso de nova versão está sendo EXIBIDO no celular dos usuários desatualizados, e se a versão obrigatória está BLOQUEANDO o uso.
- Gerar um relatório na tela "Versões do App" (Super Admin) com, por usuário: nome, perfil, plataforma, versão instalada, data do último acesso, se o aviso foi exibido, quantas vezes clicou em "Lembrar depois" e se já atualizou.
- Registrar a partir de agora cada exibição do aviso, cada "Lembrar depois", cada clique em "Atualizar agora/Baixar" e a confirmação da nova versão instalada.
- Se a cobrança NÃO estiver funcionando no mobile, identificar a causa (ex.: versão instalada não embutida no build do .apk, service worker antigo em cache no PWA, verificação só no computador, verificação apenas no login e não ao abrir o app ou voltar do segundo plano) e corrigir, seguindo a regra já implementada:
  - verificar ao abrir o app, ao voltar do segundo plano e a cada 30 minutos;
  - versão opcional: aviso com "Atualizar agora" e "Lembrar depois";
  - versão obrigatória ou abaixo da mínima: tela de bloqueio até atualizar.
- Limite de adiamentos: após X vezes em "Lembrar depois" (parametrizável, padrão 3) ou X dias (padrão 7), a versão opcional passa a ser cobrada como obrigatória para aquele usuário.
- Botão "Reavisar pendentes" (já existente) envia de novo, por push e no sino, o aviso aos usuários desatualizados.
7. SOMENTE UMA SESSÃO ATIVA POR USUÁRIO (UM LOGIN POR VEZ)
- Configurar o sistema para que cada usuário tenha SOMENTE UMA SESSÃO ATIVA por vez (um aparelho/navegador conectado).
- Ao fazer login em um novo aparelho ou navegador, se o usuário já estiver conectado em outro:
  - exibir a mensagem "Você já está conectado em outro aparelho ({tipo do aparelho/navegador}, último acesso {data e hora}). Deseja entrar aqui e desconectar o outro?" com os botões "Entrar aqui" e "Cancelar";
  - ao confirmar, a sessão anterior é ENCERRADA na hora (inclusive a sessão "Manter conectado" e a biometria daquele aparelho deixam de valer até novo login), e o aparelho antigo mostra, na próxima ação, "Sua sessão foi encerrada porque sua conta foi acessada em outro aparelho" e volta para a tela de login.
- O aparelho desconectado é avisado por push ("Sua conta foi acessada em outro aparelho") e o usuário recebe também um e-mail, para identificar acesso indevido.
- As notificações push passam a ser enviadas somente ao aparelho da sessão ativa.
- Em Configurações (GERENTE MASTER/ADMINISTRADOR):
  - liga/desliga "Sessão única por usuário" (padrão: ligado);
  - exceções por perfil (ex.: permitir mais de uma sessão para o ADMINISTRADOR), se necessário.
- Tela "Sessões ativas" para o GERENTE MASTER: usuário, aparelho/navegador, plataforma, local aproximado (cidade) e horário do login, com o botão "Encerrar sessão".
- Em "Meu perfil", o usuário vê o aparelho conectado no momento e o histórico dos últimos acessos.
- Registrar no histórico cada login, cada sessão encerrada por novo acesso e quem encerrou.
8. TELAS DE EXTRAÇÃO DE CLIENTES E DE LEADS – LISTA DOS REGISTROS ABAIXO DOS FILTROS
- Aproveitar as telas "Extração de Clientes" e "Extração de Leads" para também CONSULTAR a base: logo abaixo dos filtros, apresentar a LISTA dos registros.
- SEM FILTRO: ao abrir a tela, a lista já mostra TODOS os leads (na Extração de Leads) e TODOS os clientes (na Extração de Clientes) que o usuário pode ver.
- COM FILTRO: ao aplicar os filtros, a lista é atualizada na hora mostrando somente os registros filtrados, com o total encontrado ("152 leads encontrados"). Botão "Limpar filtros" volta a mostrar todos.
- Colunas da lista:
  - Leads: nome, telefone (com ícone de WhatsApp), produto/tipo de interesse, origem, status, corretor, SDR, data de entrada, situação no CRM.
  - Clientes: nome, CPF (mascarado conforme as regras de LGPD já definidas), telefone (com ícone de WhatsApp), papel (Cliente/Proprietário), produto de interesse, corretor responsável, cidade, data de cadastro, comprou ou não.
  - As colunas exibidas seguem a mesma escolha de colunas da extração.
- Recursos da lista: paginação ou rolagem contínua, ordenação clicando no título da coluna, busca rápida por nome/telefone/CPF, e clicar na linha abre a ficha do lead ou do cliente.
- Seleção: caixa de seleção por linha e "selecionar todos" para exportar só os selecionados ou toda a lista filtrada (Excel, CSV, PDF), mantendo o registro da extração no histórico.
- Respeitar as permissões já definidas: SDR só leads; gerente/supervisor a equipe; gerente master tudo; máscara de CPF para quem não for gerente master.
- A tela "EXTRAÇÃO DE CLIENTES" NÃO deve aparecer para o perfil CORRETOR: retirar do menu (em todos os estilos: Dashboard, Lista e Kanban), bloquear o acesso por link direto e retirar dos perfis de acesso do corretor. A extração de clientes fica disponível somente para GERENTE MASTER/ADMINISTRADOR, GERENTE e SUPERVISOR (conforme a hierarquia). A Extração de Leads para o corretor continua seguindo o parâmetro já existente em Configurações (quando permitida, só os leads dele).
- Na versão mobile, a lista aparece em cards com as principais informações e as mesmas ações.
9. ALTERAÇÃO DO LEAD PRÓPRIO DO CORRETOR – COM TRAVA DO TELEFONE
- Criar a rotina de ALTERAÇÃO do lead próprio do corretor (botão "Editar" no card/detalhe do lead, no Meu CRM e na lista de leads), permitindo a manutenção de TODOS os dados do lead: nome, telefone/WhatsApp, e-mail, produto e tipo de imóvel de interesse, origem, observações e demais campos.
- TRAVA DO NÚMERO DE TELEFONE: o corretor NÃO pode mais alterar o telefone do lead quando ocorrer qualquer uma destas condições (a que acontecer primeiro):
  1. passaram 12 HORAS da inclusão do lead (prazo parametrizável em Configurações, padrão 12 horas); ou
  2. houve EVOLUÇÃO do lead no Kanban do Meu CRM (o lead foi movido da coluna inicial "Novo" para qualquer outra coluna).
- Com a trava ativa, o campo telefone aparece bloqueado (cadeado) com a explicação "Telefone bloqueado: passou do prazo de 12 horas da inclusão ou o lead já evoluiu no Kanban. Solicite a alteração ao gerente."
- Botão "Solicitar alteração do telefone": o corretor informa o novo número e o motivo; o GERENTE recebe notificação (painel e push) e aprova ou recusa. Só o GERENTE e o GERENTE MASTER podem alterar o telefone depois da trava.
- Ao alterar o telefone (antes da trava, pelo corretor, ou depois, pelo gerente), verificar duplicidade: se o novo número já pertencer a outro lead ou cliente, avisar e enviar ao gerente, sem revelar os dados ao corretor.
- Os demais campos continuam editáveis pelo corretor a qualquer momento.
- Histórico do lead: registrar toda alteração (campo, valor anterior, valor novo, quem alterou, quando e, no caso do telefone após a trava, quem aprovou).
- Leads da imobiliária (vindos da roleta/SDR) continuam com a regra atual; esta rotina vale para os leads próprios do corretor.
10. ALTERAÇÃO DE LEADS PELOS DEMAIS PERFIS (TODOS, MENOS CORRETOR)
- Criar a rotina de ALTERAÇÃO DE LEADS para os perfis SDR, SUPERVISOR, GERENTE, DIRETOR e GERENTE MASTER/ADMINISTRADOR (o CORRETOR NÃO tem acesso a esta rotina; ele só altera os seus leads próprios, pela regra do item 9).
- Acesso pelo botão "Editar" no detalhe do lead e na lista/consulta de leads (inclusive na lista da Extração de Leads), permitindo a manutenção de TODOS os dados do lead: nome, telefone/WhatsApp, e-mail, produto e tipo de imóvel de interesse, origem, observações, status e demais campos.
- Alcance por perfil (respeitando a hierarquia):
  - SDR: leads da imobiliária que ele cadastrou ou distribuiu (não altera os leads próprios dos corretores).
  - SUPERVISOR: leads do seu grupo.
  - GERENTE: leads da sua equipe, inclusive os leads próprios dos corretores.
  - DIRETOR e GERENTE MASTER: todos os leads.
- O TELEFONE pode ser alterado por esses perfis sem a trava de 12 horas/evolução no Kanban (a trava vale só para o corretor).
- Ao alterar o telefone ou o e-mail, verificar duplicidade com outros leads e clientes e avisar antes de salvar.
- A alteração do lead não muda o corretor responsável (a transferência continua pela rotina própria de transferência).
- O corretor responsável pelo lead é notificado (painel e push) quando outro perfil alterar o telefone, o produto ou o status do lead dele.
- Histórico do lead: registrar toda alteração (campo, valor anterior, valor novo, quem alterou, perfil e quando).
- Permitir também a ALTERAÇÃO EM LOTE de campos simples (ex.: origem, produto de interesse, status) para os leads selecionados, somente para GERENTE e GERENTE MASTER.
11. OFERECER A INSTALAÇÃO DO APP QUANDO O ACESSO FOR PELO SITE NO CELULAR (ANDROID)
- Identificar quando o usuário (corretor ou outro perfil) está acessando pelo SITE em um NAVEGADOR DE CELULAR (e não pelo app instalado).
- NO PRIMEIRO ACESSO/CADASTRO pelo celular (logo após completar o cadastro e trocar a senha) e nos acessos seguintes pelo navegador do celular, exibir a oferta: "Instale o app da Central de Vendas no seu celular: receba leads, visitas e avisos na hora", com os botões "Instalar app" e "Agora não".
- INSTALAÇÃO NO ANDROID:
  - Botão "Instalar app": baixar e instalar o .apk da VERSÃO ATUAL cadastrada em "Versões do App" (link de download direto do Drive, já tratado para não parar na página de aviso de antivírus), com as instruções na tela: "1. Toque em Baixar. 2. Abra o arquivo baixado. 3. Se o Android pedir, permita instalar apps desta fonte. 4. Toque em Instalar e entre com o seu login."
  - Se não houver .apk publicado, usar a instalação do app web (PWA) pelo próprio navegador (pedido de "Adicionar à tela inicial"/"Instalar app" do Chrome).
- iPhone: mostrar o passo a passo "No Safari, toque em Compartilhar → Adicionar à Tela de Início" (não há .apk para iPhone).
- BOTÃO NO MENU DO CELULAR: incluir o item "Instalar app" no menu (em todos os estilos: Dashboard, Lista e Kanban) e em "Meu perfil", visível SOMENTE quando o acesso for pelo navegador do celular; quando o usuário já estiver usando o app instalado, o botão não aparece.
- "Agora não": a oferta volta a aparecer depois de 3 dias (parametrizável); o botão do menu continua disponível.
- Após a instalação, ao abrir o app, pedir a ativação das notificações (rotina já existente).
- Registrar por usuário: oferta exibida, clicou em instalar, plataforma e se passou a acessar pelo app instalado; mostrar no relatório do Super Admin (Versões do App) quantos usuários usam o app instalado × navegador.
Testes:
- Na captação de um imóvel, clicar em "+ Cadastro rápido de proprietário", informar nome e telefone e salvar → o proprietário fica selecionado no imóvel, sem perder os dados já preenchidos, e aparece no cadastro único como proprietário com "Cadastro incompleto".
- Informar no cadastro rápido o telefone de um cliente já existente → o sistema oferece usar o cadastro existente e ativa o papel de proprietário.
- Enviar o link de autocadastro ao proprietário → ele preenche, o corretor recebe o aviso (push e sino), valida, e o status passa para cadastro completo.
- Em Configurações, cadastrar a divisão captador 25%, vendedor 50%, imobiliária 25%; na captação, informar comissão de 5% em um imóvel de R$ 400.000,00 → a tela mostra: captador 1,25% (R$ 5.000,00), vendedor 2,50% (R$ 10.000,00), imobiliária 1,25% (R$ 5.000,00); tentar salvar a divisão somando 90% → bloqueado.
- Como corretor, abrir o cadastro do imóvel → a divisão aparece só para consulta; como gerente → alterar o captador para 30% e o vendedor para 45% (somando 100%) e salvar → o imóvel mostra "Divisão personalizada", o histórico registra a alteração e o captador é notificado; "Voltar ao padrão" restaura a divisão das Configurações.
- Na lista de propostas, clicar em uma linha → abre a proposta enviada com os dados, o plano, os documentos, o histórico e o botão "Ver PDF"; como gerente, numa proposta "Aguardando aprovação", aparecem os botões Aprovar, Devolver e Recusar; "Voltar à lista" mantém os filtros.
- Em Configurações, o país padrão aparece como Brasil (+55) e a lista de países com as máscaras pode ser editada.
- Cadastrar um cliente com telefone do Brasil → máscara (61) 99999-8888 e gravação +5561999998888; trocar o país para Portugal → a máscara muda para o formato português; o botão de WhatsApp abre a conversa no número correto.
- Endereço com país Brasil → CEP automático funciona; com outro país → campos de endereço livres.
- Telefones antigos aparecem com +55 e os links de WhatsApp continuam funcionando.
- Em Configurações → Dados da imobiliária, digitar o CEP → logradouro, bairro, cidade e UF são preenchidos; completar número e salvar → o endereço aparece na tela Sobre, no rodapé do e-mail e no PDF do orçamento.
- Com um celular Android e um iPhone (PWA) em versão antiga, publicar uma versão nova → ao abrir o app, os dois mostram o aviso; o relatório do Super Admin mostra o aviso como exibido; clicar 3 vezes em "Lembrar depois" → na próxima abertura, a atualização passa a ser obrigatória.
- Entrar com o mesmo usuário no celular e depois no computador → o computador mostra o aviso de sessão em outro aparelho; ao confirmar "Entrar aqui", o celular é desconectado, recebe o push e volta para o login; a tela "Sessões ativas" mostra apenas a sessão do computador.
- Abrir a Extração de Leads sem filtro → a lista mostra todos os leads que o usuário pode ver, com o total; filtrar por status "Encerrado" e motivo "Minha Casa Minha Vida" → a lista mostra só esses; clicar em uma linha abre a ficha do lead; exportar só os selecionados.
- Entrar como corretor → a "Extração de Clientes" não aparece no menu e, ao tentar abrir pelo link direto, o acesso é bloqueado; como gerente → a tela aparece com a lista dos clientes da equipe.
- Corretor cadastra um lead e, dentro de 12 horas e sem mexer no Kanban, altera o telefone → permitido e registrado no histórico.
- Após 12 horas da inclusão → o campo telefone aparece bloqueado; os demais campos continuam editáveis.
- Mover o lead de "Novo" para "Em contato" logo após a inclusão → o telefone fica bloqueado na hora.
- Corretor solicita a alteração do telefone → gerente aprova → telefone alterado e histórico registra quem aprovou.
- Como SDR, editar um lead da imobiliária e alterar o telefone após 12 horas → permitido, com verificação de duplicidade e registro no histórico; tentar editar um lead próprio de corretor → não permitido.
- Como gerente, alterar o produto de interesse de um lead próprio de um corretor da equipe → alterado, e o corretor é notificado.
- Como corretor, a rotina de alteração de leads de outros perfis não aparece.
- Acessar o site pelo navegador de um celular Android e concluir o primeiro acesso → aparece a oferta de instalação; "Instalar app" baixa o .apk da versão atual com as instruções; após instalar e abrir o app, o botão "Instalar app" não aparece mais no menu.
- Acessar pelo computador → nem a oferta nem o botão aparecem.
- No iPhone pelo Safari → aparece o passo a passo para adicionar à tela de início.
FINALIZAÇÃO
- Inclua os ajustes nos perfis de acesso (CORRETOR: cadastro rápido de proprietário, informa a comissão inicial, consulta a divisão, abre as suas propostas, altera os seus leads próprios com a trava do telefone e solicita alteração do telefone ao gerente, vê a oferta e o botão de instalação do app; SEM acesso à Extração de Clientes e à alteração de leads de outros perfis; SDR, SUPERVISOR, GERENTE, DIRETOR e GERENTE MASTER: alteram leads conforme o alcance de cada perfil; GERENTE e GERENTE MASTER: alteram a divisão da comissão por imóvel, aprovam/devolvem/recusam propostas pela tela da proposta, aprovam alteração de telefone e fazem alteração de leads em lote; GERENTE MASTER/ADMINISTRADOR: cadastra a divisão padrão da comissão, o país e os formatos de telefone, os dados e o endereço da imobiliária, o limite de adiamentos da atualização, a sessão única e o prazo da trava do telefone, acompanha o relatório de versões e as sessões ativas; todos os perfis: telefones com país e máscara, endereços com país, cobrança da atualização do app e sessão única) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (imóveis, proprietários, propostas, leads, links de cadastro, versões, sessões e notificações de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe, o imóvel real cadastrado pelo Evandro e os demais dados reais já cadastrados.

---
# NOVA RODADA — Pix "Usar meu CPF/nome" e orçamento por valor (sem lote)
Regra permanente: fazer na web e no app mobile. Sistema publicado; trabalhar no preview, usuário republica.
Pedido do usuário (verbatim):

Faça os seguintes ajustes no sistema Central de Vendas:
1. CADASTRO – BOTÕES DE CONFIRMAÇÃO DO CPF E DO NOME NA PARTE DO PIX
- Na tela de cadastro (usuários/corretores, primeiro acesso, Meu perfil e proprietários), na seção "Dados do Pix", incluir:
  - Ao lado do campo da CHAVE PIX: botão "Usar meu CPF" – preenche o tipo da chave como CPF e a chave com o CPF já informado no cadastro (o usuário pode trocar para outro tipo de chave, se preferir).
  - Ao lado do campo NOME DO TITULAR: botão "Usar meu nome" – preenche o titular com o nome completo do cadastro.
  - Quando os dados do Pix forem iguais aos do cadastro, mostrar o selo "Confirmado – mesmo titular do cadastro".
  - Se o CPF/CNPJ ou o nome do titular do Pix forem diferentes dos do cadastro, exibir o aviso "O titular do Pix deve ser o próprio cadastrado" e não deixar salvar (regra já existente para corretores), exceto para proprietários pessoa jurídica ou casos liberados pelo GERENTE MASTER.
- Toda alteração dos dados do Pix continua gerando notificação ao gerente e registro no histórico.
2. NOVO ORÇAMENTO – CÁLCULO POR VALOR INFORMADO (SEM ESCOLHER LOTE)
- Na tela de novo orçamento, incluir o campo "Valor para cálculo (R$)" posicionado LOGO ABAIXO do campo "Loteamento / subdivisão", para o usuário informar um valor e simular os planos SEM escolher um lote/unidade.
- Para usar o valor informado, é OBRIGATÓRIO escolher antes o EMPREENDIMENTO (e a subdivisão, quando houver, ex.: Mirante, Brisas ou Vista do Vale). Sem o empreendimento, o campo fica bloqueado com o aviso "Escolha o empreendimento para calcular pelo valor".
- Ao preencher o "Valor para cálculo", o campo de escolha de LOTE fica DESABILITADO (não é possível escolher lote enquanto houver valor informado). Para escolher um lote, o usuário apaga o valor informado e o campo de lote volta a ficar habilitado.
- Se o empreendimento escolhido NÃO tiver espelho/lotes disponíveis cadastrados (ex.: Brisas do Vale sem tabela vigente, ou empreendimento ainda sem lotes), o campo de LOTE fica DESABILITADO com o aviso "Sem lotes disponíveis no espelho – informe o valor para calcular", e o cálculo é feito somente pelo "Valor para cálculo".
- O cálculo usa TODAS as regras e parâmetros do empreendimento escolhido (Configurações): entrada padrão e mínima, taxas, planos e prazos, anuais/balões, Ato Urba e Desconto Urba, Plano Fácil, entrada parcelada, divisão da entrada, dias de vencimento; os botões e campos do orçamento funcionam normalmente.
- O valor informado é tratado como o valor de tabela (sem desconto de tabela, pois não há lote); o desconto de negociação segue as regras do empreendimento.
- Para trocar a simulação por um lote real, o usuário apaga o valor informado, o campo de lote é habilitado (quando houver espelho disponível) e o valor passa a vir da tabela do lote, com recálculo.
- O orçamento por valor fica identificado como "SIMULAÇÃO POR VALOR – sem lote definido" na tela, no PDF (nome do arquivo: Orcamento_{EMPREENDIMENTO}_SIMULACAO_{CLIENTE}_{DATA}.pdf), na impressão e no link enviado ao cliente.
- O orçamento por valor pode ser salvo e enviado ao cliente, mas NÃO pode virar proposta nem reserva sem antes escolher um lote/unidade (o sistema pede para escolher o lote no espelho e recalcula com o valor da tabela).
- Disponível para todos os perfis que fazem orçamento, na versão web e mobile.
Testes:
- No cadastro, clicar em "Usar meu CPF" e "Usar meu nome" → a chave Pix e o titular são preenchidos com os dados do cadastro e aparece o selo "Confirmado"; digitar um titular diferente → aviso e bloqueio para salvar.
- Novo orçamento sem empreendimento → o campo "Valor para cálculo" fica bloqueado.
- Escolher o Botânico e informar R$ 149.963,48 com entrada de 8% → o campo de lote fica desabilitado e os planos são calculados com as regras do Botânico (ex.: sem desconto, 228 × R$ 1.112,12); o PDF sai como "Simulação por valor".
- Apagar o valor informado → o campo de lote volta a ficar habilitado.
- Escolher o Brisas do Vale (sem lotes disponíveis) → o campo de lote aparece desabilitado com o aviso, e o cálculo só é possível pelo valor.
- Escolher o Unique e informar R$ 199.990,00 → os planos seguem as regras do Unique (Ato Urba, Desconto Urba, Plano Fácil).
- Tentar transformar a simulação em proposta → o sistema pede para escolher o lote.
FINALIZAÇÃO
- Inclua os ajustes nos perfis de acesso (todos os perfis que preenchem os dados do Pix e que fazem orçamento) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (cadastros e orçamentos de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe e os demais dados reais já cadastrados.

---
# NOVA RODADA — Entrada: parcelas com valor total (loteadora + imobiliária)
Regra permanente: fazer na web e no app mobile. Sistema publicado; trabalhar no preview, usuário republica.
Pedido do usuário (verbatim):

Faça o seguinte ajuste no sistema Central de Vendas (todos os produtos):
1. "ENTRADA — COMPOSIÇÃO E PARCELAS": PARCELAS DA ENTRADA COM O VALOR TOTAL (LOTEADORA + IMOBILIÁRIA)
- Na seção "Entrada — composição e parcelas" da tela de novo orçamento, a linha "Parcelas da entrada parcelada" passa a SOMAR as parcelas da LOTEADORA com as parcelas da IMOBILIÁRIA, mostrando o VALOR TOTAL de cada parcela que o cliente vai pagar.
- Para cada parcela da entrada, exibir: número da parcela, data de vencimento e VALOR TOTAL da parcela (parte da loteadora + parte da imobiliária).
  - Na tela, abaixo do valor total, mostrar em letra menor a composição: "Loteadora R$ X + Imobiliária R$ Y".
  - Quando todas as parcelas tiverem o mesmo valor total, exibir resumido: "{qtd} × {valor total}".
- Regra de soma:
  - Parcelas da loteadora e da imobiliária com o MESMO vencimento são somadas em uma única parcela.
  - Se a quantidade ou as datas forem diferentes (ex.: loteadora em 3x e imobiliária em 5x), listar todas as datas em ordem, somando o que vence no mesmo dia e mostrando o valor total de cada data.
- O ATO (sinal pago à vista) continua aparecendo em linha própria, também com o valor total (Ato da loteadora + parte da imobiliária paga no ato).
- Incluir ao final da lista o "Total da entrada" (soma do ato e de todas as parcelas da entrada).
- As parcelas continuam editáveis separadamente (loteadora e imobiliária, cada uma com a sua crítica de soma – regra já implementada); a linha somada é apenas a apresentação do total para o cliente.
- PDF, impressão e link do orçamento enviados ao cliente: mostrar somente o valor total de cada parcela e o vencimento (sem a composição loteadora/imobiliária, seguindo a regra já aplicada no PDF).
- Aplicar também no preenchimento da proposta.
Teste:
- Unique: Ato Urba 2% com entrada parcelada em 3x e comissão da imobiliária parcelada em 3x nas mesmas datas → a linha mostra 3 parcelas com o valor total de cada uma (Urba + imobiliária), a composição em letra menor na tela e o "Total da entrada"; no PDF aparece só o valor total.
- Botânico: entrada GRUPOCAP em 4x e intermediação em 2x → a lista mostra as 4 datas, somando nas datas em que as duas vencem juntas.
FINALIZAÇÃO
- Inclua o ajuste nos perfis de acesso (todos os perfis que fazem orçamentos e propostas) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (orçamentos e propostas de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe e os demais dados reais já cadastrados.
Nota anterior: o PDF já não mostra os totais por bloco nem as linhas "Entrada da loteadora/imobiliária"; o usuário agora pede o "Total da entrada" no fim da lista de parcelas da entrada.

---
# NOVA RODADA — (1) Entrada com valor total [JÁ CONSTRUÍDO na rodada anterior: apenas conferir/ajustar o que faltar], (2) CRM Encerrado x Descartar, (3) Retirar Operações CRI
Regra permanente: fazer na web e no app mobile. Sistema publicado; trabalhar no preview, usuário republica. Cuidado com dados antigos da produção (rodadas anteriores tiveram erro 500 com registros no formato antigo): migrações/leituras devem tolerar dados antigos.
Pedido do usuário (verbatim):

Faça os seguintes ajustes no sistema Central de Vendas:
1. "ENTRADA — COMPOSIÇÃO E PARCELAS": PARCELAS DA ENTRADA COM O VALOR TOTAL (LOTEADORA + IMOBILIÁRIA)
- Na seção "Entrada — composição e parcelas" da tela de novo orçamento (todos os produtos), a linha "Parcelas da entrada parcelada" passa a SOMAR as parcelas da LOTEADORA com as parcelas da IMOBILIÁRIA, mostrando o VALOR TOTAL de cada parcela que o cliente vai pagar.
- Para cada parcela da entrada, exibir: número da parcela, data de vencimento e VALOR TOTAL da parcela (parte da loteadora + parte da imobiliária).
  - Na tela, abaixo do valor total, mostrar em letra menor a composição: "Loteadora R$ X + Imobiliária R$ Y".
  - Quando todas as parcelas tiverem o mesmo valor total, exibir resumido: "{qtd} × {valor total}".
- Regra de soma:
  - Parcelas da loteadora e da imobiliária com o MESMO vencimento são somadas em uma única parcela.
  - Se a quantidade ou as datas forem diferentes (ex.: loteadora em 3x e imobiliária em 5x), listar todas as datas em ordem, somando o que vence no mesmo dia e mostrando o valor total de cada data.
- O ATO (sinal pago à vista) continua aparecendo em linha própria, também com o valor total (Ato da loteadora + parte da imobiliária paga no ato).
- Incluir ao final da lista o "Total da entrada" (soma do ato e de todas as parcelas da entrada).
- As parcelas continuam editáveis separadamente (loteadora e imobiliária, cada uma com a sua crítica de soma – regra já implementada); a linha somada é apenas a apresentação do total para o cliente.
- PDF, impressão e link do orçamento enviados ao cliente: mostrar somente o valor total de cada parcela e o vencimento (sem a composição loteadora/imobiliária, seguindo a regra já aplicada no PDF).
- Aplicar também no preenchimento da proposta.
2. CRM – STATUS "ENCERRADO" E "DESCARTAR"
- No Meu CRM (e no detalhe do lead), o corretor passa a ter DUAS opções para tirar o lead do seu funil, com finalidades diferentes. Nas DUAS, o lead SAI DO PERFIL DO CORRETOR.
  A) ENCERRADO – lead que ainda pode ser contatado no futuro
  - Usado quando a negociação não avançou agora, mas o lead continua válido (ex.: sem perfil no momento, Minha Casa Minha Vida, comprou com terceiros, sem renda/crédito agora, desistiu por enquanto, não atende).
  - Motivo obrigatório (lista editável pelo ADMINISTRADOR) e observação opcional.
  - Ao ENCERRAR, o lead SAI DO PERFIL DO CORRETOR: deixa de aparecer no Kanban, no Meu CRM, nas listas e nas buscas do corretor e deixa de ser vinculado a ele (inclusive quando for lead próprio do corretor). O histórico registra quem era o corretor e o motivo do encerramento.
  - O lead vai para a base da imobiliária, na categoria "ENCERRADOS – PODE CONTATAR", que continua disponível para:
    - consulta e REATIVAÇÃO somente pelo SDR, GERENTE e GERENTE MASTER, que podem atribuí-lo de novo a um corretor (o mesmo ou outro) ou enviá-lo para a roleta;
    - campanhas e mensagens para clientes (respeitando o consentimento LGPD);
    - lembrete opcional de recontato: ao encerrar, o corretor pode sugerir uma data em "Recontatar em"; o aviso na data vai para o SDR/gerente responsável pela base.
  - Aparece na Extração de Leads com o status "Encerrado" e o motivo.
  B) DESCARTAR – lead a ser analisado pelo gerente para exclusão
  - Usado quando o lead não serve (ex.: telefone inválido/inexistente, duplicado, spam/teste, contato falso, pediu para não ser mais contatado, fora da área de atuação).
  - Motivo obrigatório (lista editável pelo ADMINISTRADOR) e observação opcional.
  - Ao DESCARTAR, o lead SAI DO PERFIL DO CORRETOR: deixa de aparecer no Kanban, no Meu CRM, nas listas e nas buscas do corretor e deixa de ser vinculado a ele (inclusive quando for lead próprio). O histórico registra quem era o corretor e o motivo do descarte.
  - O lead fica com o status "AGUARDANDO ANÁLISE DE DESCARTE", visível somente para o GERENTE e o GERENTE MASTER; não recebe mensagens nem campanhas.
  - O GERENTE (e o GERENTE MASTER) recebe notificação no painel e por push e vê a tela "Leads para descarte", com o motivo, quem pediu e o histórico do lead, e decide:
    - EXCLUIR: o lead é excluído da base ativa (mantendo apenas o registro mínimo da exclusão: data, quem pediu, quem aprovou e o motivo; no caso de "pediu para não ser contatado", anonimizar os dados pessoais conforme a LGPD);
    - NÃO EXCLUIR → ENCERRAR: o lead passa para "Encerrados – pode contatar";
    - REATIVAR E ATRIBUIR: o lead volta ao funil, atribuído pelo gerente a um corretor (o mesmo ou outro) ou enviado para a roleta, com o motivo registrado.
  - O corretor que pediu o descarte é notificado da decisão.
  - Exclusão em lote permitida na tela "Leads para descarte" (somente GERENTE e GERENTE MASTER).
- O status "Encerrado" já existente passa a seguir a regra A; os leads já encerrados continuam na categoria "Encerrados – pode contatar" e deixam de aparecer no perfil dos corretores.
- Registrar no histórico do lead toda mudança de status, motivo, quem fez e quem aprovou.
- Painel: quantidade de leads encerrados e descartados por corretor, por motivo e por período.
3. RETIRAR AS "OPERAÇÕES CRI" DO SISTEMA
- Retirar do sistema todas as informações de "Operações CRI" (lista de operações como Opea, True, Riza, com parcelamento máximo e % mínimo para escrituração, importada das tabelas da Urba/Unique):
  - da tela de novo orçamento e do orçamento salvo;
  - do espelho de lotes e do detalhe do lote;
  - da proposta e da tela de aprovação;
  - dos PDFs, impressões e links enviados ao cliente;
  - do cadastro/configurações do empreendimento e da rotina de importação de tabelas (a IA não deve mais extrair nem exibir essas informações).
- Remover também qualquer validação, aviso ou cálculo ligado às operações CRI.
- Os demais dados e regras do Unique continuam iguais.
Testes:
- Unique: Ato Urba 2% com entrada parcelada em 3x e comissão da imobiliária parcelada em 3x nas mesmas datas → a linha mostra 3 parcelas com o valor total de cada uma (Urba + imobiliária), a composição em letra menor na tela e o "Total da entrada"; no PDF aparece só o valor total.
- Botânico: entrada GRUPOCAP em 4x e intermediação em 2x → a lista mostra as 4 datas, somando nas datas em que as duas vencem juntas.
- Corretor encerra um lead com o motivo "Comprou com terceiros" → o lead some do Kanban, do Meu CRM e das buscas do corretor e aparece em "Encerrados – pode contatar" para o SDR e o gerente; o gerente reativa e atribui a outro corretor → o lead aparece no Kanban do novo corretor.
- Corretor descarta um lead → o lead some do Kanban, do Meu CRM e das buscas do corretor e aparece só para o gerente em "Leads para descarte"; o gerente reativa e atribui a outro corretor → o lead aparece no Kanban do novo corretor.
- Gerente exclui um lead descartado com o motivo "Telefone inválido" → o lead sai da base ativa e o histórico registra quem pediu e quem aprovou.
- Abrir um orçamento, o espelho, o detalhe de um lote e o PDF do Unique → nenhuma informação de "Operações CRI" aparece; importar uma nova tabela da Urba → as operações CRI não são extraídas.
FINALIZAÇÃO
- Inclua os ajustes nos perfis de acesso (CORRETOR: encerra e descarta os seus leads, que saem do seu perfil; SDR: consulta e reativa leads encerrados; GERENTE e GERENTE MASTER: consultam e reativam encerrados, analisam, excluem, encerram ou reativam os leads para descarte, inclusive em lote; ADMINISTRADOR: edita as listas de motivos de encerramento e de descarte; todos os perfis que fazem orçamentos e propostas: parcelas da entrada com o valor total e telas sem as operações CRI) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (orçamentos, propostas, leads, tabelas importadas e notificações de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe e os demais dados reais já cadastrados.

## Nota para a próxima rodada (decisão do usuário)
- Quem cuida da base "Encerrados – pode contatar" no dia a dia: "a" = um SDR dedicado. Lembretes de "Recontatar em" vão para o SDR. Ainda não existe usuário SDR real cadastrado.

---
# NOVA RODADA — Cobrança de atualização e biometria somente no celular
Regra permanente: fazer na web e no app mobile. Sistema publicado; trabalhar no preview, usuário republica. Tolerar dados antigos da produção.
Pedido do usuário (verbatim):

Faça os seguintes ajustes no sistema Central de Vendas:
1. COBRANÇA DE ATUALIZAÇÃO SOMENTE NA VERSÃO MOBILE
- O aviso e a cobrança de atualização do app (janela de nova versão, "Lembrar depois", limite de adiamentos e tela de bloqueio da versão obrigatória) devem acontecer SOMENTE na VERSÃO MOBILE:
  - app Android (.apk) instalado;
  - app instalado na tela inicial do celular (PWA no Android ou iPhone);
  - site aberto no navegador do celular.
- Na VERSÃO WEB no COMPUTADOR (navegador de desktop/notebook), NÃO exibir aviso, NÃO cobrar e NÃO bloquear por versão: o sistema web deve carregar sempre a versão mais recente automaticamente (atualização silenciosa do service worker e do cache ao abrir ou recarregar a página).
- Na tela "Versões do App" e no relatório do Super Admin, contabilizar "atualizados × pendentes" somente para os acessos mobile; os acessos pelo computador aparecem como "Web – sempre atualizado".
- O botão "Avisar usuários" e o "Reavisar pendentes" enviam o aviso apenas para quem usa o app no celular.
2. BIOMETRIA SOMENTE NO CELULAR – NÃO OFERECER NO COMPUTADOR
- No acesso pelo COMPUTADOR (navegador de desktop/notebook), NÃO oferecer a ativação da biometria:
  - não exibir o convite "Deseja entrar com biometria nas próximas vezes?" após o login;
  - não exibir o botão "Entrar com biometria" na tela de login;
  - ocultar a opção "Entrar com biometria" em Configurações/Meu perfil.
- A biometria continua disponível somente na VERSÃO MOBILE (app Android, app instalado na tela inicial do celular e navegador do celular).
- No computador, o login segue por e-mail e senha, com a opção "Manter conectado".
- Biometrias já cadastradas em computadores devem ser desativadas, sem afetar as cadastradas nos celulares.
Testes:
- Publicar uma versão nova obrigatória → no celular (Android e PWA) o aviso aparece e bloqueia até atualizar; no computador, o sistema abre normalmente, já na versão nova, sem nenhum aviso.
- Fazer login pelo computador → não aparece o convite nem o botão de biometria, e a opção não existe em Meu perfil; fazer login pelo celular → o convite de biometria aparece normalmente.
FINALIZAÇÃO
- Inclua os ajustes nos perfis de acesso (todos os perfis: cobrança de atualização e biometria somente no celular) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (versões e notificações de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe e os demais dados reais já cadastrados.

---
# NOVA RODADA — Pasta fixa do Drive para os APKs
Regra permanente: web + app mobile. Sistema publicado; tolerar dados antigos.
Pedido do usuário (verbatim): "manter o endreço da pasta no drive aonde o app esta mantido"
Decisões do usuário: os APKs ficam no Drive como UM ARQUIVO NOVO PARA CADA VERSÃO, SEMPRE NA MESMA PASTA (resposta "a").
Default assumido (usuário não respondeu): ao tocar "Atualizar agora"/"Instalar app", o celular BAIXA DIRETO o APK da versão atual (não abre a pasta). O link da pasta será informado pelo usuário depois, em Versões do App.
Contexto: versão atual do código 1.0.10; aparelhos em 1.0.9. Nada de alterar eas.json.

---
# NOVA RODADA — Download do único APK da pasta fixa do Drive (substitui o default da rodada anterior)
Regra permanente: web + app mobile. Sistema publicado; tolerar dados antigos.
Pedido do usuário (verbatim): "sempre na mesma pasta; baixar o unico arquivo que estará na pastas, endereço https://drive.google.com/drive/folders/1ZZSgz0uU4NrYQKv3s3WOpmv3iVraxUTC?usp=drive_link; mas ele precisa ficar disponivel para alteração;"
Entendimento: a pasta terá SEMPRE UM ÚNICO arquivo APK (o usuário troca o arquivo a cada versão). "Atualizar agora"/"Instalar app" deve baixar direto esse único arquivo da pasta, sem o usuário precisar colar o link do arquivo a cada versão. O endereço da pasta deve continuar editável em Versões do App (pelo administrador).
Link da pasta informado pelo usuário: https://drive.google.com/drive/folders/1ZZSgz0uU4NrYQKv3s3WOpmv3iVraxUTC?usp=drive_link (pré-preencher; na produção o usuário pode precisar salvar de novo após republicar).
Se o download direto do arquivo da pasta exigir alguma chave/credencial externa, avise antes de implementar.

---
# NOVA RODADA — Distribuição: roleta ou corretor direto + Roleta do Plantão (dinâmica pela escala)
Regra permanente: web + app mobile. Sistema publicado; trabalhar no preview, usuário republica. Tolerar dados antigos da produção.
Pedido do usuário (verbatim):

Faça os seguintes ajustes no sistema Central de Vendas:
1. TELA DE LEADS – BOTÃO DE DISTRIBUIÇÃO: ROLETA OU CORRETOR DIRETO
- No botão onde hoje se define a roleta do lead, oferecer duas opções:
  a) ROLETA: escolher a roleta (as roletas já cadastradas e a nova "Roleta do Plantão", item 2);
  b) ATRIBUIR DIRETO A UM CORRETOR: lista de corretores ativos com busca por nome; o lead vai direto para o corretor escolhido, sem passar pela roleta.
- Na atribuição direta:
  - o corretor recebe a notificação de novo lead (push + painel), como já acontece na roleta;
  - a atribuição direta NÃO conta como vez da roleta (não altera a ordem nem o rodízio);
  - registrar no histórico do lead quem atribuiu, para quem, data e hora, com a observação "Atribuição direta".
- Também na distribuição em lote (vários leads selecionados), permitir escolher entre roleta e corretor direto.
- Quem vê e usa o botão de distribuição (roleta e atribuição direta): SDR, Supervisor, Gerente, Diretor e Administrador.
CORRETOR:
- O botão de distribuição (roleta / atribuir a corretor) NÃO aparece para o perfil Corretor, nem no cadastro, nem na lista, nem na distribuição em lote.
- O lead cadastrado pelo corretor fica automaticamente atribuído a ele mesmo, sem passar por roleta e sem opção de escolher outro corretor.
2. ROLETA DO PLANTÃO (DINÂMICA, PELA ESCALA)
- Criar um novo tipo de roleta, "Roleta do Plantão". Nela não se anexam corretores manualmente: os participantes vêm automaticamente da ESCALA DE PLANTÃO, ou seja, todos os corretores escalados naquele dia e naquele horário.
- A roleta é dinâmica e se atualiza sozinha:
  - quando muda o turno/horário da escala, entram os corretores do novo horário e saem os do horário anterior;
  - quando a escala é alterada (troca de plantão aprovada, inclusão ou retirada de corretor), a roleta se ajusta na hora;
  - fora de qualquer horário de plantão, a roleta fica sem participantes, e os leads ficam "Aguardando distribuição", com aviso para o SDR e o gerente.
- Ordem do rodízio: segue a regra já definida para as roletas (1 a 1 / 2 a 2), entre os corretores presentes no plantão naquele momento. O corretor que entra no meio do turno vai para o fim da fila; quem sai do plantão deixa de receber, mas mantém os leads que já recebeu.
- AJUSTE MANUAL: o SDR, o Supervisor, o Gerente e o Administrador podem, sem alterar a escala:
  - retirar um corretor da roleta naquele turno (ex.: está em atendimento, ausente);
  - incluir um corretor que não está na escala naquele turno;
  - o ajuste vale só para aquele dia/turno e é registrado (quem fez, quando e motivo opcional); no turno seguinte a roleta volta a seguir a escala.
- CONFIRMAÇÃO DOS PARTICIPANTES:
  - no início de cada turno de plantão, o sistema envia ao SDR e aos Gerentes (push + painel) o pedido "Confirme os corretores da Roleta do Plantão", com a lista dos escalados naquele horário;
  - na tela de confirmação, para cada corretor: "Participando" ou "Não participando", mais a opção de incluir outro corretor; botão "Confirmar roleta";
  - enquanto não houver confirmação, a roleta funciona com todos os escalados e mostra o selo "Pendente de confirmação"; após confirmar, mostra "Confirmada por [nome] às [hora]";
  - se ninguém confirmar em 30 minutos (parâmetro editável), reenviar o pedido uma vez.
- Tela da Roleta do Plantão (SDR, Supervisor, Gerente, Diretor e Administrador): dia e turno atual, corretores participantes (origem "Escala" ou "Incluído manualmente"), retirados no turno, posição na fila, próximo a receber, quantidade de leads recebidos no turno e status da confirmação.
- O corretor não acessa a tela da roleta; apenas vê no seu painel se está ou não participando da roleta no turno atual.
Testes:
- Atribuir um lead direto a um corretor → ele recebe a notificação e a ordem da roleta não muda.
- Entrar com um corretor e cadastrar um lead → o botão de distribuição não aparece e o lead fica atribuído a ele mesmo.
- Com a escala de um dia com dois turnos (ex.: manhã com 3 corretores, tarde com outros 3), conferir que a Roleta do Plantão troca os participantes sozinha na virada do turno.
- Alterar a escala durante o turno → a roleta se ajusta na hora.
- Retirar um corretor manualmente → ele deixa de receber só naquele turno.
- Confirmação: o pedido chega ao SDR e ao gerente no início do turno, o selo muda após confirmar e o reenvio acontece após 30 minutos sem confirmação.
FINALIZAÇÃO
- Inclua as novas funções nos perfis de acesso (distribuição por roleta, atribuição direta e ajuste/confirmação da Roleta do Plantão: SDR, Supervisor, Gerente, Diretor e Administrador; Corretor sem botão de distribuição, lead cadastrado por ele fica atribuído a ele mesmo, e apenas visualiza sua participação no plantão) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (leads, escalas, roletas, confirmações e notificações de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe e os demais dados reais já cadastrados.

## Ajuste do usuário à Roleta do Plantão (mesma rodada, verbatim)
"a roleta so existe se tiver mais de um corretor nela, não tendo deve ser atribuiçao direta, pois a roleta não deve ser criada, sim uma roleta por empreendimento,"
Decisões: (1) UMA Roleta do Plantão POR EMPREENDIMENTO — o lead vai para os corretores no plantão do empreendimento de interesse dele; turnos/horários variam por empreendimento. (2) A roleta só existe com MAIS DE UM corretor; com apenas um corretor no plantão daquele empreendimento, não há roleta: o lead é atribuído direto a ele.
- Decisão do usuário: lead SEM empreendimento informado, ou cujo empreendimento não tem plantão naquele horário → fica "Aguardando distribuição" e o SDR decide (com aviso ao SDR/gerente).

---
# NOVA RODADA — Firebase google-services.json no app Android
Arquivo enviado pelo usuário (projeto Firebase "luh-imoveis", pacote com.emergent.luhimoveis.rrafk1 — conferido):
https://customer-assets-7cd3h4nn.emergentagent.net/job_luh-imoveis--9k4ochv6/artifacts/c68e8ee94169a07d_google-services%20%282%29.json
Pedido: colocar em /app/mobile/google-services.json e apontar "android.googleServicesFile" no app.json, para o push nativo Android funcionar no próximo build (1.0.10). Manter expo-notifications; não alterar eas.json. O service-account.json o usuário envia no formulário de build (não vai para o código).

---
# NOVA RODADA — Celulares registrados, aviso do plantão, leads aguardando
Regra permanente: web + app mobile. Sistema publicado; tolerar dados antigos.
Pedido do usuário (verbatim):
"Celulares Registrados: Mostre quais celulares da equipe já aceitaram as notificações e quais ainda faltam
Aviso do Plantão: Avise cada corretor no celular quando o turno começar, dizendo se ele está na roleta
Leads Aguardando: Mostre ao gerente todos os leads aguardando distribuição com um botão rápido para distribuir"
Contexto: SDR ainda não contratado — gerente/administrador cuidam dos leads aguardando. Roleta do Plantão é por empreendimento.

---
# NOVA RODADA — Lembrete do plantão e alarme de espera
Regra permanente: web + app mobile. Sistema publicado; tolerar dados antigos.
Pedido do usuário (verbatim):
"Lembrete do Plantão: Lembre cada corretor no celular 30 minutos antes do turno de plantão começar
Alarme de Espera: Avise o gerente de novo quando um lead esperar mais de 15 minutos por distribuição"
Contexto: SDR ainda não contratado — gerente/administrador cuidam dos leads aguardando. Roleta do Plantão é por empreendimento; turnos variam por empreendimento.
- Ajuste do usuário (verbatim): "os tempos devem ser parametrizaveis, sem responder volte a alertar" → os 30 min do lembrete e os 15 min do alarme são editáveis em Configurações; se ninguém distribuir, o alarme volta a avisar repetidamente até o lead ser distribuído.

---
# NOVA RODADA — Presença no plantão
Regra permanente: web + app mobile. Sistema publicado; tolerar dados antigos.
Pedido do usuário (verbatim):
"Presença no Plantão: Deixe o corretor tocar em "estou no plantão" no lembrete para o gerente saber quem chegou"
Contexto: o lembrete do plantão já existe (enviado X minutos antes do turno, tempo editável). Roleta do Plantão é por empreendimento; turnos variam por empreendimento. SDR ainda não contratado — gerente/administrador acompanham.
- Decisão do usuário (resposta "b"): só entra na Roleta do Plantão quem CONFIRMAR a presença ("estou no plantão"). Quem não confirmou não recebe leads da roleta naquele turno.
- Pedido do usuário (verbatim): "mande um aviso ao corretor que não confirmou quue enquanto ele nao confirmar na ira receber os leads de forma automática" → o corretor escalado que ainda não confirmou recebe um aviso (celular + painel) explicando que, enquanto não confirmar a presença, não vai receber leads automaticamente da roleta.
- Decisão do usuário (resposta "a"): além do lembrete e do aviso, ter também um botão "estou no plantão" no painel do app/web do corretor, para confirmar a presença sem depender da notificação.

---
# NOVA RODADA — Push Android direto pelo Firebase, com upload do service-account.json em Integrações
Regra permanente: web + app mobile. Sistema publicado; tolerar dados antigos.
Pedido do usuário (verbatim): "não seria possivel deixar um campo na integração para subir o arquivo de forma manual?" — decisões: "1 - a; 2 b; criar botão para testar,"
Contexto: no formulário de build da Emergent o campo "Upload .json file" não apareceu mais (provavelmente ficou salvo o service-account do projeto errado "gestao-de-locadora"). O app já tem google-services.json do projeto Firebase "luh-imoveis" (pacote com.emergent.luhimoveis.rrafk1), versão 1.0.10.
Decisões do usuário:
1. (a) Campo em Integrações para subir o service-account.json manualmente, somente para o ADMINISTRADOR; o arquivo fica guardado de forma protegida e nunca é exibido depois de enviado; pode ser substituído a qualquer momento.
2. (b) As notificações push do celular passam a ser enviadas SOMENTE direto pelo Firebase com esse arquivo (sem tentar pelo serviço da Emergent como alternativa).
3. Botão para TESTAR o envio (ex.: enviar push de teste ao aparelho do administrador) com resultado claro na tela.

---
# BUG — Orçamento por valor informado (sem lote) redireciona e não libera o campo de valor
Regra permanente: web + app mobile. Sistema publicado (produção pode estar em publicação antiga — ver rodada "Sobre mostra 1.0.5").
Pedido do usuário (verbatim):

Corrija o seguinte erro no sistema Central de Vendas:
ERRO – ORÇAMENTO POR VALOR INFORMADO (SEM LOTE)
Situação atual: no menu/link "Novo Orçamento", ao fazer o orçamento pelo valor (escolhendo só o empreendimento e informando o valor), assim que o empreendimento é escolhido o sistema leva para outra tela e o campo de valor não é desbloqueado para digitação.
Antes de corrigir, diagnostique e me mostre a causa, verificando:
- se ao selecionar o empreendimento existe algum redirecionamento/navegação (rota, onChange ou link) que leva para a tela de espelho/disponibilidade ou para o orçamento por lote;
- qual condição controla o bloqueio do campo "Valor do lote" e por que ela não é liberada quando há só o empreendimento escolhido;
- se o problema acontece no computador, no celular (PWA) e no app Android.
Comportamento correto:
1. Em "Novo Orçamento", escolher o modo "Orçamento por valor informado" (sem escolher quadra/lote).
2. O campo EMPREENDIMENTO (obrigatório) fica logo abaixo do LOTEAMENTO, como já definido.
3. Ao escolher o empreendimento, o sistema PERMANECE na mesma tela, sem redirecionar, e na hora:
   - desbloqueia o campo "Valor do lote" para digitação (formato R$ com máscara);
   - carrega as regras de cálculo daquele empreendimento (taxas, prazos, entrada mínima, dias de vencimento, comissão, Plano Fácil etc.);
   - mantém os campos de quadra/lote desabilitados nesse modo (e também quando não houver espelho disponível cadastrado).
4. Ao informar o valor, o orçamento é calculado normalmente, com as mesmas regras do orçamento por lote: entrada (valor ou %), desconto, planos, composição loteadora × imobiliária, vencimentos e PDF.
5. Se o usuário trocar o empreendimento, os campos financeiros são reiniciados e recalculados com as regras do novo empreendimento, sem sair da tela.
6. O orçamento salvo fica identificado como "Por valor informado – sem lote", com o empreendimento e o valor usados.
Testes:
- Novo Orçamento → por valor informado → escolher Unique → digitar R$ 199.990,00 → o campo fica liberado, a tela não muda e os planos aparecem calculados (conferir 156 × R$ 1.824,41 no plano com Plano Fácil, entrada à vista).
- Repetir com Residencial Botânico (R$ 149.963,48, desconto R$ 35.000, entrada 8% → 228 × R$ 852,56) e com Reserva do Vale (R$ 294.370,89 → 240 × R$ 1.898,07).
- Testar no computador, no celular (PWA) e no app Android.
- Trocar o empreendimento depois de digitar o valor → recalcula sem sair da tela.
FINALIZAÇÃO
- Inclua o ajuste nos perfis de acesso (todos os perfis que fazem orçamento) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (orçamentos de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe e os demais dados reais já cadastrados.

Nota do orquestrador: na rodada original da simulação por valor, a regra era "valor tratado como valor de tabela, SEM desconto de tabela" (Botânico R$ 149.963,48 com 8% → 228 × R$ 1.112,12). O teste novo do usuário pede, no Botânico, "desconto R$ 35.000 → 228 × R$ 852,56". Entenda como: o usuário pode informar um desconto no modo por valor. Se isso exigir um campo de desconto novo ou mudar a regra anterior, explique no relatório.
- Respostas do usuário (bug orçamento por valor): (1) acontece "nos dois" (produção e preview). (2) "ao escolher o enpreendimento tras todas as informações" → no modo por valor, ao escolher o empreendimento, TODAS as regras e informações dele entram sozinhas, inclusive a campanha/desconto vigente do empreendimento (ex.: Black Friday R$ 35.000 no Botânico → 228 × R$ 852,56). Isso substitui a regra anterior "por valor, sem desconto de tabela"; o botão "Aplicar desconto de tabela" deve continuar permitindo desligar.

---
# PRÓXIMA RODADA (enviar depois do bug do orçamento por valor) — Desconto promocional temporário no cadastro do loteamento
Regra permanente: web + app mobile.
Pedido do usuário (verbatim): "sugestão colocar no cadastro o valor do desconto ou o percentual no cadastro do loteamento como promocional e temporario"
Respostas do usuário (verbatim): "1 - a; 2 - a; 3 - b; 4 - b: colocar no cadastro do loteamento o percentual ou valor maximo que o corretor pode conceder"
Decisões:
1. Desconto promocional informado em VALOR (R$) OU PERCENTUAL, à escolha de quem cadastra.
2. Promoção com DATA DE INÍCIO e DATA DE FIM; desliga sozinha no fim.
3. Quem cadastra/altera: ADMINISTRADOR e GERENTE.
4. Desconto promocional e desconto de negociação do corretor NÃO se somam: vale só o MAIOR. E no cadastro do loteamento incluir o PERCENTUAL OU VALOR MÁXIMO de desconto que o corretor pode conceder.
Vale para orçamento por lote e por valor informado; o botão "Aplicar desconto de tabela" continua existindo.
- Decisão do usuário (resposta "a"): se o corretor tentar dar desconto ACIMA do máximo cadastrado no loteamento, o sistema BLOQUEIA e não deixa passar do limite.
- Complemento do usuário (verbatim): "informando que extrapolou o limite de desconto" → ao bloquear, mostrar ao corretor uma mensagem clara de que o desconto extrapolou o limite permitido (indicando o máximo do loteamento).

---
# NOVA RODADA — Retirar definitivamente a mensagem "notificações na próxima versão"
Regra permanente: web + app mobile. Sistema publicado.
Pedido do usuário (verbatim): "retire a mensagem definitivamente sobre a notifição na proxima versão, já esta atualizada para a 1.0.10 e continua com a mensagem"
Contexto: o celular do usuário está com o APK 1.0.10 e a janela "Quase lá" (MSG_FIREBASE em mobile/src/push.ts, PushPrompt.tsx) continua aparecendo — sinal de que o Android ainda responde "FirebaseApp is not initialized", ou seja, o APK 1.0.10 provavelmente foi gerado a partir de um código publicado ANTIGO, sem o google-services.json (a produção estava rodando publicação antiga).
Pedido para esta rodada:
- Retirar essa mensagem do app em definitivo (nenhuma janela/aviso dizendo que as notificações virão "na próxima versão").
- Como a mudança é no app, subir a versão para 1.0.11 (app.json e version.js). Manter google-services.json, android.googleServicesFile e o plugin expo-notifications; não mexer em eas.json.
- Para o administrador conseguir saber se o push do aparelho está funcionando sem essa janela, o erro de registro do aparelho deve ficar visível na tela "Celulares registrados" (web), não para o corretor.

---
# NOVA RODADA — 7 itens: Produtos, excluir lead (cascata), lead que entra novamente, roleta sequencial/aleatória, "Crie a sua conta", horário de notificações, bug chave Pix
Regra permanente: web + app mobile. Sistema publicado; tolerar dados antigos da produção. Versão atual do código 1.0.11 (se mudar o app, avisar). Asaas em Sandbox.
Pedido do usuário (verbatim):

1. RENOMEAR "LOTEAMENTOS" PARA "PRODUTOS" (MENU E TELA)
- No menu, o item "Loteamento(s)" passa a se chamar "Produtos".
- A tela que abre a partir desse menu também passa a se chamar "Produtos": título, subtítulo, breadcrumb, botão "Novo loteamento" → "Novo produto", textos de busca/filtro ("Buscar produto"), mensagens de lista vazia e de confirmação (ex.: "Produto salvo com sucesso").
- A tela de cadastro/edição aberta a partir da lista também troca os títulos para "Novo produto" / "Editar produto".
- Aplicar no computador, no celular (PWA) e no app Android, inclusive no menu lateral, no menu inferior/caixinha do celular e nos atalhos do dashboard que apontam para essa tela.
- Somente a troca de nome: não alterar rotas internas, permissões, dados cadastrados, regras de cálculo nem vínculos com orçamentos, propostas, espelhos e tabelas.
2. EXCLUSÃO DE LEADS INDEVIDOS – SOMENTE ADMINISTRADOR
- Na tela de Leads (em todas as visualizações: lista, kanban e dashboard) e dentro do lead, exibir o botão "Excluir lead" (ícone de lixeira) SOMENTE para o perfil ADMINISTRADOR (Gerente Master).
- Para os demais perfis (Diretor, Gerente, Supervisor, SDR, Corretor, Financeiro), o botão não aparece.
- Exclusão em lote: na lista, permitir que o Administrador selecione vários leads e use "Excluir selecionados".
- Ao excluir, abrir uma confirmação com:
  - nome e telefone do lead (ou a quantidade, no lote);
  - a lista do que será apagado junto (ex.: "3 acompanhamentos, 1 visita agendada, 2 orçamentos");
  - motivo obrigatório: "Lead duplicado", "Teste", "Spam / número inválido", "Cadastro indevido" ou "Outro" (com campo de texto);
  - aviso "Esta ação não pode ser desfeita" e botão "Confirmar exclusão".
EXCLUSÃO EM CASCATA – APAGAR TUDO O QUE ESTÁ LIGADO AO LEAD
- Ao excluir o lead, excluir junto, definitivamente, todos os registros relacionados a ele:
  - acompanhamentos, anotações, histórico de status e movimentações no kanban;
  - agenda: visitas, compromissos, lembretes e tarefas;
  - registros de distribuição (roleta, atribuição direta, transferências) e do contador/cronômetro do card;
  - notificações e alertas referentes ao lead (push e painel), inclusive "orçamento aberto";
  - solicitações de orçamento ao SDR, orçamentos e PDFs gerados para o lead;
  - links de autocadastro enviados, mensagens e conversas registradas (inclusive as do WhatsApp/IA);
  - anexos e documentos enviados pelo lead.
- Nada relacionado ao lead pode ficar órfão no banco: o lead e seus vínculos somem de todas as telas, contadores, roletas, kanbans, agendas, dashboards, extrações e relatórios.
- Se o corretor responsável tiver uma visita agendada com o lead, ele recebe uma notificação simples: "O lead [nome] foi excluído pela administração e a visita de [data/hora] foi cancelada".
- Se o lead já tiver CADASTRO DE CLIENTE vinculado, perguntar na confirmação: "Excluir também o cadastro do cliente?" (Sim / Não); com "Não", o cliente fica mantido e apenas o vínculo com o lead é removido.
LEAD COM PROPOSTA OU VENDA – AVISO REFORÇADO E EXCLUSÃO SE CONFIRMAR
- Se o lead tiver PROPOSTA ou VENDA vinculada, a exclusão segue a mesma regra (cascata), mas antes exibir um aviso reforçado, em destaque vermelho:
  "ATENÇÃO: este lead possui uma VENDA/PROPOSTA vinculada. Se prosseguir, serão excluídos também dados relevantes:"
  e listar o que será apagado, com quantidades e valores:
  - proposta(s)/venda(s): produto, quadra/lote, valor e data;
  - boletos e cobranças Pix (em aberto e pagos) e as baixas;
  - comissões (corretor, gerente, imobiliária e demais) e lançamentos de contas a pagar ligados à venda, inclusive os já incluídos em lote de pagamento;
  - pré-contrato/contrato e documentos gerados;
  - reserva do lote.
- Para prosseguir, o Administrador precisa digitar a palavra EXCLUIR e clicar em "Prosseguir com a exclusão". Com "Cancelar", nada é alterado.
- Se prosseguir, executar a exclusão completa, incluindo:
  - cancelar no Asaas os boletos e cobranças Pix ainda em aberto antes de apagá-los (para o cliente não receber cobrança de algo que não existe mais no sistema);
  - apagar a proposta/venda, boletos, cobranças, comissões, contas a pagar e contratos vinculados;
  - liberar o lote no espelho, voltando para "Disponível" (verde);
  - avisar o Financeiro, o Gerente e o corretor responsável: "A venda do lead [nome] – [produto, quadra/lote] foi excluída pela administração".
- Se houver comissão já paga (transferência Pix feita), mostrar isso no aviso ("Comissão já paga ao corretor: R$ X") para o Administrador decidir; a exclusão não estorna transferências já feitas.
LOG DE AUDITORIA
- Único registro mantido após a exclusão: quem excluiu, data e hora, motivo, nome e telefone do lead, corretor responsável, quantidade de registros apagados por tipo e, quando houver venda, produto, quadra/lote, valor da venda, boletos cancelados no Asaas e comissões excluídas.
- Os leads marcados como "Descartar" que vão para o gerente para exclusão também aparecem para o Administrador num filtro "Para exclusão", com o mesmo botão e a mesma exclusão em cascata.
3. LEAD QUE ENTRA NOVAMENTE (JÁ CADASTRADO)
- Em toda rotina de inclusão de lead (cadastro manual, SDR, plantão, autocadastro, WhatsApp/IA, formulários, importação), verificar antes se o lead já existe, pelo telefone (formato internacional E.164), e-mail ou CPF.
- Se já existir, NÃO criar um lead novo (nem duplicado): registrar a nova entrada no histórico do lead existente ("Nova entrada em [data/hora] – origem [canal] – produto [produto]") e aplicar as regras abaixo.
3.1 MESMO PRODUTO – LEAD ATIVO COM O CORRETOR
- O lead continua com o mesmo corretor.
- No kanban do corretor, a caixinha (card) do lead fica VERMELHA, com o selo "Lead entrou novamente – [data/hora] – [origem]".
- O card só volta à cor normal quando o corretor MOVIMENTAR o lead (mudar de etapa no kanban, registrar acompanhamento ou agendar visita).
- O corretor recebe notificação (push + painel): "O lead [nome] entrou novamente interessado em [produto]. Entre em contato."
- O card vermelho também aparece para o Gerente/Supervisor da equipe, para acompanhamento.
3.2 OUTRO PRODUTO – LEAD ATIVO COM CORRETOR QUE NÃO VENDE ESSE PRODUTO
- Verificar se o corretor responsável vende o novo produto de interesse (pelo vínculo corretor × produtos que ele vende; se ainda não existir, criar no cadastro do corretor o campo "Produtos que vende", com seleção múltipla, editável pelo Gerente/Administrador, e por padrão marcar todos os produtos para os corretores já cadastrados).
- Se o corretor NÃO vende o novo produto E o lead NÃO tem agendamento em aberto:
  - avisar o corretor (push + painel): "O lead [nome] demonstrou interesse em [novo produto], que você não atende. Ele será transferido para um corretor desse produto.";
  - transferir o lead automaticamente para os corretores que vendem o produto de interesse, pela distribuição já definida (Roleta do Plantão, somente entre os escalados que vendem o produto; se não houver nenhum no plantão, pela roleta do produto; se também não houver, fica "Aguardando distribuição" com aviso ao SDR e ao Gerente);
  - o novo corretor recebe o lead com todo o histórico (acompanhamentos, orçamentos e anotações anteriores) e com o selo "Lead transferido – novo interesse em [produto]";
  - registrar no histórico: corretor anterior, novo corretor, produto anterior, novo produto, data e hora, motivo "Novo interesse em produto não atendido pelo corretor";
  - avisar o Gerente/Supervisor das duas equipes, quando forem diferentes.
- Atualizar no cadastro do lead o PRODUTO DE INTERESSE para o novo produto, mantendo o produto anterior no histórico ("Interesses anteriores").
COM AGENDAMENTO EM ABERTO (visita, reunião ou compromisso futuro com o corretor atual):
- NÃO transferir automaticamente e NÃO cancelar o agendamento.
- O lead fica com o status "Transferência pendente – agendamento em aberto" e o card fica VERMELHO no kanban do corretor.
- Avisar o CORRETOR e o GERENTE dele (push + painel): "O lead [nome] demonstrou interesse em [novo produto], que o corretor [nome] não atende, mas possui agendamento em [data/hora] – [tipo]. Resolvam a situação."
- Na notificação e dentro do lead, o Gerente tem as opções:
  a) "Manter com o corretor atual" → o lead fica com ele (exceção registrada), produto de interesse atualizado;
  b) "Transferir e manter o agendamento" → transfere pela distribuição acima; o agendamento passa para o novo corretor, que é avisado da data/hora;
  c) "Transferir e cancelar o agendamento" → transfere pela distribuição acima e cancela o agendamento; o novo corretor é avisado para recontatar o cliente.
- O corretor pode registrar uma observação no lead para o gerente (ex.: "visita confirmada amanhã, cliente quer ver os dois produtos"), mas a decisão é do Gerente.
- Enquanto o Gerente não decidir, o lead continua com o corretor atual, e o aviso é reenviado ao Gerente a cada 4 horas (parâmetro editável) e também 2 horas antes do horário do agendamento.
- Registrar no histórico a decisão: quem decidiu, qual opção, data e hora.
3.3 OUTRO PRODUTO – CORRETOR VENDE OS DOIS PRODUTOS
- O lead continua com o mesmo corretor, o produto de interesse é atualizado para o novo (anterior fica no histórico) e o card fica VERMELHO, como no item 3.1, até ele movimentar o lead.
3.4 LEAD JÁ ENCERRADO OU DESCARTADO
- Se o lead existente estiver Encerrado ou Descartado (fora do perfil do corretor), ele é reativado com o produto de interesse da nova entrada e segue a distribuição normal (Roleta do Plantão/roleta do produto), com o selo "Lead reativado" e todo o histórico anterior.
4. ROLETA – FORMA DE DISTRIBUIÇÃO CONFIGURÁVEL (ALEATÓRIA OU SEQUENCIAL)
- Na criação e na edição de qualquer roleta (inclusive a Roleta do Plantão), incluir o campo obrigatório "Forma de distribuição":
  a) SEQUENCIAL: os leads seguem a ordem da fila dos corretores (1º, 2º, 3º…), na ordem definida na roleta (arrastar para ordenar); na Roleta do Plantão, a ordem inicial é a da escala;
  b) ALEATÓRIA: a cada lead, o sistema sorteia o corretor entre os que ainda NÃO receberam lead na rodada atual.
- Manter junto a configuração já existente de quantidade por vez (1 a 1 / 2 a 2).
- REGRA DA RODADA (vale para as duas formas): um corretor só volta a receber depois que TODOS os corretores participantes da roleta já receberam na rodada atual. Quando todos receberem, fecha a rodada e começa uma nova:
  - no sequencial, a nova rodada recomeça a fila na mesma ordem;
  - no aleatório, todos voltam a concorrer ao sorteio, mas o último corretor da rodada anterior não pode ser o primeiro da nova rodada (não receber 2 seguidos).
- Participantes que mudam durante a rodada (principalmente na Roleta do Plantão):
  - corretor que ENTRA (mudança de escala ou inclusão manual) entra na rodada atual como "ainda não recebeu" (no sequencial, vai para o fim da fila);
  - corretor que SAI (fim do turno, retirado manualmente, inativo, ou notificações desligadas – item 6) é retirado da rodada e não trava o fechamento dela;
  - se um corretor não puder receber naquele momento (ex.: não vende o produto do lead, regra do item 3.2), ele é pulado só naquele lead e continua como "ainda não recebeu" para o próximo lead compatível.
- Atribuição direta, transferências por decisão do gerente e leads que entram novamente (item 3) NÃO contam como vez na rodada.
- Na tela da roleta, mostrar: forma de distribuição (Sequencial / Aleatória), número da rodada atual, quem já recebeu nesta rodada (✓), quem falta receber e o próximo da fila (no sequencial) ou "sorteio entre: [nomes]" (no aleatório).
- Registrar em cada lead distribuído: roleta, forma de distribuição, número da rodada e posição.
- A forma de distribuição pode ser alterada na edição da roleta; ao alterar, a rodada atual é mantida (quem já recebeu continua marcado).
- Para as roletas já existentes, definir "Sequencial" como padrão.
5. "CRIE A SUA CONTA" – CRÍTICA DOS CAMPOS OBRIGATÓRIOS E SENHA INICIAL
CRÍTICA ANTES DE ENVIAR PARA APROVAÇÃO
- Na tela "Crie a sua conta", validar TODOS os campos obrigatórios antes de enviar o cadastro para aprovação do gerente. O cadastro só é enviado se estiver tudo correto.
- Marcar os campos obrigatórios com asterisco (*).
- Validar cada campo ao sair dele (e novamente ao clicar em "Enviar para aprovação"):
  - nome completo (nome e sobrenome);
  - CPF válido (dígitos verificadores) e não cadastrado para outro usuário;
  - e-mail em formato válido e não cadastrado para outro usuário;
  - telefone/WhatsApp válido no formato do país escolhido;
  - data de nascimento válida (maior de 18 anos);
  - CRECI (para o perfil Corretor) e demais campos obrigatórios do perfil escolhido;
  - senha dentro das regras de segurança do sistema e campo "Confirmar senha" igual à senha;
  - aceite dos termos/LGPD.
- Ao clicar em "Enviar para aprovação" com pendências:
  - NÃO enviar e NÃO criar o cadastro;
  - destacar em vermelho cada campo com problema, com a mensagem logo abaixo (ex.: "CPF inválido", "Este e-mail já possui cadastro", "As senhas não conferem");
  - mostrar no topo um resumo: "Corrija os campos destacados: [lista]";
  - levar a tela (rolar) até o primeiro campo com erro;
  - manter tudo o que já foi digitado (não limpar o formulário).
- O botão "Enviar para aprovação" fica habilitado, mas só conclui o envio quando não houver nenhuma pendência; mostrar "Enviando..." e bloquear duplo clique.
- Após o envio correto, mostrar: "Cadastro enviado para aprovação. Você será avisado quando for liberado."
- Aplicar no computador, no celular (PWA) e no app Android.
SENHA INICIAL – NÃO PEDIR PARA RECADASTRAR
- Quem criou a conta pelo "Crie a sua conta" já definiu a própria senha no cadastro. Depois da aprovação do gerente, no primeiro acesso, NÃO exigir troca nem recadastro da senha: o usuário entra direto com o e-mail e a senha que cadastrou.
- A troca obrigatória de senha no primeiro acesso continua valendo SOMENTE para usuários criados pelo Administrador/Gerente com senha provisória (enviada por WhatsApp/e-mail).
- Os demais passos obrigatórios do primeiro acesso que não sejam a senha (ex.: aceite de termos, completar dados faltantes) continuam como já estão.
- Corrigir os usuários que já criaram conta pelo "Crie a sua conta" e ainda estão com a troca de senha pendente: remover essa pendência.
6. HORÁRIO DE RECEBIMENTO DE NOTIFICAÇÕES DO CORRETOR
CONFIGURAÇÃO NO PERFIL
- No perfil do corretor (Meu perfil e cadastro do corretor), incluir o campo "Horário de recebimento de notificações", com hora inicial e hora final (ex.: das 08:00 às 18:00).
- Valor padrão para todos os corretores (inclusive os já cadastrados): 08:00 às 18:00.
- O corretor pode ajustar a própria faixa; o Gerente e o Administrador também podem ajustar no cadastro do corretor.
- Considerar o fuso horário de Brasília (America/Sao_Paulo).
FORA DO HORÁRIO
- Fora da faixa configurada, o corretor NÃO recebe notificações push (celular, PWA e computador), EXCETO quando estiver escalado de plantão naquele horário (ver abaixo).
- As notificações geradas fora do horário ficam guardadas no sino/painel do sistema (sem som e sem push) e, no início da próxima faixa, o corretor recebe um único push de resumo: "Você tem [N] notificações novas".
RELIGAR AS NOTIFICAÇÕES – SOMENTE SE ESTIVER NA ESCALA E NA ROLETA
- O sistema só religa/exige as notificações quando o corretor estiver, AO MESMO TEMPO:
  a) escalado na ESCALA DE PLANTÃO naquele dia e horário; E
  b) participando de uma ROLETA ativa (Roleta do Plantão ou outra roleta em que esteja incluído).
- Se o corretor NÃO estiver na escala e na roleta naquele momento, o sistema NÃO religa as notificações, NÃO exibe faixa vermelha e NÃO faz nenhum bloqueio: vale apenas a escolha do corretor e a faixa de horário dele.
- Quando o corretor estiver na escala e na roleta (no início do turno do plantão e a cada vez que ele abrir o sistema durante o turno), o sistema verifica se as notificações estão ligadas:
  - se o corretor desligou as notificações nas configurações do sistema, RELIGAR automaticamente;
  - se a permissão foi bloqueada no aparelho/navegador (o sistema não consegue religar sozinho), exibir uma janela pedindo para reativar, com o botão "Ativar notificações" e o passo a passo do aparelho (Android, iPhone/PWA e navegador).
- Durante o turno de plantão, o corretor recebe as notificações mesmo que o turno esteja fora da sua faixa de horário configurada.
- Registrar no histórico do corretor cada religação automática.
SE O CORRETOR DESLIGAR DE NOVO DURANTE O PLANTÃO
- Se, estando na escala e na roleta, o corretor voltar a desligar as notificações (ou continuar com a permissão bloqueada no aparelho):
  - o corretor fica BLOQUEADO PARA RECEBER LEADS: é retirado de todas as roletas, inclusive da Roleta do Plantão, enquanto as notificações estiverem desligadas (não conta como vez na rodada; os leads seguem para os próximos corretores);
  - a atribuição direta para esse corretor também mostra o aviso "Corretor com notificações desligadas – não está recebendo leads" (o SDR/Gerente pode confirmar mesmo assim, se quiser);
  - exibir no DASHBOARD do corretor uma faixa fixa em vermelho, no topo: "Você NÃO está recebendo leads porque suas notificações estão desligadas. Ative as notificações para voltar a receber." com o botão "Ativar notificações";
  - avisar o Gerente/Supervisor da equipe e o SDR (painel): "O corretor [nome] está de plantão com as notificações desligadas e não está recebendo leads".
- Assim que o corretor religar as notificações, ele volta automaticamente para as roletas (na rodada atual, como "ainda não recebeu") e a faixa vermelha some do dashboard.
- Quando o turno de plantão do corretor terminar, o bloqueio e a faixa vermelha deixam de valer (ele já não está na escala).
- Na tela da roleta e na tela da Roleta do Plantão, mostrar o corretor como "Fora – notificações desligadas".
7. ERRO – CHAVE PIX NÃO SALVA NA ALTERAÇÃO DO CADASTRO DO CORRETOR
Situação atual: ao alterar o cadastro do corretor e salvar, o registro aparece no HISTÓRICO de alterações, mas a CHAVE PIX não é gravada (ao reabrir o cadastro, a chave continua a antiga ou vazia).
Antes de corrigir, diagnostique e me mostre a causa, verificando:
- se o campo da chave Pix (e o tipo da chave: CPF, CNPJ, e-mail, telefone ou aleatória) está sendo enviado na requisição de salvar (payload do formulário);
- se o backend recebe o campo e se ele está na lista de campos permitidos para atualização (whitelist/schema/modelo) do cadastro do corretor;
- se o nome do campo é o mesmo no formulário, na API e no banco (ex.: pix_key × chave_pix × pixKey);
- se a chave Pix está gravada em outra coleção/tabela (dados bancários/financeiro) que não está sendo atualizada junto com o cadastro;
- se a confirmação de CPF/nome do titular do Pix (botões de confirmação já implementados) está bloqueando a gravação sem mostrar erro;
- por que o histórico registra a alteração mesmo sem a gravação ter sido feita.
Comportamento correto:
- Ao alterar a chave Pix (e o tipo) no cadastro do corretor e salvar, gravar no banco e exibir "Cadastro salvo com sucesso"; ao reabrir, a chave nova aparece.
- Validar o formato conforme o tipo da chave (CPF/CNPJ válidos, e-mail, telefone no formato +55, chave aleatória com 32 caracteres/UUID) e mostrar o erro no campo, sem salvar, se estiver inválida.
- O HISTÓRICO só pode ser registrado DEPOIS que a gravação for concluída com sucesso, mostrando o valor anterior e o novo (chave Pix mascarada no histórico, ex.: ***.456.789-**).
- Se a gravação falhar, mostrar a mensagem de erro na tela e NÃO registrar histórico.
- A chave Pix atualizada deve ser a usada no contas a pagar e nos lotes de pagamento de comissão a partir do salvamento (lotes já pagos não mudam).
- A mesma correção vale para quando o próprio corretor altera a chave em "Meu perfil" e para os demais dados bancários do cadastro.
- Revisar também os demais campos do cadastro do corretor (dados bancários, endereço, CRECI, produtos que vende, horário de notificações) para garantir que todos estão sendo gravados.
Testes:
- Conferir o menu e a tela "Produtos" no computador, no celular e no app Android, como Administrador, Gerente e Corretor.
- Abrir, criar e editar um produto → os títulos aparecem como "Produto" e os dados existentes continuam iguais.
- Entrar como Administrador → o botão "Excluir lead" aparece; entrar como Gerente, SDR e Corretor → o botão não aparece.
- Criar um lead de teste com acompanhamentos, visita na agenda, orçamento e notificação → excluir → conferir no banco e nas telas que nada relacionado ficou e que o log registrou as quantidades apagadas.
- Criar um lead de teste com venda, boletos (Asaas sandbox) e comissões → excluir → o aviso reforçado aparece com a lista; sem digitar EXCLUIR não prossegue; ao prosseguir, boletos cancelados no sandbox, venda/comissões/contas a pagar apagados, lote volta a "Disponível" e Financeiro/Gerente/corretor avisados.
- Excluir vários leads em lote.
- Lead ativo com corretor entra de novo no MESMO produto → não duplica, card fica vermelho e só volta ao normal depois de o corretor movimentar.
- Lead ativo com corretor que só vende Botânico entra interessado em Unique, sem agendamento → corretor é avisado, lead transferido para corretor do plantão que vende Unique, produto de interesse muda para Unique e histórico mantido.
- Mesmo caso, mas com visita agendada → não transfere, status "Transferência pendente", corretor e gerente avisados; testar as três opções do gerente (manter, transferir mantendo a visita, transferir cancelando a visita) e o reenvio do aviso.
- Lead ativo com corretor que vende os dois produtos entra em outro produto → continua com ele, produto atualizado e card vermelho.
- Lead encerrado entra de novo → reativado e distribuído pela roleta.
- Roleta SEQUENCIAL com 4 corretores, 1 a 1 → distribuir 9 leads → ordem 1-2-3-4 / 1-2-3-4 / 1 e nenhum recebe 2 antes de todos receberem 1.
- Roleta ALEATÓRIA com 4 corretores → distribuir 12 leads → em cada rodada de 4, todos recebem exatamente 1, e o último de uma rodada não é o primeiro da seguinte.
- Testar 2 a 2 nas duas formas.
- Roleta do Plantão: um corretor entra no meio da rodada (recebe ainda nessa rodada) e outro sai (a rodada fecha sem ele).
- Atribuição direta no meio da rodada → não altera quem já recebeu.
- "Crie a sua conta": enviar com campos vazios, CPF inválido, e-mail já cadastrado e senhas diferentes → não envia, campos destacados com mensagem e dados mantidos; corrigir tudo → envia para aprovação.
- Aprovar a conta criada pelo "Crie a sua conta" → primeiro acesso entra direto com a senha cadastrada, sem pedir troca.
- Usuário criado pelo Administrador com senha provisória → continua exigindo troca no primeiro acesso.
- Corretor com faixa 08:00–18:00, sem plantão: gerar notificação às 19:00 → sem push, fica no painel; às 08:00 recebe o push de resumo.
- Corretor FORA da escala desliga as notificações às 10:00 → nada é religado, sem faixa vermelha, sem bloqueio.
- Corretor NA escala e NA roleta desliga as notificações → são religadas automaticamente; desliga de novo → sai das roletas, faixa vermelha no dashboard, gerente e SDR avisados; religar → volta para a roleta e a faixa some.
- Corretor de plantão até 13:00 com notificações desligadas → às 13:01 o bloqueio e a faixa vermelha deixam de valer.
- Corretor escalado às 19:00 (fora da faixa 08–18) → recebe as notificações durante o plantão.
- Chave Pix: em um corretor de TESTE, alterar a chave Pix pelo cadastro (Gerente/Administrador) e por "Meu perfil" (Corretor), nos cinco tipos de chave → salvar, reabrir e conferir que a chave nova aparece e o histórico mostra anterior × novo; testar chave inválida (não salva, sem histórico); conferir que o contas a pagar usa a chave nova.
FINALIZAÇÃO
- Inclua as alterações nos perfis de acesso ("Produtos" no lugar de "Loteamentos", mantendo as mesmas permissões; "Excluir lead" com exclusão em cascata, inclusive de vendas, somente para o ADMINISTRADOR; alerta de lead que entrou novamente para Corretor, Supervisor e Gerente; decisão de transferência pendente por agendamento para Gerente e Administrador, com observação do Corretor; campo "Produtos que vende" editável por Gerente e Administrador; configuração da forma de distribuição da roleta para SDR, Gerente e Administrador; validação do "Crie a sua conta" e senha inicial sem recadastro para todos os perfis; horário de notificações editável pelo Corretor, Gerente e Administrador, com religação e bloqueio de leads somente para corretor na escala e na roleta; chave Pix editável pelo próprio Corretor, Gerente, Financeiro e Administrador) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (leads, acompanhamentos, agendas, orçamentos, propostas, vendas, boletos de sandbox, comissões, transferências, roletas, rodadas e escalas de teste, contas criadas em teste pelo "Crie a sua conta", corretores de teste, chaves Pix de teste, notificações e logs de teste, produtos de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe (com as chaves Pix reais) e os demais dados reais já cadastrados.

---
# NOVA RODADA — Acesso do admin (URGENTE), relógio dos leads sem horário noturno, confirmação de nova senha, clonar acesso, entrada Urba < 3% com comissão
Regra permanente: web + app mobile. Sistema publicado (produção); versão do código 1.0.11.
Pedido do usuário (verbatim):
"o relogio dos leads devem desconsiderar o horario noturno, quando um leads for adiocionado no horario noturno adicionar o horario da atribuição até as 9hs da manhã do dia seguinte e mais o tempo do leads; quando for criar uma nova senha perguntar se deseja realmente criar nova senha; perdi o acesso do admin, ao clicar mudar senha sai achando que não tinha reiniciado; levar o registro do admin na implantação para resolver; criar botão para clonar acesso e licenças para outro perfil; na tela novo orçamento do unique ao informar que a entrada urba for menor 3%, a parte que compete a comissão da imobiliaria, deve participar também somando junto com as parcelas da urba"

Itens:
1. URGENTE – ACESSO DO ADMIN PERDIDO NA PRODUÇÃO: o usuário clicou em mudar senha do admin, saiu achando que não tinha alterado e perdeu o acesso. Ele pede para "levar o registro do admin na implantação" (na próxima publicação, restaurar o acesso do ADMINISTRADOR principal admin@luhimoveis.com.br). Fazer de forma segura: restaurar uma única vez na próxima publicação (não deixar uma porta permanente que sobrescreva a senha a cada reinício), destravar bloqueios/sessão única/troca pendente desse usuário, e não apagar nenhum dado real. Após entrar, o usuário troca a senha. Também investigar o fluxo de "mudar senha": por que o usuário ficou sem saber se a senha foi alterada (deve mostrar confirmação clara de sucesso).
2. Relógio (timer) dos leads desconsidera o horário noturno: lead atribuído no horário noturno começa a contar às 9h da manhã do dia seguinte, somando o tempo do lead a partir daí.
3. Ao criar uma nova senha, perguntar "Deseja realmente criar uma nova senha?" antes de concluir.
4. Botão para CLONAR acessos e licenças (permissões) de um perfil/usuário para outro.
5. Unique – Novo orçamento: quando a entrada Urba for menor que 3%, a parte da comissão da imobiliária também participa do parcelamento, somando junto com as parcelas da Urba.
- Decisões do usuário: (2) horário noturno começa às 18:00 (até 09:00 do dia seguinte), deixar editável em Configurações. (4) Clonar acesso: as DUAS coisas — copiar permissões de um usuário para outro usuário E copiar as permissões de um perfil inteiro para criar um perfil novo.
- Regra do usuário para o clonar acesso (verbatim): "a copia do perfil é sempre levando e nunca trazendo os perfis" → o botão fica no perfil/usuário de ORIGEM e LEVA (copia) as permissões dele PARA outro perfil/usuário escolhido; não existe a opção de "trazer/importar" permissões de outro para o que está aberto.

---
# PRÓXIMA RODADA (enviar após a rodada atual do acesso do admin)
Pedido do usuário (verbatim): "ao clicar nos campos de login os mesmos devem reiniciar"
Entendimento: na tela de login (web e app), ao tocar/clicar nos campos de e-mail e senha, o conteúdo preenchido antes (inclusive o que o navegador/celular preencheu sozinho) é apagado para digitar do zero.
Pedido do usuário (verbatim): "criar um link na aba conta coma função de atualizar a versão"
Entendimento: na aba "Conta" (app Android e celular/PWA; no computador também, se existir a aba), um link/botão "Atualizar versão" que mostra a versão instalada e a mais recente e, no Android, baixa o APK atual da pasta fixa do Drive (mesma rotina do "Atualizar agora"); no navegador/PWA, força o carregamento da versão mais recente.

---
# NOVA RODADA — Kanban colorido (opção)
Regra permanente: web + app mobile. Sistema publicado; versão do código 1.0.11.
Pedido do usuário (verbatim): "na tela kanban, dar uma opção de usar colorida ou normal, a colorida as caixinhas devem ser coloridas com cores pertinentes ao momento mas cores translucidas, verde para novo, vermelho para vencido, as demais voce decide"
Contexto: já existe card vermelho com selo para "Lead entrou novamente" e "Transferência pendente"; manter esses alertas distinguíveis no modo colorido.
Pendente (sem resposta do usuário): ele pediu "no unique no novo orcamento quando houver parcelamento juntar as parcelas da urba e da imobiliaria" — já implementado em rodadas anteriores; aguardando onde ele vê separado. Não mexer nisso nesta rodada.

---
# BUG/REGRA — Unique: juntar parcelas da Urba e da imobiliária na entrada (produção 1.0.11)
Pedido do usuário (verbatim): "no unique no novo orcamento quando houver parcelamento juntar as parcelas da urba e da imobiliaria"
Onde vê separado: lista "Parcelas da entrada parcelada" do Novo Orçamento, no sistema publicado 1.0.11, com Ato de 3% ou mais.
Decisão do usuário: quando as datas da Urba e da imobiliária forem diferentes, "A imobiliária passa a vencer nas mesmas datas da Urba, e tudo vira uma linha só por parcela".

---
# PRÓXIMA RODADA (enviar após o bug das parcelas da Unique) — Orçamento busca o lead
Regra permanente: web + app mobile. Versão do código 1.0.11.
Pedido do usuário (verbatim): "na tela de orçamento em vez de procurar o cliente, buscar o cadastro do leads"
Contexto: já existe "transformar lead em cliente" (lead → cadastro único) e a proposta exige cliente cadastrado.
Decisões do usuário ("1 - b; 2 - a; 3 - a"):
1. A busca do orçamento mostra LEADS e CLIENTES juntos, com etiqueta "Lead" ou "Cliente".
2. Quando o orçamento de um lead virar proposta, o lead é transformado em cliente na hora (usando a rotina já existente lead → cliente), com os dados já cadastrados, pedindo só o que faltar.
3. O corretor vê só os leads/clientes dele na busca; gerente vê os da equipe (seguindo a hierarquia já existente).

---
# NOVA RODADA — Botão "Orçar" no lead e orçamentos dentro do lead
Regra permanente: web + app mobile. Sistema publicado; versão do código 1.0.11.
Pedido do usuário (verbatim):
"Botão Orçar no Lead: Coloque um botão "Orçar" no card do lead que já abre o orçamento com ele escolhido
Orçamentos no Lead: Mostre dentro do lead todos os orçamentos já enviados para ele"
Contexto: o Novo Orçamento já busca "Lead ou cliente" juntos; o lead vira cliente ao emitir a proposta, e os orçamentos passam para o cliente.
- Decisão do usuário (resposta "c"): cada orçamento na lista dentro do lead mostra produto, lote (ou "simulação por valor"), valor, data e se o link foi aberto pelo cliente, e tem um botão para REENVIAR pelo WhatsApp.

---
# NOVA RODADA — Lembrete de link de orçamento não aberto
Regra permanente: web + app mobile. Sistema publicado; versão do código 1.0.11.
Pedido do usuário (verbatim):
"Link Não Aberto: Lembre o corretor quando o cliente não abrir o orçamento em um dia, com reenvio num toque"
Contexto: o sistema já registra se o link do orçamento foi aberto (Não enviado / Enviado / Aberto N× / Sem abertura) e já existe o botão "Reenviar" pelo WhatsApp dentro do lead (só para orçamentos válidos). Corretor tem horário de notificações (padrão 08:00–18:00) e há horário noturno 18:00–09:00 no relógio dos leads.
- Decisão do usuário (resposta "a"): o prazo do lembrete de link não aberto é ajustável em Configurações, padrão 24 horas.

---
# NOVA RODADA — 11 itens: nome automático, 4 cenários, PDF comparativo, autocadastro (máscaras/RG/checklist), cores do kanban no servidor, espelho "Todos", Origens do Lead, aniversários, regras da escala, prioridade/conflitos, dias da semana
Regra permanente: web + app mobile. Sistema publicado; tolerar dados antigos. Versão do código 1.0.11.
Pedido do usuário (verbatim, resumido só na forma; manter todas as regras):

1. NOVO ORÇAMENTO – NOME PREENCHIDO AUTOMATICAMENTE
- O campo "Nome do orçamento" vem preenchido assim que o lote é escolhido: produtos com QUADRA: "QD 05 LT 42"; com CONJUNTO (Unique): "CJ 01 LT 17"; por valor informado: "[PRODUTO] – VALOR R$ 199.990". Sempre 2 dígitos e rótulo conforme o cadastro do produto (Quadra ou Conjunto).
- Plano diferente do padrão acrescenta, separado por " - ": entrada maior que a padrão "ENT R$ 50.000"; desconto "DESC 3%" (ou "DESC R$ 35.000"); Plano Fácil "PF"; prazo diferente "180X", "120X + ANUAIS"; entrada parcelada "ENT 3X". Ex.: "QD 05 LT 42"; "QD 05 LT 42 - ENT R$ 50.000"; "CJ 01 LT 17 - DESC 3% - ENT 3X - PF".
- Atualiza sozinho quando lote, entrada, desconto ou plano mudam, enquanto o usuário não editar; se editar, mantém o digitado, com botão "Restaurar nome automático".
2. ATÉ 4 CENÁRIOS NA MESMA SESSÃO DE ORÇAMENTO
- Até 4 cenários no mesmo orçamento (mesmo cliente/lead): mesmo lote com outra condição, outro lote do mesmo produto, ou lote de outro produto.
- Abas/cartões "Cenário 1 – QD 05 LT 42" etc. Botões por cenário: "Salvar cenário", "Duplicar cenário", "Excluir cenário". "+ Novo cenário" (em branco ou com mesmo cliente e produto); com 4, desabilita com "Limite de 4 cenários por orçamento".
- Cada cenário calculado independente com todas as regras do produto e nome automático próprio. Não permitir cenários idênticos: "Este cenário já existe".
- Ao reabrir, os cenários aparecem juntos e podem ser editados, duplicados ou excluídos. Na lista de orçamentos: "3 cenários" e os nomes.
- Na proposta, o corretor escolhe o cenário: "Usar este cenário na proposta".
3. IMPRESSÃO E ENVIO – CENÁRIOS LADO A LADO (COMPARATIVO)
- Impressão, PDF e envio (WhatsApp/e-mail/link) levam TODOS os cenários lado a lado. PDF em paisagem, uma coluna por cenário (até 4), nome do cenário no topo, linhas alinhadas: produto, quadra/conjunto e lote, área (m²); valor de tabela, desconto, valor final; entrada (com parcelas quando parcelada); Plano Fácil; plano (qtd × valor); anuais/intermediárias; índice de correção e dias de vencimento; bloco da intermediação/imobiliária conforme regras já existentes do PDF do cliente.
- Linha que não se aplica: "—". Destacar o que muda entre cenários (ex.: negrito).
- Manter logo, cabeçalho, dados do corretor, observações/validade. A divisão interna da comissão continua NÃO saindo no PDF do cliente.
- Nome do arquivo: "Orçamento - QD 05 LT 42 x QD 02 LT 45.pdf"; mesmo lote: "Orçamento - QD 05 LT 42 - 3 cenários.pdf". Um cenário: PDF como hoje.
- Ao imprimir/enviar, permitir desmarcar cenários (padrão todos marcados). No celular, comparativo na tela com rolagem horizontal; PDF mantém colunas. Alerta de "orçamento aberto" continua funcionando.
4. FORMULÁRIO DE AUTOCADASTRO ENVIADO AO CLIENTE
- CPF com máscara 000.000.000-00, só números, validar dígitos ("CPF inválido"). Telefone com seletor de país (padrão +55) e máscara (XX) XXXXX-XXXX / (XX) XXXX-XXXX; outros países, máscara do país; gravar em E.164. Mesmas regras para 2º proponente/cônjuge e todos os campos de CPF/telefone. CEP 00000-000 com busca automática; data de nascimento dd/mm/aaaa.
- Documento: tipo RG ou CNH. RG: número, ÓRGÃO EMISSOR obrigatório (lista SSP, PC, DETRAN, IFP, IIRGD, SDS, SESP, PM, CBM, MD, Outro com texto) e UF obrigatória; data de emissão opcional. CNH: número de registro, órgão emissor (padrão "DETRAN", editável) e UF. Sem órgão/UF com número preenchido: "Informe o órgão emissor e a UF". Exibir no contrato/proposta "RG 1234567 SSP/DF" ou "CNH 01234567890 DETRAN/DF". Mesma regra para cônjuge.
- Checklist de documentos ao clicar "Enviar": tudo anexado → envia. Faltando → janela com pendentes, cada um com "Anexar agora"; botões "Anexar documentos" (volta rolando ao primeiro pendente) e "ENVIAR ASSIM MESMO" (envia e marca "Documentação pendente: [lista]"). Corretor notificado com a lista; selo "Documentação pendente" no cliente, some quando anexados. Cliente completa depois pelo link (válido) ou corretor anexa. Campos obrigatórios de dados continuam impedindo envio; só documentos permitem "Enviar assim mesmo".
5. KANBAN – GUARDAR A OPÇÃO DE CORES NO SERVIDOR
- Gravar a escolha de cores (modo, cores de colunas/cards, tema) nas preferências do usuário no servidor; vale após logout/login, recarregar, atualizar app ou limpar cache, e igual em computador, PWA e app. Salva automático com aviso "Preferência de cores salva". Individual. Botão "Restaurar cores padrão". Alertas automáticos (entrou novamente, transferência pendente) têm prioridade. Aplicar em todos os kanbans com opção de cores.
6. ESPELHO DE LOTES – OPÇÃO "TODOS" (PADRÃO: DISPONÍVEIS)
- Filtros com "Todos": situação (Disponível, Todos, Reservado, Vendido/Indisponível e demais), quadra/conjunto (Todas), condomínio/etapa (Todos). Sempre abre em "DISPONÍVEL" (e os outros em Todos). Com "Todos", mostra todos com as cores. Contagem no topo "Disponíveis 120 | Reservados 8 | Vendidos 312" em qualquer filtro. "Limpar filtros" volta ao padrão. Computador, PWA, app e também na escolha de lote do orçamento/proposta (com "Todos", vendidos/reservados aparecem só para consulta; só disponíveis podem ser escolhidos).
7. ORIGEM DO LEAD – TABELA E ALTERAÇÃO PELOS GERENTES
- Tabela "Origens do Lead": descrição, ativa/inativa, ordem. Iniciais: Plantão Stand, Plantão Tenda, Campanha Meta, Panfletagem, Faixas.
- Tela "Origens do Lead" é uma opção DENTRO de Configurações (mesmo padrão visual), sem item novo no menu principal; aparece só para Gerente, Diretor e Administrador. "+ Nova origem" (obrigatória, sem repetida); editar descrição (reflete em todos os leads); ativar/inativar (inativa some para novos leads, fica nos antigos e relatórios); ordenar arrastando; não excluir origem usada (só inativar); nunca usada pode excluir.
- Campo ORIGEM em todas as telas de lead (cadastro manual, SDR, plantão, kanban, filtros, relatórios, dashboards, extrações) usa SOMENTE a lista (sem digitação livre). Migração: origens já gravadas fora da lista entram na tabela (ativas). Origens automáticas das integrações (WhatsApp/IA, autocadastro, formulários) também viram registros da tabela.
- Alterar origem (dentro do lead/edição e em lote "Alterar origem"): só GERENTE, DIRETOR e ADMINISTRADOR; demais perfis veem bloqueado (cadeado) após gravado; no lead novo, quem cadastra escolhe. Motivo opcional; histórico com anterior, nova, quem, data/hora. Não muda corretor, roleta, rodada nem status. Relatórios usam a nova origem, com filtro "Origem original".
8. ANIVERSÁRIO DA EQUIPE – AVISO AOS GERENTES
- Rotina diária pela data de nascimento de todos os usuários ativos. Às 08:00 de Brasília (editável), aviso aos Gerentes, Diretores e Administrador: push + sino e WhatsApp/e-mail pelos canais já configurados (cada canal liga/desliga). Texto editável: "🎉 Hoje é aniversário de [Nome] ([cargo] – equipe [equipe]). Não esqueça de dar os parabéns!", com botão "Enviar parabéns pelo WhatsApp" (abre WhatsApp do aniversariante com mensagem pronta editável). Vários no dia: um aviso com a lista. Aniversariante gestor não recebe o próprio aviso. 29/02 em ano não bissexto: avisar em 28/02. Sem idade/ano. Sem duplicidade no dia.
- Card "Aniversariantes" no dashboard de Gerentes, Diretores e Administrador: do dia (destaque) e próximos do mês, com nome, cargo, equipe e dia.
- Em Configurações, "Aniversários da equipe": liga/desliga, horário, canais, modelos do aviso e da mensagem de parabéns, opção (desligada por padrão) de parabéns automático ao aniversariante em nome da LUH com a logo. Lista "Usuários sem data de nascimento".
9. ESCALA DE PLANTÃO – NOVAS REGRAS (cada uma liga/desliga, padrão ligadas)
a) Evitar a MESMA DUPLA em plantões consecutivos (ex.: JACY + PAULA na segunda não se repete no plantão seguinte daquele local); em turnos com 3+, vale para cada par; variar duplas ao longo do mês.
b) Evitar o MESMO CORRETOR em dias consecutivos de calendário, inclusive virada de semana/mês, considerando a escala já publicada do período anterior e TODAS as escalas do corretor (ex.: Garden sexta + Botânico sábado).
- São regras de "EVITAR" (preferência forte): só quebra se impossível (poucos corretores, folgas, férias, indisponibilidades, restrições do item 11, produtos que vende), o mínimo possível, marcando com ícone ("Dupla repetida" / "Dias consecutivos") e resumo "Escala gerada com X exceções às regras" com lista e motivo. Funcionam junto com as regras existentes sem desfazer nenhuma.
- Edição manual e trocas: aviso "Esta alteração gera [dupla repetida / dias consecutivos]. Deseja confirmar mesmo assim?", Gerente decide; registrar exceções confirmadas no histórico.
10. CONFLITO ENTRE ESCALAS E PRIORIDADE
- Campo obrigatório "PRIORIDADE" em cada escala (1 = maior). Ex.: Garden 1, Unique 2, Botânico 3. Mesma prioridade permitida (conflito decidido pelo Gerente). Tela "Prioridade das escalas" com arrastar, editável por Gerente e Administrador.
- Corretor NÃO pode estar em duas escalas no MESMO DIA. Ex.: EVANDRO no Garden (1) na sexta não pode estar no Botânico (3) nem em outra na sexta.
- Geração: gerar/considerar primeiro as de maior prioridade e excluir esses corretores nas de menor. Se uma de maior prioridade ocupar depois um corretor já em menor no mesmo dia, a maior prevalece: ele sai da menor, sistema sugere substituto (respeitando itens 9 e 11 e demais regras) e avisa o Gerente para confirmar.
- Manual/trocas: outra escala de prioridade MAIOR → bloquear "[Corretor] já está escalado em [Escala] (prioridade X) neste dia"; MENOR → avisar "Ao confirmar, [Corretor] será retirado da escala [Escala] (prioridade Y) neste dia" e sugerir substituto; MESMA → avisar e Gerente escolhe.
- Rotina "Verificar conflitos de escala" (publicadas e rascunho; também violações do item 11): automática ao gerar/publicar/alterar escala e aprovar trocas; diária de madrugada para os próximos 60 dias; manual pelo botão "Verificar conflitos". Tela "Conflitos de escala": data, corretor, escalas (com prioridade), situação ("Resolvido automaticamente pela prioridade" / "Pendente – mesma prioridade" / "Pendente – aguardando substituto" / "Restrição de dia da semana"), botões "Resolver" e "Ver escala". Avisar (push + painel) os Gerentes das escalas envolvidas e o corretor retirado: "Você foi retirado do plantão [Escala] em [data] porque está escalado em [Escala de maior prioridade]". Roleta do Plantão usa só a escala que ficou.
11. ESCALA – DIAS DA SEMANA (seleção múltipla)
a) Em cada escala, "Dias da semana em que a escala funciona" (Dom…Sáb, atalhos "Todos", "Seg a Sex", "Fim de semana"). Ex.: Garden Sex/Sáb/Dom; Botânico Seg a Sáb; Stand Todos. Opcional: horários/turnos por dia da semana. Gerador cria plantões só nos dias marcados; outros dias vazios/cinza "Sem plantão". "Plantão extra" manual em data fora dos dias, com aviso "Dia fora dos dias da escala – confirmar plantão extra?". Roleta do Plantão e confirmação de participantes seguem só esses dias/turnos.
b) No cadastro do corretor (e nas regras da escala): "Dias em que NÃO pode ser escalado" (múltipla), valendo para TODAS as escalas (padrão) ou escalas escolhidas (múltipla); várias restrições por corretor, com validade opcional (início/fim) e observação. Gerador NUNCA escala nesses dias (restrição, não preferência); faltando corretor, vaga "Vaga sem corretor disponível" e aviso no resumo. Manual/trocas: "[Corretor] tem restrição para [dia da semana] nesta escala"; só Gerente/Administrador confirmam como exceção (histórico); para o corretor, troca bloqueada. Cadastram: Gerente e Administrador; corretor pode SOLICITAR restrição com motivo (pendente até aprovação do Gerente). Ícone de restrições ao lado do nome na escala (tocar/passar o mouse lista dias e escalas).
TESTES pedidos pelo usuário: nome automático (QD 05 LT 42 → "- ENT R$ 50.000" → volta; Unique CJ com "DESC 3% - ENT 3X - PF"; edição manual mantida e "Restaurar"); 4 cenários + 5º bloqueado + idêntico avisado; valores (Botânico R$ 149.963,48 desc R$ 35.000 entrada 8% → 228 × R$ 852,56; Unique R$ 199.990,00 com Plano Fácil → 156 × R$ 1.824,41); PDF 4 colunas paisagem com "—" e nome com lotes, WhatsApp no celular; desmarcar 1 → 3 colunas; reabrir e usar cenário na proposta; autocadastro com máscaras, CPF inválido, E.164, RG sem órgão/UF não avança, "RG ... SSP/DF" na proposta, "Enviar assim mesmo" com pendência e selo que some; cores do kanban persistem (logout, recarregar, limpar cache, celular, outro usuário, restaurar); espelho abre em Disponível, "Todos", contagem, volta ao padrão; Origens dentro de Configurações (sem item no menu, corretor não vê, 5 iniciais, nova "Indicação", repetida bloqueia, inativar, não excluir usada, migração); alteração de origem por gerente e em lote, corretor/SDR bloqueados, relatório e "Origem original"; aniversário com 2 usuários de TESTE (um aviso, sem idade, sem duplicar, gestor aniversariante não recebe o próprio, botão parabéns, card, 29/02); escala de TESTE de 1 mês com os 11 corretores e 2 por turno sem dupla consecutiva nem dias consecutivos (sáb/dom e virada do mês), poucos corretores com exceções e resumo, regra desligada, troca manual com aviso; conflitos de TESTE (Garden 1, Botânico 3, EVANDRO sexta; bloqueio manual; retirada com substituto e avisos; mesma prioridade pendente; botão Verificar); dias da semana de TESTE (Garden Sex/Sáb/Dom, plantão extra na quarta, restrição Seg/Qua todas + Dom só Botânico, validade vencida, manual só gerente, troca do corretor bloqueada, vaga sem corretor, solicitação pendente).
FINALIZAÇÃO (do usuário): incluir nos perfis de acesso (nome automático, 4 cenários e PDF comparativo para quem faz orçamento; selo/notificação de documentação pendente para Corretor, Supervisor e Gerente; cores do kanban gravadas para quem usa kanban; espelho "Todos" com padrão Disponível para quem acessa o espelho; Origens do Lead em Configurações e alteração de origem só Gerente, Diretor e Administrador; aniversários, card e configuração para Gerente, Diretor e Administrador; regras da escala, prioridade, conflitos, dias da semana e restrições para Gerente e Administrador, com aviso ao Corretor e solicitação de restrição pelo Corretor) e nos planos do sistema. Ao terminar, apagar todos os dados de teste (orçamentos, cenários, PDFs, clientes, links, documentos, leads, origens de teste, usuários de teste, escalas/conflitos/restrições de teste, notificações e preferências de teste), mantendo o ADMINISTRADOR principal, os corretores reais (com as preferências de cores que já tiverem), as 5 origens iniciais e as origens reais migradas, as escalas reais publicadas e os demais dados reais.
- Info do usuário sobre a escala (verbatim): "depende da escala unique 1 corretor por turno, no botanico hoje parametrizado 2 porem pode ser um também" → Unique: 1 corretor por turno (regra de dupla não se aplica; vale só a de dias consecutivos). Botânico: parametrizado 2 por turno, mas pode ter 1 (se faltar corretor, aceitar 1 sem tratar como erro).

---
# NOVA RODADA — Impressão direta, preferência de turno, quantidade por dia/"Todos" e exceções
Regra permanente: web + app mobile (Expo). Sistema publicado. Versão atual 1.0.11 — esta rodada mexe no app nativo (impressão): subir para 1.0.12, mantendo package com.emergent.luhimoveis.rrafk1, google-services.json e expo-notifications; não mexer em eas.json.
Pedido do usuário (forma condensada, todas as regras mantidas):
1. IMPRESSÃO DIRETA EM IMPRESSORA DA REDE
- Botão "IMPRIMIR" (ícone impressora) em: Orçamento (inclusive comparativo até 4 cenários), Proposta, Disponibilidade/Espelho, Tabela de preços do produto. Gera o PDF (mesmo layout do PDF/envio quando existir) e abre a impressão NATIVA do aparelho, que encontra impressoras na mesma rede Wi-Fi:
  - App Android: serviço de impressão nativo do Android (Print Framework / Mopria / Serviço de impressão padrão); window.print() de WebView não serve. Verificar como o app é gerado (é Expo) e usar a impressão nativa adequada (ex.: expo-print).
  - Navegador/PWA (Android e iPhone/AirPrint): abrir o PDF e chamar a impressão do sistema. Computador: janela de impressão do navegador com o PDF.
  - Não fazer varredura própria de rede. Manter "Baixar PDF" e "Compartilhar/Enviar".
  - Falha/sem impressora: "Nenhuma impressora encontrada. Verifique se o celular e a impressora estão na mesma rede Wi-Fi" com "Ver como ativar a impressão" e "Baixar PDF".
- Layout A4 com logo LUH, cabeçalho, data/hora da impressão, nome do usuário, "Página X de Y":
  a) Orçamento: igual ao PDF do cliente (1 cenário retrato; 2–4 em paisagem lado a lado), opção de desmarcar cenários, sem divisão interna da comissão.
  b) Proposta: proponente(s), produto, quadra/conjunto e lote, valores, plano com parcelas e vencimentos, composição loteadora/construtora × imobiliária, campos de assinatura; divisão interna da comissão só para perfis internos, com "Via do cliente" (sem divisão) marcada por padrão.
  c) Espelho: conforme os FILTROS da tela (padrão Disponíveis; ou Todos, por quadra/conjunto, por condomínio), cores, legenda, contagem por situação, "Disponibilidade em dd/mm/aaaa hh:mm – sujeita a alteração"; formato "Mapa/grade" ou "Lista" (quadra, lote, área, valor, situação); paisagem quando largo.
  d) Tabela: tabela vigente (produto, mês/vigência, quadra/conjunto, lote, área, valor, condições/planos), filtro opcional por quadra/conjunto e situação (padrão só disponíveis), paisagem se muitas colunas, cabeçalho repetido em todas as páginas.
  - Forçar impressão de cores de fundo; quebras de página sem cortar linhas.
- Ajuda "Impressão" em Configurações (e no link do erro): Android → Configurações → Dispositivos conectados → Preferências de conexão → Impressão → ativar "Serviço de impressão padrão" (ou instalar "Mopria Print Service"), mesma rede Wi-Fi; iPhone → impressora AirPrint na mesma rede; Computador → impressora instalada no Windows/Mac.
- Permissões: quem já acessa cada tela, com as mesmas regras de visibilidade (corretor só os dele; dados internos só perfis internos). Registrar no histórico do orçamento/proposta quem imprimiu e quando.
2. ESCALA – PREFERÊNCIA DE TURNO (MANHÃ/TARDE) COM PERCENTUAIS
- Nas regras da escala e no cadastro do corretor: percentuais Manhã/Tarde somando 100% (um calcula o outro), ex. JACY 70/30, IURY 20/80, PAULA 50/50; "Sem preferência" (padrão de todos os atuais = 50/50); atalhos "Só manhã" (100/0) e "Só tarde" (0/100). Vale para todas as escalas (padrão) ou diferente por escala; validade opcional e observação.
- Cada turno da escala é classificado Manhã ou Tarde (ex.: 08–13 Manhã, 13–18 Tarde); integral/noite fora do cálculo.
- Gerador distribui o mais próximo dos percentuais (ex.: 10 plantões 70/30 ≈ 7 manhã/3 tarde). Ordem: 1º restrições de dias, dias de funcionamento e quantidade por dia/turno (inclusive exceções – item 3) (obrigatórias); 2º conflito/prioridade (obrigatória); 3º evitar duplas e dias consecutivos; 4º preferência de turno; 5º equilíbrio. Sem conseguir: resumo "Preferência de turno não atendida integralmente: [corretor] – desejado 70% manhã / obtido 55% manhã".
- Gerente pode marcar a preferência como "Obrigatória" → vira restrição (nunca no outro turno; faltando, "Vaga sem corretor disponível" no resumo).
- Manual/trocas: fora da preferência → só aviso "Turno fora da preferência do corretor"; se Obrigatória → só Gerente/Administrador confirmam como exceção (histórico).
- Tela da escala mostra por corretor "Manhã X (Y%) | Tarde Z (W%)" ao lado do desejado, verde se dentro de 10 p.p., amarelo se fora.
- Cadastram: Gerente e Administrador; corretor vê no perfil e pode SOLICITAR alteração (motivo), pendente até aprovação.
3. ESCALA – QUANTIDADE POR DIA (NÚMERO OU "TODOS") E EXCEÇÃO POR PERÍODO
- Grade "Quantidade de corretores por plantão": linha por dia da semana × coluna por turno; valor = quantidade (sem limite fixo) ou "TODOS". Ex.: Seg–Sex 1, Sáb 2, Dom Todos. Atalhos "Aplicar a Seg a Sex", "Aplicar ao fim de semana", "Aplicar a todos os dias". Dias sem funcionamento "Sem plantão" bloqueados. Opcional "mínima" e "ideal" por dia/turno. Escalas existentes mantêm a quantidade em uso hoje.
- "Todos" = corretores ATIVOS da escala (que vendem o produto) e APTOS no dia/turno, excluindo restrição de dia/preferência obrigatória, quem está em escala de prioridade maior no dia, folga/férias/indisponível. Em "Todos" não se aplicam duplas/dias consecutivos e não contam para equilíbrio nem percentuais. Selo "TODOS" com lista de incluídos e excluídos (motivo).
- "+ Exceção de quantidade": data inicial e final (1 ou mais dias), dias da semana no período (opcional, padrão todos), turnos (Manhã/Tarde/ambos), quantidade ou "Todos", motivo. Várias exceções; prevalecem sobre a regra padrão; sobrepostas → vale a maior ("Todos" maior). Em período já gerado/publicado: "Regerar os dias afetados agora?" → completa sem retirar os já escalados e avisa os incluídos (push + painel). Lista de exceções com editar/excluir.
- Gerador usa a quantidade do dia (exceção ou padrão) com as demais regras; dupla só vale com 2+ e não em "Todos"; faltando: "Vaga sem corretor disponível" e resumo "[data] – [escala] – [turno]: faltam X corretor(es)"; equilíbrio considera o total de vagas (fins de semana bem distribuídos).
- Tela: "preenchido/necessário" ("2/2" verde, "1/2" amarelo, "0/2" vermelho, "TODOS (8)"), ícone nos dias com exceção mostrando o motivo. Manual: acima → aviso "Acima da quantidade prevista para este dia"; abaixo → "Abaixo da quantidade prevista"; Gerente decide. Roleta do Plantão e confirmação de participantes consideram todos os escalados (inclusive "Todos"). Configuram: Gerente e Administrador.
TESTES do usuário: Imprimir no APP ANDROID instalado (orçamento 1 e 4 cenários, proposta, espelho Disponíveis e Todos, tabela) abre a impressão do Android com a impressora da rede; repetir navegador do celular, iPhone PWA, computador; layouts (paisagem, cores/legenda, cabeçalho repetido, sem cortar linhas); fora da rede → mensagem e ajuda; corretor só os dele; "Via do cliente"; novo .apk instala por cima. Preferência (escalas de TESTE): 70/30, 20/80, sem preferência, só manhã obrigatória → mês gerado próximo dos percentuais, obrigatório nunca à tarde, demais regras valendo; muitos preferindo manhã → resumo; troca manual → aviso; solicitação pendente. Quantidade (TESTE): Seg–Sex 1, Sáb 2, Dom Todos → quantidades exatas, domingo com aptos e excluídos com motivo, indicadores. Exceção de 1 dia (4) e de 3 dias "Todos" só manhã → prevalecem; sobreposição → maior; período publicado → regerar completa sem retirar e avisa. Poucos corretores → vagas abertas e resumo; fins de semana distribuídos; incluir um a mais → aviso e permite.
FINALIZAÇÃO: incluir nos perfis de acesso (Imprimir para quem acessa cada tela e ajuda "Impressão"; preferência por Gerente/Administrador com visualização e solicitação pelo Corretor; quantidade, "Todos" e exceções por Gerente/Administrador) e nos planos. Apagar dados de teste (orçamentos, propostas, PDFs, registros de impressão, escalas, preferências, quantidades e exceções de teste), mantendo ADMINISTRADOR principal, corretores reais, escalas reais publicadas (com quantidades em uso) e demais dados reais.

### Impressão — complemento (palavras do usuário)
"se tiver como colocar também a impressora de rede que está ligada na rede no roteador por cabo"
- O plantão usa impressora Wi-Fi comum e também impressora de rede ligada ao roteador por cabo. Quem imprime: corretor pelo celular e recepção/gerente pelo computador (ambos).

## Próxima rodada — Prioridade das escalas
Pedido do usuário: "Prioridade das Escalas: Defina a ordem de prioridade entre Garden, Unique, Botânico e Reserva para resolver conflitos"
- Decisão do usuário: não criar escalas de Unique e Reserva agora; só definir a prioridade das 3 escalas que já existem.
- O usuário não informou a ordem; usar como padrão (maior → menor): 1) Garden, 2) Botânico Domingo, 3) Botânico Semana. O usuário poderá alterar depois em Escala → Locais.
- Não alterar plantões já gerados/publicados.

## Próxima rodada — Painel da Roleta em Fila ou Caixinhas (Kanban) com ordem arrastável
(Regra contínua: tudo na web/PWA E no app Android Expo.) Texto do usuário, literal:

1. PAINEL DA ROLETA – VISUALIZAÇÃO EM FILA OU EM CAIXINHAS (KANBAN) COM ORDEM ARRASTÁVEL
OPÇÃO DE VISUALIZAÇÃO
- No painel da roleta (todas as roletas, inclusive a Roleta do Plantão), incluir o seletor de visualização:
  a) FILA DE ATENDIMENTO: lista na ordem de atendimento (1º, 2º, 3º…), como hoje;
  b) CAIXINHAS (KANBAN): cada corretor em uma caixinha (card), organizadas em colunas.
- A escolha da visualização fica gravada nas preferências do usuário (no servidor) e é trazida sempre do mesmo jeito, no computador, no celular (PWA) e no app Android.
COLUNAS DO KANBAN
- "PRÓXIMO A RECEBER" (o 1º da fila, em destaque);
- "NA FILA" (os demais que ainda não receberam na rodada atual, na ordem de atendimento);
- "JÁ RECEBEU NESTA RODADA";
- "FORA DA ROLETA" (retirados no turno, notificações desligadas, fora do plantão, conflito de escala), com o motivo.
INFORMAÇÕES DENTRO DE CADA CAIXINHA
- foto e nome do corretor;
- posição na fila (nº) e número da rodada atual;
- situação na rodada: "Falta receber" / "✓ Recebeu" (com hora do último lead);
- quantidade de leads recebidos no turno e no dia;
- tempo desde o último lead recebido (ex.: "há 35 min");
- origem na roleta: "Escala" ou "Incluído manualmente"; turno do plantão (Manhã/Tarde) e escala;
- produtos que vende;
- status das notificações (ligadas/desligadas) e se está participando (confirmado pelo SDR/Gerente);
- leads em aberto sem atendimento (contador do card do lead), quando houver;
- botões rápidos: "Retirar do turno", "Ver leads do corretor" e "Atribuir lead direto".
MUDAR A ORDEM DE ATENDIMENTO ARRASTANDO
- Na visualização em CAIXINHAS e também na FILA, permitir arrastar e soltar (drag and drop) para mudar a ordem de atendimento:
  - arrastar uma caixinha para cima/para frente dentro de "Na fila" ou para "Próximo a receber" muda a posição dela na fila; as demais posições são renumeradas automaticamente;
  - arrastar de "Fora da roleta" para "Na fila" inclui o corretor no turno (como inclusão manual, se ele estiver apto);
  - arrastar de "Na fila" para "Fora da roleta" retira o corretor do turno (pedir motivo opcional);
  - arrastar de "Já recebeu nesta rodada" para "Na fila" devolve a vez ao corretor nesta rodada (ex.: lead inválido/duplicado), com confirmação "Devolver a vez a [corretor]?".
- No celular: arrastar com o dedo (segurar e mover) e também setas ▲▼ em cada caixinha para quem prefere tocar.
- A nova ordem vale IMEDIATAMENTE para a distribuição dos próximos leads e fica mantida até o fim da rodada; na rodada seguinte:
  - na Roleta do Plantão, volta para a ordem padrão (ordem da escala);
  - nas demais roletas sequenciais, opção na roleta "Manter a ordem alterada nas próximas rodadas" (Sim/Não – padrão: Não).
- Na roleta com forma de distribuição ALEATÓRIA, a ordem não se aplica (é sorteio): as caixinhas aparecem sem número de posição e o arrastar só serve para incluir/retirar do turno e devolver a vez; mostrar "Roleta aleatória – sorteio entre os que ainda não receberam".
- Antes de mover, conferir se não há distribuição acontecendo naquele instante (evitar conflito): se houver, aguardar e atualizar a tela.
ATUALIZAÇÃO E HISTÓRICO
- O painel atualiza em tempo real (sem recarregar a página) quando um lead é distribuído, quando alguém muda a ordem ou quando um corretor entra/sai do turno; se duas pessoas mexerem ao mesmo tempo, vale a última alteração e a tela da outra é atualizada com o aviso "A ordem foi alterada por [nome]".
- Registrar no histórico da roleta cada mudança: quem mudou, data/hora, ordem anterior e nova ordem (ou inclusão/retirada/devolução de vez, com motivo).
PERMISSÕES
- Ver o painel e mudar a ordem: SDR, Supervisor, Gerente, Diretor e Administrador.
- O Corretor continua sem acesso ao painel da roleta; apenas vê no próprio painel se está participando e a sua posição na fila ("Você é o 3º da fila").
Testes:
- Alternar entre Fila e Caixinhas → a escolha fica salva ao sair, entrar de novo e abrir no celular.
- Conferir todas as informações dentro das caixinhas, com a roleta em funcionamento (distribuir alguns leads de TESTE).
- Roleta sequencial: arrastar o 4º para o 1º lugar → o próximo lead de teste vai para ele e as posições são renumeradas; na próxima rodada da Roleta do Plantão, volta para a ordem da escala.
- Arrastar um corretor para "Fora da roleta" → deixa de receber no turno; trazer de volta → volta a receber.
- Devolver a vez a quem já recebeu → ele volta para "Na fila" na rodada atual.
- Roleta aleatória → sem números de posição e com o aviso de sorteio.
- No celular: arrastar com o dedo e usar as setas ▲▼.
- Abrir o painel em dois aparelhos, mudar a ordem em um → o outro atualiza sozinho com o aviso.
- Conferir o histórico das mudanças e que o Corretor só vê a própria posição.
FINALIZAÇÃO
- Inclua as novas funções nos perfis de acesso (painel da roleta em fila ou caixinhas, mudança de ordem, inclusão/retirada e devolução de vez para SDR, Supervisor, Gerente, Diretor e Administrador; Corretor vê apenas a própria posição) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (leads, distribuições, alterações de ordem e históricos de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe, as roletas e escalas reais e os demais dados reais já cadastrados.

## Próxima rodada — Espelho: produto preferencial do corretor (somente um)
(Regra contínua: tudo na web/PWA E no app Android Expo. Versão: usar 1.0.15 ou maior, pois o usuário já gerou build 1.0.14.) Texto do usuário, literal:

1. ESPELHO DE LOTES – PRODUTO PREFERENCIAL DO CORRETOR (SOMENTE UM)
- Na tela do espelho de lotes (disponibilidade), ao lado do seletor de produto, incluir o ícone de estrela "☆ Definir como meu produto preferencial".
- O corretor pode marcar SOMENTE UM produto como preferencial:
  - ao marcar a estrela em um produto, ela fica preenchida (★) e o aviso "Produto preferencial salvo" aparece;
  - se ele marcar outro produto, o novo substitui o anterior automaticamente (o anterior perde a estrela), sem permitir dois ao mesmo tempo;
  - clicar de novo na estrela preenchida remove a preferência (fica sem produto preferencial).
- Ao abrir o espelho, o sistema já carrega direto o PRODUTO PREFERENCIAL do usuário, com o filtro padrão (Disponíveis); o corretor pode trocar de produto normalmente na tela, sem perder a preferência.
- Na lista de produtos do seletor, o produto preferencial aparece em primeiro lugar, com a estrela.
- Só podem ser escolhidos como preferencial os produtos que o corretor vende (campo "Produtos que vende" do cadastro dele) e que estejam ativos.
- Se o produto preferencial for inativado ou retirado dos produtos que o corretor vende, a preferência é removida automaticamente e o espelho volta a abrir como hoje (primeiro produto da lista, em ordem alfabética), com o aviso "Seu produto preferencial não está mais disponível. Escolha outro."
- A preferência fica gravada no cadastro do usuário, no servidor (não só no navegador), e vale no computador, no celular (PWA) e no app Android, mesmo depois de sair/entrar, atualizar o app ou limpar o cache.
- A opção também fica disponível para os demais perfis que acessam o espelho (SDR, Supervisor, Gerente, Diretor e Administrador), cada um com a sua preferência individual; para esses perfis, qualquer produto ativo pode ser escolhido.
- Também mostrar e permitir alterar o produto preferencial em "Meu perfil".
Testes:
- Como Corretor, marcar a estrela no Botânico → sair e entrar de novo → o espelho abre direto no Botânico, com o filtro Disponíveis.
- Marcar a estrela no Unique → o Botânico perde a estrela; só o Unique fica preferencial.
- Desmarcar a estrela → o espelho volta a abrir como hoje.
- Tentar marcar um produto que o corretor não vende → a estrela não aparece/fica desabilitada.
- Inativar o produto preferencial (em teste) → preferência removida e aviso exibido.
- Conferir no celular (PWA), no app Android e no computador com o mesmo usuário → mesma preferência; outro usuário → preferência própria.
FINALIZAÇÃO
- Inclua a nova função nos perfis de acesso (produto preferencial no espelho e em Meu perfil para todos os perfis que acessam o espelho; corretor limitado aos produtos que vende) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (preferências e produtos de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe e os demais dados reais já cadastrados.

## Próxima rodada — Escala: mostrar só o primeiro nome
(Regra contínua: web/PWA E app Android Expo.) Texto do usuário, literal:
"na apresentação da escala usar somente o primeiro nome"

## Próxima rodada — Excluir escalas já geradas
(Regra contínua: web/PWA E app Android Expo.) Texto do usuário, literal:
"permitir excluir escalas já geradas"

## Próxima rodada — Montagem de escala: rascunho, escalas salvas, publicação na Escala Geral e alteração após publicada
(Regra contínua: web/PWA E app Android Expo. Nota: a rodada anterior criou "Excluir escala" para escalas publicadas; este pedido diz que EXCLUIR na lista é somente para rascunhos — seguir este pedido mais recente na lista "Escalas salvas"; mantenha a exclusão de publicada apenas se não conflitar, restrita ao Administrador.) Texto do usuário, literal:

1. MONTAGEM DE ESCALA – SALVAR COMO RASCUNHO, LISTA DE ESCALAS SALVAS, PUBLICAÇÃO NA ESCALA GERAL E ALTERAÇÃO DEPOIS DE PUBLICADA
SALVAR A ESCALA (RASCUNHO)
- Na tela de montagem da escala (geração automática e edição manual), incluir o botão "SALVAR ESCALA".
- Ao salvar, a escala é gravada com a situação "RASCUNHO", com:
  - nome (preenchido automaticamente, editável): "[Local/Escala] – [período]", ex.: "Botânico – Dezembro/2026";
  - local/escala, período (data inicial e final), quem montou, data/hora da criação e da última alteração;
  - todas as regras e parâmetros usados na geração (quantidade por dia/turno, exceções por período, prioridade, restrições, preferências de turno) e as alterações manuais feitas.
- Salvamento automático do RASCUNHO a cada alteração (ou a cada 1 minuto), com o aviso discreto "Rascunho salvo às hh:mm", para não perder o trabalho se a tela fechar ou cair a conexão.
- Ao sair da tela com alterações não salvas, perguntar "Deseja salvar antes de sair?".
VÁRIAS ESCALAS DO MESMO LOCAL – SOMENTE EM PERÍODOS DIFERENTES
- Permitir salvar VÁRIAS escalas do MESMO LOCAL (ex.: Botânico – Dezembro/2026, Botânico – Janeiro/2027, Botânico – 1ª quinzena de Fevereiro/2027), desde que os PERÍODOS sejam DIFERENTES e NÃO se sobreponham.
- Ao salvar (ou ao alterar o período), validar: se já existir escala do mesmo local (rascunho ou publicada) com período que coincide total ou parcialmente com o novo, NÃO permitir salvar e mostrar:
  "Já existe a escala [nome] ([situação]) para este local no período de dd/mm/aaaa a dd/mm/aaaa. Escolha outro período ou abra a escala existente." com o botão "Abrir escala existente".
- Períodos encostados são permitidos (ex.: 01/12 a 31/12 e 01/01 a 31/01).
- Escalas de LOCAIS diferentes podem ter o mesmo período normalmente (o conflito de corretores entre elas continua tratado pela prioridade das escalas).
LISTA DE ESCALAS SALVAS (NA MESMA TELA DA MONTAGEM)
- Na mesma tela da montagem, exibir a lista "Escalas salvas" (painel lateral no computador; aba/seção abaixo no celular), com:
  - nome, local/escala, período, situação (RASCUNHO / PUBLICADA / PUBLICADA – ALTERAÇÕES PENDENTES), quem montou, última alteração, quantidade de vagas em aberto e de conflitos/alertas;
  - agrupada por local, em ordem de período (mais recente primeiro), com filtros por local, período e situação.
- Botões em cada escala da lista:
  - "ABRIR / EDITAR": carrega a escala na tela de montagem para continuar ajustando – vale para RASCUNHO e também para PUBLICADA; pode ser aberta e alterada quantas vezes for preciso;
  - "DUPLICAR PARA OUTRO PERÍODO": cria um novo rascunho a partir dela, pedindo o novo período (que não pode se sobrepor a outra escala do mesmo local);
  - "PUBLICAR" (somente para rascunhos);
  - "EXCLUIR" (somente para rascunhos, com confirmação);
  - "VER NA ESCALA GERAL", "VISUALIZAR" e "IMPRIMIR".
PUBLICAR (SOMENTE QUANDO PRONTA) → APARECE NA ESCALA GERAL
- A escala só passa a valer depois de PUBLICADA. Enquanto estiver em RASCUNHO:
  - NÃO aparece na Escala Geral nem para os corretores;
  - NÃO é usada pela Roleta do Plantão nem pelas notificações e confirmações de plantão;
  - NÃO envia avisos aos corretores.
- Ao clicar em "PUBLICAR", o sistema roda a verificação (conflitos entre escalas, restrições, vagas em aberto, exceções às regras) e mostra o resumo:
  - se houver CONFLITO não resolvido com escala de maior prioridade ou restrição obrigatória violada: bloquear a publicação até resolver;
  - se houver apenas alertas (vagas em aberto, duplas repetidas, dias consecutivos, preferência de turno não atendida): mostrar a lista e pedir confirmação "Publicar mesmo assim?".
- Ao publicar:
  - a escala fica com a situação "PUBLICADA", com data/hora e quem publicou;
  - passa a APARECER NA ESCALA GERAL (abaixo), junto com as demais escalas publicadas;
  - os corretores escalados recebem a notificação (push + painel): "A escala [nome] foi publicada. Confira seus plantões." com o link para os plantões dele;
  - passa a ser usada pela Roleta do Plantão e pelas demais rotinas.
- Várias escalas publicadas do mesmo local convivem normalmente, cada uma valendo no seu período.
ESCALA GERAL
- Tela "ESCALA GERAL" (no menu de Escalas), que reúne TODAS as escalas PUBLICADAS de todos os locais, em calendário:
  - visualizações: mês, semana e dia; e também lista;
  - cada dia mostra, por local e turno, os corretores escalados (com a cor do local/escala);
  - filtros por local, corretor, turno e período; botão "Hoje";
  - indicadores de vagas em aberto e de dias com exceção de quantidade.
- O Corretor vê a Escala Geral com os plantões dele em destaque e a opção "Ver somente os meus plantões".
- A Escala Geral é atualizada automaticamente sempre que uma escala é publicada ou alterada.
- Botões "Imprimir" e "Compartilhar" (PDF da visualização atual).
ALTERAR UMA ESCALA DEPOIS DE PUBLICADA
- Mesmo depois de publicada, a escala PODE SER ALTERADA diretamente (sem precisar criar outra escala ou nova versão): abrir pelo botão "ABRIR / EDITAR" da lista ou pelo "Editar" na Escala Geral.
- Para não publicar alterações pela metade, na escala publicada as mudanças ficam primeiro como "ALTERAÇÕES PENDENTES" (salvas automaticamente, mas ainda sem valer), com os botões:
  - "SALVAR E ATUALIZAR A ESCALA PUBLICADA": roda a mesma verificação da publicação (bloqueia conflito com escala de maior prioridade ou restrição obrigatória; mostra alertas e pede confirmação), aplica as mudanças na escala publicada e atualiza na hora a Escala Geral e a Roleta do Plantão;
  - "DESCARTAR ALTERAÇÕES": volta para a escala como estava publicada.
- Pode ser alterada quantas vezes for preciso, inclusive mudando corretores, turnos, quantidades e exceções de dias futuros.
- Dias/turnos que JÁ PASSARAM ficam bloqueados para alteração (somente o Administrador pode corrigir, com motivo), para manter o histórico do que de fato aconteceu.
- Ao salvar as alterações, somente os corretores AFETADOS recebem a notificação (push + painel) com o que mudou: "Sua escala foi alterada: [data] [local] [turno] – incluído/retirado/alterado", com o link para os plantões dele.
- Se a alteração for no dia de hoje, num turno em andamento, a Roleta do Plantão se ajusta na hora (entra/sai do turno atual, conforme as regras já existentes).
- As trocas de plantão aprovadas e as inclusões/retiradas pela roleta continuam funcionando como hoje, registradas no histórico, e também aparecem na Escala Geral.
HISTÓRICO
- Guardar o histórico de cada escala: criação, salvamentos, publicação, cada alteração depois de publicada (o que mudou, antes × depois, quem e quando) e exclusão de rascunho, com a opção de ver como a escala estava em uma data/hora anterior.
PERMISSÕES
- Montar, salvar, abrir, duplicar e excluir rascunhos: Gerente, Administrador e Supervisor.
- Publicar e alterar escala publicada: Gerente e Administrador (Supervisor pode preparar alterações pendentes, mas não aplicá-las).
- Corrigir dias que já passaram: somente Administrador.
- Escala Geral: todos os perfis (Corretor com destaque nos próprios plantões).
Testes:
- Montar uma escala de TESTE, salvar → aparece na lista "Escalas salvas" como RASCUNHO e NÃO aparece na Escala Geral; fechar a tela, voltar e "Abrir/Editar" → abre exatamente como foi salva; alterar e salvar várias vezes.
- Fechar o navegador no meio da edição → o salvamento automático preservou as alterações.
- Salvar 3 escalas de TESTE do mesmo local em meses diferentes → as 3 ficam salvas; tentar período sobreposto → bloqueia; períodos encostados → permite; outro local no mesmo período → permite.
- Publicar → aparece na Escala Geral (mês, semana, dia e lista), corretores avisados e roleta passa a usar.
- Abrir a escala publicada, mudar 2 plantões futuros → ficam como "Alterações pendentes" (ainda não aparecem na Escala Geral); "Salvar e atualizar" → aparecem na Escala Geral na hora e só os 2 corretores afetados são avisados; "Descartar alterações" → volta como estava.
- Alterar o turno de hoje em andamento → a Roleta do Plantão se ajusta na hora.
- Tentar alterar um dia que já passou como Gerente → bloqueado; como Administrador → permite com motivo.
- Como Corretor → vê a Escala Geral com os plantões dele em destaque e o filtro "somente os meus"; não vê rascunhos nem alterações pendentes.
- Conferir o histórico com antes × depois de cada alteração.
FINALIZAÇÃO
- Inclua as novas funções nos perfis de acesso (salvar rascunho, lista de escalas salvas, várias escalas do mesmo local em períodos diferentes, duplicar para outro período e excluir rascunho para Gerente, Administrador e Supervisor; publicar e alterar escala publicada para Gerente e Administrador; correção de dias passados somente Administrador; Escala Geral para todos os perfis, com destaque dos próprios plantões para o Corretor) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (escalas, rascunhos, alterações e notificações de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe, as escalas reais já publicadas (que devem aparecer na lista como "PUBLICADA" e na Escala Geral) e os demais dados reais já cadastrados.

### Ajuste de permissão (resposta do usuário, literal)
"somente o gerente adiministrativo pode excluir escala publicada e alterar da mesma forma"
- Decisão: EXCLUIR escala PUBLICADA e ALTERAR escala PUBLICADA (aplicar "Salvar e atualizar a escala publicada") = somente perfil GERENTE ADMINISTRATIVO (GERENTE_ADM). O ADMINISTRADOR principal mantém acesso total como dono do sistema. Substitui "Gerente e Administrador" nessas duas ações; Gerente/Supervisor podem preparar alterações pendentes, mas não aplicá-las. Publicar rascunho continua como no pedido.
- Exclusão de escala publicada continua com confirmação, motivo, aviso aos corretores e auditoria (já existente).

## CORREÇÃO (bug) — Controle de versão e atualização do app
Contexto do orquestrador: o código foi de 1.0.12 → 1.0.13 (rodada da roleta) → 1.0.15 (o orquestrador pediu 1.0.15 porque o usuário disse que gerou "build 1.0.14" na tela de build) → a rodada de escalas pediu 1.0.16 (CANCELAR esse bump). O número 1.0.14 veio da tela de geração de build (provável incremento próprio do sistema de build), não do código. Texto do usuário, literal:

1. ERROS NO CONTROLE DE VERSÃO E NA ATUALIZAÇÃO DO APP
Situação atual:
a) Ao clicar em "Atualizar", às vezes o app NÃO atualiza (continua na versão antiga e o aviso volta a aparecer).
b) A numeração pulou da versão 1.0.12 para a 1.0.15, sendo que a build atual está na 1.0.14.
Antes de corrigir, diagnostique e me mostre a causa de cada problema, verificando:
- de onde vem o número da versão exibido e cobrado: do build (APP_VERSION / package.json / versionName do Android) ou de um registro no banco/tela de administração que é incrementado separadamente;
- se existe incremento automático da versão a cada publicação/deploy/salvamento (inclusive incrementos duplicados ou publicações repetidas), o que explicaria o salto de 1.0.12 para 1.0.15;
- se a versão do APK (versionName/versionCode), a versão da build web/PWA e a versão registrada no banco estão diferentes entre si;
- no PWA/navegador do celular: se o botão "Atualizar" chama corretamente a ativação do novo service worker (skipWaiting/clients.claim), limpa o cache antigo e recarrega a página; se o arquivo de versão é lido com cache (sem "no-cache");
- no app Android: se o link de download (Google Drive) aponta para o APK novo ou para um arquivo antigo/em cache; se o APK novo tem versionCode maior e a mesma assinatura e package; se, depois de instalar, o app informa ao servidor a versão realmente instalada;
- como a comparação de versões é feita (deve ser numérica por partes: 1.0.9 < 1.0.10 < 1.0.14, e não por texto).
Comportamento correto:
VERSÃO ÚNICA (FONTE DA VERDADE = BUILD)
- O número da versão deve vir SEMPRE do build: gerar, no momento do build, um arquivo de versão (ex.: version.json com versão, versionCode, data/hora do build e número do build) embutido no app e publicado no servidor.
- A tela "Versões do App" deve LER a versão do build, e não criar/incrementar números por conta própria. Remover qualquer incremento automático por publicação/deploy.
- Não permitir publicar/cobrar uma versão maior do que a versão do build disponível (ex.: cobrar 1.0.15 quando o build é 1.0.14).
- Para o app Android, a versão cobrada só pode ser publicada depois que o APK daquela versão estiver disponível no link de download; validar que o APK do link é da mesma versão (versionName/versionCode) – de preferência fazendo o upload do APK pelo sistema e lendo a versão de dentro do arquivo, ou conferindo o versionName informado no cadastro do link.
- Mostrar na tela "Versões do App": versão do build web/PWA, versão do APK disponível no link, versão publicada como obrigatória/opcional e, por usuário, a versão instalada no aparelho (informada pelo próprio app a cada abertura).
ATUALIZAÇÃO QUE REALMENTE ATUALIZA
- PWA/navegador do celular: ao clicar em "Atualizar", baixar a versão nova, ativar o novo service worker, apagar os caches antigos e recarregar; depois de recarregar, conferir se a versão carregada é a nova; se não for, repetir uma vez limpando todo o cache do app e, se ainda falhar, mostrar "Não foi possível atualizar automaticamente. Feche o app e abra novamente." (com passo a passo).
- App Android (.apk): ao clicar em "Atualizar", abrir o download do APK pelo link direto do Drive (formato drive.usercontent.google.com/download?id=ID&export=download&confirm=t, com parâmetro para evitar cache), e mostrar o passo a passo de instalação; ao abrir o app depois de instalar, ele informa a versão instalada e o aviso some. Se o app abrir ainda na versão antiga, mostrar "A instalação não foi concluída" com as instruções (permitir instalação de fontes desconhecidas, abrir o arquivo baixado).
- O APK novo precisa ter versionCode maior que o anterior, mesma assinatura e mesmo package, para instalar por cima sem desinstalar.
- O arquivo de versão sempre lido sem cache (no-cache), para o app não achar que está desatualizado ou atualizado por engano.
- Manter a regra já existente: cobrança/aviso/bloqueio de versão SOMENTE no mobile; no computador, atualização silenciosa.
CORREÇÃO DOS DADOS ATUAIS
- Ajustar o registro de versões para refletir a realidade: versão atual = 1.0.14 (a do build).
- Remover/corrigir os registros de versão que não correspondem a um build real (ex.: 1.0.15 e qualquer número pulado), mantendo o histórico das versões reais.
- Recalcular o relatório "atualizados × pendentes" com base na versão 1.0.14 e na versão realmente instalada informada por cada aparelho.
- A próxima versão publicada deve ser a 1.0.15, gerada a partir de um build novo (versionName 1.0.15 e versionCode maior).
Testes:
- Gerar um build de teste e conferir que a tela "Versões do App" mostra exatamente a versão do build, sem incrementos extras; publicar duas vezes seguidas a mesma versão → o número não muda.
- Tentar publicar uma versão maior que a do build → bloqueado.
- PWA no celular: publicar versão obrigatória → clicar "Atualizar" → o app recarrega já na versão nova e o aviso não volta (repetir o teste 3 vezes).
- App Android: publicar versão obrigatória com o APK novo no Drive → baixar, instalar por cima → ao abrir, versão nova registrada e aviso sumindo; testar também com o link apontando para APK antigo → o sistema identifica a divergência e não cobra a versão.
- Comparação de versões: 1.0.9 < 1.0.10 < 1.0.14.
- No computador: nenhum aviso, sempre na versão mais recente.
FINALIZAÇÃO
- Inclua os ajustes nos perfis de acesso (tela "Versões do App" e publicação de versão para o Administrador; atualização no mobile para todos os perfis) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (versões, builds, notificações e registros de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe, o histórico das versões reais e os demais dados reais já cadastrados.

## Próxima rodada — Aceite com cadastro incompleto + CORREÇÃO (bug) Editar escala
(Regra contínua: web/PWA E app Android Expo. Versão continua 1.0.15 — não incrementar sem pedido.) Texto do usuário, literal:

1. ACEITE DE USUÁRIO COM CADASTRO INCOMPLETO E FINALIZAÇÃO OBRIGATÓRIA NO PRIMEIRO ACESSO
APROVAÇÃO (ACEITE) PELO GERENTE
- Na tela de aceite/aprovação de novos usuários, permitir APROVAR o usuário mesmo que ele NÃO esteja com todos os dados preenchidos (ex.: sem CRECI, endereço, chave Pix, data de nascimento, documentos).
- Na lista de aprovação, mostrar ao lado do usuário o selo "CADASTRO INCOMPLETO" e, ao abrir, a lista dos campos que faltam; ao aprovar, mostrar o aviso "Este usuário será obrigado a completar o cadastro no primeiro acesso" e confirmar.
- Os dados mínimos para criar o acesso continuam obrigatórios: nome, e-mail, telefone/WhatsApp, perfil e senha (ou senha provisória).
- A rotina "Crie a sua conta" continua validando o FORMATO dos campos preenchidos (CPF válido, e-mail, telefone etc.); os campos complementares que ficarem em branco passam a ser completados no primeiro acesso, conforme abaixo.
PRIMEIRO ACESSO – FORÇAR A FINALIZAÇÃO DO CADASTRO
- No primeiro acesso de um usuário aprovado com cadastro incompleto, logo após o login (e depois da troca de senha, quando ela for obrigatória), abrir a tela obrigatória "COMPLETE SEU CADASTRO":
  - mostrar somente os campos que faltam (os já preenchidos aparecem para conferência, editáveis);
  - campos obrigatórios conforme o perfil do usuário (ex.: Corretor: CPF, data de nascimento, CRECI, endereço com CEP, chave Pix e tipo da chave, produtos que vende quando aplicável; demais perfis: os campos obrigatórios do perfil);
  - mesmas máscaras e validações do sistema (CPF, telefone E.164, CEP com busca automática, chave Pix conforme o tipo, data);
  - destacar em vermelho os campos com problema, com a mensagem abaixo, e manter tudo o que foi digitado.
- Enquanto o cadastro não for concluído, o usuário NÃO consegue usar o sistema: menus e telas ficam bloqueados (não recebe leads, não entra em roleta/escala), e só fica disponível o botão "Sair".
- Salvar o progresso automaticamente: se ele sair no meio, na próxima entrada volta para a mesma tela com o que já preencheu.
- Ao concluir: mostrar "Cadastro concluído com sucesso", liberar o sistema, remover o selo "Cadastro incompleto" e avisar o Gerente que aprovou (painel): "[Nome] concluiu o cadastro".
- Se o usuário não concluir o cadastro em 3 dias após a aprovação (parâmetro editável), avisar o Gerente (painel) "[Nome] ainda não concluiu o cadastro".
- Registrar no histórico do usuário: aprovado com cadastro incompleto (quem aprovou e quando) e data/hora da conclusão.
- Aplicar no computador, no celular (PWA) e no app Android.
2. ERRO – BOTÃO "EDITAR" DA ESCALA NÃO TRAZ OS CAMPOS PREENCHIDOS
Situação atual: na tela de escala, ao clicar em "EDITAR" (na lista de escalas salvas ou na Escala Geral), a tela de montagem não traz todos os campos preenchidos, e não dá para realmente editar a escala salva/publicada.
Antes de corrigir, diagnostique e me mostre a causa, verificando:
- se o botão "Editar" está carregando a escala pelo identificador correto (id da escala/versão) ou abrindo a tela de montagem em branco/como nova escala;
- quais dados são gravados ao salvar/publicar (cabeçalho, período, regras/parâmetros, dias/turnos e corretores de cada dia, exceções, ajustes manuais) e quais deixam de ser carregados ao editar;
- se os nomes dos campos são os mesmos na gravação e na leitura (formulário × API × banco);
- se a tela de montagem, ao abrir, executa a geração automática e sobrescreve os dados carregados;
- se o problema acontece em rascunho, em escala publicada ou nas duas.
Comportamento correto – ao clicar em "EDITAR", carregar DE FATO a escala com TODOS os campos preenchidos exatamente como foram salvos, prontos para alterar:
- CABEÇALHO: nome da escala, local/escala, período (data inicial e final), situação (Rascunho/Publicada), prioridade;
- PARÂMETROS E REGRAS usados: dias da semana em que funciona, turnos e horários, quantidade de corretores por dia/turno (número ou "Todos"), quantidade mínima/ideal, exceções por período (datas, dias, turnos, quantidade e motivo), regras ligadas/desligadas (evitar duplas consecutivas, evitar dias consecutivos), restrições e preferências de turno consideradas;
- GRADE DA ESCALA: todos os dias e turnos com os corretores escalados em cada um, inclusive os ajustes manuais, plantões extras, vagas em aberto, alertas e exceções confirmadas;
- CORRETORES participantes da escala.
- Ao abrir em modo edição, NÃO rodar a geração automática por conta própria (para não apagar o que foi montado); a geração só roda se o usuário clicar em "Gerar novamente" (com confirmação "Isso vai refazer a escala do período. Deseja continuar?"), com opção de regerar só os dias selecionados.
- Todos os campos devem ficar editáveis (exceto os dias que já passaram, que seguem bloqueados conforme a regra já existente) e, ao salvar, gravar as alterações na MESMA escala (sem criar outra), seguindo as regras já definidas: rascunho → salva o rascunho; publicada → "Alterações pendentes" até "Salvar e atualizar a escala publicada".
- Mostrar no topo da tela de montagem, em modo edição, o aviso "Editando: [nome da escala] – [situação]", para o usuário saber que está alterando uma escala existente.
Testes:
- Criar um usuário de TESTE sem CRECI, endereço e chave Pix → aparece "Cadastro incompleto" na aprovação → aprovar → no primeiro acesso, tela "Complete seu cadastro" com os campos faltantes e o sistema bloqueado.
- Sair no meio e entrar de novo → volta com o que já preencheu; concluir → sistema liberado e Gerente avisado.
- Usuário que não conclui em 3 dias (simular) → Gerente avisado.
- Usuário aprovado com cadastro completo → entra direto, sem a tela.
- Escala: montar uma escala de TESTE com exceções, quantidades diferentes por dia, "Todos" no domingo e ajustes manuais → salvar → clicar "Editar" → conferir que TODOS os campos e a grade vêm exatamente como salvos; alterar um corretor e salvar → a mesma escala é atualizada (sem duplicar).
- Repetir com uma escala PUBLICADA (pela lista e pela Escala Geral) → campos completos, alterações pendentes até "Salvar e atualizar".
- Conferir que abrir em edição não regera a escala sozinho e que "Gerar novamente" pede confirmação.
FINALIZAÇÃO
- Inclua os ajustes nos perfis de acesso (aprovação com cadastro incompleto para Gerente e Administrador; tela obrigatória "Complete seu cadastro" para todos os perfis; edição de escala para Gerente e Administrador, e Supervisor conforme as regras já existentes) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (usuários de teste, escalas de teste, notificações e registros de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe, as escalas reais já publicadas e os demais dados reais já cadastrados.

## CORREÇÃO (bug) — Botão "Aprovar" não aparece para usuário com cadastro incompleto
(Regra contínua: web/PWA E app Android Expo. Versão continua 1.0.15.) Texto do usuário, literal:

1. ERRO – BOTÃO "APROVAR" NÃO APARECE PARA USUÁRIO COM CADASTRO INCOMPLETO
Situação atual: na aprovação (aceite) de novos usuários, quando o usuário está com o cadastro incompleto, o botão de aprovar NÃO aparece, e o gerente não consegue aprovar.
Antes de corrigir, diagnostique e me mostre a causa, verificando:
- qual condição controla a exibição do botão "Aprovar" (provavelmente ainda exige o cadastro completo para mostrar o botão);
- se a regra nova (aprovar com cadastro incompleto) foi aplicada em TODOS os lugares onde a aprovação acontece: tela de aprovação/aceite de usuários, Minha Equipe, cadastro do usuário, notificação/painel de "novo cadastro aguardando aprovação" e versão mobile;
- se o backend também bloqueia a aprovação de cadastro incompleto (validação na API), mesmo que o botão apareça;
- se o problema acontece no computador, no celular (PWA) e no app Android.
Comportamento correto:
- Para todo usuário pendente de aprovação, exibir SEMPRE os botões "APROVAR" e "RECUSAR", com o cadastro completo ou incompleto, em todos os lugares onde a aprovação é feita.
- Usuário com cadastro INCOMPLETO:
  - mostrar o selo "CADASTRO INCOMPLETO" e a lista dos campos que faltam;
  - ao clicar em "Aprovar", mostrar o aviso "Este usuário será obrigado a completar o cadastro no primeiro acesso" com os botões "Confirmar aprovação" e "Cancelar";
  - a API deve aceitar a aprovação e marcar o usuário para a tela obrigatória "Complete seu cadastro" no primeiro acesso.
- Somente se faltar algum dado MÍNIMO para criar o acesso (nome, e-mail, telefone/WhatsApp, perfil), o botão "Aprovar" aparece DESABILITADO, com a mensagem "Faltam dados mínimos para aprovar: [lista]" (nunca escondido).
- Usuário com cadastro completo: aprovação como já funciona hoje.
- Conferir que, depois da aprovação, o primeiro acesso abre a tela "Complete seu cadastro" e bloqueia o sistema até a conclusão, conforme já definido.
Testes:
- Criar um usuário de TESTE pelo "Crie a sua conta" sem CRECI, endereço e chave Pix → na tela de aprovação (computador, celular e app Android) aparecem o selo e o botão "Aprovar" → aprovar → primeiro acesso com a tela "Complete seu cadastro".
- Aprovar pelo painel/notificação e pela Minha Equipe → o botão também aparece e funciona.
- Usuário sem e-mail ou telefone (simular) → botão desabilitado com a mensagem dos dados mínimos.
- Usuário com cadastro completo → aprovação normal.
FINALIZAÇÃO
- Inclua o ajuste nos perfis de acesso (aprovação de usuário com cadastro incompleto para Gerente e Administrador) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (usuários de teste, notificações e registros de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe e os demais dados reais já cadastrados.

## CORREÇÃO (bug) — Botão "Aprovar" desabilitado em Aprovações de usuários (PRODUÇÃO, após publicar)
Palavras do usuário: "o botão aprovar ficou desabilitado" / "mesmo escolhendo perfil e superior; não apareceu nenhuma mensagem na tela aprovações de usuarios, para aprovar basta ter o nome e email"
- Repro: produção, tela "Aprovações de usuários", cadastro pendente; o gerente escolhe perfil e superior → botão Aprovar continua desabilitado e NENHUMA mensagem aparece.
- Esperado: Aprovar habilitado. Regra nova de dados mínimos: SOMENTE nome e e-mail (telefone/WhatsApp deixa de ser mínimo; se faltar, vai para "Complete seu cadastro"). Se faltar nome ou e-mail, botão desabilitado COM a mensagem "Faltam dados mínimos para aprovar: [lista]". Botão nunca desabilitado sem motivo visível.

## CORREÇÃO (bug) — Escala: validação de período não pode criticar alteração/regeração da escala existente
(Regra contínua: web/PWA E app Android Expo. Versão continua 1.0.15.) Texto do usuário, literal:

1. ESCALA – VALIDAÇÃO DE PERÍODO NÃO PODE CRITICAR ALTERAÇÕES NEM REGERAÇÃO DA ESCALA EXISTENTE
Situação atual: ao alterar ou regerar uma escala que já existe (edição de escala salva ou publicada, botão "Gerar novamente" / regerar dias), o sistema aplica a validação de período ("Já existe a escala [nome] para este local no período...") e bloqueia, como se fosse uma escala nova.
Antes de corrigir, diagnostique e me mostre a causa, verificando:
- se a validação de sobreposição de período está comparando a escala com ela mesma (sem excluir o id da escala que está sendo editada/regerada);
- se a alteração/regeração está criando um registro novo de escala, em vez de atualizar a mesma escala;
- em quais ações a validação está rodando: salvar, regerar todos os dias, regerar dias selecionados, aplicar exceção de quantidade, salvar alterações de escala publicada.
Comportamento correto:
- A validação de período (não permitir duas escalas do MESMO LOCAL com períodos sobrepostos) vale SOMENTE para:
  - CRIAR uma escala NOVA;
  - DUPLICAR uma escala para outro período.
- Em QUALQUER ALTERAÇÃO de uma escala que já existe, NÃO fazer nenhuma crítica de período, incluindo:
  - editar a escala (rascunho ou publicada) e salvar;
  - regerar a escala inteira ("Gerar novamente") ou somente dias/turnos selecionados;
  - aplicar ou alterar exceções de quantidade, regras e parâmetros;
  - ajustar as datas do período da própria escala;
  - "Salvar e atualizar a escala publicada".
- A alteração/regeração sempre ATUALIZA A MESMA ESCALA (mesmo id e mesmo nome), sem criar outra:
  - rascunho → atualiza o rascunho;
  - publicada → as mudanças ficam como "Alterações pendentes" até "Salvar e atualizar a escala publicada", como já definido.
- Na alteração/regeração, continuam valendo as demais verificações (conflito de corretores entre escalas/prioridade, restrições, vagas em aberto, alertas), que não têm relação com a validação de período.
- Manter a confirmação já existente antes de regerar: "Isso vai refazer a escala do período. Deseja continuar?".
Testes:
- Abrir uma escala de TESTE em rascunho, alterar corretores e salvar → sem crítica de período, mesma escala atualizada.
- "Gerar novamente" e regerar só 3 dias selecionados → sem crítica de período; a lista de escalas salvas continua com 1 registro.
- Ajustar as datas do período da própria escala → sem crítica de período.
- Abrir uma escala PUBLICADA de teste → alterar e regerar → sem crítica de período; fica como "Alterações pendentes" até salvar e atualizar.
- Criar uma escala NOVA ou DUPLICAR para um período sobreposto do mesmo local → a crítica continua aparecendo e bloqueando.
FINALIZAÇÃO
- Inclua o ajuste nos perfis de acesso (alteração e regeração de escala para Gerente e Administrador, e Supervisor conforme as regras já existentes) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (escalas, rascunhos e notificações de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe, as escalas reais já publicadas e os demais dados reais já cadastrados.

## Próxima rodada — Unique: ATO IMOB quando o Ato Urba for menor que 3%
(Regra contínua: web/PWA E app Android Expo. Versão continua 1.0.15. Refina/substitui a regra anterior do Unique <3%; mantém a regra já existente de parcelas da imobiliária nas mesmas datas da Urba e uma linha somada por parcela.) Texto do usuário, literal:

1. NOVO ORÇAMENTO – UNIQUE: ATO IMOB QUANDO O ATO URBA FOR MENOR QUE 3%
QUANDO APARECE
- Na tela de Novo Orçamento do UNIQUE (e no preenchimento da proposta), quando o percentual do ATO URBA for MENOR QUE 3% (entre o mínimo de 1% e 2,99%), abrir automaticamente, AO LADO do campo "Ato Urba", o campo "ATO IMOB".
- Com Ato Urba igual ou maior que 3%, o campo "Ato Imob" não aparece e tudo continua como hoje (comissão da imobiliária paga integralmente no ato).
CAMPO ATO IMOB
- O Ato Imob pode ser informado em PERCENTUAL (%) ou em VALOR (R$), com um seletor % / R$ ao lado do campo; ao digitar um, o sistema mostra o outro calculado.
- Base do percentual: o valor final do lote (a mesma base da comissão da imobiliária, 5% do valor final). Ex.: Ato Imob 2% de R$ 199.990,00 = R$ 3.999,80.
- LIMITE: o Ato Imob NUNCA pode ser maior que o VALOR CALCULADO DA COMISSÃO DA IMOBILIÁRIA (5% do valor final), nem em % nem em R$.
  - Mínimo: 0 (zero). Máximo: o valor calculado da comissão da imobiliária.
  - Se for digitado valor/percentual acima do máximo, não aceitar: mostrar no campo "O Ato Imob não pode ser maior que a comissão da imobiliária (R$ X)" e manter o valor anterior.
  - Se a comissão mudar (troca de lote, desconto, valor), revalidar o Ato Imob e, se ficar acima do novo máximo, ajustar para o máximo com aviso.
- Valor inicial sugerido: o mesmo percentual do Ato Urba (editável), respeitando o limite.
RESTANTE DA COMISSÃO – PARCELADO JUNTO COM A URBA
- RESTANTE DA COMISSÃO DA IMOBILIÁRIA = comissão total (5% do valor final) − Ato Imob.
- O restante é parcelado JUNTO com o parcelamento da entrada da Urba: mesma QUANTIDADE de parcelas e mesmos VENCIMENTOS das parcelas da entrada da Urba.
  - Ex.: entrada da Urba em 3 parcelas → restante da comissão também em 3 parcelas, nas mesmas datas.
- Valor de cada parcela da imobiliária = restante ÷ quantidade de parcelas, com a diferença de arredondamento (centavos) na última parcela.
PRIMEIRA PARCELA (ATO) = ATO URBA + ATO IMOB
- A primeira parcela/ato do cliente passa a ser a SOMA: ATO URBA + ATO IMOB.
- Ex.: Ato Urba R$ 3.999,80 + Ato Imob R$ 3.999,80 = Ato do cliente R$ 7.999,60.
ATO IMOB ZERADO
- Se o Ato Imob ficar ZERADO (0% ou R$ 0,00), a comissão da imobiliária é parcelada INTEGRALMENTE no MESMO PRAZO das parcelas da entrada da Urba (mesma quantidade e mesmas datas), e o ato do cliente fica só com o Ato Urba.
- Ex.: comissão R$ 9.999,50, entrada da Urba em 3 parcelas → imobiliária 3 parcelas (R$ 3.333,17 + R$ 3.333,17 + R$ 3.333,16), junto com as parcelas da Urba.
- Se a entrada da Urba NÃO for parcelada (sem parcelas para acompanhar), o Ato Imob fica travado no valor total da comissão (tudo no ato), com o aviso "Sem parcelamento da entrada da Urba: comissão da imobiliária paga integralmente no ato".
EXIBIÇÃO NO ORÇAMENTO, NA PROPOSTA E NO PDF
- No quadro da entrada, mostrar cada parcela com a composição e o total:
  - Ato: Urba R$ X + Imob R$ Y = Total R$ Z;
  - Parcelas da entrada: qtd × (Urba R$ X + Imob R$ Y) = Total por parcela R$ Z, com os vencimentos.
- No quadro "Composição dos pagamentos" (loteadora × imobiliária), o bloco da IMOBILIÁRIA passa a mostrar: Ato Imob + parcelas da comissão (qtd × valor) e vencimentos; o bloco da URBA continua como hoje.
- O saldo a financiar da Urba NÃO muda por causa do Ato Imob (a comissão da imobiliária continua cobrada separadamente, como já é a regra).
- Os boletos/cobranças gerados a partir da proposta seguem essa divisão: as parcelas da imobiliária vencem nas mesmas datas das parcelas da entrada da Urba.
- O nome automático do orçamento/cenário inclui a variação quando houver Ato Imob (ex.: "CJ 01 LT 17 - ATO 2% - IMOB 2%").
- Ao mudar o Ato Urba, o Ato Imob, a quantidade de parcelas da entrada ou o desconto, recalcular tudo na hora (regra já existente de reinício dos campos financeiros).
Testes:
- Unique, valor final R$ 199.990,00, Ato Urba 3% → campo Ato Imob não aparece, comissão integral no ato (como hoje).
- Ato Urba 2% (R$ 3.999,80) e entrada da Urba em 3 parcelas → campo Ato Imob aparece; informar 2% → Ato Imob R$ 3.999,80; ato do cliente R$ 7.999,60; restante da comissão R$ 5.999,70 em 3 × R$ 1.999,90, nas mesmas datas das parcelas da Urba.
- Informar o Ato Imob em R$ (ex.: R$ 5.000,00) → percentual calculado e restante R$ 4.999,50 em 3 parcelas (R$ 1.666,50 cada).
- Ato Imob zerado → comissão R$ 9.999,50 em 3 parcelas (R$ 3.333,17 + R$ 3.333,17 + R$ 3.333,16) junto com a Urba; ato só com o Ato Urba.
- Limite: tentar Ato Imob de 6% ou R$ 10.000,00 (acima da comissão de R$ 9.999,50) → não aceita, mensagem no campo e valor anterior mantido; informar exatamente R$ 9.999,50 → aceita (sem parcelas da imobiliária).
- Trocar para um lote mais barato com Ato Imob acima da nova comissão → ajustado para o máximo com aviso.
- Entrada da Urba sem parcelamento → Ato Imob travado no total da comissão.
- Conferir que o saldo a financiar e as parcelas do financiamento da Urba não mudam com o Ato Imob, e que o PDF, a proposta e os boletos mostram a composição correta.
FINALIZAÇÃO
- Inclua a nova função nos perfis de acesso (campo Ato Imob no orçamento e na proposta do Unique para todos os perfis que fazem orçamento/proposta) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (orçamentos, propostas, cenários, boletos de sandbox e PDFs de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe e os demais dados reais já cadastrados.

## Próxima rodada — Pré-contrato Botânico + Contrato de Corretagem (Intermediação)
Requisitos completos (texto literal do usuário + links dos 2 modelos .docx anexados) em: /app/memory/product/round_precontrato_botanico.md

## Próxima rodada — Contrato de intermediação em todos os produtos + assinatura pelo WhatsApp
(Regra contínua: web/PWA E app Android Expo. Versão continua 1.0.15.) Pedido do usuário, literal:
- "Contrato nos Produtos: Use o contrato de intermediação também no Unique, no Reserva e nos demais produtos"
- "Assinar pelo WhatsApp: Envie o pré-contrato e o contrato pelo WhatsApp com link para o cliente assinar"
Contexto: o contrato de intermediação e o pré-contrato do Botânico já existem (ver /app/memory/product/round_precontrato_botanico.md). O usuário ainda não informou o percentual/divisão de intermediação do Unique, Reserva e demais; usar os parâmetros de comissão já cadastrados em cada produto, editáveis na aba "Comissão / Intermediação".

## Próxima rodada — Novo nome e ícone: IMOBI360
(Regra contínua: web/PWA E app Android Expo.) Pedido do usuário, literal:
"vamos usar o icone no projeto, e mudar o nome na applicação mudar de central de vendas para imobi360"
- Ícone enviado pelo usuário (i360 dourado sobre fundo preto): https://customer-assets-7cd3h4nn.emergentagent.net/job_luh-imoveis--9k4ochv6/artifacts/71f1417a33a7f0fc_IMOBI360_Icone_App.png
- Usar esse ícone como ícone do projeto (app Android, PWA/atalho na tela, favicon do navegador) e trocar o nome "Central de Vendas" por "Imobi360" na aplicação.
- Manter o mesmo pacote Android (com.emergent.luhimoveis.rrafk1), assinatura e google-services.json, para o novo APK instalar por cima sem desinstalar e o push continuar funcionando. Não alterar eas.json.
- A logo da imobiliária configurada em Identidade visual (LUH Imóveis) e os documentos (pré-contrato, contrato) não mudam por causa disso.

## Próxima rodada — Ícone i360 nas notificações
(web/PWA E app Android Expo.) Pedido do usuário, literal:
"Ícone nas Notificações: Mostre o ícone i360 nos avisos do celular para reconhecer o app na hora"
- Ícone: https://customer-assets-7cd3h4nn.emergentagent.net/job_luh-imoveis--9k4ochv6/artifacts/71f1417a33a7f0fc_IMOBI360_Icone_App.png

## Próxima rodada — Várias imobiliárias no Imobi360 (multi-imobiliária)
(Regra contínua: web/PWA E app Android Expo. Versão continua 1.0.15.) Pedido do usuário, literal:
"Várias Imobiliárias: Prepare o Imobi360 para cada imobiliária ter seus dados, logo, produtos e usuários separados"
Decisões do usuário:
1. Produtos: cada imobiliária cadastra os PRÓPRIOS produtos (não há cadastro compartilhado).
2. Criação: a própria imobiliária se cadastra sozinha no Imobi360.
3. Login: cada login pertence a UMA imobiliária.
4. Cobrança/planos de assinatura: DEPOIS (não nesta rodada); primeiro só separar as imobiliárias.
Regras do orquestrador (para proteger dados reais):
- A LUH IMÓVEIS vira a primeira imobiliária; TODOS os dados reais atuais (usuários, corretores, produtos, leads, clientes, propostas, escalas, roletas, comissões, modelos de documentos, configurações, integrações) ficam ligados à LUH, sem perder nem alterar nada. Isso precisa funcionar também na produção ao publicar (migração segura e idempotente).
- Nenhuma imobiliária vê dados de outra (separação também no servidor).
- Padrão adotado (o usuário pode mudar): a imobiliária nova que se cadastra sozinha fica ativa após aprovação do dono do Imobi360 (Administrador principal), que terá uma área para ver/aprovar/suspender imobiliárias.

## Próxima rodada — Convite de corretores, marca por imobiliária, numeração própria e página do Imobi360
(Regra contínua: web/PWA E app Android Expo. Versão continua 1.0.15.) Pedido do usuário, literal:
- "Convite de Corretores: Dê a cada imobiliária um link próprio para novos corretores entrarem na imobiliária certa"
- "Marca de Cada Imobiliária: Mostre o nome e a logo de cada imobiliária nas páginas públicas e links de clientes"
- "Numeração Própria: Dê a cada imobiliária sua própria numeração de propostas e orçamentos, começando do 1"
- "Página do Imobi360: Crie uma página de apresentação do Imobi360 para mostrar a outras imobiliárias"
Regras do orquestrador:
- LUH: a numeração atual de propostas e orçamentos continua exatamente de onde está (sem renumerar nada existente); só imobiliárias novas começam do 1.
- A tela de login atual continua sendo a entrada do sistema; a página de apresentação é uma página pública separada, com link para "Cadastrar minha imobiliária". Sem preços (cobrança fica para depois).

## CORREÇÃO (bug) — Corretor fora da escala/roleta com "aprovado com cadastro incompleto" já completo (caso KLESIA, produção)
Usuário aprovou a correção proposta ("a"):
1. Código: ao completar o cadastro pelo gestor (Minha Equipe › Editar), também limpar a marca de aprovado incompleto, registrar data de conclusão e histórico "Cadastro concluído (pelo gestor)".
2. Escala (montagem, web + app): mostrar os corretores excluídos em cinza, com o motivo, em vez de escondê-los; badge em Minha Equipe para quem ainda está marcado como aprovado incompleto.
3. Dados: correção automática, segura e repetível ao publicar, liberando quem tem cadastro completo, sem nada faltando, e ainda marcado como aprovado incompleto. Não mexer em nenhum outro campo. Não criar dados de teste em produção.

## Próxima rodada — Imobi360 (varredura do nome) + Escala manual/arrastar, sem plantão, VALIDAR + Presença + Roletas "Exige presença"
Requisitos completos (texto literal do usuário + notas) em: /app/memory/product/round_imobi360_escala_manual_presenca.md

## CORREÇÃO — Reverter a rotina da ROLETA para como estava antes da rodada "Imobi360 + escala manual + presença"
Nota do orquestrador: as mudanças na roleta vieram da rodada /app/memory/product/round_imobi360_escala_manual_presenca.md (itens 3 e 4: presença/"Exige presença"), entregue junto com a varredura do nome. O usuário agora pede para desfazer TUDO o que mudou na roleta naquela rodada. Manter a troca de nome Imobi360 e o restante (montagem manual, sem plantão, VALIDAR) fora da roleta. Diagnóstico ANTES de alterar. Versão continua 1.0.15. Texto do usuário, literal:

1. REVERTER A ROTINA DA ROLETA PARA COMO ESTAVA ANTES DA TROCA DE NOME
Situação: ao implementar a troca do nome do sistema para "Imobi360", a rotina da ROLETA foi alterada, o que NÃO foi pedido. A roleta deve voltar a funcionar EXATAMENTE como estava antes dessa implementação.
Antes de alterar, diagnostique e me mostre:
- a lista de todos os arquivos/telas/rotinas da roleta que foram modificados na implementação da troca de nome (comparar com a versão/checkpoint imediatamente anterior);
- o que mudou em cada um (telas, regras de distribuição, painel em fila/caixinhas, Roleta do Plantão, rodadas, forma aleatória/sequencial, 1 a 1 / 2 a 2, atribuição direta, confirmação de participantes, regras de notificações);
- se algum dado das roletas foi alterado ou perdido (roletas cadastradas, participantes, ordem da fila, rodada atual, histórico de distribuição).
Correção:
- Restaurar o código, as telas e as regras da roleta para a versão IMEDIATAMENTE ANTERIOR à implementação da troca de nome, desfazendo todas as alterações feitas na roleta.
- MANTER a troca do nome para "Imobi360" (login, menu, títulos, "Sobre", PWA, app, mensagens) e tudo o que não for da roleta.
- Na roleta, a única mudança permitida é trocar o texto "Central de Vendas" por "Imobi360", se ele aparecer em alguma tela ou mensagem da roleta.
- Se algum dado das roletas foi alterado, restaurar a partir do estado anterior; se não for possível, me informar exatamente o que foi perdido antes de prosseguir.
- Não aplicar nenhuma das funções novas de presença/escala nesta correção (elas serão tratadas depois).
Testes:
- Comparar o funcionamento da roleta com a versão anterior: painel (fila e caixinhas), arrastar para mudar a ordem, Roleta do Plantão seguindo a escala, rodadas, aleatória/sequencial, 1 a 1 / 2 a 2, atribuição direta, confirmação de participantes pelo SDR/Gerente e bloqueio por notificações desligadas.
- Distribuir leads de TESTE e conferir que a ordem e as rodadas funcionam como antes.
- Conferir que o nome "Imobi360" continua em todas as telas.
FINALIZAÇÃO
- Manter os perfis de acesso e os planos do sistema como estavam antes para a roleta.
- Ao terminar, apague todos os dados criados para teste durante a correção (leads e distribuições de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe, as roletas reais e os demais dados reais já cadastrados.

## Próxima rodada — Escala: Indisponibilidades do corretor
Requisitos completos (texto literal do usuário + notas) em: /app/memory/product/round_indisponibilidades.md

## Próxima rodada — Escala: exclusão + lixeira; Locais: mesmo corretor não ocupa os dois plantões do dia
Requisitos completos (texto literal do usuário + notas) em: /app/memory/product/round_exclusao_escala_locais.md

## Rodada seguinte (NÃO iniciar antes de terminar a rodada de exclusão/locais) — Indisponibilidade nas Restrições individuais da escala
Requisitos completos em: /app/memory/product/round_indisp_restricoes_individuais.md

## Rodada seguinte 2 (depois da de Restrições individuais) — Contas vinculadas: mesmo CPF/telefone quando um cargo for Gerente
Requisitos completos em: /app/memory/product/round_contas_vinculadas.md

## Próxima rodada — Locais de Plantão: mover a chave "mesmo corretor nos dois plantões" para a seção Parâmetros
(web/PWA E app Android Expo. Versão 1.0.15. NÃO mexer na roleta (`git diff f348cce` vazio) nem nas regras da escala.) Texto do usuário, literal:
1. TELA "LOCAIS DE PLANTÃO" – MUDAR O BOTÃO DE LUGAR
- Na tela "Locais de Plantão", o botão/chave "Não permitir o mesmo corretor nos dois plantões do mesmo dia" (Ligado/Desligado) SAI da seção onde está hoje e passa para a seção "PARÂMETROS" da MESMA tela.
- Somente mudança de lugar na tela: manter a MESMA FUNÇÃO e as mesmas regras já implementadas (efeito apenas nos dias com mais de um plantão; regra obrigatória quando ligado; validação, avisos, exceção pelo Gerente/Administrador e verificação das escalas publicadas ao ligar).
- Manter o valor atual de cada local (quem está Desligado continua Desligado; quem está Ligado continua Ligado) – não alterar nenhum dado.
- O botão não pode ficar duplicado: deve aparecer SOMENTE na seção "Parâmetros".
- Na seção "Parâmetros", manter o mesmo padrão visual dos demais parâmetros (rótulo, chave liga/desliga e texto de ajuda: "Vale somente nos dias com mais de um plantão no local").
- Aplicar no computador, no celular (PWA) e no app Android.
Testes:
- Abrir "Locais de Plantão" → o botão aparece somente na seção "Parâmetros", com o mesmo valor que tinha antes em cada local.
- Ligar e desligar o parâmetro em um local de TESTE → salva e funciona como antes na geração, montagem manual e VALIDAR da escala.
- Conferir que a roleta, as escalas e as demais rotinas continuam funcionando exatamente como antes.
FINALIZAÇÃO
- Manter as mesmas permissões do parâmetro nos perfis de acesso (Gerente e Administrador) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (locais e escalas de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe, os locais reais (com os valores atuais do parâmetro) e os demais dados reais já cadastrados.

## Próxima rodada — Escala: percentual Manhã/Tarde, Preferência, inversão, regras quebradas, plantões vagos, "+ REGRA"
Requisitos completos em: /app/memory/product/round_percentual_inversao_vagas.md

## Próxima rodada — CORREÇÃO inversão manhã/tarde + variação de duplas/aleatório + distribuição uniforme
Requisitos completos em: /app/memory/product/round_inversao_duplas_uniforme.md

## Rodada: diagnóstico de duplas repetidas (produção)
Usuário: "porque priscila repete tanto com naiara e paula com jacinta? o que fazer para resolver essa repetencia?"
- Produção, após publicar a última correção e gerar de novo.
- Escala Unique, 23/11 a 31/12, 4 corretores (Priscila, Naiara, Paula, Jacinta).
- Usuário disse que elas têm regras especiais (preferência de turno/indisponibilidade/local), sem detalhar.
- Pedido: DIAGNOSTICAR antes de corrigir, reproduzindo no preview com cenário equivalente (dados fictícios, apagar ao final). Não alterar a roleta nem outras rotinas.

## Rodada: Datas e períodos de exclusão (sem plantão) por local
Contexto: app já existe (web + Expo). Manter paridade web/app. A decisão sobre "Priorizar variação de duplas" (A/B/C) da rodada anterior NÃO foi aprovada; não construir.
Pedido do usuário (literal):

No sistema Imobi360, faça o seguinte ajuste (alterar SOMENTE o que está descrito abaixo; não mexer em nenhuma outra rotina, principalmente na roleta):
1. REGRA DE PLANTÃO POR EMPREENDIMENTO/LOCAL – DATAS E PERÍODOS DE EXCLUSÃO (SEM PLANTÃO)
CADASTRO
- Nas regras de plantão de cada empreendimento/local (cadastro de Locais de Plantão, seção Parâmetros), incluir a lista "DATAS E PERÍODOS DE EXCLUSÃO", com o botão "+ Incluir exclusão", onde se informa:
  - DATA: uma data específica, ou um PERÍODO (data inicial e data final), ou várias datas avulsas (seleção múltipla no calendário);
  - TURNO excluído: "Dia todo" (padrão), "Somente manhã" ou "Somente tarde" (conforme os turnos do local);
  - DIAS DA SEMANA dentro do período (opcional): permitir excluir só alguns dias da semana dentro do período (ex.: de 01/12 a 31/12, somente as segundas e terças);
  - MOTIVO (opcional, ex.: "Feriado", "Stand fechado", "Evento", "Manutenção").
- Permitir várias exclusões no mesmo local, inclusive dentro do mesmo período da escala (vários dias e determinados turnos sem plantão).
- Lista das exclusões com data/período, dias da semana, turno, motivo, e os botões editar e excluir; filtro "vigentes / futuras / encerradas".
COMO A ESCALA USA
- Nos dias/turnos excluídos, NÃO haverá plantão nesse local:
  - a geração automática não coloca nenhum corretor nesses dias/turnos e não conta essas vagas no equilíbrio de plantões nem nos percentuais de preferência de turno;
  - na montagem manual, a célula fica bloqueada para receber corretores (somente Gerente/Administrador pode desbloquear, removendo a exclusão);
  - o VALIDAR mostra como ERRO qualquer corretor escalado em dia/turno excluído;
  - a Roleta do Plantão não tem participantes vindos desse local nesses dias/turnos (sem nenhuma outra alteração na roleta);
  - os avisos de plantão e pedidos de confirmação não são enviados para esses dias/turnos.
- PREENCHIMENTO VISUAL: em todas as telas e impressões da escala (grade da montagem, Escala Geral, lista de plantões do corretor, PDF/impressão), o lugar do dia/turno excluído deve ser preenchido com:
  -x-x-x-x-x-x-x-
  (ocupando o espaço da célula, em cinza), e ao passar o mouse/tocar mostrar o motivo da exclusão.
- Ao incluir uma exclusão em datas que já têm escala (rascunho ou publicada) com corretores escalados: avisar "Existem corretores escalados em [datas/turnos]. Ao confirmar, eles serão retirados e avisados." – ao confirmar, retirar esses plantões, enviar notificação (push + painel) aos corretores afetados ("O plantão de [data] [turno] no [local] foi cancelado – motivo: [motivo]") e registrar no histórico da escala.
- Ao excluir uma exclusão (voltar a ter plantão), o dia/turno volta a aparecer como vaga em aberto para preenchimento (manual ou "Completar vagas em aberto").
PERMISSÕES E HISTÓRICO
- Incluir, editar e excluir datas/períodos de exclusão: Gerente e Administrador.
- Registrar no histórico do local e da escala quem incluiu/alterou e quando.
Testes (em locais e escalas de TESTE):
- Incluir no local: o dia 25/12 (dia todo), o período de 26/12 a 31/12 somente à tarde, e no mês somente as segundas pela manhã → gerar a escala do mês → nenhum corretor nesses dias/turnos e as células preenchidas com "-x-x-x-x-x-x-x-" na grade, na Escala Geral, na lista do corretor e no PDF/impressão.
- Tentar arrastar um corretor para um dia/turno excluído → bloqueado; VALIDAR com corretor nesse dia → erro.
- Incluir exclusão numa data já publicada com corretores → aviso, corretores retirados e notificados, histórico registrado.
- Remover a exclusão → o dia/turno volta como vaga em aberto.
- Conferir que a roleta e as demais rotinas continuam funcionando exatamente como antes.
FINALIZAÇÃO
- Inclua a nova função nos perfis de acesso (datas e períodos de exclusão no cadastro de locais para Gerente e Administrador; visualização "-x-x-x-x-x-x-x-" para todos os perfis que veem a escala) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (locais, exclusões, escalas e notificações de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe, os locais e escalas reais e os demais dados reais já cadastrados.

## Próxima rodada (salvo, não enviado): Escala Geral a partir de hoje
Usuário: "ao apresentar a escala geral mostre do dia em que está para frente"

## Bug (produção): KLESIA ainda não aparece na força de trabalho da montagem
Usuário: "porque a klesia continua sem aparecer na forma de trabalho na montagem da escala"
Correção anterior (limpar incompleto_aprovado ao gestor completar cadastro + mostrar excluídos em cinza com motivo + correção idempotente no startup só para cadastro completo) já foi publicada.

## Correção pequena: máscara de CPF na confirmação da chave Pix
Usuário: "o campo do cpf na confirmação da chave pix está sem mascara, ajustar isso"

## Rodada: Termos de Uso e Política de Privacidade
Usuário aprovou os textos em /app/memory/product/termos_privacidade_aprovados.md. Decisões do usuário: "luciana alencar venancio imobiliaria, cada empresa cadastra com o nome da sua empresa"; CNPJ 12.314.900/0001-92; e-mail luhimoveis@gmail.com; foro Brasília; sem cobrança definida ainda (cláusula genérica).
- Cadastrar na LUH (Identidade Visual: termos_texto / privacidade_texto) com os dados acima.
- Novas imobiliárias: começar com o mesmo texto preenchido com o nome, CNPJ e e-mail delas (editável).
- Mostrar a data da última versão no topo das páginas /termos e /privacidade.
- Usuário: "não deixe de implementar o botão de aceite". Decisão: usuários que ainda não aceitaram (ou quando o texto mudar de versão) veem, ao entrar, uma tela com links para Termos e Política e o botão "Li e aceito"; registrar data/hora e versão aceita. Manter o checkbox de aceite no cadastro.

## Rodada: Erro na escala do Botânico + mensagens de erro claras + log de erros
Contexto: preview e produção têm bancos separados; o construtor não acessa a produção. Reproduzir no preview (Botânico real do preview + locais de TESTE). Se não reproduzir, dizer isso claramente e listar as causas possíveis no código. DIAGNÓSTICO PRIMEIRO, mostrar ao root antes de corrigir.
Pedido do usuário (literal):

No sistema Imobi360, faça os seguintes ajustes (alterar SOMENTE o que está descrito abaixo; não mexer em nenhuma outra rotina, principalmente na roleta e nas regras da escala):
1. ERRO NA CRIAÇÃO DA ESCALA DO BOTÂNICO – DESCOBRIR E CORRIGIR A CAUSA
Situação atual: ao criar/gerar a escala do local Botânico, aparece uma mensagem de erro GENÉRICA (ex.: "Erro ao gerar escala" / "Ocorreu um erro"), sem dizer o que aconteceu.
Antes de corrigir, diagnostique e me mostre:
- a mensagem de erro REAL registrada no servidor/log (erro técnico, linha/rotina onde acontece);
- em qual etapa acontece (abrir a montagem, gerar automaticamente, completar vagas, salvar rascunho, validar, publicar, regerar);
- qual dado do Botânico provoca o erro (ex.: configuração do local, turnos/horários, quantidade por dia, exceções/datas de exclusão, indisponibilidades, preferências e percentuais, prioridade, corretores vinculados, escala anterior do mesmo período);
- se o mesmo erro acontece em outros locais.
- Depois de mostrar o diagnóstico, corrigir a causa para que a escala do Botânico seja criada normalmente, sem mudar nenhuma regra da escala.
2. MENSAGENS DE ERRO CLARAS NA ESCALA (NO LUGAR DA MENSAGEM GENÉRICA)
- Em TODAS as ações da escala (abrir, gerar, completar vagas, salvar, validar, publicar, regerar, editar publicada, excluir), substituir as mensagens genéricas por mensagens que digam DE FATO qual foi o erro, em linguagem simples, com 3 partes:
  1) O QUE ACONTECEU: ex.: "Não foi possível gerar a escala do Botânico: o turno 'Tarde' de sábado está sem horário cadastrado.";
  2) ONDE: local, data, turno e/ou corretor envolvido (ex.: "Sábado 13/12 – Tarde – Botânico");
  3) COMO RESOLVER: o que o usuário deve fazer, com botão de atalho quando possível (ex.: "Cadastre o horário do turno em Locais de Plantão → Botânico → Parâmetros" [Abrir]).
- Exemplos de mensagens esperadas (conforme o erro encontrado):
  - "Período da escala inválido: a data final (10/12) é anterior à data inicial (15/12)."
  - "Quantidade de corretores por plantão não configurada para domingo no Botânico."
  - "Não há corretores vinculados ao Botânico (verifique 'Produtos que vende' no cadastro dos corretores)."
  - "A preferência de turno da JACY tem percentual inválido (0%)."
  - "Já existe a escala 'Botânico – Dezembro/2026' para este período."
  - "A escala foi alterada por outra pessoa enquanto você editava. Recarregue para ver a versão atual."
- Quando houver mais de um problema, listar TODOS de uma vez (e não um por vez), cada um com onde e como resolver.
- Incluir o link "Ver detalhes técnicos" (recolhido), com o código do erro, data/hora e a mensagem técnica, para enviar ao suporte; os detalhes técnicos não aparecem abertos para o usuário comum.
- Erros inesperados (que o sistema não sabe explicar): mostrar "Ocorreu um erro inesperado ao [ação] a escala do [local]. Código: [código]. O administrador foi avisado." e registrar o erro completo no log, avisando o Administrador (painel) com o código, usuário, local, ação e mensagem técnica.
- Não perder o que o usuário já montou: em caso de erro ao gerar/salvar, manter na tela a escala como estava (e o rascunho salvo automaticamente), para tentar de novo depois de corrigir.
3. LOG DE ERROS DA ESCALA
- Em Configurações (somente Administrador), incluir "Log de erros – Escalas", com: data/hora, usuário, local, ação, mensagem exibida, código e detalhe técnico, com filtro por local, período e ação.
Testes (em locais e escalas de TESTE, e conferindo o Botânico):
- Gerar a escala do Botânico → depois da correção, gera normalmente.
- Provocar erros de propósito em um local de TESTE (turno sem horário, período invertido, sem corretores vinculados, percentual inválido, período já ocupado) → cada um mostra a mensagem clara com o que aconteceu, onde e como resolver, com botão de atalho; vários problemas ao mesmo tempo → todos listados juntos.
- Simular um erro inesperado → mensagem com código, Administrador avisado e registro no "Log de erros – Escalas"; a escala montada continua na tela.
- Conferir que a roleta e as demais rotinas continuam funcionando exatamente como antes.
FINALIZAÇÃO
- Inclua os ajustes nos perfis de acesso (mensagens claras para todos os perfis que montam escala; "Ver detalhes técnicos" e "Log de erros – Escalas" para o Administrador) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (locais, escalas e registros de erro de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe, os locais e escalas reais e os demais dados reais já cadastrados.

## Rodada: Orçamento com cliente – WhatsApp e e-mail preenchidos automaticamente
Contexto: app já existe (web/PWA + Expo). Manter paridade. Pedido do usuário (literal):

No sistema Imobi360, faça o seguinte ajuste (alterar SOMENTE o que está descrito abaixo; não mexer em nenhuma outra rotina, principalmente na roleta e nos cálculos do orçamento):
1. ORÇAMENTO COM CLIENTE – WHATSAPP E E-MAIL PREENCHIDOS AUTOMATICAMENTE
- No Novo Orçamento (e na edição de orçamento salvo), quando o orçamento tiver CLIENTE (ou lead) selecionado, os campos "WhatsApp" e "E-mail" do orçamento devem ser PREENCHIDOS AUTOMATICAMENTE com os dados do cadastro do cliente, SE HOUVER:
  - WhatsApp: o celular/WhatsApp do cadastro, no formato do país (ex.: +55 (61) 99999-9999), gravado em E.164, como já é feito no sistema;
  - E-mail: o e-mail do cadastro.
- O preenchimento acontece assim que o cliente é escolhido e os dados são GRAVADOS junto com o orçamento ao salvar.
- Se o cliente não tiver WhatsApp ou e-mail cadastrado, o campo correspondente fica em branco (sem erro), para preenchimento manual, com a dica "Cliente sem WhatsApp/e-mail no cadastro".
- Os campos continuam editáveis; se o usuário alterar o WhatsApp ou o e-mail no orçamento, perguntar ao salvar: "Atualizar também no cadastro do cliente?" (Sim/Não – padrão: Não).
- Se o cliente for trocado no orçamento, atualizar os campos com os dados do novo cliente (avisando se havia algo digitado manualmente).
- Ao enviar o orçamento (WhatsApp/e-mail), usar esses campos já preenchidos, sem precisar digitar de novo.
- Valer também para os cenários do orçamento (todos usam o WhatsApp e o e-mail do cliente do orçamento) e para os orçamentos já salvos com cliente que estiverem com esses campos vazios: ao abrir, preencher automaticamente a partir do cadastro.
- Aplicar no computador, no celular (PWA) e no app Android.
Testes (com clientes e orçamentos de TESTE):
- Cliente com WhatsApp e e-mail → escolher no orçamento → campos preenchidos; salvar e reabrir → continuam preenchidos; enviar por WhatsApp e e-mail → usa os dados sem digitar.
- Cliente só com WhatsApp (sem e-mail) → e-mail em branco com a dica; cliente sem nenhum dos dois → ambos em branco, sem erro.
- Alterar o e-mail no orçamento → ao salvar pergunta se atualiza o cadastro; "Sim" → cadastro atualizado; "Não" → só no orçamento.
- Trocar o cliente → campos atualizados com o novo cliente.
- Orçamento antigo com cliente e campos vazios → ao abrir, preenchidos.
- Conferir que os cálculos do orçamento, a roleta e as demais rotinas continuam funcionando exatamente como antes.
FINALIZAÇÃO
- Inclua o ajuste nos perfis de acesso (todos os perfis que fazem orçamento) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (clientes e orçamentos de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe e os demais dados reais já cadastrados.

## Rodada: Tudo o que vai ao cliente usa o ícone/logo da imobiliária
Contexto: já existe branding público por imobiliária (rodada multi-imobiliária). Pré-contrato Botânico e Contrato de intermediação seguem SEM logos. LEVANTAMENTO PRIMEIRO: mostrar ao root a lista de pontos de contato e o logo que cada um usa hoje, antes de implementar.
Pedido do usuário (literal):

No sistema Imobi360, faça o seguinte ajuste (alterar SOMENTE o que está descrito abaixo; não mexer em nenhuma outra rotina, principalmente na roleta e nos cálculos):
1. TUDO O QUE FOR ENVIADO AO CLIENTE DEVE USAR O ÍCONE/LOGO DA IMOBILIÁRIA
REGRA
- Em tudo o que o sistema enviar ou mostrar ao CLIENTE, usar o ÍCONE/LOGO DA IMOBILIÁRIA (LUH Imóveis), cadastrado em Configurações → Dados da imobiliária, e NÃO o ícone/logo do sistema Imobi360 (nem ícone padrão da plataforma).
Antes de implementar, verifique e me mostre a lista de todos os pontos de contato com o cliente e qual ícone/logo cada um usa hoje, incluindo:
- PRÉVIA DO LINK no WhatsApp/e-mail/redes (imagem e título que aparecem quando o link é colado – metatags Open Graph/Twitter: og:image, og:title, og:site_name);
- ícone da aba do navegador (favicon) e ícone de atalho das PÁGINAS PÚBLICAS abertas pelo cliente: orçamento enviado (com os cenários), formulário de autocadastro, página de documentos, página de pagamento/boleto/Pix, confirmações;
- cabeçalho/rodapé das páginas públicas e das mensagens;
- e-mails enviados ao cliente (cabeçalho, assinatura e rodapé);
- PDF do orçamento enviado ao cliente;
- mensagens de WhatsApp com mídia/cartão.
COMO DEVE FICAR
- Prévia do link (WhatsApp, e-mail, redes): imagem = logo/ícone da imobiliária; título = "[nome da imobiliária] – [assunto]" (ex.: "LUH Imóveis – Seu orçamento QD 05 LT 42"); nome do site = nome da imobiliária.
- Páginas públicas: favicon e ícone de atalho com o ícone da imobiliária; título da aba com o nome da imobiliária; logo da imobiliária no topo; sem logo do Imobi360 (no máximo um discreto "Enviado por [nome da imobiliária]").
- E-mails ao cliente: logo da imobiliária no cabeçalho, nome da imobiliária como remetente exibido e assinatura com os dados da imobiliária.
- PDF do orçamento: logo da imobiliária no cabeçalho.
- Gerar automaticamente, a partir do logo cadastrado, as versões necessárias (ícone quadrado para favicon/atalho e imagem para prévia de link, ex.: 1200×630), com boa qualidade; se o logo for trocado em Configurações, atualizar todas as versões.
- Se não houver logo da imobiliária cadastrado, usar só o nome da imobiliária em texto (nunca o ícone do Imobi360) e avisar o Administrador.
EXCEÇÕES (NÃO ALTERAR)
- Pré-contrato do Botânico e Contrato de Corretagem (intermediação) continuam SEM LOGOS, conforme já definido.
- Telas e notificações internas (usadas pelos corretores e gestores) continuam com a identidade do Imobi360.
Testes:
- Enviar um orçamento de TESTE pelo WhatsApp → a prévia do link mostra o logo e o nome da imobiliária; abrir o link → favicon, título da aba e topo da página com a imobiliária.
- Enviar o link de autocadastro e o e-mail de orçamento → logo da imobiliária na prévia, na página e no e-mail.
- Baixar o PDF do orçamento → logo da imobiliária no cabeçalho.
- Trocar o logo em Configurações (teste) → as prévias, favicons e e-mails passam a usar o novo; voltar ao logo real.
- Conferir que pré-contrato e contrato de intermediação continuam sem logos e que as telas internas continuam com o Imobi360.
- Conferir que a roleta e as demais rotinas continuam funcionando exatamente como antes.
FINALIZAÇÃO
- Inclua o ajuste nos perfis de acesso (todos os envios ao cliente; troca do logo em Configurações para o Administrador) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (orçamentos, links, e-mails e logos de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe, o logo real da imobiliária e os demais dados reais já cadastrados.

## Correção pequena: proposta sem as palavras de correção e Price
Usuário: "na proposta retire as palavras da correção, price"
Decisão: só no documento da proposta (tela/PDF/DOCX enviados ao cliente). Retirar os textos que falam de correção (índice/reajuste) e "Price" (Tabela Price). Não mudar valores, cálculos, orçamento, contratos nem a roleta.
- Usuário, sobre incluir o orçamento: "do orçamento". Decisão: retirar também do orçamento enviado ao cliente (página pública /o, cenários, PDF e mensagem de envio). Valores e cálculos idênticos.

## Rodada: Comparativo de cenários – linha "ATO URBA" abaixo da entrada
Contexto: ATO IMOB/Ato Urba do Unique já existe (v1.0.15). Rodada anterior retirou palavras de correção/Price do orçamento impresso; manter isso.
Pedido do usuário (literal):

No sistema Imobi360, faça o seguinte ajuste (alterar SOMENTE o que está descrito abaixo; não mexer em nenhuma outra rotina, principalmente nos cálculos do orçamento):
1. IMPRESSÃO/PDF DO ORÇAMENTO COM MAIS DE UM CENÁRIO – LINHA "ATO URBA" ABAIXO DA ENTRADA
- Na impressão/PDF do orçamento COMPARATIVO (2 a 4 cenários lado a lado), incluir a linha "ATO URBA" logo ABAIXO da linha do valor da ENTRADA, alinhada entre as colunas como as demais linhas.
- Conteúdo da linha em cada coluna (cenário):
  - cenários do UNIQUE: o valor do Ato Urba em R$ e o percentual entre parênteses (ex.: "R$ 5.999,70 (3%)"), exatamente o valor já calculado no orçamento;
  - cenários de outros produtos (sem Ato Urba): "—".
- Manter o destaque visual já existente quando o valor muda de um cenário para o outro (ex.: valor diferente em negrito).
- Não alterar nenhum valor, cálculo, ordem das demais linhas nem o layout de impressão com um único cenário.
- Aplicar também na visualização do comparativo na tela, no envio (WhatsApp/e-mail/link) e na impressão direta.
Testes (com orçamentos de TESTE):
- Orçamento com 3 cenários do Unique (Ato Urba 3%, 2% e 1%) → PDF com a linha "ATO URBA" logo abaixo da entrada, com valor e percentual em cada coluna e destaque nas diferenças.
- Orçamento com 1 cenário do Unique e 1 do Botânico → Unique com o valor; Botânico com "—".
- Conferir que os valores conferem com os da tela do orçamento e que a impressão com um único cenário continua igual.
FINALIZAÇÃO
- Inclua o ajuste nos perfis de acesso (todos os perfis que imprimem/enviam orçamento) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (orçamentos, cenários e PDFs de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe e os demais dados reais já cadastrados.

## Rodada: Parcelas da entrada com o total junto (Urba + Imob) na tela do orçamento
Contexto: o item 1 (linha ATO URBA no comparativo) JÁ FOI construído na rodada anterior; apenas conferir que continua correto, sem refazer. Construir o item 2.
Pedido do usuário (literal):

No sistema Imobi360, faça os seguintes ajustes (alterar SOMENTE o que está descrito abaixo; não mexer em nenhuma outra rotina, principalmente nos cálculos do orçamento):
1. (já feito – linha "ATO URBA" abaixo da entrada no comparativo)
2. TELA DO ORÇAMENTO – PARCELAS DA ENTRADA COM O TOTAL JUNTO (URBA + IMOB)
- Na tela do orçamento, em TODOS os cenários em que houver PARCELAMENTO da entrada, mostrar as parcelas JUNTAS, com o VALOR TOTAL de cada parcela (parte da Urba + parte da imobiliária), e não em blocos separados.
- Formato de cada linha (na ordem dos vencimentos):
  - "Ato – [data] – TOTAL R$ [Urba + Imob]  (Urba R$ X + Imob R$ Y)";
  - "Parcela 1 – [data] – TOTAL R$ [Urba + Imob]  (Urba R$ X + Imob R$ Y)";
  - "Parcela 2 – ..." e assim por diante.
- O TOTAL de cada parcela aparece em destaque (negrito); a composição (Urba + Imob) aparece menor, ao lado ou abaixo.
- Quando uma parcela tiver só a parte da Urba ou só a da imobiliária (ex.: Ato Imob zerado, ou parcela só de comissão), mostrar o total com a parte existente e a outra como R$ 0,00.
- Ao final da lista, mostrar o "TOTAL DA ENTRADA" (soma de todas as parcelas, com Urba e Imob separados entre parênteses).
- Mesmo padrão para os demais produtos que tenham entrada parcelada dividida entre loteadora e imobiliária (ex.: Botânico: GRUPOCAP + Imob), com o nome da loteadora no lugar de "Urba".
- Valer em cada cenário (abas/cartões) e na visualização do comparativo na tela.
- Somente apresentação: não alterar valores, vencimentos, cálculos nem os boletos/cobranças já gerados.
Testes (com orçamentos de TESTE):
- Orçamento com 3 cenários do Unique (Ato Urba 3%, 2% e 1%) → PDF com a linha "ATO URBA" logo abaixo da entrada (conferir que continua).
- Unique com Ato Urba 2%, Ato Imob 2% e entrada em 3 parcelas → na tela, Ato e cada parcela com o TOTAL (Urba + Imob) e a composição; total da entrada correto.
- Unique com Ato Imob zerado → parcelas com a parte da Imob somando a comissão e Ato só com a Urba (Imob R$ 0,00).
- Botânico com entrada GRUPOCAP e comissão em 3 parcelas → mesmas linhas com "GRUPOCAP + Imob".
- Conferir que os valores conferem com os cálculos atuais, que a impressão com um único cenário continua igual e que nada mais mudou.
FINALIZAÇÃO
- Inclua os ajustes nos perfis de acesso (todos os perfis que fazem, imprimem ou enviam orçamento) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (orçamentos, cenários e PDFs de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe e os demais dados reais já cadastrados.

## Rodada: Unique parcelar Imob, R$ travado, Follow-up padrão, Transferir lead, coluna TODOS, link de convite, excluir/desativar produto
Pedido completo e literal em /app/memory/product/round_unique_followup_crm_produtos.md

## Rodada: Hierarquia, Avaliações, Menu web, Sessões, Fileiras do Kanban, Nome da empresa, Nome de guerra, Destaque do endereço
Pedido completo e literal em /app/memory/product/round_avaliacoes_sessoes_kanban.md

## Bug: Botânico com 1 corretor por dia (2 vagas configuradas)
Pedido completo e literal em /app/memory/product/round_bug_botanico_2vagas.md

## Rodada: Botânico com provas (prioridade) + Importação de planilha + Termômetro + Validação roleta + Campo maior CRM
Pedido completo e literal em /app/memory/product/round_botanico_provas_importacao_termometro.md

## Rodada: Controle de empréstimo de chaves
Pedido completo e literal em /app/memory/product/round_controle_chaves.md

## Rodada: Botânico 2ª vaga + CRM barra superior + Importar Planilha + Orçar/Ver orçamento + Materiais
Pedido completo e literal em /app/memory/product/round_botanico_2avaga_crm_materiais.md

## Rodada: Follow-up com canal e resultado + Efetividade do follow-up
Pedido completo e literal em /app/memory/product/round_followup_canal_resultado.md

## Rodada: Orçamento impresso simplificado
Pedido completo e literal em /app/memory/product/round_orcamento_impresso_simplificado.md

## Rodada: Proposta – datas do plano de pagamento
Pedido completo e literal em /app/memory/product/round_proposta_datas.md

## Rodada: Importação – correção do telefone e edição dos inválidos
Pedido completo e literal em /app/memory/product/round_importacao_telefone.md

---
# NOVA RODADA — Proposta: datas orientadas pelo "Dia de vencimento" + "Data do 1º pagamento do financiamento"
(App já existe; a rodada anterior já criou o campo "Dia de vencimento", ajuste manual e reaplicar. Esta rodada amplia. Pedido do usuário, verbatim:)

No sistema Imobi360, faça o seguinte ajuste (alterar SOMENTE o que está descrito abaixo; não mexer em nenhuma outra rotina, principalmente nos cálculos dos valores e na roleta):
ESCOPO
- Este ajuste vale SOMENTE para a TELA DE EMISSÃO DE PROPOSTA (preenchimento do plano de pagamento da proposta). A tela de orçamento, os cenários e os demais cálculos NÃO mudam; quando a proposta vier de um orçamento, apenas usar as datas dele como ponto de partida.
CAMPOS NO TOPO DO PLANO DE PAGAMENTO DA PROPOSTA
- Incluir, no topo do plano de pagamento, na ordem:
  1) "DIA DE VENCIMENTO" – o dia do mês (com os dias permitidos do produto – ex.: Botânico 05, 10, 18, 24; Unique 06, 09, 15, 25; Reserva do Vale livre) que ORIENTA todas as datas de vencimento;
  2) logo em seguida, "DATA DO 1º PAGAMENTO DO FINANCIAMENTO" – a data da primeira parcela do financiamento do lote, calculada automaticamente (regra abaixo) e editável.
- Valores iniciais: se a proposta vier de um orçamento/cenário, usar o dia e as datas do orçamento; senão, sugerir o primeiro dia permitido do produto após a data da proposta.
COMO AS DATAS SÃO GERADAS
- ATO/SINAL: na data da proposta (data livre, editável).
- PARCELAS DA ENTRADA (quando a entrada for parcelada): seguem o DIA DE VENCIMENTO, uma a cada mês, durante TODO o prazo de parcelamento da entrada.
  - Ex.: dia de vencimento 10, entrada em 3 parcelas, proposta em 20/11 → entrada: 10/12, 10/01, 10/02.
- PLANO FÁCIL (Unique, quando houver): continua logo após a última parcela da entrada, no mesmo dia de vencimento, mês a mês, pelo prazo do Plano Fácil.
- 1º PAGAMENTO DO FINANCIAMENTO: no mês SEGUINTE à última parcela da entrada (ou do Plano Fácil, quando houver), no mesmo DIA DE VENCIMENTO.
  - Ex. acima (sem Plano Fácil): 1º pagamento do financiamento em 10/03.
  - Sem entrada parcelada: no mês seguinte ao ato, no dia de vencimento.
- PARCELAS DO FINANCIAMENTO: mês a mês a partir da data do 1º pagamento, no mesmo dia.
- ANUAIS/INTERMEDIÁRIAS (quando houver): ano a ano, no mesmo dia, conforme a regra do produto já existente.
- As datas aparecem preenchidas nas DUAS caixas da proposta: CONSTRUTORA/LOTEADORA e IMOBILIÁRIA; as parcelas da IMOBILIÁRIA (comissão/intermediação parcelada) acompanham as MESMAS datas das parcelas da entrada da loteadora.
- Em meses que não têm o dia escolhido (ex.: 31), usar o último dia do mês.
RECÁLCULO AUTOMÁTICO
- Ao mudar o "DIA DE VENCIMENTO", recalcular todas as datas (entrada, Plano Fácil, 1º pagamento do financiamento, financiamento e anuais) nas DUAS caixas, com o aviso "Datas atualizadas com o dia [DD]".
- Ao mudar a quantidade de parcelas da entrada (ou do Plano Fácil), recalcular automaticamente a "Data do 1º pagamento do financiamento" e as datas seguintes.
- Se o usuário EDITAR a "Data do 1º pagamento do financiamento", as parcelas do financiamento e as anuais passam a partir dessa data (mantendo o dia de vencimento nas seguintes); validar que ela seja posterior à última parcela da entrada/Plano Fácil.
TODAS AS DATAS EDITÁVEIS (PARTICULARIDADES)
- Todas as datas continuam EDITÁVEIS individualmente, direto no campo de cada parcela (digitando ou pelo calendário), para atender a alguma particularidade do cliente.
- Editar a data de UMA parcela altera SOMENTE aquela parcela; ela fica marcada como "ajustada manualmente" (ícone) e não é sobrescrita se o "Dia de vencimento" for alterado depois – a não ser que o usuário clique em "Reaplicar o dia de vencimento em todas" (que pergunta se deve sobrescrever também as ajustadas manualmente).
- Validações que continuam valendo: nenhuma data anterior à data da proposta; cada vencimento posterior ao anterior; somente os dias permitidos do produto nas parcelas que seguem a regra (o ato continua livre); dia não permitido → "Dia não permitido para este produto – dias permitidos: [lista]".
PROPAGAÇÃO
- As datas da proposta (inclusive as ajustadas manualmente) seguem para o PDF da proposta/pré-contrato, os boletos/cobranças gerados a partir da proposta e o contrato de intermediação.
Testes (com propostas de TESTE):
- Proposta em 20/11, dia de vencimento 10, entrada em 3 parcelas, sem Plano Fácil → entrada 10/12, 10/01, 10/02; "Data do 1º pagamento do financiamento" = 10/03; financiamento mês a mês a partir de 10/03; parcelas da imobiliária nas mesmas datas da entrada.
- Unique com entrada em 2 parcelas e Plano Fácil de 24 → Plano Fácil logo após a entrada, e 1º pagamento do financiamento no mês seguinte à última parcela do Plano Fácil.
- Sem entrada parcelada → 1º pagamento do financiamento no mês seguinte ao ato, no dia de vencimento.
- Mudar o dia de vencimento para 18 → todas as datas recalculadas nas duas caixas; mudar a quantidade de parcelas da entrada para 5 → 1º pagamento do financiamento recalculado.
- Editar a "Data do 1º pagamento do financiamento" → financiamento e anuais a partir da nova data; data antes da última parcela da entrada → não aceita.
- Editar a data de uma parcela específica → só ela muda e fica "ajustada manualmente"; "Reaplicar o dia de vencimento em todas" → pergunta e sobrescreve, se confirmado.
- Unique: tentar o dia 20 → aviso de dia não permitido. Dia 31 → meses curtos com o último dia do mês.
- Conferir as datas no PDF da proposta/pré-contrato, no contrato de intermediação e nos boletos (sandbox); conferir que os valores, a tela de orçamento e os cenários não mudaram.
FINALIZAÇÃO
- Inclua o ajuste nos perfis de acesso (todos os perfis que emitem proposta) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (propostas, boletos de sandbox e PDFs de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe e os demais dados reais já cadastrados.
Nota: web e app Expo (/app/mobile) se a tela de proposta existir nos dois. Nenhum envio real (e-mail/push/WhatsApp) durante testes.

---
# NOVA RODADA — Versões do App (numeração web/PWA x APK)
Pedido do usuário, verbatim:
No sistema Imobi360, a tela "Versões do App" mostra o erro: "A versão do build web/PWA implantado é 1.0.15: não é possível publicar 1.0.25 para PWA/navegador antes do build". Antes de alterar, diagnostique e me mostre: - a versão gravada no arquivo de versão do build web/PWA que está no ar, a versão do APK Android (versionName/versionCode) disponível no link e a versão cadastrada para publicação; - de onde veio o número 1.0.25 (incremento automático, digitação ou APK) e por que o build web continua 1.0.15 depois do último deploy. Corrigir: - Alinhar a numeração: web/PWA e APK devem sair do MESMO número de versão, gerado no build (fonte única), sem saltos. - Gerar e implantar o build web/PWA com a versão correta e publicar essa mesma versão para Android e PWA. - Se a 1.0.25 for só do APK, permitir publicar a versão apenas para o Android, sem bloquear, e mostrar na tela qual versão vale para cada plataforma. - Manter a trava: não publicar para PWA/navegador uma versão maior que a do build web implantado. Testes: - Após o deploy, a tela "Versões do App" mostra a mesma versão para web/PWA e Android; publicar funciona sem o erro; celulares recebem o aviso de atualização e, ao atualizar, ficam na versão publicada. FINALIZAÇÃO - Manter os perfis de acesso e planos como estão. - Apagar os dados criados para teste, mantendo o ADMINISTRADOR principal, os corretores reais e os dados reais.
Notas: erro visto na PRODUÇÃO (sem acesso direto do builder). Etapa 1 = só diagnóstico (sem alterar código) e reportar; etapa 2 = correção após aprovação do usuário. Não mexer em cálculos nem roleta.

---
# NOVA RODADA — Roleta: campo "LIGAR À ESCALA"
ATENÇÃO MÁXIMA: a roleta é muito sensível. O usuário autorizou SOMENTE acrescentar esta opção, sem alterar as regras de distribuição já existentes. Com "Ligar à escala" desligado (padrão, e em todas as roletas reais existentes), a roleta deve funcionar EXATAMENTE como hoje (checkpoint f348cce). Rodar os testes de regressão da roleta antes e depois.
Pedido do usuário, verbatim:

No sistema Imobi360, faça o seguinte ajuste (alterar SOMENTE o que está descrito abaixo; não mexer em nenhuma outra rotina; nas roletas, só acrescentar a opção abaixo, sem alterar as regras de distribuição já existentes):
1. ROLETA – CAMPO "LIGAR À ESCALA" (DISTRIBUIR SOMENTE PARA OS CORRETORES QUE ESTÃO DE PLANTÃO)
CAMPO NA ROLETA
- Na criação e na edição de qualquer roleta, incluir o campo "LIGAR À ESCALA" (Ligado/Desligado – padrão: Desligado), e, quando ligado, escolher:
  - a(s) ESCALA(S)/LOCAL(IS) de plantão a que a roleta fica ligada (seleção múltipla; a lista mostra primeiro as escalas do(s) PRODUTO(S) da roleta, ex.: Botânico, Garden, Stand);
  - "Corretores participantes": "Todos os escalados no plantão" (padrão) ou "Somente os escalados que também estão marcados nesta roleta" (cruza a lista de participantes da roleta com a escala).
VERIFICAÇÃO AO LIGAR (TESTAR SE EXISTE ESCALA PARA O PRODUTO E A DATA)
- Ao LIGAR o campo e ao SALVAR a roleta, o sistema testa se existe ESCALA PUBLICADA definida para o(s) PRODUTO(S) da roleta (escalas/locais ligados a esse produto) que COBRE A DATA DE HOJE:
  - EXISTE e cobre hoje → permite ligar e mostra "Escala encontrada: [escala] – período de dd/mm a dd/mm";
  - NÃO EXISTE escala publicada para o produto, ou nenhuma escala cobre a data de hoje → NÃO permite ligar e mostra: "Não existe escala publicada para o produto [produto] na data [dd/mm/aaaa]. Crie/publique a escala antes de ligar a roleta à escala.", com o botão "Ir para a escala";
  - existe escala só em RASCUNHO → não permite ligar e avisa "A escala [nome] está em rascunho – publique para ligar a roleta".
  - a escala escolhida não é do produto da roleta → aviso "A escala [nome] não é do produto [produto]" e pedir confirmação.
- Mostrar também até quando a escala cobre (data final) e, se terminar em menos de 7 dias (parâmetro), o aviso "A escala termina em dd/mm – publique a próxima para a roleta continuar distribuindo".
- Verificação diária automática (e na troca de cada turno): se uma roleta ligada à escala ficar sem escala publicada para a data (escala terminou, foi excluída ou o período acabou), avisar o Gerente/SDR (painel) – "Roleta [nome] sem escala para hoje" – e aplicar o comportamento de "fora do horário de plantão" (abaixo) até a escala ser publicada.
COMO FUNCIONA (QUANDO LIGADO)
- A roleta passa a mandar os leads SOMENTE para os corretores que estão DE PLANTÃO naquele momento na(s) escala(s) ligada(s), respeitando:
  - o corretor ESCALADO no dia e turno (escala PUBLICADA, com as alterações já confirmadas e as trocas de plantão aprovadas);
  - os HORÁRIOS DE TROCA DE PLANTÃO já definidos nos turnos da escala (ex.: manhã 08h–13h, tarde 13h–18h): na hora da troca, os corretores do turno que terminou saem da distribuição e os do novo turno entram automaticamente.
- A roleta NÃO altera a escala: não inclui, não retira e não troca corretores na escala. Ela apenas LÊ quem está de plantão para decidir para quem mandar o lead.
- Continuam valendo as regras atuais da roleta para os corretores de plantão: forma de distribuição (sequencial/aleatória), quantidade por vez (1 a 1, 2 a 2), rodadas, exigência de presença confirmada (quando ligada), notificações desligadas, produtos que o corretor vende e retirada manual do turno.
- Corretor que entra no plantão no meio da rodada entra como "ainda não recebeu"; quem sai do plantão deixa de receber e mantém os leads já recebidos (mesma regra já usada na Roleta do Plantão).
- FORA DO HORÁRIO DE PLANTÃO ou SEM ESCALA PARA A DATA (nenhum corretor escalado naquele momento): o lead fica "Aguardando distribuição" e o SDR/Gerente é avisado (painel), como já acontece na Roleta do Plantão; em Configurações, opção para escolher outro comportamento: "Distribuir para todos os participantes da roleta" ou "Distribuir pela roleta reserva [escolher]".
- Dias/turnos sem plantão (datas de exclusão "-x-x-x-x-x-x-x-") são tratados como fora do horário de plantão.
TELA DA ROLETA
- Mostrar na roleta ligada à escala: o selo "Ligada à escala: [locais]", a escala e o período de cobertura, o turno atual (ex.: "Botânico – Tarde 13h–18h"), os corretores de plantão agora (vindos da escala) e o próximo horário de troca com os corretores que vão entrar.
- No painel da roleta (fila e caixinhas), os corretores que não estão de plantão aparecem em "Fora – não está de plantão".
HISTÓRICO
- Registrar em cada lead distribuído: roleta, escala/local, turno e corretor de plantão que recebeu.
Testes (com roletas, escalas e leads de TESTE):
- Roleta do produto Botânico sem escala publicada → ao ligar, bloqueia com a mensagem e o botão "Ir para a escala"; escala só em rascunho → bloqueia com o aviso; publicar a escala cobrindo hoje → permite ligar e mostra o período.
- Escala terminando em 5 dias → aviso de término; simular o fim do período sem nova escala → aviso "Roleta sem escala para hoje" e leads em "Aguardando distribuição".
- Roleta ligada à escala do Botânico (manhã 08h–13h com A e B; tarde 13h–18h com C e D) → leads às 10h vão só para A e B; às 13h a distribuição passa automaticamente para C e D; a escala não é alterada.
- Troca de plantão aprovada entre B e E → a roleta passa a mandar para E no turno trocado.
- Opção "Somente os escalados que também estão marcados nesta roleta" → só recebe quem está nas duas listas.
- Lead às 20h (fora do plantão) → "Aguardando distribuição" e aviso ao SDR; testar as outras opções de comportamento fora do plantão.
- Data com exclusão de plantão → tratada como fora do plantão.
- Roleta com "Ligar à escala" desligado → funciona exatamente como hoje.
- Conferir que as regras de distribuição, rodadas, ordem, presença e notificações continuam funcionando exatamente como antes.
FINALIZAÇÃO
- Inclua a nova opção nos perfis de acesso (configurar "Ligar à escala" para quem cria/edita roletas; comportamento fora do plantão e prazo do aviso de término em Configurações para Gerente e Gerente Administrativo) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (roletas, escalas, leads e distribuições de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe, as roletas e escalas reais (com "Ligar à escala" desligado nas roletas que já existem) e os demais dados reais já cadastrados.
Nota: web e app Expo. Sem envios reais (push/e-mail/WhatsApp) a corretores reais durante testes — lembrar do incidente anterior em que avisos reais foram disparados.

---
# NOVA RODADA — Escolha do WhatsApp (WhatsApp / WhatsApp Business) com identificação automática no Android
Restrições: não mexer na roleta nem em outras rotinas. Mensagens automáticas do servidor não mudam. Seguir o controle de versão único (frontend/src/version.js) criado na rodada anterior. Não alterar eas.json sem necessidade e não expor google-services.json.
Pedido do usuário, verbatim:

No sistema Imobi360, faça o seguinte ajuste (alterar SOMENTE o que está descrito abaixo; não mexer em nenhuma outra rotina, principalmente na roleta):
1. ESCOLHA DO WHATSAPP QUE O USUÁRIO USA (WHATSAPP OU WHATSAPP BUSINESS) – COM IDENTIFICAÇÃO AUTOMÁTICA NO APP ANDROID
PREFERÊNCIA EM "MEU PERFIL"
- Em "Meu perfil", incluir a seção "WHATSAPP QUE USO", com:
  - NO CELULAR: "WhatsApp", "WhatsApp Business" ou "Perguntar sempre" (padrão: identificar automaticamente no app Android; nos demais, "Perguntar sempre");
  - NO COMPUTADOR: "WhatsApp Web (navegador)" ou "Aplicativo do WhatsApp instalado no computador" (padrão: WhatsApp Web).
- A preferência fica gravada no cadastro do usuário (no servidor) e vale em todos os aparelhos dele, separada para celular e computador.
- O Gerente/Administrador pode ver e ajustar a preferência no cadastro do usuário.
IDENTIFICAÇÃO AUTOMÁTICA NO APP ANDROID (.apk)
- No app Android, verificar quais aplicativos estão instalados no celular: WhatsApp (pacote com.whatsapp) e/ou WhatsApp Business (pacote com.whatsapp.w4b) – declarar no manifesto do Android as consultas de pacotes necessárias (queries) para isso funcionar nas versões novas do Android.
  - só um instalado → usar esse automaticamente e gravar como preferência (sem perguntar);
  - os dois instalados → perguntar UMA vez "Qual WhatsApp você usa para atender clientes?" (WhatsApp / WhatsApp Business) e gravar a escolha;
  - nenhum instalado → abrir o WhatsApp Web e avisar "WhatsApp não encontrado neste celular".
- Se a preferência gravada não estiver mais instalada (ex.: desinstalou o Business), identificar de novo e avisar.
- Ao abrir a conversa no Android, chamar diretamente o aplicativo escolhido (abertura direcionada ao pacote escolhido), já com o número do cliente e o texto pronto.
NAVEGADOR, PWA E IPHONE
- No navegador e no PWA (Android e iPhone) não é possível identificar os aplicativos instalados: usar a preferência de "Meu perfil".
  - Android (navegador/PWA): usar o link direcionado ao aplicativo escolhido (WhatsApp ou WhatsApp Business); se não abrir, cair no link padrão do WhatsApp (wa.me).
  - iPhone: usar o link padrão (o próprio iPhone decide qual WhatsApp abre); mostrar em "Meu perfil" a observação "No iPhone, o aparelho escolhe qual WhatsApp abrir".
- No computador: "WhatsApp Web" abre web.whatsapp.com com o número e o texto; "Aplicativo instalado" abre o aplicativo do WhatsApp do computador (se não abrir, cair no WhatsApp Web).
ONDE APLICAR
- Todos os botões/links do sistema que abrem o WhatsApp passam a usar essa escolha, entre eles: "Enviar pelo WhatsApp" do follow-up, envio de orçamento e cenários, link de autocadastro do cliente, mensagens ao lead no CRM, "Enviar parabéns pelo WhatsApp", convites, chaves e materiais (mensagens manuais), e qualquer outro botão de WhatsApp existente.
- Mensagens enviadas AUTOMATICAMENTE pelo sistema (pela integração de WhatsApp do servidor) não são afetadas.
- Manter o número do cliente no formato internacional (E.164) e o texto pronto já existente em cada botão.
Testes (com usuários de TESTE):
- App Android com só o WhatsApp Business instalado → abre o Business automaticamente e grava a preferência; com os dois instalados → pergunta uma vez, grava e passa a abrir o escolhido; sem nenhum → abre o WhatsApp Web com aviso.
- Desinstalar o app escolhido → identifica de novo e avisa.
- Navegador/PWA no Android com preferência "WhatsApp Business" → abre o Business; no iPhone → abre pelo link padrão e a observação aparece em "Meu perfil".
- Computador com "WhatsApp Web" → abre o web.whatsapp.com com número e texto; com "Aplicativo instalado" → abre o aplicativo (ou cai no Web).
- Conferir todos os botões de WhatsApp listados abrindo o WhatsApp escolhido com o número e o texto corretos.
- Conferir que as mensagens automáticas, a roleta e as demais rotinas continuam funcionando exatamente como antes.
FINALIZAÇÃO
- Inclua a nova preferência nos perfis de acesso (todos os perfis em "Meu perfil"; Gerente e Administrador também no cadastro do usuário) e nos planos do sistema.
- Gerar a nova versão do app Android (mesmo package e mesma assinatura, versionCode maior) e da web/PWA, com a mesma numeração de versão, seguindo o controle de versão já existente.
- Ao terminar, apague todos os dados criados para teste durante a implementação (usuários, preferências e registros de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe e os demais dados reais já cadastrados.
Nota do E1: testes que exigem aparelho físico (apps instalados/desinstalados) provavelmente não podem ser feitos no ambiente — reportar com clareza o que foi testado de verdade e o que só compilou. Se gerar o APK exigir algo do usuário (conta/credencial de build), avisar.

---
# NOVA RODADA — Escala: local pelo produto, diagnóstico só participantes, "Editar escala manualmente", prova da roleta ligada à escala, avisos de plantão
ATENÇÃO: não alterar as regras de geração da escala nem de distribuição da roleta (checkpoint f348cce). Somente corrigir a roleta ligada à escala se a prova do item 4 mostrar lead indo para corretor fora do plantão — e reportar a causa com provas. NENHUM push/aviso real a corretores reais durante testes (incidente anterior: 8 corretores reais receberam aviso de escala TEST). Itens 4 e 5 exigem PROVAS com dados (tabelas) no relatório final. Item 5: o relatório dos últimos 7 dias é de dados REAIS do preview (somente leitura); lembrar que produção é outro banco.
Pedido do usuário, verbatim:

No sistema Imobi360, faça os seguintes ajustes (alterar SOMENTE o que está descrito abaixo; não mexer em nenhuma outra rotina, principalmente nas regras de geração da escala e de distribuição da roleta):
1. MONTAGEM DE ESCALA – LOCAL JÁ SELECIONADO PELO PRODUTO
- Na tela de MONTAGEM DE ESCALA, ao montar a escala de um determinado PRODUTO, o LOCAL de plantão já deve vir SELECIONADO automaticamente, conforme o local definido na REGRA DO PLANTÃO RECORRENTE desse produto (cadastro de Locais de Plantão).
- Situações:
  - ao escolher o PRODUTO na montagem → o campo LOCAL é preenchido na hora com o local do plantão recorrente desse produto, junto com os parâmetros já cadastrados para ele (turnos/horários, dias de funcionamento, quantidade de corretores por turno, exceções e datas de exclusão);
  - ao abrir a montagem a partir do PRODUTO ou do LOCAL (ex.: botão "Montar escala" na tela do produto/local) → o PRODUTO e o LOCAL já vêm selecionados;
  - se o produto tiver MAIS DE UM local de plantão recorrente → mostrar só os locais desse produto, já com o principal (ou o primeiro) selecionado, permitindo trocar;
  - se o produto NÃO tiver local de plantão cadastrado → mostrar o aviso "Este produto não tem local de plantão cadastrado – cadastre em Locais de Plantão" com o botão de atalho.
- O usuário pode trocar o local manualmente, se precisar; nesse caso, recarregar os parâmetros do local escolhido.
- Valer para gerar nova escala, duplicar para outro período e montagem manual.
2. DIAGNÓSTICO DA MONTAGEM DA ESCALA – MOSTRAR SOMENTE OS CORRETORES QUE PARTICIPAM DO PLANTÃO
- Na tela de DIAGNÓSTICO da montagem da escala (rastreamento/relatório de conformidade), na parte dos CORRETORES, mostrar SOMENTE os corretores que PARTICIPAM do plantão daquela escala/local (participantes cadastrados no plantão/escala, com o checkbox de participação marcado).
- Corretores que não participam do plantão (de outros produtos/locais ou desmarcados) NÃO aparecem na lista do diagnóstico, nem nas contagens.
- Opção "Mostrar também os não participantes" (desmarcada por padrão), apenas para consulta, com esses corretores em cinza e o motivo ("não participa deste plantão").
- Somente exibição: não alterar a regra de quem é escalado nem a geração.
3. ESCALAS – BOTÃO "EDITAR ESCALA MANUALMENTE" (RETIRAR E SUBSTITUIR CORRETOR, COM CRÍTICA DE CONFLITO)
ONDE FICA
- No MENU DE ESCALAS, incluir o botão/opção "EDITAR ESCALA MANUALMENTE".
- Ao abrir, escolher a escala (lista das escalas salvas – rascunho e publicadas –, com filtro por produto/local e período) e MOSTRAR a escala na grade (dias em colunas, turnos em linhas, corretores em cada célula), pronta para alteração manual.
ALTERAÇÃO MANUAL – RETIRAR E SUBSTITUIR
- Em cada célula (dia × turno), em cada corretor, os botões:
  - "SUBSTITUIR": abre a lista de corretores para escolher quem entra no lugar; o corretor escolhido SUBSTITUI o atual naquele dia/turno;
  - "RETIRAR": remove o corretor da célula (a vaga fica aberta, mostrando "VAGA ABERTA" com o botão "+ Preencher").
- Também permitir arrastar um corretor do painel lateral para a célula (como na montagem manual).
- A lista para substituir mostra primeiro os corretores que PARTICIPAM do plantão daquela escala, separados em:
  - "DISPONÍVEIS" (sem nenhum impedimento);
  - "COM ALERTA" (quebra alguma regra de preferência – ex.: dias consecutivos, dupla repetida, preferência de turno – mostrando qual);
  - "IMPEDIDOS" (com o motivo – ver crítica abaixo).
CRÍTICA – CONFLITO COM OUTRO PLANTÃO NO MESMO PERÍODO
- Ao escolher o substituto (ou ao incluir um corretor), o sistema CRITICA se ele JÁ ESTÁ EM OUTRO PLANTÃO NO MESMO PERÍODO (mesmo dia e horário sobreposto, em qualquer outra escala/local publicada ou em rascunho), mostrando: "[Corretor] já está no plantão [local] em [data] das [hh:mm] às [hh:mm]".
  - Escala de MAIOR prioridade → bloquear;
  - Escala de MENOR ou MESMA prioridade → avisar e permitir somente com confirmação do Gerente/Administrador (com a opção de retirá-lo do outro plantão), registrando o motivo.
- Continuar criticando também as demais regras OBRIGATÓRIAS já existentes (indisponibilidade, data de exclusão do local, não vende o produto, inativo/cadastro incompleto, mesmo corretor nos dois plantões do dia quando o parâmetro estiver ligado), com a mensagem do motivo; e mostrar como ALERTA as regras de preferência.
SALVAR
- Escala em RASCUNHO → as alterações são salvas no rascunho.
- Escala PUBLICADA → as alterações ficam como "ALTERAÇÕES PENDENTES" até "SALVAR E ATUALIZAR A ESCALA PUBLICADA" (regra já existente), que roda a verificação; ao salvar, avisar (push + painel) somente os corretores AFETADOS (quem saiu e quem entrou), atualizar a Escala Geral e a Roleta do Plantão / roletas ligadas à escala.
- Dias/turnos que já passaram continuam bloqueados (somente o Administrador corrige, com motivo).
- Registrar no histórico da escala cada substituição/retirada: dia, turno, corretor que saiu, corretor que entrou, quem alterou, data/hora e motivo (opcional, obrigatório quando houver confirmação de conflito).
4. ROLETA LIGADA À ESCALA – CONFERIR QUE SÓ OS CORRETORES DE PLANTÃO NO LOCAL RECEBEM OS LEADS
VERIFICAÇÃO COM PROVAS (em roleta e escala de TESTE)
- Conferir e me mostrar, com dados, que uma roleta com "LIGAR À ESCALA" ligado manda leads SOMENTE para os corretores que estão DE PLANTÃO NO LOCAL ligado, NAQUELE DIA E HORÁRIO:
  a) criar uma escala de teste do local (ex.: Botânico) com turnos manhã e tarde e corretores diferentes em cada turno, e incluir na roleta de teste também corretores que NÃO estão de plantão nesse local (de outro local, de folga ou de outro turno);
  b) simular a entrada de leads em vários horários (manhã, tarde, troca de turno, fora do plantão, dia com exclusão de plantão) e mostrar uma tabela: horário do lead × corretores de plantão no local naquele momento (pela escala) × corretor que recebeu;
  c) confirmar que NENHUM lead foi para corretor fora do plantão do local (outro local, outro turno, folga, indisponível, retirado do turno, substituído na escala);
  d) confirmar que, após uma SUBSTITUIÇÃO manual na escala (item 3) e após uma TROCA DE PLANTÃO aprovada, a roleta passa a mandar para o novo corretor imediatamente;
  e) confirmar que corretor de plantão em OUTRO local, no mesmo horário, não recebe leads da roleta ligada a este local.
- Se algum lead for para corretor que não está de plantão no local, corrigir a causa (ex.: leitura da escala errada, cache de participantes, roleta usando a lista de participantes em vez da escala, fuso horário/horário de troca de turno, escala em rascunho sendo lida) e repetir a prova.
BOTÃO "QUEM RECEBE AGORA?"
- Na tela da roleta ligada à escala, incluir o botão "QUEM RECEBE AGORA?", que mostra, sem distribuir nenhum lead:
  - local(is) e turno atuais, com o horário da próxima troca;
  - corretores de plantão agora (vindos da escala publicada) que vão receber, na ordem da roleta;
  - corretores da roleta que NÃO vão receber agora e o motivo (não está de plantão neste local/turno, presença não confirmada, notificações desligadas, retirado do turno etc.);
  - simulação para outro dia/horário (escolher data e hora) para conferir quem receberia.
5. AVISO DE PLANTÃO AO CORRETOR – NA VÉSPERA ÀS 18H E 2 HORAS ANTES DO INÍCIO
VERIFICAÇÃO COM PROVAS
- Conferir e me mostrar se o corretor escalado está RECEBENDO a notificação do plantão:
  a) no DIA ANTERIOR ao plantão, às 18h;
  b) 2 HORAS ANTES do INÍCIO do turno do plantão.
- Mostrar: se a rotina existe, em que horário roda, para quais corretores enviou nos últimos 7 dias (data/hora, corretor, plantão, canal) e se houve falhas (sem token de push, notificações desligadas, erro de envio), comparando com a escala publicada desses dias (quem deveria ter recebido × quem recebeu).
COMPORTAMENTO CORRETO
- AVISO NA VÉSPERA: no dia anterior ao plantão, às 18h (horário de Brasília – parâmetro), enviar ao corretor (push + painel): "Lembrete: amanhã, [dia da semana] [dd/mm], você está de plantão no [local], das [hh:mm] às [hh:mm]." (com o(s) colega(s) do mesmo turno, se houver).
- AVISO 2 HORAS ANTES: 2 horas antes do horário de início do turno (parâmetro), enviar (push + painel): "Seu plantão no [local] começa às [hh:mm] (em 2 horas)."
- Os dois avisos valem para TODOS os turnos (manhã, tarde, fim de semana) e somente para escalas PUBLICADAS; não enviar para dias/turnos com exclusão de plantão.
- Se o plantão começar cedo (ex.: 08h) e o aviso de 2 horas antes cair fora da faixa de horário de notificações do corretor, ENVIAR mesmo assim (aviso de plantão tem prioridade sobre a faixa de horário).
- Se a escala for ALTERADA depois do aviso da véspera (substituição, troca de plantão, retirada), avisar imediatamente quem entrou e quem saiu, e ajustar os próximos avisos (quem saiu não recebe o aviso de 2 horas antes; quem entrou recebe).
- Não enviar avisos duplicados (controle por corretor/plantão/tipo de aviso).
- Em Configurações → Escalas, parametrizar: horário do aviso da véspera (padrão 18h) e antecedência do aviso antes do início (padrão 2 horas), e ligar/desligar cada aviso.
- Registrar cada envio (data/hora, corretor, plantão, tipo, status: enviado/entregue/falhou) num log consultável pelo Gerente/Administrador; quando o envio falhar (ex.: corretor sem push ativo), avisar o Gerente no painel: "[Corretor] não recebeu o aviso do plantão de [data] – verificar notificações".
- Se a rotina não existir ou estiver com falha, implementar/corrigir conforme acima.
Testes (com produtos, locais, escalas, roletas, leads e corretores de TESTE):
- Na montagem, escolher o produto Botânico → local do plantão recorrente do Botânico já selecionado, com os parâmetros carregados; abrir "Montar escala" a partir do produto → produto e local já selecionados.
- Produto com dois locais → lista só com os locais dele e o principal selecionado; trocar o local → parâmetros recarregados. Produto sem local cadastrado → aviso com atalho.
- Diagnóstico de uma escala do Botânico → lista de corretores só com os participantes do plantão; marcar "Mostrar também os não participantes" → aparecem em cinza com o motivo.
- Menu de Escalas → "Editar escala manualmente" → escolher a escala → grade aberta; substituir A por B num dia → B entra no lugar; retirar C → "Vaga aberta".
- Tentar colocar um corretor que já está no Garden (prioridade maior) no mesmo dia/horário → bloqueado com a mensagem; em escala de prioridade menor → aviso e confirmação do Gerente com motivo.
- Tentar colocar corretor indisponível naquele dia → impedido com o motivo.
- Escala publicada → alterações pendentes até "Salvar e atualizar"; só os corretores afetados são avisados; Escala Geral e roleta atualizadas; histórico registrado.
- Item 4: tabela de prova completa (horários × de plantão × quem recebeu), sem nenhum lead para corretor fora do plantão do local; "Quem recebe agora?" mostrando corretamente quem recebe, quem não recebe e o motivo, inclusive na simulação de outro dia/horário.
- Item 5: relatório dos últimos 7 dias (deveria receber × recebeu); escala de TESTE com plantão amanhã às 08h e às 13h → aviso da véspera às 18h de hoje para os dois turnos; aviso às 06h e às 11h (2 horas antes), inclusive fora da faixa de notificações; substituir um corretor depois do aviso da véspera → quem entrou recebe o aviso de 2 horas antes e quem saiu não; sem duplicidade; falha simulada → Gerente avisado; log consultável.
- Conferir que a geração da escala, as regras de distribuição da roleta e as demais rotinas continuam funcionando exatamente como antes.
FINALIZAÇÃO
- Inclua os ajustes nos perfis de acesso (perfis que montam escala: Gerente, Gerente Administrativo, Administrador e Supervisor – Supervisor prepara alterações, Gerente/Administrador confirmam conflitos e salvam escala publicada; botão "Quem recebe agora?" para SDR, Supervisor, Gerente, Gerente Administrativo, Diretor e Administrador; avisos de plantão para o Corretor; parâmetros e log dos avisos para Gerente, Gerente Administrativo e Administrador) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (produtos, locais, escalas, roletas, leads, distribuições, notificações e registros de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe, os locais, escalas e roletas reais e os demais dados reais já cadastrados.

---
# NOVA RODADA — Controle de versão e publicação (1.0.29 x 1.0.26)
Contexto: erro visto na PRODUÇÃO (https://luh-imoveis.emergent.host), sem acesso direto do builder; ler o que for público (ex.: /version.json da produção, APK do link). Etapa 1 = SOMENTE diagnóstico, sem alterar código, e reportar a causa; etapa 2 = correção somente após aprovação do usuário. Não mexer em roleta nem escala. Fonte única de versão criada antes: frontend/src/version.js.
Pedido do usuário, verbatim:

No sistema Imobi360, faça o seguinte ajuste no CONTROLE DE VERSÃO E PUBLICAÇÃO (alterar SOMENTE o que está descrito abaixo; não mexer em nenhuma outra rotina, principalmente na roleta e na escala):
PROBLEMA
- A versão 1.0.29 JÁ ESTÁ PUBLICADA, mas ao publicar aparece o erro "A versão do build web/PWA implantado é 1.0.26: não é possível publicar 1.0.29 para PWA/navegador antes do build". O registro de publicação diz 1.0.29 e o build web/PWA diz 1.0.26. Quero entender a causa e que isso NUNCA mais aconteça.
1. DIAGNÓSTICO PRIMEIRO (mostrar antes de corrigir)
- Mostrar, com dados:
  a) a versão gravada no código (frontend e backend), a versão retornada pelo build web/PWA que está no ar (endpoint/arquivo de versão), a versão do APK publicado (versionName/versionCode) e o histórico de publicações (versão, data, plataformas marcadas: Android, PWA instalado, Navegador);
  b) se a 1.0.29 foi publicada somente para Android e agora está tentando publicar a mesma versão para PWA/Navegador;
  c) se o deploy atual contém o código da 1.0.29 e apenas o número de versão do build web ficou em 1.0.26 (arquivo/constante de versão não atualizado no build, variável de ambiente fixa, endpoint lendo valor antigo);
  d) se o service worker/cache do PWA está servindo o build antigo;
  e) de onde a tela de publicação lê a "versão do build implantado" e por que leu 1.0.26.
- Informar qual é a causa real antes de alterar qualquer coisa.
2. SOLUÇÃO DEFINITIVA – A VERSÃO É DEFINIDA PELO BUILD IMPLANTADO
- O número da versão passa a ser gerado AUTOMATICAMENTE no BUILD/DEPLOY e gravado no próprio build e em um endpoint /version (fonte única da verdade). NÃO aumentar mais a versão no código a cada implementação feita pelo agente.
- A tela de PUBLICAR VERSÃO não permite digitar a versão: LÊ a versão do build implantado (/version) e mostra preenchida e bloqueada.
- Se a versão do build já tiver sido publicada em alguma plataforma, permitir publicar a MESMA versão nas plataformas que faltam (ex.: 1.0.29 publicada no Android → publicar agora para PWA/Navegador), sem erro; se já estiver publicada em todas, botão desabilitado com a mensagem "A versão [x.x.x] já foi publicada em todas as plataformas. Faça um novo Deploy para gerar uma nova versão."
- Se houver alterações no código ainda não implantadas, mostrar o aviso informativo: "Há alterações ainda não implantadas. Faça o Deploy no Emergent para publicá-las."
- APK Android: versionName igual à versão do build web e versionCode calculado automaticamente a partir dela (sempre maior que o anterior), mantendo o mesmo pacote e a mesma assinatura. Se houver diferença, mostrar exatamente qual lado está desatualizado (web ou APK), em vez de um erro genérico.
- Web, PWA e APK mostram a mesma versão em "Sobre o sistema" e no rodapé.
- Após o deploy, PWAs instalados e navegadores detectam a nova versão sozinhos (pelo /version) e mostram "Nova versão disponível – Atualizar", limpando o cache do service worker antigo.
3. CORRIGIR A SITUAÇÃO ATUAL
- Conforme a causa encontrada no diagnóstico, alinhar tudo na 1.0.29 (código, build web/PWA, /version, APK e registro de publicação), sem criar uma nova versão desnecessária, e deixar a 1.0.29 publicada em todas as plataformas.
Testes (com dados de TESTE):
- Após a correção: /version, rodapé do web, PWA e APK mostram 1.0.29; tela de publicação sem erro.
- Fazer deploy → versão nova preenchida e bloqueada → publicar sem erro.
- Publicar uma versão só no Android e depois publicar a mesma para PWA/Navegador → funciona sem erro.
- Publicar em todas as plataformas e tentar de novo → botão desabilitado com a mensagem.
- Alteração sem deploy → aviso de alterações não implantadas.
- APK com versionName igual ao web e versionCode maior → instala por cima do anterior.
- PWA aberto recebe "Nova versão disponível" após o deploy e carrega o build novo.
- Conferir que a roleta, a escala e as demais rotinas continuam funcionando exatamente como antes.
FINALIZAÇÃO
- Inclua os ajustes nos perfis de acesso (publicação de versão somente para Administrador; aviso de nova versão para todos os perfis) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (versões, publicações, notificações e registros de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe e todos os dados reais já cadastrados.

---
# NOVA RODADA — Tela "Versões do App": bug do botão "Nova versão" + simplificação
Contexto: na PRODUÇÃO, o botão "Nova versão" da tela "Versões do App" está DESABILITADO e NENHUMA mensagem explica o porquê (relato do usuário). Builder não acessa a produção; produção já tem o deploy da rodada anterior (versão automática pelo build / /api/version).
Pedido do usuário (verbatim): "tem como simplificar a tela de publicação e versão? o botão nova versão está desabilitado"
Decisão do usuário sobre a simplificação: "Um passo a passo guiado: conferir, publicar e avisar usuários".
Regras: botão desabilitado nunca sem motivo — sempre mostrar a mensagem do motivo. Manter as travas e regras da rodada anterior (versão travada vinda do build, publicar nas plataformas que faltam, só Administrador publica). Não mexer em roleta nem escala. Sem envios reais nos testes; apagar dados de teste.

---
# NOVA RODADA — Roleta "Ligar à escala": crítica diz que não existe escala publicada
Contexto do usuário: aconteceu na PRODUÇÃO (builder não acessa a produção), roleta do UNIQUE, escala publicada de 01/12 a 31/12. Data de hoje no momento do relato: ~26/11/2026 — a escala só cobre o FUTURO, e a regra atual exige cobrir hoje (causa provável; confirmar). Etapa 1 = diagnóstico com dados (reproduzir no preview com cópias de TESTE com os mesmos dados: produto Unique, escala 01/12–31/12 publicada) e reportar; etapa 2 = correção após aprovação do usuário. Não mexer na distribuição da roleta nem na geração da escala. Nenhum lead real distribuído, nenhum aviso real enviado.
Pedido do usuário, verbatim:

No sistema Imobi360, corrija o seguinte problema (alterar SOMENTE o que está descrito abaixo; não mexer em nenhuma outra rotina, principalmente nas regras de distribuição da roleta e nas regras de geração da escala):
PROBLEMA
- A escala está GERADA e PUBLICADA, mas ao ligar a escala na roleta (campo "LIGAR À ESCALA"), a crítica diz que NÃO EXISTE ESCALA PUBLICADA para o produto/data.
1. DIAGNÓSTICO PRIMEIRO (mostrar com dados antes de corrigir)
- Para a roleta e a escala reais em questão, mostrar:
  a) os dados que a crítica usa para procurar a escala: produto(s) da roleta (id e nome), local(is), data/período consultado, status procurado e a consulta/filtro exatos;
  b) os dados da escala publicada: id, produto(s) (id e nome), local, período (data inicial e final), status gravado, data/hora de publicação e se tem "alterações pendentes";
  c) a comparação lado a lado, campo por campo, mostrando onde não bate.
- Verificar e informar qual destas é a causa (ou outra):
  - a crítica procura pelo PRODUTO e a escala está gravada pelo LOCAL (ou o contrário), ou o produto da roleta tem id diferente do produto da escala (produto duplicado, renomeado ou recadastrado);
  - roleta com mais de um produto/local e a crítica exige escala para todos, ou só olha o primeiro;
  - a crítica procura escala que cubra a DATA DE HOJE e a escala começa em outra data (ou o contrário), ou exige que a escala cubra o período inteiro da roleta;
  - fuso horário: data comparada em UTC em vez do horário de Brasília (vira o dia);
  - status gravado com valor diferente do procurado (ex.: "publicada" × "published" × "PUBLICADA"), ou a escala publicada ficou com "alterações pendentes" e a crítica não a considera;
  - a crítica lê outra tabela/coleção (ex.: rascunhos, versão antiga após as últimas atualizações) ou dados em cache.
2. CORREÇÃO
- Corrigir a causa encontrada para que a crítica considere a escala PUBLICADA do mesmo produto/local que cobre a data consultada, usando horário de Brasília.
- Regra da crítica ao ligar: aceitar se existir escala publicada para o(s) produto(s)/local(is) da roleta que cubra HOJE ou uma data FUTURA; se cobrir apenas o futuro, ligar com o aviso "A escala começa em [dd/mm]; até lá a roleta não distribui pela escala". Bloquear somente quando não existir nenhuma escala publicada vigente ou futura.
- Quando bloquear, a mensagem deve dizer exatamente o que foi procurado: "Não encontrei escala publicada para [produto] / [local] em [data]. Escalas encontradas: [lista com produto, local, período e status]", para ficar fácil de ver a diferença.
- Ao ligar com sucesso, mostrar qual escala foi vinculada (produto, local, período).
- Conferir que, depois de ligada, a roleta distribui somente para os corretores de plantão no local, como já especificado (botão "Quem recebe agora?").
Testes (com produtos, locais, escalas e roletas de TESTE):
- Escala publicada cobrindo hoje → ligar à roleta → aceita e mostra a escala vinculada.
- Escala publicada só para a semana que vem → liga com o aviso da data de início.
- Escala apenas em rascunho → bloqueia com a mensagem detalhada.
- Escala publicada com alterações pendentes → aceita.
- Roleta com dois produtos/locais, cada um com sua escala → aceita.
- Ligar às 22h (horário de Brasília) → sem erro de virada de dia.
- Repetir com a roleta e a escala REAIS do caso relatado (sem distribuir leads reais) → aceita.
- Conferir que a distribuição da roleta e a geração da escala continuam funcionando exatamente como antes.
FINALIZAÇÃO
- Inclua os ajustes nos perfis de acesso e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (produtos, locais, escalas, roletas, leads e registros de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe, as escalas e roletas reais e todos os dados reais já cadastrados.

---
# NOVA RODADA — Agendamento: atualizar o status do agendamento anterior antes de agendar de novo
Restrições: não mexer na roleta nem na escala; não alterar nenhuma outra regra do agendamento. Lembrar a integração existente follow-up × agenda (remarcar/concluir/não compareceu já alimentam o follow-up) — manter como está. Web e app Expo. Sem envios reais nos testes.
Pedido do usuário, verbatim:

No sistema Imobi360, faça o seguinte ajuste (alterar SOMENTE o que está descrito abaixo; não mexer em nenhuma outra rotina, principalmente na roleta e na escala):
AGENDAMENTO – ATUALIZAR O STATUS DO AGENDAMENTO ANTERIOR ANTES DE AGENDAR DE NOVO
- Ao fazer um NOVO AGENDAMENTO para um cliente/lead, o sistema verifica se esse cliente já tem algum agendamento com data/hora NO PASSADO e que continua com o status "AGENDADO".
- Se tiver, ANTES de permitir o novo agendamento, abrir a janela: "Este cliente tem um agendamento em [dd/mm/aaaa] às [hh:mm] ([local/produto], com [corretor]) que ainda está como AGENDADO. Informe o que realmente aconteceu antes de fazer um novo agendamento."
- Na janela, escolher o STATUS REAL (usar os status já existentes no sistema, por exemplo: Realizado/Compareceu, Não compareceu, Cancelado pelo cliente, Remarcado), com campo de observação opcional.
  - Se escolher "Remarcado", o agendamento antigo fica ligado ao novo agendamento (histórico "remarcado para [nova data]").
  - Se houver MAIS DE UM agendamento vencido como "Agendado", listar todos na mesma janela para atualizar de uma vez.
- Somente depois de salvar o status real, abrir/continuar o novo agendamento. Sem atualizar o status, não deixa agendar (botão "Cancelar" volta sem agendar).
- Vale para qualquer tela onde se faz agendamento (CRM/kanban, ficha do lead, agenda, app/PWA) e para todos os perfis que agendam.
- A atualização do status alimenta normalmente os relatórios/métricas de visitas (comparecimento, não comparecimento etc.) e fica no histórico do lead (quem alterou, data/hora).
- Não alterar nenhuma outra regra do agendamento.
Testes (com leads e agendamentos de TESTE):
- Lead com agendamento de ontem ainda "Agendado" → tentar novo agendamento → janela obrigatória; marcar "Não compareceu" → novo agendamento liberado e histórico registrado.
- Marcar "Remarcado" → agendamento antigo ligado ao novo.
- Lead com dois agendamentos vencidos como "Agendado" → os dois listados na mesma janela.
- Lead com agendamento futuro "Agendado" ou com o passado já atualizado → agenda direto, sem janela.
- Testar no CRM/kanban, na ficha do lead, na agenda e no app.
- Conferir que a roleta, a escala e as demais rotinas continuam funcionando exatamente como antes.
FINALIZAÇÃO
- Inclua os ajustes nos perfis de acesso (atualização do status do agendamento anterior para todos os perfis que fazem agendamento) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (leads, agendamentos e registros de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe, os agendamentos reais e todos os dados reais já cadastrados.

---
# NOVA RODADA — Busca no sistema, busca em Permissões, reordenar colunas do kanban, apagar coluna
Restrições: não mexer na roleta, na escala, no funil/follow-up nem em outras rotinas. Web, PWA e app Expo. Sem envios reais nos testes. As colunas reais do kanban NÃO podem ser apagadas nos testes.
Pedido do usuário, verbatim:

No sistema Imobi360, faça os seguintes ajustes (alterar SOMENTE o que está descrito abaixo; não mexer em nenhuma outra rotina, principalmente na roleta e na escala):
1. BUSCA DAS OPÇÕES DO SISTEMA E BUSCA NA TELA DE PERMISSÕES
BUSCA DAS OPÇÕES DO SISTEMA
- Incluir um campo "BUSCAR NO SISTEMA" (ícone de lupa) no topo do menu/cabeçalho, em todas as telas (web, PWA e app), com atalho Ctrl+K no computador.
- Ao digitar (a partir de 2 letras), listar na hora as opções do sistema (menus, submenus, telas, relatórios, configurações e ações principais, ex.: "Nova proposta", "Importar planilha", "Editar escala manualmente") cujo nome ou palavras-chave contenham o texto digitado, mostrando o caminho (ex.: "Escalas › Editar escala manualmente").
- A busca ignora acentos e maiúsculas/minúsculas e aceita parte da palavra (ex.: "escal", "permiss", "orcam").
- Clicar (ou Enter) leva direto à tela/ação.
- Mostrar SOMENTE as opções que o perfil do usuário tem permissão para acessar.
- Mostrar as últimas opções acessadas quando o campo estiver vazio.
BUSCA NA TELA DE PERMISSÕES
- Na tela de PERMISSÕES / PERFIS DE ACESSO, incluir um campo de busca que filtra as funções/permissões pelo nome (mesma regra: sem acento, parte da palavra), mostrando o grupo/menu ao qual cada uma pertence.
- O filtro mantém marcadas/desmarcadas as permissões como estão; permitir marcar/desmarcar direto no resultado da busca e salvar normalmente.
- Opção "Mostrar somente as permitidas" / "somente as não permitidas" para o perfil selecionado.
2. KANBAN – CORRETOR PODE MOVIMENTAR (REORDENAR) AS COLUNAS DO SEU KANBAN
- No kanban do CRM (Meu CRM), permitir que o CORRETOR mude a ORDEM das colunas arrastando o cabeçalho da coluna para a posição desejada (no celular: segurar e arrastar, ou opção "Mover para a esquerda/direita" no menu da coluna).
- A ordem é PESSOAL: vale somente para o kanban do próprio corretor, fica salva no usuário (web, PWA e app) e não altera o kanban dos outros nem as colunas cadastradas.
- Botão "Restaurar ordem padrão".
- Mover colunas não altera os leads, o status nem as regras do funil/follow-up.
- Os demais perfis também podem reordenar o próprio kanban da mesma forma.
3. KANBAN – APAGAR COLUNA (GERENTE ADMINISTRATIVO)
- Incluir no menu da coluna do kanban (e na tela de configuração das colunas/fileiras do kanban) a opção "APAGAR COLUNA", disponível para o GERENTE ADMINISTRATIVO (e perfis acima: Diretor e Administrador).
- Antes de apagar:
  - se a coluna tiver leads (de qualquer corretor), mostrar a quantidade e exigir escolher a coluna de DESTINO para onde todos esses leads serão movidos; só apaga depois de mover;
  - pedir confirmação: "Apagar a coluna [nome]? [N] leads serão movidos para [coluna destino]. Essa coluna deixa de aparecer para todos os usuários.";
  - colunas do sistema que são usadas por regras (ex.: coluna inicial onde entram os leads da roleta/importação, Vendido/Convertido, Perdido/Descartado, coluna "Todos") NÃO podem ser apagadas – mostrar o motivo.
- Ao apagar: a coluna sai do kanban de todos os usuários (incluindo a ordem personalizada do item 2), os leads ficam na coluna destino com registro no histórico de cada lead ("movido de [coluna] para [coluna] por exclusão da coluna"), e a exclusão fica registrada no log (quem apagou, data/hora, quantidade de leads movidos).
- Relatórios e históricos antigos continuam mostrando o nome da coluna apagada.
Testes (com usuários, leads e colunas de TESTE):
- Busca: digitar "escala", "permissao" (sem acento), "orc" → opções certas com o caminho; abrir pela busca; corretor não vê opções de gerente; Ctrl+K abre a busca; funciona no app.
- Permissões: buscar "roleta" → só as permissões relacionadas; marcar/desmarcar no resultado e salvar → gravado corretamente; filtros de permitidas/não permitidas.
- Kanban: corretor arrasta colunas → ordem salva, mantém ao sair e entrar e no app; outro corretor não é afetado; "Restaurar ordem padrão" funciona; leads inalterados.
- Apagar coluna: Gerente Administrativo apaga coluna com leads → exige destino, move os leads com histórico e remove a coluna para todos; coluna protegida → não permite e mostra o motivo; corretor, supervisor e gerente não veem a opção.
- Conferir que a roleta, a escala, o funil/follow-up e as demais rotinas continuam funcionando exatamente como antes.
FINALIZAÇÃO
- Inclua as novas funções nos perfis de acesso (busca do sistema para todos os perfis, respeitando as permissões; busca na tela de permissões para quem acessa essa tela; reordenar o próprio kanban para todos os perfis; apagar coluna para Gerente Administrativo, Diretor e Administrador) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (usuários, leads, colunas e registros de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe, as colunas reais do kanban e todos os dados reais já cadastrados.

---
# NOVA RODADA — Kanban: busca de cliente por nome/telefone + zoom da área do kanban
Restrições: não mexer na roleta, na escala nem em outras rotinas. Web, PWA e app Expo. Manter a ordem pessoal das colunas (rodada anterior) e a normalização de telefone existente (DDD+número + E.164). Sem envios reais nos testes.
Pedido do usuário, verbatim:

No sistema Imobi360, faça os seguintes ajustes (alterar SOMENTE o que está descrito abaixo; não mexer em nenhuma outra rotina, principalmente na roleta e na escala):
1. KANBAN – CAMPO DE BUSCA DE CLIENTE POR NOME OU TELEFONE
- No topo do kanban do CRM (Meu CRM e demais visões do kanban), incluir o campo "BUSCAR CLIENTE (nome ou telefone)", com ícone de lupa e botão "X" para limpar.
- Ao digitar (a partir de 2 caracteres), o kanban FILTRA na hora os cards de TODAS as colunas, mostrando somente os clientes encontrados, com a quantidade encontrada em cada coluna e o total ("[N] clientes encontrados").
- BUSCA POR NOME: ignora acentos e maiúsculas/minúsculas, aceita parte do nome e palavras fora de ordem (ex.: "jose silva", "silv", "José da Silva"); procura também no nome de guerra/apelido do cliente, se existir.
- BUSCA POR TELEFONE: considera somente os números digitados (ignora espaços, parênteses, traços e +55) e encontra o cliente com ou sem código do país, com ou sem DDD e com ou sem o 9 inicial (ex.: "62999998888", "(62) 99999-8888", "99998888", "8888" → final do número); procura em todos os telefones cadastrados do cliente.
- Destacar no card o trecho encontrado (nome ou telefone).
- Clicar no card abre o cliente normalmente; arrastar o card entre colunas continua funcionando com o filtro ativo.
- Se não encontrar nada: "Nenhum cliente encontrado para '[texto]'".
- A busca respeita as permissões já existentes: o corretor encontra somente os SEUS clientes; Supervisor/Gerente/Gerente Administrativo/Diretor/Administrador encontram os clientes que já podem ver (equipe, coluna "Todos", filtros atuais de corretor/produto).
- A busca é feita no servidor (encontra clientes mesmo que não estejam carregados na tela, em colunas com muitos cards) e é rápida (resposta em até 1 segundo).
- Funciona no web, PWA e app (no celular, campo fixo no topo do kanban).
- Ao limpar o campo, o kanban volta a mostrar todos os cards como antes, mantendo a ordem das colunas e os filtros que já estavam aplicados.
2. KANBAN – ZOOM (– / + / RESTAURAR) SOMENTE NA ÁREA DO KANBAN
- No topo do kanban, ao lado da busca, incluir os botões de zoom: "–" (diminuir), "+" (aumentar), "RESTAURAR" (volta ao tamanho padrão) e a indicação do zoom atual (ex.: "80%").
- O zoom altera SOMENTE a área do kanban (colunas e cards); menu, cabeçalho, campo de busca e demais partes da tela continuam do tamanho normal.
- Objetivo: diminuir o zoom para ver mais colunas e mais cards ao mesmo tempo na tela.
- O tamanho PADRÃO (100%) é o MÁXIMO: se estiver no padrão, o "+" não aumenta (botão desabilitado). O "+" só funciona depois de ter diminuído, até voltar a 100%.
- Passos de 10% em 10%, mínimo de 50%.
- Com o zoom reduzido, continuam funcionando normalmente: arrastar cards e colunas, abrir o card, rolagem horizontal (inclusive a barra de rolagem superior) e vertical, e a busca.
- O zoom escolhido fica salvo para o usuário (ao sair e voltar, o kanban abre no último zoom usado), em cada dispositivo (computador e celular podem ter zooms diferentes).
- No app/PWA, além dos botões, aceitar o gesto de pinça (aumentar/diminuir) somente dentro do kanban, respeitando o mesmo limite máximo de 100%.
Testes (com clientes e leads de TESTE):
- Item 1: buscar por parte do nome, sem acento e em minúsculas → encontra; o mesmo telefone em formatos diferentes (com +55, com DDD, sem o 9, só os 4 últimos dígitos) → encontra o mesmo cliente; cliente com dois telefones → encontra pelos dois; corretor não encontra cliente de outro corretor; Gerente encontra os da equipe; coluna com muitos cards → encontra cliente que não estava carregado; arrastar card filtrado → funciona; limpar a busca → kanban volta ao normal; testar no web, PWA e app.
- Item 2: no padrão (100%) o "+" fica desabilitado; diminuir até 50% → mais colunas/cards visíveis e menu/cabeçalho inalterados; "+" volta até 100% e para; "Restaurar" volta a 100%; arrastar cards, abrir card, rolagens e busca funcionando com zoom reduzido; zoom salvo ao sair e voltar; pinça no app limitada a 100%.
- Conferir que a roleta, a escala e as demais rotinas continuam funcionando exatamente como antes.
FINALIZAÇÃO
- Inclua as novas funções nos perfis de acesso (busca e zoom no kanban para todos os perfis que acessam o kanban, respeitando a visibilidade de cada um) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (clientes, leads e registros de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe e todos os dados reais já cadastrados.

---
# NOVA RODADA — Kanban: botão Normal/Reduzido nos cards + filtro por produto na linha do termômetro
Restrições: não mexer na roleta, na escala nem em outras rotinas. Web, PWA e app Expo. Manter busca, zoom e ordem pessoal das colunas das rodadas anteriores funcionando. Os produtos reais não podem ser desativados nos testes. Sem envios reais.
Pedido do usuário, verbatim:

No sistema Imobi360, faça os seguintes ajustes (alterar SOMENTE o que está descrito abaixo; não mexer em nenhuma outra rotina, principalmente na roleta e na escala):
1. KANBAN – BOTÃO NORMAL / REDUZIDO NOS CARDS
- No topo do kanban, junto da busca e do zoom, incluir um BOTÃO DUPLO (seletor de duas opções lado a lado): "▦ NORMAL | ☰ REDUZIDO", com a opção ativa destacada (cor de fundo); um clique alterna a visualização de TODOS os cards do kanban. No celular, mostrar somente os ícones ▦ e ☰ (com o nome ao tocar e segurar), mantendo a mesma altura dos botões de zoom.
- REDUZIDO (card enxuto), mostrar SOMENTE:
  - NOME do cliente;
  - TELEFONE (com o ícone de WhatsApp/ligação funcionando normalmente);
  - TEMPERATURA (termômetro: quente/morno/frio, com a cor);
  - PRODUTO;
  - STATUS, se tiver (ex.: Agendado, Proposta emitida, Orçamento feito, Follow-up vencido) – se não tiver status, não mostrar a linha.
  - NÃO mostrar o link "ORÇAR" (nem "Ver orçamento") no card reduzido.
  - Card reduzido em formato compacto (menos altura), para caber mais cards na coluna.
- NORMAL: card exatamente como é hoje, com todas as informações (inclusive o link "Orçar"/"Ver orçamento").
- SETINHA NO CARD REDUZIDO: em cada card reduzido, mostrar uma SETINHA PARA BAIXO (▼); ao clicar, AQUELE card se expande e fica no modo normal, e a setinha passa a apontar PARA CIMA (▲) para reduzir de novo. Os demais cards não mudam.
- A escolha (normal/reduzido) fica salva para o usuário, em cada dispositivo (ao sair e voltar, o kanban abre como estava).
- Com os cards reduzidos, continuam funcionando normalmente: arrastar cards e colunas, abrir o cliente ao clicar, busca (com destaque do nome/telefone encontrado), zoom, rolagens e contadores das colunas.
- Funciona no web, PWA e app.
2. KANBAN – FILTRO POR PRODUTO NA LINHA DO TERMÔMETRO
- Na MESMA LINHA do filtro do termômetro (quente/morno/frio), incluir os botões de filtro por PRODUTO: "TODOS", "BOTÂNICO", "GARDEN", "UNIQUE" e os DEMAIS produtos ativos cadastrados (lista montada automaticamente a partir do cadastro de produtos; produto novo aparece sozinho, produto desativado/excluído some).
- Regras:
  - "TODOS" → todos os produtos ficam SELECIONADOS (destacados) e o kanban mostra os leads de todos os produtos;
  - clicar em um PRODUTO (estando em "Todos") → seleciona SOMENTE esse produto e o kanban FILTRA, mostrando só os leads dele;
  - clicar em outros produtos → somam ao filtro (ex.: Botânico + Unique); clicar de novo em um produto selecionado → retira do filtro;
  - se todos os produtos ficarem selecionados → "Todos" fica marcado; se nenhum ficar selecionado → volta para "Todos".
- Cada botão mostra a quantidade de leads do produto (ex.: "Botânico (32)"), respeitando os demais filtros aplicados.
- O filtro por produto COMBINA com o filtro do termômetro, com a busca por nome/telefone e com os demais filtros já existentes (ex.: Botânico + Quente → só os leads quentes do Botânico); os contadores das colunas acompanham o filtro.
- Cada usuário vê somente os produtos dos leads que já pode ver (corretor: os produtos dos seus leads/que vende; cadeia superior: os da equipe/visão atual).
- O filtro escolhido fica salvo para o usuário, em cada dispositivo.
- No celular, a linha de botões rola na horizontal, sem quebrar o layout.
- Somente filtro de visualização: não altera leads, produtos, colunas nem regras.
Testes (com produtos, clientes e leads de TESTE):
- Item 1: clicar em "Reduzido" no botão duplo → opção destacada; todos os cards mostram só nome, telefone, temperatura, produto e status (quando houver), sem o link "Orçar"; cards mais baixos e mais cards por coluna; lead sem status → sem a linha de status; setinha ▼ expande só aquele card (com "Orçar" de volta) e vira ▲; ▲ reduz de novo; "Normal" → todos voltam como antes; no celular só os ícones ▦ e ☰; escolha salva ao sair e voltar; arrastar, abrir cliente, WhatsApp, busca e zoom funcionando.
- Item 2: "Todos" → todos os produtos destacados e todos os leads visíveis; clicar em "Botânico" → só Botânico selecionado e só os leads dele; somar "Unique" → Botânico + Unique; desmarcar todos → volta a "Todos"; selecionar todos um a um → "Todos" marcado; cadastrar produto de teste → aparece na linha; desativar → some; combinar com termômetro e busca → resultado correto e contadores certos; corretor só vê os produtos dele; filtro salvo ao sair e voltar; celular com rolagem horizontal.
- Conferir que a roleta, a escala e as demais rotinas continuam funcionando exatamente como antes.
FINALIZAÇÃO
- Inclua as novas funções nos perfis de acesso (modo normal/reduzido e filtro por produto para todos os perfis que acessam o kanban, respeitando a visibilidade de cada um) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (produtos, clientes, leads e registros de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe, os produtos reais e todos os dados reais já cadastrados.

---
# NOVA RODADA — Menu com ordem pessoal + Kanban "Fixar kanban" e "Resumo"
Restrições: não mexer na roleta, na escala nem em outras rotinas. Web, PWA e app Expo. Manter a busca do sistema (Ctrl+K), as permissões, o menu recolhível e as funções do kanban das rodadas anteriores (busca, zoom, normal/reduzido, filtro por produto, ordem pessoal das colunas) funcionando. Sem envios reais.
Pedido do usuário, verbatim:

No sistema Imobi360, faça os seguintes ajustes (alterar SOMENTE o que está descrito abaixo; não mexer em nenhuma outra rotina, principalmente na roleta e na escala):
1. MENU – CADA USUÁRIO PODE ALTERAR A ORDEM DO SEU MENU
- Permitir que o usuário mude a ORDEM dos itens do SEU menu: ao CLICAR E SEGURAR qualquer item (no celular: tocar e segurar), o item "solta" e pode ser ARRASTADO para a posição que a pessoa achar melhor, em qualquer ordem.
- Vale para os itens principais do menu e para os itens dentro de cada grupo/submenu (o item continua dentro do seu grupo; os grupos também podem ser reordenados entre si).
- Durante o arraste, mostrar a posição onde o item vai ficar; ao soltar, a nova ordem é salva na hora.
- A ordem é PESSOAL: vale somente para o próprio usuário, fica salva no usuário (web, PWA e app) e não altera o menu dos outros.
- Botão "RESTAURAR ORDEM PADRÃO DO MENU" (no próprio menu ou em Minhas configurações).
- Um clique rápido no item continua abrindo a tela normalmente (só o clicar e segurar ativa o arraste).
- Itens novos criados no sistema aparecem na posição padrão, sem bagunçar a ordem já escolhida; itens sem permissão continuam não aparecendo.
- A busca de opções do sistema e as permissões continuam funcionando normalmente.
2. KANBAN – BOTÃO "FIXAR KANBAN" E BOTÃO "RESUMO"
- Na tela MEU CRM, incluir o botão "FIXAR KANBAN" (ícone de alfinete 📌).
- Ao FIXAR: o kanban sobe e fica FIXO no topo da tela, ocupando a área de cima; a parte superior da tela (resumo/indicadores e demais blocos acima do kanban) fica OCULTA, para sobrar mais espaço para as colunas e cards. A barra do kanban (busca, filtros de termômetro e produto, zoom e normal/reduzido) continua visível.
- Com o kanban fixado, mostrar o botão "RESUMO": ao clicar, a parte de cima aparece TEMPORARIAMENTE (abre por cima ou empurrando o kanban); clicar de novo em "Resumo", clicar fora ou rolar o kanban → a parte de cima se esconde novamente e o kanban continua fixado.
- TÍTULO DA TELA: quando o kanban estiver fixado, mostrar o título "MEU CRM" AO LADO DA DATA (no cabeçalho), para o usuário não perder a informação de em qual tela está.
- Clicar de novo no alfinete ("DESAFIXAR") → a tela volta ao normal, com a parte de cima visível e o título no lugar de sempre.
- A escolha (fixado ou não) fica salva para o usuário, em cada dispositivo.
- Com o kanban fixado, continuam funcionando normalmente: arrastar cards e colunas, abrir o cliente, busca, filtros, zoom, normal/reduzido e rolagens (inclusive a barra de rolagem superior).
- Funciona no web, PWA e app.
Testes (com usuários, clientes e leads de TESTE):
- Item 1: clicar e segurar um item do menu e arrastar para outra posição → nova ordem salva; reordenar itens dentro de um grupo e os grupos entre si; clique rápido continua abrindo a tela; outro usuário não é afetado; sair e entrar (e no app) → ordem mantida; "Restaurar ordem padrão" funciona; testar no celular com tocar e segurar.
- Item 2: clicar em "Fixar kanban" → kanban no topo, parte de cima oculta, barra do kanban visível e "Meu CRM" ao lado da data; clicar em "Resumo" → parte de cima aparece temporariamente e some ao clicar de novo/clicar fora/rolar; "Desafixar" → tela normal; escolha salva ao sair e voltar; cards, busca, filtros, zoom e rolagens funcionando com o kanban fixado; testar no celular.
- Conferir que a roleta, a escala e as demais rotinas continuam funcionando exatamente como antes.
FINALIZAÇÃO
- Inclua as novas funções nos perfis de acesso (ordem personalizada do menu para todos os perfis; fixar kanban e resumo para todos os perfis que acessam o kanban) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (usuários, clientes, leads e registros de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe e todos os dados reais já cadastrados.

---
# PRÓXIMA RODADA (enviar depois que a rodada do Menu/Fixar kanban terminar) — Tela de Autocadastro: botão "Enviar link do autocadastro"
Contexto: hoje o link de autocadastro é gerado por cliente pelo botão "Enviar link de cadastro pelo WhatsApp" (lead no CRM, Clientes > Novo/editar, proprietário do imóvel; no app: lead e cliente). A tela "Autocadastros" (web; no app: Mais → Autocadastros) só recebe/valida os cadastros. Restrições: não mexer na roleta, na escala, no formulário de autocadastro nem nas regras de aprovação. Sem envios reais nos testes. Usar a preferência "WhatsApp que uso" existente.
Pedido do usuário, verbatim:

No sistema Imobi360, faça o seguinte ajuste (alterar SOMENTE o que está descrito abaixo; não mexer em nenhuma outra rotina, principalmente na roleta e na escala):
TELA DE AUTOCADASTRO – LINK PARA ENVIAR O FORMULÁRIO
- Na tela de AUTOCADASTRO, incluir o botão "ENVIAR LINK DO AUTOCADASTRO", funcionando DA MESMA FORMA que o envio de link que JÁ EXISTE em outras telas do sistema (usar o mesmo componente/padrão: mesmo visual, mesmas opções de envio e mesmo comportamento).
- Antes de implementar, identificar quais telas já têm esse envio de link e reaproveitar o mesmo padrão; informar qual foi usado como base.
- Opções de envio (as mesmas que já existem nas outras telas), por exemplo:
  - COPIAR LINK (com o aviso "Link copiado");
  - enviar por WHATSAPP (abrindo o WhatsApp/WhatsApp Business definido para o usuário, com mensagem pronta: "Olá! Segue o link para você fazer o seu cadastro: [link]"), permitindo informar o telefone (com o mesmo tratamento de telefone do sistema: país, DDD e 9 inicial);
  - E-MAIL e QR CODE, se já existirem nas outras telas.
- O link abre o FORMULÁRIO DE AUTOCADASTRO já existente (página pública, sem login, funcionando no celular), e o que a pessoa preencher entra no sistema exatamente como o autocadastro já funciona hoje (mesmos campos, validações e fluxo de aprovação).
- Mesmas regras de segurança/validade do link usadas nas outras telas (token, validade, uso único ou não, conforme o padrão já existente).
- Registrar o envio (quem enviou, para quem/telefone, data/hora, canal) e mostrar na tela de autocadastro o status do link: enviado, aberto, preenchido.
- Não alterar o formulário de autocadastro nem as regras de aprovação.
Testes (com dados de TESTE):
- Na tela de autocadastro → "Enviar link do autocadastro" → mesmas opções e visual das outras telas que enviam link.
- Copiar link → abrir em aba anônima e no celular → formulário abre sem login.
- Enviar por WhatsApp → mensagem pronta com o link e telefone corrigido.
- Preencher o formulário pelo link → cadastro entra no sistema como no autocadastro atual; status muda para "preenchido".
- Link vencido/já usado (se o padrão tiver essas regras) → mensagem correta.
- Conferir que a roleta, a escala e as demais rotinas continuam funcionando exatamente como antes.
FINALIZAÇÃO
- Inclua a nova função nos perfis de acesso (envio do link do autocadastro para os mesmos perfis que já acessam a tela de autocadastro) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (links, cadastros, envios e registros de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe e todos os dados reais já cadastrados.

---
# PLANO EM ETAPAS (10 etapas) — executar UMA ETAPA POR VEZ, parar com relatório e aguardar "CONTINUAR" do usuário
Notas do E1:
- A Etapa 3 (botão "Enviar link do autocadastro") JÁ FOI FEITA na rodada anterior (base: botão do lead/Clientes; copiar + WhatsApp; e-mail/QR não existiam nas outras telas). Na Etapa 3, apenas reconferir contra o texto abaixo e completar o que faltar (ex.: mensagem pronta do texto do usuário), sem refazer.
- Etapa 1 (b) "rodar antes de cada deploy": o deploy é feito pelo usuário na plataforma Emergent; se não for possível interceptá-lo, dizer isso no relatório e propor a alternativa (ex.: bloquear a PUBLICAÇÃO DE VERSÃO na tela "Versões do App" quando os testes falharem).
- Todos os testes antigos de roleta/escala que falhavam por fixtures antigas (test_escala_gen, test_iter76 etc.) devem ser substituídos/organizados no conjunto fixo novo.
Pedido do usuário, verbatim:

REGRAS DE EXECUÇÃO POR ETAPAS (OBRIGATÓRIO)
- PERFIS CORRELATOS: DIRETOR e GERENTE ADMINISTRATIVO são perfis CORRELATOS (mesmo nível): têm as mesmas permissões, recebem as mesmas notificações e veem as mesmas telas e painéis. Em todo este prompt, onde estiver citado um deles, vale também para o outro.
- Executar UMA ETAPA POR VEZ, na ordem abaixo. Não misturar etapas.
- Ao terminar cada etapa: 1) rodar os testes da própria etapa; 2) rodar os TESTES AUTOMÁTICOS DE REGRESSÃO da Etapa 1 (roleta e escala) – a partir da Etapa 2; 3) incluir as funções novas da etapa nos perfis de acesso e nos planos do sistema; 4) apagar SOMENTE os dados marcados como TESTE criados na etapa (regra da Etapa 2), mostrando antes a lista do que será apagado; 5) PARAR e me apresentar um RELATÓRIO DA ETAPA: o que foi feito, resultado dos testes (com provas), problemas encontrados e como foram resolvidos, e o que ficou pendente; 6) AGUARDAR eu responder "CONTINUAR" para iniciar a próxima etapa.
- Se algum teste falhar, corrigir dentro da mesma etapa antes de apresentar o relatório. Nunca avançar com teste falhando.
- Se alguma coisa pedida não for possível no Emergent, informar no relatório da etapa e propor a alternativa, sem improvisar.

ETAPA 1 – TESTES AUTOMÁTICOS DE REGRESSÃO (ROLETA E ESCALA)
- Criar um conjunto FIXO de TESTES AUTOMÁTICOS da ROLETA e da ESCALA, que rodam com dados próprios de teste (isolados, marcados como TESTE), sem usar nem alterar dados reais e sem enviar notificações a usuários reais.
- ROLETA – cobrir no mínimo: distribuição sequencial e aleatória por rodadas; corretores desmarcados não recebem (sem crítica a eles); presença obrigatória; roleta "Ligar à escala" (só recebe quem está de plantão no local, no dia e no turno; troca de turno; dia com exclusão; corretor de outro local não recebe; substituição manual e troca de plantão refletem na hora); crítica de escala publicada ao ligar; "Quem recebe agora?" coerente com a distribuição.
- ESCALA – cobrir no mínimo: regras obrigatórias (indisponibilidades, prioridade entre escalas, dias de funcionamento e datas de exclusão, produtos que vende, mesmo corretor nos dois plantões do dia quando o parâmetro estiver ligado); local com 2 VAGAS POR TURNO preenche as 2 vagas (caso Botânico), inclusive ao REGERAR; regras de preferência (duplas e dias consecutivos, inversão manhã/tarde, percentual de turno arredondado para baixo, variação de duplas, equilíbrio) com quebra justificada no relatório de conformidade; vagas abertas para preenchimento manual; edição manual com crítica de conflito; avisos de plantão (véspera às 18h e 2 horas antes).
- Os testes rodam: (a) por botão "RODAR TESTES DE REGRESSÃO" (somente Administrador), mostrando o resultado de cada teste (passou/falhou, com o motivo); (b) AUTOMATICAMENTE ANTES DE CADA DEPLOY/PUBLICAÇÃO DE VERSÃO – se algum falhar, BLOQUEAR a publicação, mostrando quais falharam.
- Guardar o histórico das execuções (data/hora, versão, resultado).
- Rodar agora e me mostrar o resultado completo. Se algum teste falhar com o sistema atual, mostrar a causa e corrigir SOMENTE o erro apontado, sem alterar o restante.

ETAPA 2 – MARCAÇÃO E EXCLUSÃO SEGURA DOS DADOS DE TESTE
- Todo registro criado para teste (por mim, pelo agente ou pelos testes automáticos) deve nascer com a marca "TESTE" (campo próprio em todas as tabelas: usuários, corretores, clientes, leads, produtos, locais, escalas, roletas, agendamentos, avaliações, imóveis, tickets, notificações, arquivos/fotos e demais).
- Registros de teste aparecem com a etiqueta "TESTE" nas telas e ficam FORA de relatórios, métricas, painéis e notificações reais.
- A exclusão de dados de teste apaga SOMENTE registros com a marca TESTE – nunca registros sem a marca, mesmo que pareçam de teste.
- Antes de apagar, mostrar a LISTA do que será apagado (quantidade por tipo e exemplos) e registrar a exclusão em log (quem, quando, o quê).
- Tela "DADOS DE TESTE" (somente Administrador): ver os registros marcados, apagar tudo marcado ou por tipo, e marcar/desmarcar manualmente um registro como TESTE (com confirmação).
- Para os dados que JÁ existem: levantar os prováveis registros de teste existentes e me MOSTRAR a lista para eu confirmar antes de marcar – não marcar nem apagar nada sem minha confirmação. O ADMINISTRADOR principal, os corretores reais e os dados reais nunca podem ser marcados automaticamente.
- Testes: criar registros de teste → etiqueta visível e fora dos relatórios; excluir → somente os marcados são apagados, com lista prévia e log; registro real nunca é apagado.

ETAPA 3 – AUTOCADASTRO: LINK PARA ENVIAR O FORMULÁRIO
- Na tela de AUTOCADASTRO, incluir o botão "ENVIAR LINK DO AUTOCADASTRO", funcionando DA MESMA FORMA que o envio de link que JÁ EXISTE em outras telas do sistema (mesmo componente/padrão: mesmo visual, mesmas opções de envio e mesmo comportamento). Identificar quais telas já têm esse envio e informar qual foi usado como base.
- Opções de envio (as mesmas das outras telas): COPIAR LINK ("Link copiado"); WHATSAPP (WhatsApp/WhatsApp Business definido para o usuário, mensagem pronta: "Olá! Segue o link para você fazer o seu cadastro: [link]", com o tratamento de telefone do sistema: país, DDD e 9 inicial); E-MAIL e QR CODE, se já existirem nas outras telas.
- O link abre o FORMULÁRIO DE AUTOCADASTRO já existente (página pública, sem login, funcionando no celular); o que for preenchido entra exatamente como o autocadastro já funciona hoje (mesmos campos, validações e fluxo de aprovação).
- Mesmas regras de segurança/validade do link das outras telas (token, validade, uso único ou não).
- Registrar o envio (quem enviou, para quem/telefone, data/hora, canal) e mostrar o status do link: enviado, aberto, preenchido.
- Não alterar o formulário nem as regras de aprovação.
- Testes: mesmas opções e visual das outras telas; link abre sem login em aba anônima e no celular; WhatsApp com mensagem e telefone corrigido; preenchimento entra como no autocadastro atual e status "preenchido"; link vencido/usado (se o padrão tiver) → mensagem correta.

ETAPA 4 – AVALIAÇÃO: FICHA DO IMÓVEL, FOTOS, SEM INTERNET E PDF
ONDE FICA
- No item AVALIAÇÃO, ao lado do botão "AGENDAR", incluir o botão "AVALIAR", que abre a FICHA DE AVALIAÇÃO do imóvel, ligada ao cliente/lead e à avaliação.
DADOS GERAIS (topo da ficha)
- TIPO DO IMÓVEL: Casa, Apartamento, Sobrado, Lote/Terreno, Chácara, Comercial, Outro.
- ESTADO DE CONSERVAÇÃO: Novo, Bom, Regular, Precisa de reforma.
- IDADE APROXIMADA (anos).
- DOCUMENTAÇÃO (checks): Quitado, Financiado (com saldo devedor aproximado), Escriturado, Registrado em matrícula, Construção averbada, Com pendências (campo para descrever).
- FOTO DA FACHADA: OBRIGATÓRIA para concluir (câmera ou galeria).
CÔMODOS E ITENS (CHECK + QUANTIDADE + FOTOS + DESCRIÇÃO)
- Itens com botão CHECK ao lado: Sala de TV, Sala de estar, Sala de jantar, Hall, Cozinha, Quartos, Suíte, Banheiro social, Lavabo, Lavanderia, Varanda/Área gourmet, Escritório, Quintal, Área de lazer, Garagem e Segunda casa.
- Ao marcar o CHECK, abrir ao lado o campo QUANTIDADE, preenchido com 1 (editável, com – e +).
- Ao lado da quantidade, os botões de FOTO (câmera) e GALERIA, somente ícones (sem texto), REPETIDOS conforme a quantidade: ex.: Quartos = 3 → 3 linhas, cada uma com câmera, galeria e um campo de DESCRIÇÃO (ex.: "Suíte master").
  - Aumentar → acrescenta linhas; diminuir → retira a última (confirmação se tiver foto/descrição).
  - Cada linha aceita uma ou mais fotos, com miniatura, ampliar e excluir; fotos comprimidas automaticamente.
  - Desmarcar o check → confirmação se houver fotos/descrições e limpa o item.
- GARAGEM: quantidade = QUANTIDADE DE CARROS (vagas). SEGUNDA CASA: mesmo funcionamento.
- No celular, abrir direto a câmera traseira; no computador, a câmera abre a seleção de arquivo.
CAMPOS DO IMÓVEL
- ÁREA CONSTRUÍDA (m²) e ÁREA TOTAL (m²).
- ENDEREÇO (CEP com preenchimento automático, rua, número, complemento, bairro, cidade, UF).
- LOCALIZAÇÃO: "Usar minha localização" (GPS) e/ou marcar no mapa, gravando coordenadas e link do Google Maps.
- PREÇO PRETENDIDO e PREÇO DE AVALIAÇÃO (R$).
- DIFERENÇA automática em R$ e % (ex.: "Pretendido 18% acima da avaliação"), em destaque: verde até 10%, amarelo de 10% a 20%, vermelho acima de 20%.
- Check "PREÇO A ESTUDAR" (o ticket será feito na Etapa 5); quando marcado, o Preço de avaliação deixa de ser obrigatório.
- OBSERVAÇÕES (texto livre grande).
- Salvar como RASCUNHO a qualquer momento e "CONCLUIR AVALIAÇÃO" (exige a foto da fachada); registrar quem avaliou e data/hora; ficha visível no cliente/lead e na avaliação.
SEM INTERNET (APP/PWA)
- A ficha funciona SEM INTERNET: dados e fotos salvos no celular e enviados automaticamente quando a conexão voltar, com o aviso "Avaliação salva no aparelho – será enviada quando houver internet" e indicador de sincronização (pendente/enviado). Não perder nada se o app for fechado; sem duplicidade no envio.
PDF DA AVALIAÇÃO
- "GERAR PDF DA AVALIAÇÃO": dados gerais, documentação, cômodos com descrições e fotos por item, áreas, endereço com link do mapa, preços e diferença, observações, corretor e data.
- Baixar, imprimir e enviar por WhatsApp (mesmo padrão de envio do sistema).
- COM O LOGO DA IMOBILIÁRIA no cabeçalho (logo do cadastro da empresa; sem logo cadastrado → só o nome). Vale somente para este PDF – pré-contrato e contrato de intermediação continuam sem logotipos.
Testes: botão Avaliar ao lado de Agendar; dados gerais e documentação; concluir sem fachada → bloqueia; Quartos 1 → 3 linhas com câmera, galeria e descrição; diminuir com foto → confirmação; Cozinha, Garagem = 2 e Segunda casa; CEP, GPS, preços (R$ 500.000 × R$ 420.000 → diferença e cor certas); rascunho e continuar depois; modo avião → preencher com fotos, fechar e reabrir → nada perdido; voltar a internet → sincroniza sem duplicar; PDF completo com logo; app e computador.

ETAPA 5 – TICKET "PREÇO A ESTUDAR", PENDÊNCIAS E DECISÃO (DESCARTAR OU CAPTAÇÃO)
TICKET
- Ao concluir a avaliação com "PREÇO A ESTUDAR", gerar um TICKET: número, cliente, corretor, tipo e estado do imóvel, endereço, áreas, links para a ficha e o PDF, preço pretendido, observações, data de abertura e status "ABERTO".
- NOTIFICAÇÃO na abertura e DIÁRIA enquanto não resolvido (push + painel; horário parametrizável, padrão 9h) para GERENTE, GERENTE ADMINISTRATIVO e DIRETOR: "Avaliação de [cliente] com preço a estudar há [N] dias – ticket [número]".
- ESCALONAMENTO: passou de 5 DIAS (parâmetro) → a notificação diária passa a ser URGENTE (não pode ser desligada), com destaque "ATRASADO" e o ticket em vermelho no topo da lista de pendências e no resumo diário.
- Histórico do ticket: abertura, notificações, comentários, quem resolveu e quando.
DECISÃO – DUAS SITUAÇÕES (na resolução do ticket e também na avaliação concluída sem ticket)
A) DESCARTAR A AVALIAÇÃO
- "DESCARTAR AVALIAÇÃO" com MOTIVO obrigatório (preço fora da realidade, cliente desistiu, documentação irregular, imóvel fora do perfil, outro).
- Vai para "AVALIAÇÕES DESCARTADAS" com a contagem "será apagada em [N] dias".
- Durante 60 DIAS (parâmetro) pode ser RECUPERADA ("RETORNAR AVALIAÇÃO"), voltando completa; registrar quem recuperou.
- Após 60 dias, APAGAR DEFINITIVAMENTE (dados, fotos, PDF, ticket), mantendo só um registro mínimo no histórico do cliente/lead ("avaliação descartada em [data] por [motivo], apagada em [data]").
- Avisar o corretor do descarte (com motivo) e o Gerente 7 dias antes da exclusão definitiva. Ticket fechado e notificações encerradas.
B) APROVAR COMO CAPTAÇÃO
- "APROVAR COMO CAPTAÇÃO": informar o PREÇO DE AVALIAÇÃO/VENDA (e observação) → preço na ficha (diferença recalculada), ticket fechado, notificações encerradas, corretor avisado: "A avaliação de [cliente] foi aprovada como captação: R$ [valor]".
- O imóvel é enviado para "IMÓVEIS DE TERCEIROS" (estrutura completa na Etapa 6), com status "AGUARDANDO AUTORIZAÇÃO".
LISTA DE PENDÊNCIAS NA TELA DE AVALIAÇÃO
- Aba "PENDÊNCIAS – PREÇO A ESTUDAR": número, cliente, corretor, abertura, dias em aberto, status, botão abrir/resolver.
- COR DO PRAZO: verde até 2 dias, amarelo de 3 a 5, vermelho acima de 5 (parametrizável).
- Filtros (abertos/resolvidos, corretor, período); contador na aba e badge no menu.
- Abas "DESCARTADAS" (dias para exclusão e Retornar) e "APROVADAS COMO CAPTAÇÃO" (link para o imóvel).
- Corretor vê os tickets das suas avaliações (consulta); Gerente, Gerente Administrativo/Diretor e Administrador veem todos e resolvem.
Testes: ticket aberto e notificado (Gerente, Gerente Administrativo e Diretor) na abertura e no dia seguinte no horário; simular 6 dias → notificação vira urgente com "ATRASADO" e ticket em vermelho no topo da lista; descartar → contagem; retornar antes de 60 dias → completa; simular 53 dias → Gerente avisado; 60 dias → apagada com registro mínimo; aprovar como captação → preço, ticket fechado, corretor avisado, imóvel "Aguardando autorização".

ETAPA 6 – IMÓVEIS DE TERCEIROS: CÓDIGO, AUTORIZAÇÃO, EXCLUSIVIDADE, PARCEIRO, SITE E AVISOS
MENU E PERFIL DO IMÓVEL
- Menu "IMÓVEIS DE TERCEIROS" (criar se não existir) com o PERFIL DO IMÓVEL: dados e fotos da avaliação, proprietário, corretor captador, preço e status.
- CÓDIGO único e sequencial (ex.: "IMV-0023") no perfil, lista, PDFs e autorização; a busca do menu e a busca do sistema encontram pelo código.
- FOTO PRINCIPAL escolhida entre as fotos da avaliação (padrão: fachada) e DESCRIÇÃO curta (sugerida da ficha, ex.: "Casa 3 quartos, 1 suíte, 2 vagas – [bairro/cidade]", editável).
APÓS A APROVAÇÃO
1) LINK DE CADASTRAMENTO DO PROPRIETÁRIO: para completar nome, CPF, RG, estado civil, cônjuge, endereço, telefone, e-mail e documentos (fotos/arquivos), com o MESMO padrão de envio de link (copiar, WhatsApp, e-mail, QR code) e status (enviado, aberto, preenchido); alimenta o cadastro do cliente e a autorização.
2) AUTORIZAÇÃO DE VENDA: dados do proprietário e do imóvel (código, endereço, matrícula, áreas, descrição), PREÇO DE VENDA, % de COMISSÃO (parametrizável e editável), condições, início e prazo, assinaturas; PDF com o logo da imobiliária; baixar, imprimir, enviar por WhatsApp; anexar a via ASSINADA e marcar "AUTORIZAÇÃO ASSINADA".
- EXCLUSIVIDADE: check "COM EXCLUSIVIDADE" na emissão; prazo PARAMETRIZADO em 180 DIAS, mas ALTERÁVEL/PERSONALIZÁVEL na emissão (dias ou data final), saindo no documento.
- No perfil: selos "AUTORIZAÇÃO DE VENDA" (emitida/assinada) e "EXCLUSIVIDADE"; CRONÔMETRO DECRESCENTE "Exclusividade: faltam [N] dias (até dd/mm/aaaa)" com cor (verde > 30, amarelo 30–15, vermelho < 15); avisos ao captador e ao Gerente com 30, 15 e 7 dias e no vencimento; vencida → "EXCLUSIVIDADE VENCIDA" com "RENOVAR" (nova autorização/aditivo).
ATRIBUTO "IMÓVEL DE PARCEIRO"
- Check "IMÓVEL DE PARCEIRO": campos PARCEIRO (imobiliária/corretor, cadastro reaproveitável), CRECI, telefone (tratamento do sistema), e-mail e DIVISÃO DE COMISSÃO (% imobiliária / % parceiro, opcional).
- Selo "PARCEIRO" no perfil, na lista e no resumo do aviso.
- O ACORDO DE PARCERIA anexado e marcado "PARCERIA CONFIRMADA" vale como autorização assinada (libera aviso e site).
ATRIBUTO "PUBLICAR NO SITE"
- Chave "PUBLICAR NO SITE". A ROTINA DE PUBLICAÇÃO SERÁ DESENVOLVIDA DEPOIS: por enquanto só gravar o atributo, registrar quem ligou/desligou e quando, e mostrar "AGUARDANDO INTEGRAÇÃO COM O SITE".
- Deixar preparados: código, foto principal, fotos marcadas "usar no site", descrição, tipo, áreas, cômodos, bairro/cidade (sem número e sem dados do proprietário) e preço.
- Só liga com autorização ASSINADA (ou parceria confirmada); desligar → marcado para sair do site. Selo "NO SITE".
LISTA
- Código, foto principal, descrição, preço, status, selos (Autorização, Exclusividade, Parceiro, No site) e dias restantes; filtros por status, captador, com/sem exclusividade, exclusividade a vencer, parceiros/próprios e marcados para o site.
AVISO A TODOS OS CORRETORES – NOVO IMÓVEL
- QUANDO: SOMENTE depois da AUTORIZAÇÃO ASSINADA (ou PARCERIA CONFIRMADA). Antes disso, status "AGUARDANDO AUTORIZAÇÃO", visível só ao captador e perfis acima.
- PARA QUEM: todos os corretores ativos, Supervisores, Gerentes, Gerente Administrativo e Diretor – PUSH + PAINEL: "Novo imóvel [código]: [descrição] – R$ [valor]" (+ "– COM EXCLUSIVIDADE até dd/mm/aaaa" e/ou "– PARCEIRO", quando for o caso).
- O QUE MOSTRA: ao tocar, SOMENTE um resumo com FOTO PRINCIPAL, CÓDIGO, DESCRIÇÃO, VALOR e selos – nada mais (sem outras fotos, endereço completo, ficha, documentos, dados do proprietário/parceiro), com o texto "Para ver mais detalhes, acesse o menu Imóveis de terceiros e busque pelo código [código]." (sem link para o perfil completo). Push com miniatura da foto principal.
- BOTÃO "TENHO CLIENTE" (no resumo e no perfil): escolher o lead (opcional) e observação → captador e Gerente avisados: "[Corretor] tem cliente para o imóvel [código] – [descrição]"; lista de interessados no perfil, sem liberar mais dados ao corretor.
- HORÁRIO: respeita a faixa de notificações de cada usuário; fora do horário, o push sai no início da faixa do dia seguinte (o painel registra na hora).
- Uma única vez por imóvel; reativado → "Imóvel disponível novamente"; exclusividade incluída depois → aviso no mesmo formato. Registrar quem recebeu e quem abriu.
Testes: aprovado → código e "Aguardando autorização", sem aviso; foto principal e descrição; busca pelo código; link do proprietário preenchido → dados na autorização; autorização com exclusividade 180 → alterar para 90; marcar assinada → todos os corretores de teste recebem push + painel; resumo só com foto, código, descrição, valor e selos, sem link e sem dados do proprietário; sem duplicidade; assinada às 23h → push no dia seguinte; "Tenho cliente" → captador e Gerente avisados; cronômetro e avisos 30/15/7 e vencimento/renovar; sem exclusividade → só selo de autorização; parceiro com acordo confirmado → aviso com "Parceiro"; publicar no site sem autorização → bloqueado; com autorização → "Aguardando integração", selo e registro; filtros.

ETAPA 7 – CENTRAL DE NOTIFICAÇÕES E RESUMO DIÁRIO DOS GERENTES
- Criar a CENTRAL DE NOTIFICAÇÕES (ícone de sino com contador), reunindo TODAS as notificações do sistema, com filtros por tipo e por lida/não lida, "marcar como lida" e "marcar todas como lidas".
- Classificar cada tipo de notificação existente por PRIORIDADE:
  - URGENTE (não pode ser desligada): lead novo recebido da roleta, aviso de plantão (véspera e 2 horas antes), alteração na própria escala, ticket de preço a estudar ATRASADO, aviso de nova sessão/acesso, falha de backup;
  - NORMAL: follow-up do dia/vencido, agendamentos, "Tenho cliente", transferência de lead, avaliação aprovada/descartada, ticket de preço a estudar (até 5 dias), exclusividade a vencer, chaves/materiais;
  - INFORMATIVA: novo imóvel de terceiros, exclusividade nova, novidades da versão e demais avisos gerais.
- Cor/ícone por prioridade na central e no push.
- PREFERÊNCIAS DO USUÁRIO (Minhas configurações → Notificações): ligar/desligar o PUSH das notificações NORMAIS e INFORMATIVAS por tipo (continuam aparecendo na central); URGENTES sempre ligadas. Manter a faixa de horário já existente (urgentes de plantão continuam com prioridade sobre a faixa).
- RESUMO DIÁRIO DOS GERENTES: para Gerente, Gerente Administrativo e Diretor, um ÚNICO push + item na central, todo dia (horário parametrizável, padrão 8h), com o resumo da sua equipe/visão: leads recebidos ontem e sem contato; follow-ups vencidos por corretor; agendamentos do dia; plantões do dia e confirmações; tickets de preço a estudar abertos/atrasados; exclusividades a vencer em 30 dias; avaliações descartadas a apagar em 7 dias; interesses "Tenho cliente" do dia anterior. Tocar → abre a tela do resumo com links para cada item.
- Opção do gerente: "Receber notificações NORMAIS/INFORMATIVAS da equipe só no resumo diário" (padrão ligado), para reduzir o volume.
- Não alterar QUANDO nem PARA QUEM as notificações já existentes são geradas – apenas organizar, classificar e permitir preferências.
- Testes: todas as notificações existentes aparecem na central com a prioridade correta; desligar push de uma informativa → some do push e continua na central; tentar desligar urgente → não permite; resumo diário às 8h com os números corretos da equipe de teste; opção "só no resumo" reduz os pushes do gerente; aviso de plantão continua chegando às 18h da véspera e 2 horas antes.

ETAPA 8 – PROTEÇÃO DE DADOS (LGPD) E BACKUP
LGPD
- Nos LINKS PÚBLICOS (autocadastro e cadastro do proprietário) e no cadastro de clientes: check obrigatório de ACEITE: "Autorizo o uso dos meus dados para fins de cadastro, negociação e contrato com a [nome da imobiliária], conforme a LGPD." (texto editável pelo Administrador), gravando data/hora e IP do aceite.
- REGISTRO DE ACESSO A DADOS SENSÍVEIS: registrar quem visualizou, baixou ou alterou CPF, RG, documentos anexados, dados do proprietário, selfies e senhas de chaves (usuário, data/hora, registro, ação). Tela de consulta somente para o Administrador, com filtros e exportação.
- Nas listagens, mostrar CPF mascarado (ex.: ***.456.789-**); completo somente ao abrir o registro, para quem tem permissão (o acesso é registrado).
- Opção do Administrador para EXPORTAR ou EXCLUIR os dados de um titular a pedido dele (exclusão respeitando contratos/obrigações legais, com registro).
BACKUP
- BACKUP AUTOMÁTICO DIÁRIO do banco de dados e dos arquivos (fotos, documentos, PDFs), em local separado do sistema, guardando os últimos 30 dias (parâmetro).
- Tela "BACKUP" (somente Administrador): data/hora e tamanho de cada backup, status (sucesso/falha), botão "Fazer backup agora".
- TESTE DE RESTAURAÇÃO: restaurar o último backup num ambiente separado (sem afetar o sistema em uso) e me mostrar que os dados e fotos foram recuperados. Repetir o teste de restauração automaticamente 1 vez por mês, com relatório.
- Se o backup falhar, avisar o Administrador (notificação URGENTE).
- Informar no relatório da etapa o que o Emergent permite nativamente e o que foi implementado (onde ficam os backups e como restaurar).
- Testes: aceite obrigatório nos links e no cadastro, gravado com data/hora/IP; abrir CPF/documento → acesso registrado; CPF mascarado nas listas; exportar dados de um titular de teste; backup manual e automático com sucesso; restauração comprovada em ambiente separado; falha simulada → Administrador avisado.

ETAPA 9 – NOVIDADES DA VERSÃO
- A cada nova versão publicada, registrar as NOVIDADES DA VERSÃO em linguagem simples (o que mudou e como usar, em poucas linhas), indicando para quais perfis cada novidade vale.
- Após a atualização, mostrar UMA VEZ para cada usuário a janela "O QUE MUDOU NESTA VERSÃO [x.x.x]", somente com as novidades do seu perfil, com botões "Entendi" e "Ver depois" (volta no próximo acesso). Não mostrar se não houver novidade para o perfil.
- Histórico de todas as versões e novidades em "Sobre o sistema".
- O Administrador pode editar o texto das novidades antes/depois de publicar.
- Ao final desta etapa, cadastrar as novidades de TODAS as etapas deste prompt na versão publicada.
- Testes: publicar versão de teste → janela aparece uma vez por usuário, só com as novidades do perfil; "Ver depois" reaparece no próximo acesso; histórico em "Sobre o sistema".

ETAPA 10 – PAINEL DO DIRETOR (FUNIL DE VENDAS)
- Criar o "PAINEL DO DIRETOR" com o FUNIL: Lead recebido → Primeiro contato → Agendamento → Visita realizada (status real do agendamento) → Orçamento → Proposta → Venda, mostrando quantidades e TAXA DE CONVERSÃO entre cada etapa.
- Filtros: período, produto, corretor, equipe/gerente, origem do lead (roleta, plantão, importação, indicação, Meta etc.).
- Indicadores: tempo médio entre etapas; leads sem contato; follow-ups vencidos; efetividade do follow-up por canal (ligação × WhatsApp); leads por plantão e por roleta; comparecimento × não comparecimento nas visitas; avaliações → captações → imóveis vendidos; ranking de corretores por conversão (não só por volume).
- Gráficos simples e tabela detalhada; clicar em um número abre a lista dos leads correspondentes (respeitando permissões).
- Exportar em Excel e PDF.
- Excluir sempre os registros marcados como TESTE.
- Acesso: Diretor/Gerente Administrativo e Administrador (visão geral); Gerente vê somente a sua equipe.
- Testes: com leads de teste em todas as etapas, conferir os números e as taxas do funil manualmente; filtros; clique abre a lista certa; Gerente só vê a equipe; exportações; dados de teste fora dos números reais (desmarcar o filtro de teste apenas para esta conferência).

FINALIZAÇÃO (ao final de CADA etapa e ao final de todas)
- Incluir as novas funções nos perfis de acesso e nos planos do sistema (lembrando que Diretor e Gerente Administrativo são correlatos e têm sempre as mesmas permissões):
  - Etapa 1 e 2: testes de regressão e tela Dados de teste – somente Administrador;
  - Etapa 3: envio do link do autocadastro – mesmos perfis que já acessam a tela de autocadastro;
  - Etapa 4: Avaliar, ficha e PDF – Corretor e perfis acima;
  - Etapa 5: pendências – consulta para o Corretor das suas avaliações; resolver, descartar, retornar e aprovar como captação – Gerente, Gerente Administrativo/Diretor e Administrador;
  - Etapa 6: Imóveis de terceiros – Corretor vê todos e edita os que captou (dados do proprietário/parceiro só para o captador e perfis acima); perfis acima veem e editam todos; aviso, resumo e "Tenho cliente" – todos os corretores e perfis acima; autorização, exclusividade e parceiro – captador e perfis acima; Publicar no site – Gerente, Gerente Administrativo/Diretor e Administrador;
  - Etapa 7: central e preferências – todos; resumo diário – Gerente e Gerente Administrativo/Diretor;
  - Etapa 8: aceite – público/clientes; registro de acessos, exportação/exclusão de titular e backup – somente Administrador;
  - Etapa 9: janela de novidades – todos; edição das novidades – Administrador;
  - Etapa 10: Painel do Diretor – Gerente Administrativo/Diretor e Administrador; Gerente somente a sua equipe;
  - parâmetros (horários de notificação e resumo, dias de escalonamento, cores de prazo, dias para exclusão das descartadas, prazo padrão da exclusividade, comissão padrão, retenção de backup, texto do aceite) – Gerente Administrativo/Diretor e Administrador.
- Apagar SOMENTE os registros marcados como TESTE (regra da Etapa 2), mostrando a lista antes, e manter o usuário ADMINISTRADOR principal, os corretores reais da equipe e todos os dados reais já cadastrados.
- Conferir, em todas as etapas, que a roleta, a escala, o agendamento e as demais rotinas continuam funcionando exatamente como antes (testes automáticos de regressão passando).

---
# ETAPA 11 (acrescentada pelo usuário ao final do PLANO EM ETAPAS; executar só depois da Etapa 10, com as mesmas regras de execução por etapas)
Pedido do usuário, verbatim:

ETAPA 11 – CADASTRO DE LOCAL DA ESCALA: QUANTIDADE DE CORRETORES QUANDO HOUVER DOIS PERÍODOS
(acrescentar ao final das etapas já em andamento, seguindo as mesmas REGRAS DE EXECUÇÃO POR ETAPAS; alterar SOMENTE o que está descrito; não mexer na roleta nem nas demais regras da escala)
- No CADASTRO DE LOCAL DE PLANTÃO, quando os DOIS PERÍODOS (manhã e tarde) estiverem selecionados, mostrar o atributo "QUANTIDADE DE CORRETORES NO DIA" NA MESMA LINHA dos períodos, ALINHADO AO LADO deles (ex.: [✓] Manhã  [✓] Tarde  |  Quantidade de corretores no dia: [ 1 ]), aparecendo ao marcar o segundo período e sumindo ao desmarcar um deles. No celular, se não couber na mesma linha, ficar logo abaixo dos períodos, alinhado à esquerda com eles.
  - Se for 1 → o MESMO CORRETOR faz o plantão da MANHÃ e da TARDE (dia inteiro). Na geração da escala, o corretor é escalado nos dois períodos do mesmo dia;
  - Se for 2 ou mais → os períodos são preenchidos como já funciona hoje (vagas por turno e todas as regras atuais).
- Quando a quantidade for 1:
  - a vaga por turno fica fixa em 1 nesse local;
  - a regra "não permitir mesmo corretor nos dois plantões do dia" NÃO se aplica a esse local (mostrar a explicação no cadastro: "Com 1 corretor no dia, o mesmo corretor faz manhã e tarde");
  - indisponibilidade do corretor em qualquer um dos períodos impede o dia inteiro;
  - substituição manual, troca de plantão e retirada valem para o DIA INTEIRO (os dois períodos juntos);
  - a contagem de plantões, o equilíbrio e o relatório de conformidade consideram o dia inteiro como 1 plantão de dia inteiro (manhã + tarde), sem marcar quebra de regra;
  - os avisos de plantão saem uma vez para o dia (véspera às 18h com o horário de início da manhã até o fim da tarde; 2 horas antes do início da manhã);
  - a roleta ligada à escala continua seguindo a escala (o corretor recebe nos dois períodos).
- Locais já cadastrados não mudam de comportamento: o campo vem preenchido com a quantidade que reproduz a regra atual de cada local.
- Se só um período estiver selecionado, o atributo não aparece.
- Acrescentar este caso aos TESTES AUTOMÁTICOS DE REGRESSÃO da Etapa 1.
Testes (com locais, escalas e corretores de TESTE):
- Marcar manhã e tarde → campo aparece na mesma linha, ao lado dos períodos; desmarcar um período → campo some; no celular → logo abaixo, alinhado com os períodos.
- Local com manhã e tarde e quantidade 1 → gerar escala → o mesmo corretor nos dois períodos de cada dia, sem quebra de regra na conformidade.
- Mesmo local com quantidade 2 → períodos preenchidos como hoje.
- Local com só um período → atributo não aparece.
- Corretor indisponível só à tarde → não é escalado no dia inteiro (local com quantidade 1).
- Substituir o corretor do dia → troca manhã e tarde juntas; avisos de plantão uma vez para o dia.
- Locais reais existentes → comportamento igual ao de antes; testes de regressão passando.
FINALIZAÇÃO
- Incluir o novo atributo nos perfis de acesso (quem já cadastra locais de plantão) e nos planos do sistema.
- Apagar SOMENTE os registros marcados como TESTE, mostrando a lista antes, mantendo o ADMINISTRADOR principal, os corretores reais e todos os dados reais.

---
# NOVA RODADA — (1) Agendamento de avaliação "Invalid time value" (2) Cadastro de Interesses + atributo Interesse no lead (3) Follow-up com Flyer + Mensagens padrão
Ordem: ITEM 1 = DIAGNÓSTICO PRIMEIRO (reproduzir, mostrar com dados, listar agendamentos reais inválidos SEM alterar nada) → relatório e aguardar aprovação do usuário; depois corrigir o item 1 e fazer os itens 2 e 3. Regras permanentes: não mexer na roleta (continua usando o PRODUTO) nem na escala; 142 testes de regressão passando; só dados marcados TESTE; nenhum envio real. Diretor = Gerente Administrativo (perfis correlatos). Não contratar nada para WhatsApp; só informar o que exige a WhatsApp Business API.
Pedido do usuário, verbatim:

No sistema Imobi360, faça os seguintes ajustes (alterar SOMENTE o que está descrito abaixo; não mexer em nenhuma outra rotina, principalmente na roleta e na escala):
1. AGENDAMENTO DE AVALIAÇÃO – ERRO "INVALID TIME VALUE"
PROBLEMA
- Na tela de AGENDAMENTO DE AVALIAÇÃO aparece o erro "Invalid time value".
DIAGNÓSTICO PRIMEIRO (mostrar com dados antes de corrigir)
- Reproduzir o erro e mostrar: em que momento acontece (ao abrir a tela, ao escolher a data/hora, ao salvar, ao listar agendamentos existentes), a mensagem completa com o rastreamento (arquivo/função/linha) e os VALORES exatos de data e hora que causaram o erro (como chegam do formulário e como estão gravados no banco).
- Verificar e informar qual destas é a causa (ou outra): data no formato brasileiro (dd/mm/aaaa) sendo lida como data americana ou texto; data e hora juntadas de forma errada (ex.: hora vazia, "undefined", "08:00h", hora sem minutos); campo de data/hora vazio ou nulo em algum agendamento já gravado (ex.: criado pela janela de status real do agendamento anterior, pelo botão Avaliar ou por importação); fuso horário/conversão UTC gerando data inválida; formatação de data (ex.: format/toISOString) chamada sobre valor inválido; diferença entre web, PWA e app (ex.: navegador do celular/iPhone não aceitando o formato da data).
- Listar quantos agendamentos REAIS estão com data/hora inválida ou vazia no banco (sem alterar nada ainda).
CORREÇÃO
- Corrigir a causa encontrada, usando sempre um formato padrão de data/hora (gravação em ISO com o fuso de Brasília; exibição em dd/mm/aaaa hh:mm).
- Validar a data e a hora antes de salvar: campos obrigatórios, hora no formato hh:mm, data válida; mostrar mensagem clara ao usuário ("Informe uma data válida" / "Informe a hora no formato hh:mm") em vez de erro técnico.
- A tela NUNCA deve quebrar por causa de um registro com data inválida: mostrar esse registro com "Data inválida – corrigir" e permitir editar.
- Corrigir os agendamentos reais com data/hora inválida: mostrar a lista antes e corrigir somente os que puderem ser recuperados com segurança; os demais, marcar como "Data inválida – corrigir" para o corretor ajustar. Não apagar nenhum agendamento real.
- Conferir as outras telas que usam a mesma rotina de data/hora (agenda, agendamento de visita, janela do status real do agendamento anterior, avaliação, plantões) e corrigir se tiverem o mesmo problema, informando quais foram ajustadas.
2. CADASTRO DE "INTERESSES" (FILTROS DO KANBAN) E ATRIBUTO "INTERESSE" NO LEAD
CADASTRO
- Criar o cadastro "INTERESSES (FILTROS DO KANBAN)", em Configurações/Cadastros, com: nome, cor (para o selo/botão), ordem de exibição e ativo/inativo.
- O cadastro começa com os PRODUTOS atuais (Botânico, Garden, Unique e os demais), cada um LIGADO ao seu produto; produto novo cadastrado cria o interesse correspondente automaticamente, e produto desativado/excluído desativa o interesse ligado.
- Permitir cadastrar interesses que NÃO são produtos, por exemplo: "MCMV" (Minha Casa Minha Vida) e "OUTROS" – já criar esses dois.
- Não permitir excluir interesse que tenha leads; nesse caso, só desativar (com a quantidade de leads mostrada).
ATRIBUTO NO LEAD
- O campo "INTERESSE" fica DENTRO DO LEAD: na ficha/cadastro do lead (web, PWA e app), em destaque junto dos dados principais, e também na criação manual do lead (obrigatório na criação).
- PODE SER MUDADO A QUALQUER MOMENTO, direto na ficha do lead (lista do cadastro de Interesses), pelo corretor responsável e pelos perfis acima, sem precisar mudar de coluna nem de status.
- Ao mudar: o kanban atualiza na hora (o lead passa a aparecer no filtro do novo interesse) e a alteração fica registrada no histórico do lead (interesse anterior → novo, quem mudou, data/hora).
- Exemplo: cadastrar um lead com interesse "MCMV" → ele aparece no kanban no filtro MCMV, mesmo sem existir produto MCMV; depois o cliente decide pelo Botânico → mudar o interesse para "Botânico" na ficha → o lead passa para o filtro Botânico.
- Mudar o INTERESSE NÃO altera o produto do lead nem a roleta. Se o novo interesse for ligado a um produto e o lead ainda não tiver produto, o sistema SUGERE preencher o produto (o usuário confirma ou não).
- Se o PRODUTO do lead for alterado, o interesse muda junto SOMENTE se ele estava ligado ao produto anterior; interesses que não são produtos (MCMV, Outros) não são mexidos.
- Leads que JÁ existem: preencher o interesse automaticamente com o produto atual do lead; leads sem produto ficam com "OUTROS".
- Lead com interesse que não é produto (MCMV, Outros): segue normalmente no kanban, follow-up e agendamentos; para ORÇAR/PROPOSTA, o sistema pede para escolher um produto (o interesse continua registrado).
- IMPORTAÇÃO DE LEADS POR EXCEL: aceitar a coluna "Interesse" (pelo nome do cadastro, ignorando acentos e maiúsculas); se não reconhecer, marcar o campo para correção como já é feito com os demais campos inválidos.
KANBAN
- A linha de filtros ao lado do termômetro passa a usar o cadastro de INTERESSES (em vez da lista de produtos): "TODOS" + cada interesse ativo, na ordem e cor do cadastro, com as mesmas regras já existentes (Todos seleciona todos; clicar em um filtra; somar/retirar; contadores; combina com termômetro e busca; filtro salvo por usuário e dispositivo).
- No card (normal e reduzido), mostrar o INTERESSE (e o produto, quando for diferente).
ROLETA E DEMAIS ROTINAS
- NÃO alterar a regra de distribuição da roleta nem a escala: continuam usando o PRODUTO como hoje. O interesse é usado apenas para organizar/filtrar os leads.
- Relatórios e o Painel do Diretor ganham o filtro "Interesse" (além do produto).
3. FOLLOW-UP – FLYER (IMAGEM) + MENSAGEM PADRÃO COM TÍTULO DE IMPACTO
TELA "FLYERS" (BIBLIOTECA DE IMAGENS)
- Criar a tela/menu "FLYERS", com a galeria dos flyers em miniaturas, e o botão "SUBIR FLYER" (imagem JPG/PNG, do computador ou da galeria/câmera do celular; imagem otimizada automaticamente para WhatsApp sem perder qualidade visível).
- Cada flyer tem: título, interesse/produto vinculado (do cadastro de Interesses do item 2, opcional), validade (opcional – depois de vencido, sai da lista de escolha automaticamente) e ativo/inativo.
- FLYERS DA EMPRESA: cadastrados por Gerente, Gerente Administrativo/Diretor e Administrador – disponíveis para todos os corretores.
- MEUS FLYERS: o corretor pode subir os seus próprios flyers (visíveis só para ele).
- Filtros por interesse/produto, por empresa/meus e por ativos/vencidos; ampliar ao clicar.
MENU "MENSAGENS PADRÃO" (TÍTULO DE IMPACTO + TEXTO)
- Criar o menu "MENSAGENS PADRÃO", com mensagens prontas compostas de: TÍTULO DE IMPACTO (ex.: "🔥 ÚLTIMAS UNIDADES NO BOTÂNICO!", "💰 CONDIÇÃO ESPECIAL ESTA SEMANA!") + TEXTO da mensagem, interesse/produto vinculado (opcional) e ativo/inativo.
- Aceitar variáveis preenchidas automaticamente no envio: {nome_cliente} (primeiro nome), {nome_corretor} (nome de guerra), {produto}, {interesse}.
- MENSAGENS DA EMPRESA: cadastradas por Gerente, Gerente Administrativo/Diretor e Administrador – para todos.
- MINHAS FRASES: o corretor pode criar, editar e excluir as suas próprias mensagens (título + texto), visíveis só para ele.
- Já criar algumas mensagens padrão de exemplo (marcadas como TESTE para eu revisar/substituir).
NO ENVIO DO FOLLOW-UP
- Na tela de envio do follow-up (canal WhatsApp), incluir:
  1) "ESCOLHER FLYER" (opcional): abre a galeria de Flyers (empresa + meus), já filtrada pelo interesse do lead, com opção de ver todos; ou "SUBIR AGORA" (o flyer enviado fica salvo em Meus flyers);
  2) "ESCOLHER MENSAGEM": lista das Mensagens padrão (empresa + minhas frases), filtrada pelo interesse do lead, mostrando o título de impacto; ou "ESCREVER MINHA MENSAGEM" (com opção "Salvar em Minhas frases");
  3) PRÉVIA do envio como vai chegar ao cliente: primeiro o FLYER, depois o TEXTO com o TÍTULO DE IMPACTO na primeira linha em negrito (formatação do WhatsApp *título*) e as variáveis já preenchidas; o texto pode ser ajustado antes de enviar.
- ORDEM DO ENVIO: SEMPRE PRIMEIRO A IMAGEM (flyer) e EM SEGUIDA O TEXTO.
- Como o link padrão do WhatsApp (wa.me) não envia imagem, implementar o envio da melhor forma possível em cada plataforma, com o WhatsApp/WhatsApp Business escolhido pelo corretor:
  - APP ANDROID: compartilhar o flyer direto para a conversa do cliente (abrindo o WhatsApp na conversa do número do lead) e, ao voltar para o app, botão "ENVIAR TEXTO" que abre a mesma conversa com o texto já preenchido;
  - PWA/NAVEGADOR NO CELULAR: usar o compartilhamento nativo do celular para enviar o flyer e, em seguida, o botão "ENVIAR TEXTO";
  - COMPUTADOR: baixar/copiar o flyer para colar na conversa e abrir o WhatsApp Web na conversa do cliente com o texto preenchido, com instrução curta na tela ("1 – cole a imagem; 2 – envie o texto");
  - mostrar um guia de 2 passos (1 Flyer → 2 Texto) com o passo atual destacado, para o corretor não inverter a ordem.
- Informar no relatório o que é possível automatizar em cada plataforma e o que exige o WhatsApp Business API (envio 100% automático) – sem contratar nada, apenas informar.
- Registrar no histórico do lead e do follow-up: flyer usado, mensagem usada (título), canal, data/hora e corretor.
- MÉTRICAS: nas métricas de efetividade do follow-up já existentes, incluir a efetividade por FLYER e por MENSAGEM (quantos envios, quantos clientes responderam/avançaram de coluna em até 7 dias), para saber quais flyers e títulos funcionam melhor.
Testes (com leads, agendamentos, produtos, interesses, flyers e mensagens de TESTE):
- Item 1: agendar avaliação com data e hora válidas → salva e exibe dd/mm/aaaa hh:mm, sem erro; hora vazia/inválida → mensagem clara; registro de teste com data inválida → tela abre normalmente com "Data inválida – corrigir"; agendar às 23h30 → sem virar o dia; testar no computador, PWA, Android e navegador do iPhone.
- Item 2: cadastro com os produtos atuais + MCMV e Outros; criar produto de teste → interesse criado; desativar → interesse desativado; cadastrar lead com interesse MCMV → aparece no filtro MCMV do kanban; abrir a ficha de um lead MCMV e mudar o interesse para Botânico → kanban atualiza na hora para o filtro Botânico, histórico registrado, produto e roleta inalterados (com a sugestão de preencher o produto); corretor de outro lead não consegue mudar; leads existentes com o interesse do seu produto; leads sem produto com "Outros"; lead MCMV tenta orçar → pede produto; importar Excel com coluna Interesse (inclusive "mcmv" minúsculo) → reconhecido; valor desconhecido → campo para correção; filtros do kanban com as regras de sempre; card mostra o interesse; tentar excluir interesse com leads → só desativa; filtro Interesse nos relatórios e no Painel do Diretor; roleta distribuindo exatamente como antes.
- Item 3: Gerente sobe flyer da empresa ligado ao Botânico → aparece para todos; corretor sobe flyer próprio → só ele vê; flyer vencido some da escolha; Gerente cria mensagem padrão; corretor cria "minha frase" → só ele vê; variáveis {nome_cliente} e {nome_corretor} preenchidas na prévia; follow-up de lead do Botânico → galeria e mensagens já filtradas pelo interesse; prévia com flyer primeiro e título em negrito; envio no app Android → flyer na conversa do cliente e depois o texto; no PWA e no computador → guia de 2 passos funcionando, sempre imagem antes do texto; escrever mensagem própria e "Salvar em Minhas frases" → salva; histórico do lead com flyer e mensagem; métricas por flyer e por mensagem; relatório informando o que cada plataforma permite.
- Testes automáticos de regressão passando; roleta, escala e demais rotinas funcionando exatamente como antes.
FINALIZAÇÃO
- Incluir os ajustes nos perfis de acesso (correção de agendamento com data inválida para quem já pode editar o agendamento; cadastro de Interesses para Gerente, Gerente Administrativo/Diretor e Administrador; campo Interesse no lead – ver e mudar – para o corretor responsável e perfis acima; filtro no kanban para todos os perfis que acessam o kanban; Flyers e Mensagens da empresa – cadastrar: Gerente, Gerente Administrativo/Diretor e Administrador; usar: todos; Meus flyers e Minhas frases para todos os perfis que fazem follow-up; métricas por flyer/mensagem para Supervisor e perfis acima) e nos planos do sistema.
- Apagar SOMENTE os registros marcados como TESTE, mostrando a lista antes, mantendo o usuário ADMINISTRADOR principal, os corretores reais da equipe e todos os dados reais já cadastrados.

---
# BUG — Novo orçamento: campo VALOR apagado continua calculando com o valor antigo
Etapa 1 = DIAGNÓSTICO com dados (sem alterar código) → relatório → aguardar aprovação; Etapa 2 = correção. Não alterar REGRAS de cálculo (desconto promocional do Botânico substituído e nunca somado, Ato Urba/Ato Imob, parcelamento da entrada, dia de vencimento), roleta nem escala. Os valores do Botânico e do Unique com dados conhecidos devem ficar idênticos antes/depois. Web, PWA e app (o campo de moeda brasileiro já foi corrigido numa rodada antiga — ver se foi essa máscara).
Pedido do usuário, verbatim:
PROBLEMA
- Na tela de NOVO ORÇAMENTO, depois de informar um valor no campo VALOR e sair do campo, a tela fica "suja": os cálculos continuam aparecendo com o valor antigo mesmo depois que o valor foi APAGADO do campo. O campo está vazio, mas a simulação segue calculando como se o valor ainda existisse.
1. DIAGNÓSTICO PRIMEIRO (mostrar com dados antes de corrigir)
- Reproduzir o erro e mostrar, passo a passo: valor digitado → o que fica guardado internamente (estado/variável usada no cálculo) → valor apagado → o que fica guardado internamente → o que o cálculo usou e o que a tela mostrou.
- Verificar e informar qual destas é a causa (ou outra): a máscara de moeda mostra o campo vazio, mas o valor numérico interno continua com o valor anterior; campo vazio ("" ou "R$ ") convertido para o valor anterior, para NaN ou ignorado, em vez de zero/nulo; o recálculo só roda quando há um número válido e, com o campo vazio, a tela não é atualizada (fica o último resultado); recálculo ao sair do campo (onBlur) usando o valor antigo (atraso/debounce ou estado ainda não atualizado); resultados guardados em cache/memória que não são limpos; diferença entre computador, PWA e app.
- Verificar se os OUTROS campos numéricos do orçamento (entrada, desconto, parcelas, taxas, datas que influenciam o cálculo) têm o mesmo problema ao serem apagados, e informar.
2. CORREÇÃO
- O cálculo deve usar SEMPRE o valor que está no campo NAQUELE MOMENTO: ao alterar, apagar ou sair do campo, recalcular na hora.
- Campo VALOR vazio → LIMPAR todos os resultados que dependem dele (entrada, parcelas, saldo, totais, financiamento etc.), mostrando "—" e a mensagem "Informe o valor para calcular", sem nenhum resultado antigo na tela.
- Campo vazio nunca pode virar o valor anterior nem "NaN"/"R$ NaN" na tela.
- Aplicar a mesma correção aos demais campos numéricos do orçamento que tiverem o mesmo problema.
- Não permitir SALVAR/IMPRIMIR/GERAR PROPOSTA com o valor vazio (mensagem clara).
- Não alterar as regras de cálculo – apenas garantir que o cálculo use os valores atuais dos campos.
Testes (com leads e orçamentos de TESTE): digitar valor → sair → resultados corretos; apagar → sair → todos limpos com "—" e a mensagem; digitar outro valor → recalculado; apagar e digitar rapidamente várias vezes → sempre igual ao campo; mesmo teste com entrada, desconto e parcelas; salvar/imprimir com valor vazio → bloqueado com mensagem; Botânico e Unique com valores conhecidos → mesmos resultados de antes; computador, PWA e app; regressão passando.
FINALIZAÇÃO: sem mudança de permissões; apagar SOMENTE registros TESTE, mostrando a lista antes.

---
# NOVA RODADA — Escala: excluir ofertas de plantão do corretor removido + exclusão de oferta pelos gerentes
Restrições: não mexer na roleta nem nas regras de geração da escala; 142 testes de regressão passando (acrescentar estes casos ao conjunto fixo); só dados TESTE; nenhum aviso real a corretores reais. Diretor = Gerente Administrativo. Produção é outro banco: para as ofertas órfãs que já existem, criar uma forma de o Administrador ver a lista e confirmar a exclusão na produção (no preview, mostrar a lista encontrada).
Pedido do usuário, verbatim:
1. ESCALA – EXCLUIR AS OFERTAS DE PLANTÃO DO CORRETOR REMOVIDO DA ESCALA
- Quando um corretor for REMOVIDO da escala e tiver colocado OFERTAS dos seus plantões (oferta/troca/repasse de plantão), EXCLUIR TODAS as ofertas dele ligadas aos plantões dos quais saiu.
- Vale para todas as formas de remoção: retirado ou substituído de um plantão (edição manual da escala) → excluir as ofertas daquele plantão; removido da escala inteira / desmarcado como participante do plantão → excluir todas as ofertas dele nessa escala; corretor inativado/desligado → excluir todas as ofertas dele em todas as escalas; regeração da escala em que ele não ficou mais nos plantões ofertados → excluir as ofertas desses plantões.
- Ofertas EM ANDAMENTO (algum corretor já pediu para assumir, aguardando aprovação) também são excluídas: avisar os corretores interessados (push + painel): "A oferta do plantão de [dd/mm] [turno] no [local] foi cancelada porque [corretor] não está mais nesse plantão."
- As ofertas excluídas somem da lista de ofertas/trocas de todos os usuários; manter apenas o registro no histórico da escala (oferta, quem ofertou, data e motivo "corretor removido da escala"), sem aparecer como oferta ativa.
- Ofertas de outros corretores e trocas JÁ APROVADAS antes da remoção não são alteradas.
- Aplicar também ao que JÁ EXISTE: localizar as ofertas ativas de corretores que não estão mais nos plantões ofertados, me mostrar a lista e excluir.
2. OFERTA DE TROCA DE PLANTÃO – EXCLUSÃO PELOS GERENTES
- Quando entrar uma OFERTA DE TROCA DE PLANTÃO, os GERENTES (Gerente, Gerente Administrativo/Diretor e Administrador) podem EXCLUIR a oferta.
- AVISO AOS GERENTES: ao entrar uma nova oferta, avisar os gerentes (central de notificações, prioridade NORMAL): "[Corretor] ofertou o plantão de [dd/mm] [turno] no [local]", com os botões "VER" e "EXCLUIR OFERTA".
- Onde excluir: na própria notificação, na lista de ofertas/trocas de plantão e na grade da escala (no plantão ofertado), com o botão "EXCLUIR OFERTA" visível somente para os gerentes.
- Ao excluir: pedir confirmação e MOTIVO (obrigatório, ex.: "plantão estratégico", "oferta fora do prazo", "corretor deve cumprir o plantão", outro).
- Depois de excluída: a oferta some da lista de todos; o plantão continua com o corretor que ofertou; avisar o corretor que ofertou (push + painel): "Sua oferta do plantão de [dd/mm] [turno] no [local] foi excluída por [gerente]. Motivo: [motivo]"; se algum corretor já tinha pedido para assumir, avisar também: "A oferta do plantão de [dd/mm] [turno] no [local] foi cancelada pela gerência."; registrar no histórico da escala (oferta, quem ofertou, quem excluiu, data/hora e motivo).
- Trocas JÁ APROVADAS não podem ser excluídas por essa rotina (mostrar a mensagem "Troca já aprovada – para desfazer, use a edição manual da escala").
- O corretor continua podendo cancelar a própria oferta enquanto ela não for aceita (regra atual).
Testes (com escalas, corretores e ofertas de TESTE):
- Item 1: corretor oferta 2 plantões → é retirado de 1 deles na edição manual → só a oferta desse plantão é excluída; removido da escala inteira → todas as ofertas dele na escala excluídas; inativado → ofertas em todas as escalas excluídas; oferta com outro corretor aguardando aprovação → excluída e o interessado avisado; ofertas de outros corretores e trocas já aprovadas → inalteradas; ofertas órfãs existentes → listadas e excluídas.
- Item 2: corretor cria oferta → gerentes avisados com "Ver" e "Excluir oferta"; gerente exclui com motivo → oferta some, plantão continua com o corretor, corretor avisado com o motivo, interessado avisado, histórico registrado; tentar excluir sem motivo → não permite; corretor e supervisor não veem o botão; troca já aprovada → não exclui, com a mensagem.
- Testes automáticos de regressão passando; roleta, escala e demais rotinas funcionando exatamente como antes.
FINALIZAÇÃO: perfis de acesso (excluir oferta: Gerente, Gerente Administrativo/Diretor e Administrador; avisos de oferta cancelada/excluída para os corretores envolvidos; aviso de nova oferta para os gerentes); apagar SOMENTE registros TESTE, mostrando a lista antes.

---
# NOVA RODADA — PROPOSTA: ALTERAÇÃO, EDITAR/EXCLUIR NA LINHA E CANCELAMENTO
IMPORTANTE: PRIMEIRO apenas DIAGNÓSTICO. Mostrar o fluxo de status atual da proposta e qual é o status imediatamente ANTERIOR a "Aprovada pela construtora". NÃO implementar até o usuário aprovar.

Pedido do usuário (verbatim):
"No sistema Imobi360, faça o seguinte ajuste (alterar SOMENTE o que está descrito abaixo; não mexer em nenhuma outra rotina, principalmente na roleta, na escala e nas regras de cálculo da proposta):
PROPOSTA – ALTERAÇÃO (VOLTA AO STATUS ANTERIOR À APROVAÇÃO DA CONSTRUTORA), LINKS EDITAR/EXCLUIR NA LINHA E CANCELAMENTO
ANTES DE IMPLEMENTAR
- Me mostrar o FLUXO DE STATUS atual da proposta (ex.: Rascunho → Emitida → Enviada à construtora/Aguardando aprovação → Aprovada pela construtora → Contrato → Vendida/Cancelada), indicando qual é o status imediatamente ANTERIOR a "Aprovada pela construtora", que será usado nesta rotina.
ALTERAR PROPOSTA
- Incluir a rotina "ALTERAR PROPOSTA" (acessada pelo link EDITAR na linha da proposta e também na tela da proposta).
- Ao alterar, abrir a proposta para edição com todos os campos atuais preenchidos (cliente, produto/lote, valores, descontos, entrada, parcelamento, datas, condições), recalculando com as MESMAS regras de cálculo já existentes.
- MOTIVO DA ALTERAÇÃO obrigatório (ex.: mudança de lote, condição de pagamento, valor de entrada, datas, correção de dados, outro).
- Ao SALVAR a alteração:
  - se a proposta já estava APROVADA PELA CONSTRUTORA (ou em qualquer status depois do envio), ela VOLTA para o STATUS ANTERIOR À APROVAÇÃO DA CONSTRUTORA (ex.: "Aguardando aprovação da construtora"), perdendo a aprovação anterior, e precisa ser aprovada de novo;
  - se ainda não tinha sido aprovada, continua no status em que estava;
  - avisar (push + painel) o Gerente, o Gerente Administrativo/Diretor e o responsável pela aprovação junto à construtora: "Proposta [número] de [cliente] foi ALTERADA por [usuário] e voltou para aprovação. Motivo: [motivo]";
  - avisar o corretor responsável, se a alteração foi feita por outra pessoa.
- VERSÕES: cada alteração gera uma nova VERSÃO da proposta (v1, v2, v3…), mantendo as anteriores para consulta, com a comparação "ANTES × DEPOIS" destacando os campos alterados, quem alterou, data/hora e motivo.
- DOCUMENTOS: os PDFs da proposta/pré-contrato da versão anterior ficam marcados como "SUBSTITUÍDO – versão [n]"; a nova versão gera os documentos novos (mesmo layout atual, sem logotipos no pré-contrato).
- COBRANÇAS (Asaas – boletos/Pix): se a proposta já tiver cobranças geradas:
  - cobranças NÃO PAGAS afetadas pela alteração → avisar e oferecer "Cancelar e gerar novamente" após a nova aprovação;
  - cobranças JÁ PAGAS → não podem ser alteradas; mostrar o aviso e manter o valor pago abatido na nova versão;
  - nunca cancelar cobrança automaticamente sem a confirmação do usuário.
- BLOQUEIOS:
  - proposta com CONTRATO ASSINADO / VENDIDA ou CANCELADA → não pode ser alterada por essa rotina (mensagem: "Proposta com contrato assinado – alteração somente pelo Administrador, com motivo");
  - enquanto estiver em alteração (não salva), outra pessoa não consegue editar a mesma proposta ao mesmo tempo.
LINKS DE AÇÃO NA LINHA DA PROPOSTA
- Na LISTA DE PROPOSTAS (e na lista de propostas da ficha do lead), incluir na própria LINHA de cada proposta os links/ícones de ação: "EDITAR" e "EXCLUIR" (junto com os que já existem, ex.: ver/imprimir).
- EDITAR: abre a rotina de ALTERAR PROPOSTA descrita acima.
- EXCLUIR:
  - permitido somente para propostas que ainda NÃO foram aprovadas pela construtora (ex.: Rascunho, Emitida, Aguardando aprovação) e SEM nenhuma cobrança PAGA;
  - pedir confirmação e MOTIVO obrigatório;
  - se houver cobranças (boletos/Pix) NÃO PAGAS, mostrar a lista e cancelá-las somente com a confirmação do usuário;
  - exclusão LÓGICA: a proposta some das listas, mas fica registrada no histórico do lead (número, valores, quem excluiu, data/hora e motivo); o lote/unidade reservado pela proposta (se houver) volta a ficar disponível;
  - proposta APROVADA, com cobrança paga, com contrato assinado ou vendida → o link EXCLUIR aparece desabilitado, com a dica: "Não é possível excluir – use Cancelar proposta (Gerente) ou Editar".
- CANCELAR PROPOSTA (somente Gerente, Gerente Administrativo/Diretor e Administrador): para propostas aprovadas que não podem ser excluídas → status "CANCELADA" com motivo obrigatório, mantendo tudo no histórico; cobranças não pagas canceladas somente com confirmação; lote reservado volta a ficar disponível; avisar o corretor responsável.
- Os links aparecem conforme o perfil: Corretor vê Editar/Excluir apenas nas SUAS propostas; perfis acima, nas propostas que já podem ver.
- No celular, as ações ficam num menu "⋮" na linha da proposta.
HISTÓRICO
- Histórico da proposta e do lead com todas as alterações, versões, exclusões, cancelamentos e mudanças de status (quem, quando e motivo).
Testes (com leads, propostas e cobranças de TESTE):
- Lista de propostas → linha com Editar e Excluir (no celular, no menu "⋮").
- Proposta aprovada pela construtora → Editar → alterar a entrada com motivo → volta ao status anterior à aprovação, nova versão v2, comparação antes × depois, avisos enviados, PDF anterior marcado como substituído.
- Aprovar a v2 → status aprovado novamente; editar de novo → v3 e volta para aprovação.
- Proposta ainda não aprovada → editar → continua no mesmo status, com nova versão.
- Editar ou excluir sem motivo → não permite.
- Proposta com boleto não pago → na edição oferece cancelar e gerar novamente (só com confirmação); com parcela paga → valor pago mantido e abatido.
- Excluir proposta emitida sem cobrança, com motivo → some da lista, fica no histórico do lead e o lote reservado volta a ficar disponível.
- Excluir proposta com boleto não pago → lista os boletos e cancela só com confirmação.
- Proposta aprovada ou com cobrança paga → Excluir desabilitado com a dica; Gerente usa "Cancelar proposta" com motivo → status Cancelada, lote liberado e corretor avisado.
- Proposta com contrato assinado → edição bloqueada para corretor e gerente; Administrador altera com motivo.
- Duas pessoas tentando alterar ao mesmo tempo → a segunda é bloqueada.
- Corretor não vê ações nas propostas de outros corretores.
- Conferir que os cálculos da nova versão seguem exatamente as regras atuais (Botânico, Unique: Ato Urba/Ato Imob, entrada parcelada, dia de vencimento).
- Testes automáticos de regressão passando; roleta, escala e demais rotinas funcionando exatamente como antes.
FINALIZAÇÃO
- Incluir as novas funções nos perfis de acesso (Editar/Excluir na linha da proposta para o Corretor responsável – só as suas – e perfis acima; Cancelar proposta para Gerente, Gerente Administrativo/Diretor e Administrador; alteração de proposta com contrato assinado somente para o Administrador; avisos para Gerente, Gerente Administrativo/Diretor e responsável pela aprovação) e nos planos do sistema.
- Apagar SOMENTE os registros marcados como TESTE, mostrando a lista antes, mantendo o usuário ADMINISTRADOR principal, os corretores reais da equipe e todos os dados reais já cadastrados."

DECISÕES DO USUÁRIO (após diagnóstico):
- Proposta alterada depois de emitida, assinada ou aprovada → volta para "Aguardando aprovação".
- "Contrato assinado" (só Administrador altera, com motivo) = somente "Aprovada pela loteadora" e "Cancelada".
- Cancelamento de boletos não pagos passa a exigir confirmação do usuário (não automático).

---
# NOVA RODADA — LINK DE CADASTRO (CAMPOS, 48H, BASE TEMPORÁRIA), DETALHAMENTO DOS AMBIENTES NA AVALIAÇÃO, IMPRESSÃO DO ORÇAMENTO
(Rodada anterior de Proposta – alterar/excluir/cancelar – já concluída.)
Pedido do usuário (verbatim):

No sistema Imobi360, faça os seguintes ajustes (alterar SOMENTE o que está descrito abaixo; não mexer em nenhuma outra rotina, principalmente na roleta e na escala):
1. LINK DE CADASTRO ENVIADO AO CLIENTE – CAMPOS PERSONALIZÁVEIS, VALIDADE DE 48 HORAS E BASE TEMPORÁRIA
Vale para TODOS os links de cadastro enviados a clientes (autocadastro, cadastramento do proprietário de imóveis de terceiros e qualquer outro link público de cadastro).
ESCOLHA DOS CAMPOS AO ENVIAR (MARCAR/DESMARCAR)
- Ao clicar no link/botão de ENVIO AO CLIENTE, abrir antes a tela "CAMPOS DO FORMULÁRIO", mostrando TODOS os campos hoje usados no cadastro (ex.: nome completo, CPF, RG, data de nascimento, estado civil, dados do cônjuge, profissão, renda, endereço, telefone, e-mail, documentos/fotos – RG, CPF, comprovante de residência, comprovante de renda, certidão de casamento etc.), cada um com um CHECK para MARCAR ou DESMARCAR.
- Somente os campos MARCADOS aparecem no formulário que o cliente vai preencher.
- Para cada campo marcado, permitir também definir se é OBRIGATÓRIO ou OPCIONAL para o cliente.
- Campos mínimos fixos (não podem ser desmarcados): nome completo e telefone.
- MODELOS: como cada empresa/construtora pede um modelo diferente de informações, permitir SALVAR a seleção como MODELO (ex.: "Modelo Construtora X", "Modelo Unique", "Modelo Proprietário") e escolher o modelo na hora do envio (os campos vêm marcados conforme o modelo e ainda podem ser ajustados só para aquele envio).
  - Modelos da empresa: criados por Gerente, Gerente Administrativo/Diretor e Administrador, disponíveis para todos; um modelo pode ser definido como PADRÃO por tipo de link e/ou por produto.
  - O corretor pode ajustar os campos no envio, mas não altera os modelos da empresa.
- Depois da escolha, seguir para o envio normal já existente (copiar, WhatsApp, e-mail, QR code).
VALIDADE DE 48 HORAS E ENCERRAMENTO NO RETORNO
- O link enviado ao cliente vale por 48 HORAS (parâmetro em Configurações, padrão 48h), contadas do envio.
- Mostrar na tela de envio/status o tempo restante ("expira em 31h") e, no formulário do cliente, a data/hora de validade.
- Se o cliente ENVIAR (retornar) o formulário ANTES do prazo → o link é ENCERRADO NA HORA (deixa de funcionar), sem esperar a inclusão do cliente na base.
- Se passar das 48 horas sem retorno → o link EXPIRA; ao abrir, mostrar: "Este link expirou. Solicite um novo link ao seu corretor." – sem mostrar nenhum dado.
- Link encerrado ou expirado nunca mostra dados do cliente; o corretor pode gerar um NOVO link a qualquer momento (o anterior continua sem funcionar).
- Avisar o corretor (push + painel): quando o cliente enviar o formulário ("[cliente] enviou o cadastro") e quando faltar 6 horas para expirar sem retorno.
BASE TEMPORÁRIA ("CADASTROS RECEBIDOS") E TRATAMENTO
- Assim que o cliente enviar, as informações (dados e arquivos) são gravadas numa BASE TEMPORÁRIA, separada da base de clientes: tela "CADASTROS RECEBIDOS – AGUARDANDO TRATAMENTO", com data/hora de recebimento, corretor, tipo de link, modelo usado e status.
- TRATAMENTO (corretor responsável e perfis acima):
  - conferir os dados e documentos, corrigir o que for preciso;
  - o sistema verifica se já existe cliente com o mesmo CPF/telefone e mostra as diferenças, permitindo ATUALIZAR o cliente existente ou criar um novo;
  - "CONVERTER EM CLIENTE" → os dados e arquivos vão para a base de clientes (cliente/lead/proprietário ligado ao processo de origem) e são APAGADOS DA BASE TEMPORÁRIA (deixam de existir lá);
  - "DESCARTAR" (motivo obrigatório) → os dados e arquivos são APAGADOS da base temporária.
- No histórico do cliente fica registrado apenas: link enviado, campos/modelo usados, recebido em, tratado por, convertido/descartado em – sem cópia dos dados na base temporária.
- Cadastros sem tratamento: lembrete ao corretor após 2 dias e ao Gerente após 5 dias; após 30 dias (parâmetro) sem tratamento, apagar automaticamente da base temporária, com aviso prévio de 7 dias ao corretor e ao Gerente (proteção de dados).
- Ajustar a regra atual "o link deixa de existir após a inclusão do cliente na base": agora o link é encerrado no RETORNO do cliente (ou na expiração de 48h), e a inclusão na base acontece somente no tratamento.
- O ACEITE DA LGPD já existente continua obrigatório no formulário e é levado junto para o cliente na conversão.
2. AVALIAÇÃO – DETALHAMENTO DOS AMBIENTES (ACABAMENTOS E ITENS POR CÔMODO)
COMO FUNCIONA
- Na FICHA DE AVALIAÇÃO, em cada linha de ambiente (ex.: Quarto 1, Quarto 2, Suíte master, Cozinha), incluir o botão "DETALHAR" (ícone ▼) que abre o painel de DETALHES daquele ambiente, podendo ser preenchido ANTES ou DEPOIS do cadastro das fotos.
- Todas as respostas por LISTA DE ESCOLHA ou CHECK (rápido no celular), com campo de observação em cada ambiente.
- As listas de opções ficam num cadastro editável (Configurações → Avaliação → Opções), para o Administrador/Gerente Administrativo/Diretor incluir ou retirar opções.
- Nada obrigatório (exceto o já existente), para não travar a visita; mostrar o percentual preenchido de cada ambiente ("Detalhes 70%").
- Funciona sem internet como o restante da ficha.
CAMPOS COMUNS A TODOS OS AMBIENTES
- PISO (lista): Porcelanato, Cerâmica, Laminado, Vinílico, Madeira/Taco, Ardósia, Granito, Mármore, Cimento queimado, Carpete, Outro.
- PAREDE (lista): Pintura, Textura, Cerâmica, Porcelanato, Papel de parede, Ripado/Madeira, Outro.
- TETO/FORRO (lista): Laje, Gesso/rebaixado, Gesso com sanca, PVC, Madeira, Sem forro.
- AR-CONDICIONADO: Não / Instalado / Só infraestrutura.
- ILUMINAÇÃO: Comum / LED – spots/embutida.
- ESQUADRIAS/JANELAS (lista): Alumínio, Vidro temperado, Madeira, PVC, Ferro.
- ESTADO DO AMBIENTE: Novo, Bom, Regular, Precisa de reforma.
- ÁREA APROXIMADA (m², opcional).
QUARTO
- ARMÁRIO: Planejado / Embutido simples / Sem armário.
- Check "É SUÍTE" → abre: BANHEIRO DA SUÍTE (mesmos detalhes do Banheiro, abaixo) e CLOSET (Não / Aberto / Fechado).
- VARANDA/SACADA: Sim/Não.
BANHEIRO (SOCIAL, DA SUÍTE E LAVABO – mesmo tratamento)
- ARMÁRIO/GABINETE: Planejado / Simples / Sem armário.
- BOX: Vidro temperado / Acrílico / Ausente.
- BANHEIRA: Não tem / Uma pessoa / Duas pessoas / Jacuzzi-hidromassagem.
- BANCADA (lista): Granito, Mármore, Porcelanato, Quartzo/Silestone, Ardósia, Louça, Outro.
- REVESTIMENTO DO PISO (lista de pisos) e REVESTIMENTO DA PAREDE (lista) + ALTURA: Até o teto / Meia parede / Só área do box.
- AQUECIMENTO DO CHUVEIRO: Elétrico / Gás / Solar / Aquecedor central.
- Checks: ducha higiênica, nichos, espelho, ventilação natural (janela).
COZINHA
- ARMÁRIOS: Planejados / Simples / Sem armários.
- Checks: PANELEIRO/torre quente, FORNO EMBUTIDO, COIFA/depurador, ILHA ou PENÍNSULA, eletrodomésticos inclusos (descrever).
- PIA/CUBA: Inox / Granito / Louça / Esculpida na bancada; Simples / Dupla.
- COOKTOP: Não / Gás / Indução / Elétrico.
- BANCADA (lista): Granito, Ardósia, Cerâmica, Porcelanato, Mármore, Quartzo/Silestone, Inox, Outro.
- REVESTIMENTO DO PISO e REVESTIMENTO DA PAREDE (lista) + ALTURA: Até o teto / Meia parede / Só faixa da bancada.
- Ponto de gás: Encanado / Botijão / Não tem.
SALAS (TV, ESTAR, JANTAR) E HALL
- PAINEL PARA TV planejado: Sim/Não; RACK planejado: Sim/Não.
- Checks: rebaixamento/sanca, lareira, home theater/infra de som, porta de vidro para varanda.
LAVANDERIA
- ARMÁRIOS planejados: Sim/Não; TANQUE: Louça / Inox / Granito / Sintético; Coberta/Descoberta; check área de serviço com banheiro de serviço.
VARANDA / ÁREA GOURMET
- CHURRASQUEIRA: Não / Alvenaria / Pré-moldada / Elétrica / A gás; checks: pia, bancada (lista), forno de pizza, fechamento em vidro.
ÁREA DE LAZER
- PISCINA: Não / Alvenaria / Fibra / Vinil + checks aquecida, com hidro/cascata; checks: sauna, espaço gourmet, playground, quadra, jardim.
GARAGEM
- Coberta / Descoberta / Parcialmente coberta; PORTÃO: Automático / Manual; piso (lista).
QUINTAL
- Checks: gramado, pavimentado, jardim, árvores frutíferas, horta, canil.
ESCRITÓRIO
- Estante/armário planejado: Sim/Não; bancada/mesa planejada: Sim/Não.
SEGUNDA CASA
- Quantidade de quartos, banheiros e cozinha (sim/não), estado e observação.
ITENS GERAIS DO IMÓVEL (bloco novo, abaixo dos campos do imóvel)
- ÁGUA QUENTE: Elétrica / Gás / Solar / Não tem.
- ENERGIA SOLAR fotovoltaica: Sim (kWp, se souber) / Não.
- ÁGUA: Caixa d'água (capacidade), cisterna, poço artesiano.
- SEGURANÇA (checks): muro, cerca elétrica, concertina, câmeras, alarme, interfone/videoporteiro, portão eletrônico.
- TELHADO: Cerâmica / Fibrocimento / Metálico-sanduíche / Laje impermeabilizada; estado (Bom / Precisa revisão).
- POSIÇÃO SOLAR: Nascente / Poente / Norte / Sul.
- PROBLEMAS ENCONTRADOS (checks): infiltração/umidade, rachaduras/trincas, mofo, problema elétrico, problema hidráulico, cupim (com observação e fotos) – exibidos em destaque no PDF.
- MOBILIADO: Não / Semimobiliado / Mobiliado (descrever o que fica).
- APARTAMENTO/CONDOMÍNIO (quando o tipo for Apartamento ou em condomínio): andar, elevador (sim/não), valor do condomínio, portaria 24h, áreas comuns.
- IPTU anual (R$, opcional).
- ACESSIBILIDADE: imóvel térreo/sem escadas, rampas, banheiro adaptado.
USO DAS INFORMAÇÕES
- PDF DA AVALIAÇÃO: mostrar os detalhes de cada ambiente junto das fotos dele (em formato resumido, só o que foi preenchido) e o bloco de Itens gerais e Problemas encontrados.
- A DESCRIÇÃO sugerida do imóvel (Imóveis de terceiros) passa a usar os destaques (ex.: "Casa 3 quartos (1 suíte com hidro), cozinha planejada com cooktop, porcelanato, energia solar").
- Perfil do imóvel e dados preparados para o site incluem os detalhes (sem dados do proprietário).
3. IMPRESSÃO DO ORÇAMENTO – VALIDADE E ORDEM DO PLANO DE PAGAMENTO
(somente a impressão/PDF e a exibição do orçamento; NÃO alterar nenhuma regra de cálculo)
VALIDADE
- Na impressão do orçamento, o PRAZO DE VALIDADE passa a ser o ÚLTIMO DIA DO MÊS da emissão (ex.: emitido em 10/12/2026 → "Válido até 31/12/2026"; emitido em 05/02/2027 → "Válido até 28/02/2027", considerando ano bissexto).
- Mostrar a mesma validade na tela do orçamento e no histórico.
ORDEM E DESCRIÇÃO DO PLANO DE PAGAMENTO
- No PLANO DE PAGAMENTO, INVERTER a ordem: o PLANO FÁCIL aparece ANTES do FINANCIAMENTO.
- PLANO FÁCIL: ao lado do título, mostrar o período e a descrição: "PLANO FÁCIL (1 a 24 meses) – Parcelas fixas".
- FINANCIAMENTO: logo depois, mostrando o período que respeita o plano do orçamento, do mês 25 até a ÚLTIMA parcela: ex.: "FINANCIAMENTO (25 a 156 meses)" quando o plano for em 156x.
- Os períodos são calculados a partir do plano do orçamento (não fixos no texto): se o Plano Fácil do produto tiver outra quantidade de meses, mostrar "(1 a [N] meses)" e o financiamento "([N+1] a [total] meses)".
- Valores, quantidade e datas das parcelas continuam exatamente como hoje – só muda a ordem de exibição e as descrições.
- Aplicar no orçamento impresso simplificado e no completo, no PDF e na tela.
Testes (com clientes, links, modelos, cadastros, avaliações, opções e orçamentos de TESTE):
- Item 1:
  - clicar em enviar → tela com todos os campos marcáveis; desmarcar RG e renda → formulário do cliente sem esses campos; nome e telefone não podem ser desmarcados; marcar campo como opcional → cliente consegue enviar sem ele;
  - Gerente cria "Modelo Construtora X" e define como padrão do Unique → no envio de um lead do Unique os campos vêm conforme o modelo; corretor ajusta só para aquele envio sem alterar o modelo;
  - cliente envia em 2 horas → link encerrado na hora; abrir de novo → mensagem sem dados; corretor avisado;
  - link sem retorno → aviso ao corretor faltando 6h; após 48h → mensagem de expirado; gerar novo link → funciona;
  - cadastro recebido aparece em "Cadastros recebidos"; converter em cliente → vai para a base de clientes e some da base temporária; cliente já existente pelo CPF → mostra diferenças e permite atualizar; descartar com motivo → apagado;
  - simular 2, 5 e 23/30 dias sem tratamento → lembretes, aviso prévio e exclusão automática;
  - testar no computador, PWA, app e no celular do cliente.
- Item 2:
  - Quarto → Detalhar → armário planejado, piso porcelanato; marcar "É suíte" → abre banheiro da suíte (box vidro, banheira jacuzzi, bancada granito, revestimento até o teto) e closet;
  - banheiro social com o mesmo tratamento; lavabo idem;
  - cozinha → armários planejados, paneleiro, cooktop a gás, bancada em ardósia, pia inox dupla, revestimento meia parede;
  - sala → painel e rack planejados; área gourmet com churrasqueira; piscina aquecida;
  - itens gerais e problemas encontrados (infiltração com foto) preenchidos;
  - preencher detalhes antes e depois das fotos → ambos funcionam; percentual de preenchimento por ambiente;
  - modo avião → detalhes salvos e sincronizados depois;
  - PDF com detalhes por ambiente, itens gerais e problemas em destaque; descrição sugerida com os destaques;
  - Administrador inclui nova opção de piso → aparece na lista.
- Item 3:
  - orçamento emitido no dia 10 → "Válido até" o último dia do mesmo mês; emitido em fevereiro → 28 ou 29 conforme o ano;
  - orçamento em 156x → "Plano Fácil (1 a 24 meses) – Parcelas fixas" aparece primeiro; depois "Financiamento (25 a 156 meses)";
  - plano com outro total (ex.: 120x) → "Financiamento (25 a 120 meses)";
  - valores e datas das parcelas idênticos aos de antes; simplificado e completo, PDF e tela.
- Testes automáticos de regressão passando; roleta, escala e demais rotinas funcionando exatamente como antes.
FINALIZAÇÃO
- Incluir as novas funções nos perfis de acesso (escolha de campos no envio para quem já envia links; modelos da empresa – criar/editar para Gerente, Gerente Administrativo/Diretor e Administrador, usar para todos; Cadastros recebidos e tratamento para o corretor responsável – só os seus – e perfis acima; parâmetros de validade do link e prazo da base temporária para Gerente Administrativo/Diretor e Administrador; detalhamento dos ambientes para Corretor e perfis acima; cadastro das opções da avaliação para Gerente Administrativo/Diretor e Administrador; impressão do orçamento sem mudança de permissões) e nos planos do sistema.
- Apagar SOMENTE os registros marcados como TESTE, mostrando a lista antes, mantendo o usuário ADMINISTRADOR principal, os corretores reais da equipe e todos os dados reais já cadastrados.

---
# NOVA RODADA — MIGRAÇÃO DO APLICATIVO PARA PWA (SEM APK), EM ETAPAS
(Rodada anterior — link de cadastro / detalhamento dos ambientes / impressão do orçamento — concluída.)
EXECUTAR UMA ETAPA POR VEZ. Ao fim de cada etapa: testes da etapa + regressão (142), relatório da etapa, e AGUARDAR o usuário responder "CONTINUAR". Começar pela ETAPA 1 (somente diagnóstico).

Pedido do usuário (verbatim):
No sistema Imobi360, faça a MIGRAÇÃO DO APLICATIVO PARA PWA (sem APK), EM ETAPAS (alterar SOMENTE o que está descrito; não mexer em nenhuma outra rotina, principalmente na roleta e na escala).
REGRAS DE EXECUÇÃO
- Executar uma etapa por vez; ao final de cada etapa: rodar os testes da etapa e os TESTES AUTOMÁTICOS DE REGRESSÃO, apresentar o RELATÓRIO DA ETAPA (o que foi feito, provas dos testes, problemas e pendências) e AGUARDAR eu responder "CONTINUAR".
- Como o APK ainda não está em uso pela equipe, NÃO haverá período de transição: o aplicativo passa a ser somente o PWA (celular e computador).
ETAPA 1 – DIAGNÓSTICO DO PWA ATUAL
- Me mostrar o que o PWA já tem e o que falta, item por item: instalação no celular e no computador (manifest, ícone, nome, tela de abertura), funcionamento sem internet (service worker), notificações push (Android, iPhone, Windows e Mac), câmera/galeria, GPS, link do WhatsApp, compartilhamento de imagem (flyer), escolha WhatsApp × WhatsApp Business, controle de sessão (1 web + 1 celular do corretor), atualização automática de versão e IMPRESSÃO de documentos.
- Listar as funções que hoje dependem do APK e como ficarão no PWA.
ETAPA 2 – PWA COMPLETO
- INSTALAÇÃO NO CELULAR: manifest completo (nome "Imobi360", ícones, cor, tela de abertura, abre em tela cheia sem barra do navegador); botão "INSTALAR APLICATIVO" dentro do sistema (Android: instalação direta; iPhone: tela com o passo a passo ilustrado "Compartilhar → Adicionar à Tela de Início").
- INSTALAÇÃO NO COMPUTADOR: botão "INSTALAR APLICATIVO" também no computador (Chrome e Edge no Windows; Chrome e Safari no Mac), criando o atalho na área de trabalho/barra de tarefas e abrindo em janela própria; notificações push do Windows/Mac funcionando; no Firefox, mostrar a dica "Para instalar como aplicativo, use Chrome ou Edge" (o uso pelo navegador continua normal).
- NOTIFICAÇÕES PUSH: funcionando no PWA instalado no Android, no iPhone (iOS 16.4 ou superior) e no computador, com pedido de permissão em momento adequado e explicação; na central de notificações, mostrar o status "Notificações ativas neste aparelho" e o botão "Enviar notificação de teste". Avisar o Gerente quando um corretor estiver sem notificações ativas em nenhum aparelho (para não perder aviso de plantão e lead da roleta).
- SEM INTERNET: a ficha de avaliação e as fotos continuam salvas no aparelho e sincronizadas depois; pedir armazenamento PERSISTENTE ao navegador; se houver avaliação NÃO SINCRONIZADA, mostrar alerta fixo "Você tem [N] avaliação(ões) não enviada(s) – conecte-se à internet" e avisar o corretor por push enquanto houver pendência (proteção contra o iPhone apagar dados de apps pouco usados).
- IMPRESSÃO: todos os documentos que hoje são impressos (orçamento simplificado e completo, proposta, pré-contrato, contrato de intermediação, PDF da avaliação, autorização de venda e demais) devem imprimir normalmente pelo PWA instalado e pelo navegador, abrindo a janela de impressão do sistema com as impressoras instaladas no computador (USB, rede, Wi-Fi), com o layout idêntico ao atual (tamanho A4, margens, quebras de página, sem cortar conteúdo) e opção de salvar em PDF.
- ATUALIZAÇÃO: ao publicar nova versão, o PWA atualiza sozinho ("Nova versão disponível – Atualizar") e mostra as Novidades da versão.
- Ícone com contador (badge) de notificações não lidas, onde o aparelho permitir.
ETAPA 3 – AJUSTES DE FUNÇÕES QUE DEPENDIAM DO APK
- WHATSAPP × WHATSAPP BUSINESS: no PWA não é possível detectar qual está instalado; no primeiro acesso pelo PWA, pedir ao corretor que escolha qual usa (usar a opção que já existe nas configurações).
- FLYER NO FOLLOW-UP: no PWA, usar o compartilhamento nativo do celular para enviar a imagem (o corretor escolhe a conversa do cliente) e, em seguida, o botão "ENVIAR TEXTO" abrindo a conversa do cliente com o texto pronto – mantendo o guia de 2 passos (1 Flyer → 2 Texto).
- CONTROLE DE SESSÃO: o PWA instalado no CELULAR conta como acesso de CELULAR; o PWA instalado no COMPUTADOR e o navegador do computador contam como acesso WEB, na regra do corretor "1 acesso web + 1 celular". Testar para o corretor não ser derrubado ao usar o PWA.
- CÂMERA, GALERIA E GPS: funcionando no PWA no Android e no iPhone (permissões com explicação).
ETAPA 4 – ENCERRAR O APK
- Deixar de gerar e publicar APK: retirar o APK da tela de versões/publicação (a publicação passa a ser só web/PWA), mantendo o controle de versão único já existente.
- Se alguém abrir um APK antigo, mostrar apenas a tela "Este aplicativo foi substituído. Toque para instalar o Imobi360" (abrindo o PWA), sem permitir uso.
- Me informar o link do APK no Google Drive para eu retirar (se o agente não tiver acesso).
- Na tela de login e no menu "Sobre o sistema", incluir "Como instalar o Imobi360" (celular e computador) com o passo a passo.
Testes (com usuários e dados de TESTE):
- Instalar o PWA no Android e no iPhone pelo botão do sistema → abre em tela cheia com ícone e nome corretos.
- Instalar pelo Chrome/Edge no Windows → atalho na área de trabalho e barra de tarefas, abre em janela própria, notificação de teste aparece no Windows.
- Notificação de teste chegando no PWA instalado (Android, iPhone e computador); aviso de plantão e lead da roleta de teste chegando no PWA; corretor sem notificações ativas → Gerente avisado.
- Imprimir orçamento, proposta, pré-contrato, contrato e PDF da avaliação pelo PWA no computador → janela de impressão com as impressoras instaladas, layout idêntico ao atual, sem cortes; salvar em PDF funcionando; imprimir/compartilhar pelo celular funcionando.
- Avaliação em modo avião no PWA → salva; alerta de não sincronizada; voltar internet → sincroniza; push de pendência enquanto não sincroniza.
- Corretor com PWA no celular + PWA ou navegador no computador → não é derrubado; segundo celular → regra atual aplicada.
- Follow-up com flyer no PWA → compartilhamento da imagem e depois o texto, na ordem certa.
- Primeira entrada no PWA → pede escolha WhatsApp/Business.
- Publicar versão de teste → PWA mostra "Nova versão disponível" e atualiza; tela de publicação sem opção de APK.
- APK antigo aberto → tela de substituição com o link para instalar o PWA.
- Testes automáticos de regressão passando; roleta, escala e demais rotinas funcionando exatamente como antes.
FINALIZAÇÃO
- Incluir as novas funções nos perfis de acesso (instalar PWA, notificação de teste e alerta de avaliação não sincronizada para todos; aviso de corretor sem notificações para Gerente, Gerente Administrativo/Diretor e Administrador; publicação de versão somente Administrador) e nos planos do sistema.
- Apagar SOMENTE os registros marcados como TESTE, mostrando a lista antes, mantendo o usuário ADMINISTRADOR principal, os corretores reais da equipe e todos os dados reais já cadastrados.

## PWA — ETAPA 2: usuário respondeu CONTINUAR, com estas definições (verbatim):
1. iPad/tablet: manter contando como COMPUTADOR (acesso web) na regra de sessão do corretor; registrar isso como regra no código e nos testes.
2. Impressão: antes de padronizar, me diga QUAL orçamento está fora do padrão. Na padronização, manter exatamente o conteúdo e os cálculos atuais e estas regras de logotipo: PDF da avaliação e autorização de venda COM o logo da imobiliária; pré-contrato e contrato de intermediação SEM logotipos; orçamento conforme está hoje. Mostrar o antes × depois de cada documento alterado.
3. Endereço: confirme qual é o endereço de PRODUÇÃO onde a equipe vai instalar o PWA (não o de preview). O manifest, o botão "Instalar aplicativo" e o passo a passo devem usar o endereço de produção. Se o domínio for mudar no futuro, me avise agora.
4. Na Etapa 2, troque a oferta de instalação no Android que hoje manda baixar o APK pela instalação do PWA.
5. Não retirar nada relacionado ao APK nesta etapa; isso fica para a Etapa 4.
Contexto: endereço de produção conhecido = https://luh-imoveis.emergent.host (confirmar no relatório). Equipe é maioria Android: priorizar Android nos testes.
Decisões do usuário (impressão/endereço, Etapa 2):
- "Baixar PDF" no Novo orçamento: só baixar (sem aba extra), com o mesmo rodapé do IMPRIMIR.
- Botão "PDF" no detalhe e em Solicitações: usar o mesmo arquivo do IMPRIMIR, com rodapé.
- PDF da avaliação e autorização de venda: usuário pulou; aplicar o padrão recomendado (mesmo caminho de impressão do orçamento, mantendo o logo).
- Endereço de produção: fica luh-imoveis.emergent.host (sem domínio próprio).

## PWA — ETAPA 3: usuário respondeu "continuar". Executar a ETAPA 3 (Ajustes de funções que dependiam do APK) conforme descrito acima; ao final, relatório e aguardar CONTINUAR. Não retirar nada do APK (Etapa 4).

## PWA — ETAPA 4: usuário respondeu "continuar". Executar a ETAPA 4 (Encerrar o APK) conforme descrito na seção PWA, mais a FINALIZAÇÃO (perfis de acesso/planos e limpeza só de TESTE). Link do APK no Drive já informado: https://drive.google.com/drive/folders/1ZZSgz0uU4NrYQKv3s3WOpmv3iVraxUTC. Ao final, relatório.

---
# NOVA RODADA — CAPTAÇÃO DE LEADS INSTAGRAM/WHATSAPP + ROLETA LIGADA À ESCALA, EM ETAPAS
(Migração PWA concluída e publicada. Produção: https://luh-imoveis.emergent.host)
EXECUTAR UMA ETAPA POR VEZ. Começar pela ETAPA 0 — e dentro dela, PRIMEIRO o DIAGNÓSTICO (relatar e aguardar OK antes de alterar a roleta). Ao fim de cada etapa: testes + regressão + relatório (incl. o que o usuário precisa fazer na Meta) e AGUARDAR "CONTINUAR".

Pedido do usuário (verbatim):
No sistema Imobi360, implemente a CAPTAÇÃO DE LEADS PELO INSTAGRAM E PELO WHATSAPP e os ajustes da ROLETA LIGADA À ESCALA, EM ETAPAS (alterar SOMENTE o que está descrito; não mexer em nenhuma outra rotina; as ÚNICAS alterações permitidas nas regras da roleta são as da ETAPA 0 – nas demais etapas os leads novos apenas ENTRAM na roleta pelo mesmo caminho dos leads de outras origens ou vão para a TRIAGEM DO SDR).
REGRAS DE EXECUÇÃO
- Executar uma etapa por vez; ao final de cada etapa: rodar os testes da etapa e os TESTES AUTOMÁTICOS DE REGRESSÃO, apresentar o RELATÓRIO DA ETAPA (o que foi feito, provas, problemas, pendências e o que EU preciso fazer na Meta) e AGUARDAR eu responder "CONTINUAR".
- Usar SOMENTE as APIs OFICIAIS da Meta. NÃO usar soluções não oficiais de WhatsApp (conexão por QR code/WhatsApp Web, Evolution API, Z-API, WPPConnect ou similares).
- NÃO contratar nenhum serviço pago nem intermediário; se alguma parte exigir contratação ou custo, PARAR e me informar as opções e custos antes.
- Tokens, chaves e segredos da Meta NUNCA no código: guardar em configuração segura (variáveis de ambiente/segredos), visíveis só ao Administrador.
======================================================================
ETAPA 0 – ROLETA LIGADA À ESCALA: HORÁRIO DA ESCALA × FORA DO HORÁRIO, CONTADORES, BOTÃO "ESTOU NO PLANTÃO" (COM LOCALIZAÇÃO) E LEADS REPRESADOS
======================================================================
DIAGNÓSTICO PRIMEIRO
- Me mostrar como a roleta com "LIGAR À ESCALA" trata HOJE um lead que chega FORA do horário da escala (fica parado? vai para alguém? para quem?) e como funciona hoje a "presença obrigatória", com exemplos reais do log de distribuição.
DEFINIÇÃO DE HORÁRIO
- HORÁRIO DA ESCALA: o horário dos turnos CADASTRADOS na escala/local de cada produto. Exemplo: roleta do Botânico com escala das 09:00 às 18:00 → de 09:00 a 18:00 é HORÁRIO DA ESCALA; de 18:01 até 08:59 do dia seguinte é FORA DO HORÁRIO.
- Também é FORA DO HORÁRIO: dias sem plantão, datas de exclusão do local, dias sem escala publicada e intervalos entre turnos (se houver).
- A troca entre os dois modos é automática pelo horário de Brasília.
DISTRIBUIÇÃO
- DENTRO DO HORÁRIO DA ESCALA: o lead vai SOMENTE para os corretores DE PLANTÃO naquele turno QUE MARCARAM "ESTOU NO PLANTÃO" (ver abaixo), conforme a escala.
  - Se NENHUM corretor de plantão tiver marcado presença: o lead fica REPRESADO (parado, sem distribuir) na fila "LEADS REPRESADOS – [produto/local]" e os GERENTES (Gerente, Gerente Administrativo/Diretor – URGENTE) são avisados na hora: "[N] lead(s) do [produto] represado(s): ninguém do plantão marcou presença", com dois botões:
    • "LIBERAR PARA A ROLETA" → distribui os leads represados (e os próximos que chegarem enquanto ninguém do plantão marcar presença) pela ORDEM DA ROLETA, usando o contador de fora do horário, ENTRE OS DEMAIS CORRETORES DA ROLETA, EXCLUINDO o(s) corretor(es) escalado(s) naquele turno que NÃO marcaram presença (faltosos). O faltoso não recebe nenhum lead desse turno enquanto não marcar "Estou no plantão"; se marcar depois, a distribuição volta a seguir a escala normalmente a partir desse momento (os leads já liberados não voltam para ele);
    • "CONTINUAR REPRESANDO" → os leads continuam parados aguardando a presença do plantão.
  - Enquanto houver lead represado, repetir o aviso aos gerentes a cada 15 minutos (parâmetro), mostrando a quantidade e há quanto tempo o mais antigo está parado.
  - Assim que um corretor do plantão marcar "ESTOU NO PLANTÃO", os leads represados são distribuídos automaticamente para os corretores de plantão com presença marcada, na ordem da escala (sem precisar do gerente), e os gerentes são avisados.
  - No FIM DO TURNO, se ainda houver leads represados: continuam parados e os gerentes recebem o aviso para decidir ("Liberar para a roleta" ou "Continuar represando").
  - A fila de represados aparece também no Dashboard dos gerentes e na tela "Quem recebe agora?", com botão para liberar.
  - Registrar quem liberou ou manteve represado, data/hora e quantos leads.
- FORA DO HORÁRIO: o lead segue a ORDEM NORMAL DA ROLETA (sequencial ou aleatória, por rodadas, conforme configurado), entre os corretores participantes da roleta (marcados), respeitando as demais regras já existentes (indisponibilidade, inativos etc.).
- Vale para leads de TODAS as origens com produto definido (inclusive Instagram, formulários de anúncio, link de contato e número central das próximas etapas).
CONTADORES SEPARADOS
- A ordem da roleta FORA do horário tem CONTADOR PRÓPRIO (continua de onde parou no último período fora do horário), separado da distribuição do plantão, para que um não desequilibre o outro.
- CONTADOR DE LEADS POR PERÍODO, para sabermos em que momento recebemos mais leads: registrar cada lead com o modo (HORÁRIO DA ESCALA ou FORA DO HORÁRIO), dia da semana e hora de chegada, e mostrar no Painel do Diretor e nos relatórios:
  - total de leads no horário da escala × fora do horário, por produto/roleta e período (dia, semana, mês);
  - gráfico de leads por HORA do dia e por DIA DA SEMANA (mapa de calor), com filtro por produto e origem;
  - destaque dos horários fora da escala com mais leads (para avaliar mudar o horário dos plantões);
  - quantidade de leads represados, tempo médio represado e decisões dos gerentes.
BOTÃO "ESTOU NO PLANTÃO"
- Incluir o botão "ESTOU NO PLANTÃO" no DASHBOARD (tela inicial após o login), em destaque no topo, visível sem precisar rolar a tela (web, PWA e celular). Depois de marcado, o botão vira o selo "NO PLANTÃO até hh:mm" no mesmo lugar do Dashboard. Não colocar o botão em outros menus.
- O botão fica ATIVO SOMENTE para o corretor que está na ESCALA naquele período (dia e turno definidos na escala publicada), a partir de 30 minutos antes do início do turno até o fim do turno; para os demais, não aparece.
- CONFERÊNCIA DE LOCALIZAÇÃO:
  - No cadastro do LOCAL DE PLANTÃO, incluir a LOCALIZAÇÃO do local (marcar no mapa ou "usar minha localização atual", gravando as coordenadas) e o RAIO permitido (padrão 300 metros, parâmetro por local).
  - Ao tocar em "Estou no plantão", o sistema pede a localização do aparelho e só confirma a presença se o corretor estiver DENTRO DO RAIO do local do plantão; registrar as coordenadas e a distância na marcação.
  - Fora do raio: não marca a presença e mostra "Você está a [N] metros do [local]. A presença só pode ser marcada no local do plantão."
  - Localização desligada, sem sinal de GPS ou marcação pelo computador: mostrar a opção "ESTOU NO LOCAL, MAS A LOCALIZAÇÃO FALHOU", com motivo; a presença fica "PENDENTE DE APROVAÇÃO" e os gerentes (Gerente e Gerente Administrativo/Diretor) recebem o aviso com os botões "APROVAR PRESENÇA" e "RECUSAR"; enquanto pendente, o corretor não recebe leads do plantão (seguem as regras de represamento).
  - Local sem localização cadastrada: marcar presença sem conferência e avisar o Administrador para cadastrar a localização do local.
- Ao marcar (com localização confirmada ou presença aprovada): registrar data/hora, mostrar "Você está no plantão do [local] até hh:mm – recebendo leads" e LIBERAR o recebimento de leads do plantão para ele.
- No fim do turno, a presença é encerrada automaticamente.
- Substituição ou troca de plantão aprovada → o botão passa a valer para o novo corretor na hora.
- Usar esta marcação no lugar da "presença obrigatória" atual (unificar, sem duplicar telas), mantendo o histórico.
AVISOS
- 30 MINUTOS ANTES do início do turno: avisar o corretor escalado (push + painel, prioridade URGENTE): "Não esqueça: seu plantão no [local] começa às hh:mm. Ao chegar, toque em 'Estou no plantão' no Dashboard para receber os leads." (além dos avisos já existentes da véspera às 18h e de 2 horas antes).
- 10 MINUTOS APÓS o início do turno sem marcar "Estou no plantão": avisar os GERENTES (Gerente, Gerente Administrativo/Diretor – URGENTE): "[Corretor] não marcou presença no plantão do [local] iniciado às hh:mm", e avisar o corretor novamente.
- Registrar no relatório de plantões: horário em que cada corretor marcou presença, distância do local na marcação, presenças aprovadas manualmente, atrasos, plantões sem marcação e faltosos (pontualidade por corretor).
TELA "QUEM RECEBE AGORA?"
- Mostrar o modo atual: "Plantão – segue a escala ([local], até hh:mm)" ou "Fora do horário – segue a ordem da roleta (próximo plantão às hh:mm)"; listar quem está escalado, quem MARCOU presença, quem está pendente de aprovação, quem não marcou e a fila de represados; na simulação de outro dia/horário, mostrar o modo correspondente.
- Registrar em cada distribuição o modo usado (escala, roleta ou liberação de represados).
======================================================================
ETAPA 1 – ESTRUTURA COMUM, TRIAGEM DO SDR, TELA DE INTEGRAÇÕES E PASSO A PASSO DA META
======================================================================
- Criar a tela "INTEGRAÇÕES" (somente Administrador e Gerente Administrativo/Diretor) com o status de cada canal: Link de contato WhatsApp, Formulários de anúncio (Lead Ads), Instagram Direct, WhatsApp oficial (coexistência) – conectado/desconectado, última mensagem/lead recebido, erros recentes e botão "Testar".
- ORIGEM DO LEAD: incluir as origens "Instagram – Direct", "Anúncio Meta – Formulário", "WhatsApp – Link de contato", "WhatsApp – Número central"; gravar também campanha/anúncio/formulário quando vier da Meta.
- DUPLICIDADE: antes de criar o lead, procurar cliente/lead existente pelo telefone (com o tratamento de telefone do sistema) ou pelo identificador do Instagram; se existir, NÃO criar outro: registrar a nova mensagem/contato no lead existente e avisar o corretor responsável ("[cliente] voltou a fazer contato pelo [canal]").
- PRODUTO/INTERESSE DE CADA ENTRADA: cadastro "MAPEAMENTO DE ORIGEM" em que o Administrador liga cada formulário de anúncio, campanha ou link de contato a um PRODUTO/INTERESSE (ex.: formulário "Black Friday Botânico" → Botânico).
- ENTRADA NA ROLETA: todo lead novo com produto/interesse definido entra na roleta desse produto, usando a rotina de entrada já existente (com as regras da Etapa 0), e o corretor sorteado recebe o aviso de lead novo (prioridade URGENTE), com a origem em destaque.
- TRIAGEM DO SDR – LEADS SEM PRODUTO OU SEM ORIGEM DEFINIDA:
  - Vão para a TRIAGEM DO SDR (e NÃO para a roleta): lead cujo produto/interesse não está cadastrado ou não foi identificado; formulário, anúncio, campanha ou link SEM mapeamento; conversa no Direct que não veio de anúncio mapeado; mensagem no número central do WhatsApp sem origem definida.
  - Nesses casos, o lead entra na fila "TRIAGEM SDR – AGUARDANDO DISTRIBUIÇÃO" e TODOS os SDRs ativos são avisados na hora (push + painel, URGENTE): "Novo lead sem produto/origem definida: [nome/usuário] – [canal]. Fazer triagem."
  - O SDR abre o lead (com a mensagem/conversa recebida) e escolhe uma ação:
    • "ATENDER" → o SDR assume o atendimento (lead fica com ele, com a conversa do Direct liberada para responder);
    • "DEFINIR PRODUTO E ENVIAR PARA A ROLETA" → escolhe o produto/interesse e o lead entra na roleta desse produto (regras da Etapa 0);
    • "ENCAMINHAR PARA CORRETOR" → escolhe um corretor específico (mesma regra de transferência de lead já existente, com aviso ao corretor);
    • "DESCARTAR" (motivo obrigatório: spam, engano, fornecedor, não é cliente etc.).
  - O primeiro SDR que abrir o lead fica com a triagem (os demais veem "em triagem por [SDR]"), evitando duplicidade.
  - Se nenhum SDR agir em 15 minutos (parâmetro), ou se não houver SDR ativo/no horário, avisar os GERENTES (Gerente e Gerente Administrativo/Diretor), que podem fazer as mesmas ações.
  - Fila da triagem no Dashboard do SDR e dos gerentes, com contador e tempo de espera; métricas de triagem (quantidade, tempo até a ação, destino dado) no Painel do Diretor.
  - O SDR pode, na própria triagem, CRIAR O MAPEAMENTO para aquela origem (se tiver permissão) para os próximos leads irem direto para a roleta.
- LGPD: registrar a origem e a data do primeiro contato; quando a Meta enviar pedido de exclusão de dados/mensagens, apagar o que for exigido e registrar.
- PASSO A PASSO PARA MIM: gerar, dentro da tela Integrações, um guia simples com tudo o que EU preciso fazer na Meta (conta profissional do Instagram ligada à página do Facebook, criação do app no painel de desenvolvedores, permissões, endereço do webhook a cadastrar, tokens, deixar o app "Live", e o que exige revisão/verificação da empresa), na ordem, para cada canal.
======================================================================
ETAPA 2 – WHATSAPP: LINK DE CONTATO QUE CRIA O LEAD ANTES DA CONVERSA (CUSTO ZERO)
======================================================================
- Criar páginas de contato do Imobi360 (uma por produto/campanha), geradas pelo Administrador/Gerente na tela "LINKS DE CONTATO": nome da campanha, produto/interesse, mensagem que vai pronta no WhatsApp (ex.: "Olá! Quero saber mais sobre o Botânico.") e imagem/título opcionais.
- Cada link gera também um QR CODE (para placas, panfletos, stand) e pode ser usado na bio do Instagram, em anúncios e no site.
- Ao abrir o link, o cliente vê uma página simples, rápida no celular, pedindo somente NOME e WHATSAPP (com o aceite da LGPD) e o botão "FALAR NO WHATSAPP".
- Ao tocar no botão: o lead é criado (origem "WhatsApp – Link de contato" + campanha), entra na roleta do produto (regras da Etapa 0) – ou na Triagem do SDR, se o link não tiver produto definido – e o WhatsApp abre na conversa do CORRETOR SORTEADO com a mensagem pronta.
- Se o lead ficar REPRESADO, for para a Triagem do SDR ou não houver corretor disponível, abrir o WhatsApp do NÚMERO CENTRAL da imobiliária (cadastrado nas Integrações), e o lead segue as regras da Etapa 0/Triagem.
- Se o telefone já existir, não duplicar: abrir o WhatsApp do corretor responsável e avisá-lo.
- Contador de acessos e de leads por link/campanha.
======================================================================
ETAPA 3 – FORMULÁRIOS DE ANÚNCIO DA META (LEAD ADS – FACEBOOK E INSTAGRAM)
======================================================================
- Receber automaticamente (webhook oficial) os leads dos FORMULÁRIOS DE ANÚNCIO da Meta: nome, telefone, e-mail e as respostas do formulário, com campanha, anúncio e formulário.
- Criar o lead (origem "Anúncio Meta – Formulário"), com o produto pelo Mapeamento de origem, e enviar para a roleta na hora (regras da Etapa 0); formulário sem mapeamento → TRIAGEM DO SDR.
- Guardar as respostas do formulário no lead (ex.: "Qual o melhor horário para contato?").
- Se a integração cair, mostrar erro na tela Integrações, avisar o Administrador (URGENTE) e, ao voltar, buscar os leads que chegaram no período (sem duplicar).
======================================================================
ETAPA 4 – INSTAGRAM DIRECT: LEAD AUTOMÁTICO E CONVERSA DENTRO DO LEAD
======================================================================
ENTRADA
- Receber (webhook oficial) as mensagens enviadas ao DIRECT do Instagram profissional da imobiliária.
- Primeira mensagem de uma pessoa → criar o lead (origem "Instagram – Direct", com o nome de usuário e nome do perfil), sem telefone ("Instagram – sem telefone"), com o produto pelo mapeamento ou pelo anúncio "Clique para Direct" mapeado e envio para a roleta; sem produto/origem definida → TRIAGEM DO SDR.
- Mensagens seguintes da mesma pessoa → entram na conversa do mesmo lead.
CONVERSA DENTRO DO LEAD
- Na ficha do lead, aba "CONVERSA – DIRECT", mostrando as mensagens (texto, imagens, áudios quando disponíveis) e um campo para RESPONDER (corretor responsável ou SDR que assumiu o atendimento): a resposta é enviada pela API e chega no Direct do cliente como mensagem do perfil da imobiliária.
- O corretor/SDR só vê e responde as conversas dos SEUS leads; perfis acima veem as da sua equipe/visão. Ninguém precisa da senha do Instagram.
- Toda a conversa fica no histórico do lead.
PRAZO PARA RESPONDER (REGRAS DA META)
- Mostrar no card e na conversa o CONTADOR do prazo: "Direct: responder em até [hh]h" (24 horas a partir da última mensagem do cliente; até 7 dias quando a conversa começou por anúncio "Clique para Direct").
- Avisar o responsável quando faltarem 4 horas e o Gerente quando o prazo vencer sem resposta.
- Depois do prazo, bloquear o envio com a mensagem "Prazo do Direct encerrado – aguarde o cliente escrever de novo ou use o WhatsApp".
- MARCAÇÃO DE ATENDENTE HUMANO (até 7 dias): preparar o uso, mas só ativar depois que a Meta aprovar o app para esse recurso; informar no relatório o que eu preciso pedir na revisão da Meta.
LEVAR PARA O WHATSAPP
- Botão de resposta pronta "PEDIR WHATSAPP": "Olá, [nome]! Para te enviar fotos e valores do [produto], me passa seu WhatsApp com DDD?" (texto editável em Mensagens padrão).
- Quando o cliente mandar um número de telefone na conversa, o sistema RECONHECE, normaliza e PREENCHE o telefone do lead automaticamente (pedindo confirmação) e mostra o botão "Continuar no WhatsApp".
- Comentários em posts NÃO fazem parte desta fase.
======================================================================
ETAPA 5 – WHATSAPP OFICIAL NO NÚMERO CENTRAL (COEXISTÊNCIA) – SOMENTE RECEBIMENTO
======================================================================
- Objetivo: quem mandar mensagem DIRETO para o NÚMERO CENTRAL da imobiliária vira lead automaticamente, mantendo o número funcionando normalmente no aplicativo WhatsApp Business (COEXISTÊNCIA: app + API no mesmo número).
- ANTES DE IMPLEMENTAR: verificar e me informar se a coexistência pode ser ativada diretamente pela imobiliária no painel da Meta ou se exige um provedor/parceiro, com custos; e confirmar a tabela de cobrança atual da Meta. Não contratar nada sem minha autorização.
- Funcionamento:
  - mensagem recebida no número central → criar o lead (origem "WhatsApp – Número central", com o telefone do cliente), sem duplicar, e enviar para a TRIAGEM DO SDR (mensagem no número central não tem origem definida), salvo se a mensagem tiver código de campanha mapeada, quando vai direto para a roleta (regras da Etapa 0);
  - quem receber o lead (corretor ou SDR) entra em contato pelo SEU WhatsApp (botão abrindo a conversa com a mensagem pronta "Olá, [nome]! Sou [nome de guerra], da [imobiliária]. Recebi seu contato sobre…");
  - o sistema NÃO ENVIA mensagens pela API nesta fase (para não gerar custo); quem responder pelo número central responde pelo aplicativo, como hoje;
  - guardar no lead somente a primeira mensagem do cliente e a data/hora.
- Se a coexistência não for possível sem contratação, deixar esta etapa preparada e me apresentar as alternativas.
======================================================================
ETAPA 6 – MÉTRICAS E PAINEL
======================================================================
- No Painel do Diretor e nos relatórios: leads por canal/origem, campanha, anúncio, formulário e link; tempo até a primeira resposta (Direct e WhatsApp); % de leads do Direct que passaram a ter WhatsApp; conversão por origem até agendamento, proposta e venda; métricas da Triagem do SDR; junto com os contadores da Etapa 0 (horário da escala × fora do horário, mapa de calor por hora/dia, represados, pontualidade).
- Excluir sempre os registros marcados como TESTE.
TESTES (com contas, escalas, roletas, locais, leads e mensagens de TESTE – usar os recursos de teste da Meta sempre que possível)
- Etapa 0:
  - Botânico com escala 09:00–18:00: lead às 10:00 → só para o corretor de plantão que marcou presença; lead às 18:01, às 23:00 e às 08:59 → ordem da roleta; lead às 17:59 → escala.
  - Dia sem plantão, data de exclusão e dia sem escala publicada → ordem da roleta.
  - Vários leads fora do horário → contador próprio; leads do plantão não alteram essa ordem.
  - Botão "Estou no plantão" no topo do Dashboard: ativo para o escalado a partir de 08:30; não aparece para quem não está na escala; marcar → vira o selo "No plantão até 18:00" e passa a receber; fim do turno → encerra; substituição → vale para o novo corretor.
  - Localização: marcar dentro do raio do local → presença confirmada com a distância registrada; a 2 km → bloqueado com a mensagem; localização desligada/computador → "Estou no local, mas a localização falhou" → pendente → gerente aprova → passa a receber; gerente recusa → não recebe; local sem localização cadastrada → marca e Administrador avisado.
  - Aviso 30 min antes às 08:30; sem marcação até 09:10 → gerentes avisados e corretor avisado de novo.
  - Plantão sem ninguém com presença marcada → lead fica represado, gerentes avisados com "Liberar para a roleta" e "Continuar represando"; aviso repetido a cada 15 min; "Continuar represando" → lead parado; corretor marca presença → represados vão para ele automaticamente; fim do turno com represados → continuam parados e gerente avisado; decisões registradas.
  - Gerente libera para a roleta sem presença marcada → leads vão para os demais corretores da roleta e o corretor escalado faltoso não recebe nenhum; faltoso marca presença depois → passa a receber pela escala dali em diante, sem receber os leads já liberados; registro do faltoso no relatório de pontualidade.
  - Painel com leads no horário da escala × fora do horário, gráfico por hora e dia da semana e represados corretos.
  - "Quem recebe agora?" mostrando modo, escalados, presença (inclusive pendentes) e represados.
  - Atualizar os TESTES AUTOMÁTICOS DE REGRESSÃO da roleta com estas regras novas (os demais testes continuam passando).
- Etapa 1: tela Integrações com status; lead duplicado pelo telefone → não cria outro e avisa o corretor; mapeamento de origem funcionando; formulário sem mapeamento, Direct orgânico e mensagem no número central → lead na Triagem SDR, todos os SDRs avisados; primeiro SDR que abre fica com a triagem; testar Atender, Definir produto e enviar para a roleta, Encaminhar para corretor e Descartar com motivo; 15 min sem ação → gerentes avisados; sem SDR ativo → gerentes avisados; SDR cria o mapeamento → próximo lead da mesma origem vai direto para a roleta.
- Etapa 2: abrir link de contato no celular → informar nome e WhatsApp → lead criado na roleta do produto e WhatsApp do corretor sorteado aberto com a mensagem; link sem produto → Triagem SDR e número central; lead represado/sem corretor → abre o número central; QR code funcionando; telefone existente → não duplica.
- Etapa 3: lead de teste do formulário de anúncio → lead criado com respostas e produto mapeado, na roleta; sem mapeamento → Triagem SDR; integração derrubada → aviso e recuperação sem duplicar.
- Etapa 4: mensagem de teste no Direct vinda de anúncio mapeado → lead na roleta; Direct orgânico → Triagem SDR; corretor/SDR responde pela conversa → chega no Direct; contador do prazo e avisos; prazo vencido → envio bloqueado; "Pedir WhatsApp" → cliente manda número → telefone reconhecido e preenchido.
- Etapa 5: relatório sobre a coexistência; se ativada, mensagem de teste para o número central → lead na Triagem SDR e SDR avisado; com código de campanha mapeada → roleta; nenhuma mensagem enviada pela API.
- Etapa 6: números do painel conferidos com os leads de teste.
- Em todas as etapas: testes automáticos de regressão passando; escala e demais rotinas funcionando exatamente como antes.
FINALIZAÇÃO (ao final de cada etapa)
- Incluir as novas funções nos perfis de acesso (botão "Estou no plantão" no Dashboard para o Corretor escalado; localização e raio do local de plantão para quem já cadastra locais; aprovação de presença pendente, fila de represados, liberar/continuar represando e avisos de presença para Gerente e Gerente Administrativo/Diretor; relatório de pontualidade e contadores para Supervisor e perfis acima; Triagem SDR – atender, definir produto, encaminhar e descartar para SDR, Gerente, Gerente Administrativo/Diretor e Administrador; criar mapeamento pela triagem para SDR (se autorizado) e perfis acima; tela Integrações e mapeamento de origem para Gerente Administrativo/Diretor e Administrador; links de contato para Gerente, Gerente Administrativo/Diretor e Administrador; conversa do Direct para o corretor responsável, o SDR que assumiu e perfis acima; métricas para Supervisor e perfis acima) e nos planos do sistema.
- Apagar SOMENTE os registros marcados como TESTE, mostrando a lista antes, mantendo o usuário ADMINISTRADOR principal, os corretores reais da equipe e todos os dados reais já cadastrados.

## ETAPA 0 — DECISÕES DO USUÁRIO APÓS O DIAGNÓSTICO
- A configuração atual "fora do plantão" (Aguardar / Todos os participantes / Roleta reserva) é SUBSTITUÍDA pela regra nova: fora do horário segue a ordem da roleta, com contador próprio.
- O botão "Estou no plantão" com GPS e o represamento valem para TODAS as roletas ligadas à escala (Roleta do Plantão, Botânico, Unique etc.), como no pedido original. A "presença obrigatória" atual da Roleta do Plantão é unificada nesse botão do Dashboard, mantendo o histórico.
- A LUH ainda NÃO tem SDR (vai contratar/definir). Na Triagem (Etapa 1), sem SDR ativo os avisos vão para os gerentes, como já previsto.

## ETAPA 1 (Captação): usuário respondeu "CONTINUAR". Executar a ETAPA 1 – Estrutura comum, Triagem do SDR, tela Integrações e passo a passo da Meta – conforme a seção acima. Lembrar: LUH ainda não tem SDR (avisos da triagem vão para os gerentes). Ao final, relatório (incl. o que o usuário precisa fazer na Meta) e aguardar CONTINUAR.

## AJUSTE PONTUAL — ESCALA "MANTER VAGO"
Pedido do usuário (verbatim): "na escala ao clicar no botão manter vago, em vez de preencher VAGO coloque --X--"
- Alterar SOMENTE o texto exibido/gravado na célula; não mexer na roleta, nas regras de geração da escala nem em outras rotinas. Garantir que a regra que reconhece a vaga continue funcionando (relatórios, roleta ligada, trocas).

## AJUSTE PONTUAL 2 — ESCALA: TODO "VAGO" VIRA --X--
Pedido do usuário (verbatim): "na apresentação da escala aonde estiver vago substituir por --x--"
- Contexto: no ajuste anterior só os plantões "mantidos vagos" (confirmados) passaram a mostrar --X--; os vagos ainda não confirmados continuaram "VAGO". Agora TODO vago na apresentação da escala (grade de montagem, escala geral grade/lista, PDF) mostra --X--, com o mesmo formato já usado (--X--).
- Só o texto exibido; a vaga continua reconhecida por dentro (roleta ligada, trocas, relatórios). Não mexer na roleta nem nas regras de geração da escala.

## BUG — NÚMERO DE VERSÃO DESENCONTRADO (PRODUÇÃO)
Usuário (verbatim): "a versão vigente é a 1.0.36,, está pedindo para atulizar na mensagem para 1.0.37 e a versao que consta no botao do app 1.0.38, esta uma confusão a proxima versão será 1.0.37"
- Visto em PRODUÇÃO após deploy. Esperado: vigente 1.0.36; a mensagem "Nova versão disponível" e o botão/tela mostram o MESMO número; a próxima versão publicada é 1.0.37.
- Diagnosticar primeiro (por que mensagem diz 1.0.37 e botão 1.0.38 — ex.: contagem automática por deploy, versão 1.0.44 apagada no teste da Etapa 4, rascunho pendente), mostrar a causa e corrigir para fonte única. Não alterar outras rotinas.

## AJUSTE — FORMULÁRIO DE CADASTRO DO CLIENTE (data, RG/CNH, fotos)
Pedido do usuário (verbatim): "no formulário a data de nascimento está invertida, deve ser no formato dd/mm/aaaa, no campo rg/cnh colocar informação de cola 123456 SSP/DF; ao subir a foto considere miniatura, ao abrir a foto coloque um icone de para fechar e no pc considerar o esc para sair"
- Interpretação: formulário de cadastro do cliente (link de cadastro/autocadastro enviado ao cliente e o mesmo formulário de cadastro no sistema, onde houver os mesmos campos).
  - Data de nascimento exibida e digitada como dd/mm/aaaa (hoje aparece invertida).
  - Campo RG/CNH: texto de exemplo (placeholder) "123456 SSP/DF".
  - Foto enviada aparece como MINIATURA; ao tocar/clicar abre a foto grande com ícone X para fechar; no computador a tecla ESC também fecha.
- Só apresentação; não mudar regras de validação, gravação, LGPD, roleta ou escala.

## AJUSTE — RESERVA, PROPOSTAS E ESPELHO
Pedido do usuário (verbatim): "na reserva só marcar como vendido, se tiver proposta emitida, no card de reserva colocar botão de emitir proposta; na lista de proposta fazer busca por nome do cliente; na tela de espelho mostrar os lotes vendidos, no lote vendido e reservados no espelho aceitar cancelar"
Itens:
1. Reserva: "marcar como vendido" só permitido se a reserva tiver proposta emitida.
2. Card da reserva: botão "Emitir proposta".
3. Lista de propostas: busca por nome do cliente.
4. Espelho: mostrar os lotes vendidos.
5. Espelho: nos lotes vendidos e reservados, permitir cancelar.
- Item 5 é sensível (lote vendido com proposta/contrato/cobranças). ANTES de implementar o item 5, mostrar ao usuário como funcionaria hoje e propor as regras (quem pode, motivo, o que acontece com proposta/cobranças, lote volta a disponível), usando as regras de cancelamento de proposta já existentes; aguardar OK. Itens 1–4 podem ser feitos direto.
- Não mexer em roleta, escala nem regras de cálculo.
- Decisão do usuário (item 5): cancelar lote vendido/reservado pelo espelho = SOMENTE Gerente, Gerente Administrativo/Diretor e Administrador (corretor não cancela).
- Item 5 — decisões do usuário sobre as regras propostas pelo construtor (aprovadas):
  - Quem cancela: Gerente, Gerente Administrativo/Diretor e Administrador; motivo obrigatório; boletos Asaas só cancelados com confirmação; reserva sem proposta → cancela e avisa corretor; com proposta → mesmo caminho do "Cancelar proposta".
  - Proposta "Aprovada pela loteadora": cancelar SOMENTE o Administrador.
  - Comissões e contas a pagar: NÃO apagar; marcar "venda cancelada – revisar" para o financeiro.
  - Lote cancelado volta direto para Disponível.

## ETAPA 2 (Captação): usuário respondeu "continua". Executar a ETAPA 2 – WhatsApp: link de contato que cria o lead antes da conversa (custo zero) – conforme a seção de captação acima. Lembrar: sem SDR ativo (triagem → gerentes); número central cadastrado em Integrações. Ao final, testes + regressão + relatório e aguardar CONTINUAR.

## CORREÇÕES DA ENTRADA DO BOTÂNICO (arquivo enviado pelo usuário — "implemente")
Arquivo completo (instruções + patch git diff): /app/memory/product/correcoes-entrada-botanico.md
Mesmas mudanças no PR #1 do GitHub (marconecostadf/imobi360, branch claude/project-thread-n542qy).
Resumo do arquivo:
1. Ao trocar entrada/desconto, limpar parcelas_imob e parcelas_lot (parcelamento manual refeito; GRUPOCAP 1,5% para entrada 6% e 3,5% para 8%).
2. Botânico: parcelas GRUPOCAP e intermediação de 1 a 6 (erro "Parcelas da X: informe de 1 a 6."; vazio/0 = 1); max_parc_intermediacao = 6; parcelamento manual >6 dá erro; listas 1–6 (outros loteamentos seguem até 12).
3. Opções "1".."6" sem o "x".
4. Entrada % → R$ usa res.entrada.total; base da conversão = res.valor_final (hoje sai R$ 2.100 a mais = 6% dos R$ 35.000 da Black Friday).
5. Destacar o atalho 6%/8% em uso.
Autorização do usuário para mudar as regras de cálculo do Botânico SOMENTE nestes pontos. Não mexer em Unique, outros produtos, roleta e escala. App mobile/ antigo: aplicar só se ainda existir e compilar; PWA é o principal.
Testes: comparar cálculos Botânico antes × depois (só mudam os casos citados), Unique idêntico, regressão completa.

## AJUSTE DO GITHUB — PARCELAMENTO MANUAL EM R$ COM 2 CASAS
Usuário pediu "busque a main". A main do GitHub está ATRÁS deste projeto (último commit 08cc2b4). A única mudança nova está na branch claude/project-thread-n542qy, commit 97d5b2a: "Parcelamento manual: valores das parcelas em R$ com 2 casas decimais" — Web: campo da parcela usa MoneyInput (R$ 1.234,56) em vez de número cru (1000 / 2333.33); App: separador de milhar e 2 casas; "Parcelar em" sem o "x".
Diff: /app/memory/product/patch-parcelas-2casas.diff. Aplicar adaptando ao código atual (as outras correções do Botânico desse PR já estão aplicadas). Só apresentação; não mudar cálculo.

## AJUSTE DO GITHUB 2 — NOVO ORÇAMENTO: VALOR LIBERADO ANTES DE ESCOLHER EMPREENDIMENTO/LOTE
Branch claude/project-thread-n542qy, commit 649ea5a (main do GitHub continua atrás deste projeto):
- Campo "Valor para cálculo" sempre liberado (web e app); sem empreendimento mostra "Escolha o empreendimento para calcular".
- Com valor já digitado, escolher o empreendimento fica na tela e calcula (não vai ao espelho perdendo o valor).
- Salvar, imprimir e PDF exigem cliente e empreendimento escolhidos.
Diff: /app/memory/product/patch-valor-liberado.diff. Aplicar adaptando ao código atual; não mudar regras de cálculo.

## AJUSTE DO GITHUB 3 — TABELAS DE PREÇO: ACEITAR PDF NO MESMO BOTÃO DE IMPORTAÇÃO
main do GitHub (PR #2, commit bd4aeb9). Diferença em relação a este projeto (base 0ba5263) = só 2 arquivos: backend/routes_loteamentos.py e frontend/src/pages/Tabelas.jsx.
- O envio reconhece o tipo do arquivo: XLSX/CSV vão para a leitura da planilha; PDF e imagem vão para a leitura do PDF (com IA se preciso). Sai o seletor de método, que deixava o PDF de fora da escolha de arquivo quando estava em Planilha.
Diff: /app/memory/product/patch-tabela-pdf.diff. Aplicar; não mudar regras de cálculo nem a leitura já existente.

## AJUSTE DO GITHUB 4 — EXCLUIR ORÇAMENTOS AUTOMATICAMENTE (PR #3, commit eec14ab)
"Excluir orçamentos automaticamente 5 dias após vencer ou quando viram venda. O orçamento sai de todas as telas, listas e links (inclusive o link/PDF do cliente), mas fica no banco marcado como excluído, para não quebrar a venda (orcamento_id) nem as métricas do Painel do Diretor, follow-up e links. Orçamento usado por proposta em aprovação ou em ajuste não é excluído."
Diff: /app/memory/product/patch-excluir-orcamentos.diff (10 arquivos). Aplicar adaptando ao código atual. Cuidado: afeta dados reais após o deploy — exclusão LÓGICA apenas, nunca apagar do banco. Informar quantos orçamentos do preview seriam ocultados na primeira execução. Testar com dados TESTE; regressão completa.
- Decisão do usuário: a exclusão automática vale para TODOS os orçamentos, inclusive os antigos já vencidos há mais de 5 dias (primeira execução pode ocultar vários de uma vez).

## SINCRONIZAÇÃO DO GITHUB (main até 936b5db, 02/12) — APLICAR AS MUDANÇAS FEITAS FORA DAQUI
Base comum: d2f30c7 (PR #3, já aplicado aqui). Diffs em /app/memory/product/github-sync-02dez/ (um por commit + TUDO_d2f30c7_a_936b5db.diff). Aplicar na ordem, adaptando ao código atual (este projeto tem trabalho que não está no GitHub: Etapa 2 links de contato, ajustes --X--, cancelamento pelo espelho etc. — NÃO perder nada daqui):
1. 20bc76d – Campo de busca de funções no topo do menu (web e app): filtra ignorando acentos/maiúsculas; Enter abre a primeira; Esc/X limpa.
2. 129efb2 (#5) – BuscaCliente: ao digitar nome/CPF/telefone, lista suspensa com até 10 clientes/leads (orçamento, propostas, espelho, card do loteamento, Solicitar orçamento, Imóveis).
3. 37dcdc4 (#6) – Botânico: lote que volta a Disponível (reserva vencida, reserva/venda/proposta cancelada, proposta excluída, troca de lote) passa a valer o preço da tabela publicada e o marcador de preço anterior é apagado.
4. cf019e0 (#7) – Tabelas de preço: enviar vários arquivos e unificar por etapa (inclui o PDF no mesmo botão, já aplicado aqui).
5. 79b7aed (#8) – Espelho: mostrar só o preço atual na caixinha do lote (sem "antes R$").
6. 936b5db (#9) – Troca 'Orçamento/Orçar' por 'Simulação/Simular' em todos os textos visíveis (web, app, backend: menus, títulos, botões, PDFs, e-mails, notificações). Rotas, campos do banco e permissões continuam 'orcamento'; marcador antigo [link do orçamento] segue funcionando.
Não alterar regras de cálculo além do item 3. Regressão completa; testar com dados TESTE.

## SINCRONIZAÇÃO DO GITHUB 2 (main até b8292ce, 02/12)
Base: 936b5db (já aplicado aqui). Diffs em /app/memory/product/github-sync-02dez-b/. Aplicar na ordem, adaptando ao código atual, sem perder o trabalho daqui:
1. 180e549 (#10) – Ao publicar tabela, lotes que não vieram nela saem do espelho (lista, PDF, totais). Reservados continuam até a reserva acabar; vendidos saem do espelho mas contam nos totais; nada é apagado; lote volta se reaparecer; lote fora da tabela não pode ser reservado.
2. b8292ce (#12) – Guardar só a última tabela de cada produto: ao importar, rascunhos/versões substituídas anteriores do mesmo produto são excluídos com seus arquivos; ao publicar, a versão que estava vigente é excluída; a nova vigente fica. (Inclui um revert interno da lixeira do Gerente Administrativo — não aplicar a lixeira.)
Regressão completa; testar com dados TESTE.

## SINCRONIZAÇÃO DO GITHUB 3 (main até 943c093, 02/12) — MEXE NA ROLETA
943c093 (#13) – Escala: vincular escalas do mesmo produto para participarem juntas da roleta.
- Novo backend/escala_vinculo.py: listar, vincular e desfazer vínculo entre escalas (só do mesmo produto; nos dois sentidos e em cadeia).
- Roleta ligada à escala e Roleta do Plantão passam a ler também os plantões das escalas publicadas vinculadas (turno atual, próxima troca, "quem recebe").
- Tela "Escalas salvas" (web e app): botão "Vincular escalas" e aviso "Vinculada a ... — participam juntas da roleta".
Diff: /app/memory/product/github-sync-02dez-c/943c093.diff. Aplicar adaptando ao código atual SEM perder as regras da Etapa 0 (Estou no plantão com GPS, represamento, contador fora do horário). Escalas vinculadas devem seguir as mesmas regras da Etapa 0 (presença, represados). Escalas não vinculadas: comportamento idêntico ao atual. Regressão completa + testes novos com escalas vinculadas TESTE.

## SINCRONIZAÇÃO DO GITHUB 4 (main até c45d667, 02/12) — PRESENÇA/GPS DO PLANTÃO
c45d667 (#14) – Plantão: localização visível no cadastro, coletar de novo, raio editável e tolerância à precisão do GPS.
- Locais: mostra coordenadas, raio, data/quem coletou e link do mapa; botões "Coletar localização de novo" e "Alterar raio".
- Nova rota PUT /plantao-locais/{id}/localizacao (só localização/raio, com histórico).
- Coleta com GPS de alta precisão e aviso quando a leitura é fraca.
- Estou no plantão: aceita quando o círculo de precisão do GPS encosta no raio (até 100 m de folga); mensagem mostra raio e precisão; guarda a tentativa.
- Fora do raio, aparece "Estou no local, mas a localização falhou" para o gerente aprovar (com link de onde o corretor estava).
- Local sem coordenadas usa as do empreendimento.
Diff: /app/memory/product/github-sync-02dez-d/c45d667.diff. Aplicar adaptando ao código atual, mantendo as demais regras da Etapa 0 e das escalas vinculadas. Regressão completa + ajustar/adicionar testes de GPS.

## SINCRONIZAÇÃO DO GITHUB 5 (main até 4e7c797, 03/12)
Base: c45d667 (já aplicado aqui). Diffs em /app/memory/product/github-sync-03dez/. Aplicar NA ORDEM, adaptando ao código atual e sem perder o trabalho daqui:
1. 59e729f (#15) – Autocadastro: lista de estado civil, regime de bens só para Casado/União estável e máscara de CPF.
2. e7d5ddf (#16) – Autocadastro: aviso dos documentos necessários e confirmação ao enviar com qualquer documento faltando.
3. ed00227 (#17) – Lead: botão "Agendar no WhatsApp" com mensagem pronta, dica de segurar Enviar e registro no histórico.
4. f8da66b (#18) – Corretor responsável obrigatório quando o gestor lança reserva, simulação ou proposta (gestor escolhe, pode ser ele mesmo; quem lançou fica registrado); botão "Trocar corretor" na proposta, inclusive aprovada pela loteadora: passa reserva, lote, parcelas e comissões previstas; comissões pagas marcadas para o financeiro revisar.
5. 4e7c797 (#19) – Produto: Gerente e acima coletam a localização do produto pelo GPS (aba Dados do produto; rota PUT /loteamentos/{id}/localizacao com histórico; aviso > 50 m; pegarGps em lib/gps.js reaproveitado no plantão).
Atenção: itens 1–2 mexem no formulário de autocadastro que aqui já tem campos personalizáveis/modelos, 48h e base temporária — compatibilizar. Item 4 mexe em propostas/comissões (regras de alteração/cancelamento já aprovadas continuam). Item 5 deve continuar alimentando o fallback do plantão (local sem coordenadas usa as do empreendimento). Regressão completa; dados TESTE.

## SINCRONIZAÇÃO DO GITHUB 6 (main até 4d7b88d, 03/12)
4d7b88d (#20) – Localização do produto: botão no topo da tela do produto, visível em qualquer aba, no celular ou no PC (antes só na aba Dados do produto).
Diff: /app/memory/product/github-sync-03dez-b/4d7b88d.diff. Aplicar adaptando ao código atual; regressão completa.

## SINCRONIZAÇÃO DO GITHUB 7 (main até 5ce5289, 03/12) — PRESENÇA NO PLANTÃO
5ce5289 (#21) – Estou no plantão: usa só a localização do produto; gerente corrige o ponto; layout no celular.
- Plantão de empreendimento usa sempre a localização do PRODUTO (ponto antigo do local é ignorado). Escala → Locais mostra a do produto (somente leitura) com link para coletar no produto; raio continua editável. Local avulso mantém coleta própria.
- Opção no local "Plantão fora do produto" (ação de rua) com ponto próprio.
- Fora do raio: gerente avisado; em "Presença no plantão hoje" vê distância, links "onde estava"/"ponto cadastrado" e botão "Corrigir ponto: usar onde o corretor está" (grava no produto, com histórico, e confirma a presença).
- Corretor vê qual ponto foi usado; botões/mensagem não estouram no celular.
Diff: /app/memory/product/github-sync-03dez-c/5ce5289.diff. Aplicar adaptando ao código atual, mantendo Etapa 0 (represamento etc.), folga de precisão do GPS (#14) e escalas vinculadas. Ajustar testes de GPS que esperavam a prioridade do ponto do local. Regressão completa.

## SINCRONIZAÇÃO DO GITHUB 8 (main até 71c3703, 04/12)
Efeito líquido (PR #22 revertido no #23 e refeito em 71c3703). Diff líquido: /app/memory/product/github-sync-04dez/NET_5ce5289_a_main.diff (8 arquivos).
- Presença no plantão guarda IP público, tipo de conexão (e SSID/BSSID no app Android), compara com redes conhecidas do local; se divergir, pede ao corretor conferir no Google Maps e avisa os gerentes.
- GPS no navegador acompanha a posição por até 20 s e usa a leitura mais precisa.
- Escala → Grade manual: botão "Montar automático nos marcados" distribui as vagas em aberto das células marcadas entre os corretores escolhidos.
- Mobile nativo (netinfo + permissões): a equipe usa só PWA; aplicar só se compilar sem quebrar, prioridade web/backend.
Aplicar adaptando ao código atual, mantendo Etapa 0, folga do GPS, ponto do produto (#21), escalas vinculadas, --X-- e regras de geração da escala. Guardar IP é dado pessoal: registrar no log de LGPD como já é feito com a localização. Regressão completa; dados TESTE.
- Contexto de uso (usuário): "a construtora manda dias antes os dias e periodos que estaremos de plantão normalmente a proxima semana" → testar o caso: marcar só os dias/períodos da próxima semana enviados pela construtora e montar automático neles.

## AJUSTE — PRESENÇA: SÓ GPS, REDE APENAS REGISTRADA, CONFERÊNCIA NO GOOGLE MAPS AO COLETAR O PONTO
Usuário (verbatim): "eu gostaria ue fosse assim, no momento que o gerente for cadastrar o ponto pela localização abrisse o google maps para conferencia, e guardar o mac do modem no nosso app para conferencia somente no android e no ios uma outra solução sem pedir localização para o corretor"
Depois de explicado que o PWA não lê o MAC do modem, decidiu: "1 -c, 2 sem reposta ainda vamo tenrar resolver pelo gps, 3 pode continar com esse conferencia opção a"
Decisões:
1. Presença continua decidida SÓ pelo GPS (sem MAC do modem, sem app Android, sem QR code por enquanto).
2. Conferência de rede (IP/Wi-Fi) do GitHub 8: passa a SOMENTE REGISTRAR a rede em cada presença (e no log LGPD). NÃO pedir ao corretor para conferir no Google Maps por rede diferente, NÃO bloquear/atrasar a presença por isso e NÃO avisar gerentes por divergência de rede. O registro continua visível no painel do gerente/histórico.
3. NOVO: ao coletar o ponto (botão "Coletar localização" do produto e coleta de local avulso/"Plantão fora do produto" em Escala → Locais), abrir o Google Maps com o ponto lido para o gerente conferir, e só salvar depois que ele confirmar ("Conferi, salvar ponto") — com opção de cancelar/coletar de novo. Vale também para "Corrigir ponto: usar onde o corretor está".
Manter Etapa 0, folga do GPS, ponto do produto, escalas vinculadas, Montar automático nos marcados. Regressão completa; dados TESTE.

## SINCRONIZAÇÃO DO GITHUB 9 (main até cecfa52, 04/12)
Diffs em /app/memory/product/github-sync-04dez-b/, aplicar na ordem, adaptando ao código atual e mantendo o trabalho daqui:
1. 179fe32 (#25) – Meu CRM: nome do corretor no card expandido e filtro de corretor no kanban (web e app).
2. cecfa52 – Importação de leads: ajuste automático do telefone (país, DDD, 9) não conta como erro; aceita + ou 00 antes de número brasileiro.
Não mexer em roleta (filtro do kanban é só visualização). Regressão completa; dados TESTE.

## SINCRONIZAÇÃO DO GITHUB 10 (main até 6ca19f3, 05/12)
Diffs em /app/memory/product/github-sync-05dez/, aplicar na ordem, adaptando ao código atual:
1. 6633af5 (#27) – Importação de planilha: alinha os campos Arquivo e Corretor de destino (sem sobreposição). Manter o ajuste local de largura em 390 px.
2. 6ca19f3 (#28) – ROTINA TEMPORÁRIA (pedido do usuário, 05/12): flag PRESENCA_SO_COLETA = True em roleta_plantao.py. "Estou no plantão" NÃO critica distância nem internet: confirma a presença e envia ao Gerente Administrativo (e Administrador) as coordenadas do corretor, o ponto do plantão, a distância e dentro/FORA do raio, com links de mapa, para descobrir onde o GPS diverge. Para voltar à crítica exata, trocar para False.
Ajustar testes de GPS para rodarem com a flag nos dois estados (True = só coleta; False = regras atuais) sem quebrar a regressão. Manter represamento/Etapa 0. Regressão completa.

## SINCRONIZAÇÃO DO GITHUB 11 (main até 62f9efb, 06/12)
62f9efb (#29) – Estou no plantão: avisa para ligar a localização (GPS) do celular quando não consegue a posição.
Diff: /app/memory/product/github-sync-06dez/62f9efb.diff. Aplicar adaptando ao código atual (rotina temporária PRESENCA_SO_COLETA continua True). Conferir a 390 px; regressão completa.

## SINCRONIZAÇÃO DO GITHUB 12 (main até 1cb5c5b, 06/12)
1cb5c5b (#30) – Produtos: subdivisões no cadastro do produto (criar subdivisão, colocar produto existente como subdivisão, tirar).
Diff: /app/memory/product/github-sync-06dez-b/1cb5c5b.diff (routes_loteamentos.py, LoteamentoDetail.jsx, Loteamentos.jsx). Aplicar adaptando ao código atual. Atenção: produtos ligam roleta, escala, tabelas, espelho, localização do plantão e mapeamento de origem — confirmar que nada disso muda para produtos existentes. Testar com produtos TESTE; regressão completa.

## SINCRONIZAÇÃO DO GITHUB 13 (main até ebbe04f, 06/12) — SUBDIVISÃO LEVANDO AS LIGAÇÕES
ebbe04f (#31) – Produto em uso (leads, roleta, plantão, links) pode virar subdivisão, levando as ligações para o produto principal.
Diff: /app/memory/product/github-sync-06dez-c/ebbe04f.diff. Isto SUBSTITUI o bloqueio local criado na sync 12 (produto em uso não vira subdivisão) pela migração do GitHub.
Cuidados (mexe em dados reais e na roleta): antes de mover, mostrar a lista do que será levado (roletas, locais de plantão, mapeamentos de origem, links de contato, leads, preferências de usuários) e pedir confirmação; registrar tudo na auditoria; roleta/escala/presença do principal devem continuar funcionando com as ligações recebidas (Etapa 0, escalas vinculadas, ponto do produto). Testar com produtos TESTE; regressão completa.
