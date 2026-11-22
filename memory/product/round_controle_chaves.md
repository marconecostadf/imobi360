# Rodada: Controle de empréstimo de chaves
Contexto: hoje o WhatsApp do sistema funciona por link wa.me (texto pronto que o usuário dispara); não há API de envio automático configurada. CONFIRMAR ISSO AO ROOT ANTES de implementar o envio. Enquanto não houver integração automática, usar o botão "Enviar pelo WhatsApp" (mensagem pronta) para o responsável disparar, como o usuário autorizou. Deixar o envio preparado para ligar depois uma integração automática. Não tocar na roleta.
Pedido do usuário (literal):

No sistema Imobi360, crie a rotina abaixo (alterar SOMENTE o que está descrito; não mexer em nenhuma outra rotina, principalmente na roleta):
1. CONTROLE DE EMPRÉSTIMO DE CHAVES
MENU
- Criar o item "CHAVES" no menu lateral, com as telas: "Painel de chaves", "Retirar chaves", "Devolver chaves", "Cadastro de chaves dos imóveis" e "Histórico".
CADASTRO DAS CHAVES DE CADA IMÓVEL (RELAÇÃO DO QUE EXISTE)
- Para cada imóvel cadastrado no sistema (imóveis de terceiros/captação e demais imóveis com chave sob guarda da imobiliária), cadastrar o "KIT DE ACESSO" do imóvel:
  - identificação do molho/kit (código ou número) e local de guarda (ex.: claviculário, gaveta, posição);
  - QUANTIDADE DE CHAVES;
  - TAG de acesso: sim/não e quantidade;
  - CONTROLE DE PORTÃO: sim/não e quantidade;
  - SENHAS DE ACESSO: sim/não; cadastrar uma ou mais senhas (ex.: fechadura eletrônica da porta, portão, alarme, cadeado), cada uma com descrição e a senha;
  - foto do kit (opcional) e observações.
- As SENHAS ficam gravadas de forma criptografada e aparecem mascaradas (••••) na tela; só os cargos responsáveis pelo controle de chaves (configuração abaixo) e o Administrador podem revelar a senha, com registro de quem visualizou e quando.
RETIRADA DAS CHAVES
- Tela "Retirar chaves":
  1) escolher o IMÓVEL (busca por endereço, código ou proprietário; a lista mostra só imóveis com kit cadastrado e situação "Disponível");
  2) quem está retirando:
     - CORRETOR (padrão: o próprio usuário logado; o responsável pelo controle pode escolher outro corretor), ou
     - CLIENTE/TERCEIRO: nome, CPF (opcional) e telefone/WhatsApp (formato do país, E.164), com o corretor responsável;
  3) itens retirados (já preenchidos com o kit, editáveis): quantidade de chaves, tags, controles de portão e se as senhas serão enviadas;
  4) motivo (visita, vistoria, avaliação, manutenção, outro) e lead/visita vinculada (opcional);
  5) PRAZO DE DEVOLUÇÃO: preenchido automaticamente com o prazo padrão parametrizado (ex.: 24 horas), podendo ser alterado até o limite máximo parametrizado; mostrar a data/hora limite;
  6) SELFIE OBRIGATÓRIA: abrir a câmera do celular/computador para tirar a selfie de quem está retirando (não aceitar foto da galeria); a selfie fica gravada no registro.
- Ao salvar, a retirada fica com a situação "AGUARDANDO CONFIRMAÇÃO" e o sistema envia uma MENSAGEM de WhatsApp para o número de quem retirou (corretor ou cliente), com o resumo (imóvel, itens, prazo de devolução) e um LINK DE CONFIRMAÇÃO.
- Página do link de confirmação (com a identidade da imobiliária): mostra os dados da retirada, a selfie em miniatura e o botão "CONFIRMO A RETIRADA". Ao confirmar, a situação muda para "RETIRADA CONFIRMADA", com data/hora.
- Somente DEPOIS da confirmação, se houver senhas de acesso e o envio estiver marcado, o sistema envia as SENHAS de acesso do imóvel por WhatsApp para o MESMO número de quem retirou (corretor ou cliente). As senhas não aparecem na mensagem inicial nem na página de confirmação.
- Se a confirmação não for feita em X minutos (parâmetro, padrão 30 min), reenviar o link uma vez e avisar o responsável pelo controle.
- Um kit retirado fica com a situação "RETIRADO" e não pode ser retirado de novo até a devolução.
DEVOLUÇÃO DAS CHAVES
- Tela "Devolver chaves": escolher a retirada em aberto (busca por imóvel ou por quem retirou), conferir os itens devolvidos (quantidade de chaves, tags, controles) contra os retirados, foto opcional do kit devolvido e observação.
- Quem registra a devolução: o responsável pelo controle de chaves (cargo configurado).
- Devolução completa → situação "DEVOLVIDA"; faltando algum item → "DEVOLVIDA COM PENDÊNCIA" (lista do que falta), mantendo a cobrança do item pendente.
- Ao devolver, enviar ao número de quem retirou a mensagem "Devolução registrada", e, se houver senhas eletrônicas, mostrar ao responsável o alerta "Considere trocar as senhas temporárias do imóvel".
- Registrar no histórico: quem recebeu, data/hora, itens e se houve atraso (quanto tempo).
PRAZOS, ALERTAS E COBRANÇA (TUDO PARAMETRIZÁVEL)
- Em Configurações → "Controle de chaves", parametrizar:
  - PRAZO PADRÃO de devolução e PRAZO MÁXIMO permitido (em horas/dias);
  - CARGOS RESPONSÁVEIS pelo controle e pelos alertas (seleção múltipla; no momento: SDR), com a possibilidade de CRIAR um novo cargo (ex.: "Controlador de chaves") na estrutura de cargos já existente e escolhê-lo aqui;
  - LEMBRETE antes do vencimento (ex.: 2 horas antes) e COBRANÇAS após o vencimento (ex.: no vencimento e a cada 4 horas), com limite de cobranças por dia e horário permitido de envio (ex.: das 8h às 20h);
  - ESCALONAMENTO: após X cobranças sem devolução, avisar o Gerente do corretor;
  - MODELOS DAS MENSAGENS (editáveis, com campos automáticos: [nome de quem retirou], [imóvel/endereço], [itens], [prazo], [link de confirmação], [nome da imobiliária]):
    - confirmação de retirada (com o link);
    - envio das senhas de acesso;
    - lembrete antes do vencimento;
    - cobrança de devolução (ex.: "Olá, [nome]! O prazo para devolver as chaves do imóvel [endereço] venceu em [prazo]. Por favor, devolva o quanto antes na [nome da imobiliária]. Obrigado!");
    - devolução registrada.
- No vencimento do prazo sem devolução: a retirada passa para "ATRASADA", os cargos responsáveis (SDR) recebem ALERTA (push + painel) com quem retirou, imóvel, itens e tempo de atraso, e o sistema envia AUTOMATICAMENTE as mensagens de cobrança pelo WhatsApp ao número cadastrado de quem retirou, conforme a parametrização; o responsável também tem o botão "Enviar cobrança agora".
- Envio das mensagens: usar a integração de WhatsApp já configurada no sistema. Antes de implementar, me informe se essa integração permite envio automático (sem ação manual); se não permitir, me avise e use, por enquanto, o botão "Enviar pelo WhatsApp" (mensagem pronta) para o responsável disparar.
PAINEL E HISTÓRICO
- "Painel de chaves": cards com totais de kits Disponíveis, Retirados, Aguardando confirmação, Atrasados e Com pendência; lista das retiradas em aberto com quem retirou, imóvel, prazo, tempo restante/atraso (atrasados em vermelho) e ações (devolver, cobrar, ver selfie).
- "Histórico": todas as retiradas e devoluções, com filtros por imóvel, corretor/cliente, período e situação; detalhe com selfie, confirmação, mensagens enviadas e visualizações de senha.
- No cadastro do imóvel, mostrar a situação atual das chaves e o histórico daquele imóvel.
PERMISSÕES E LGPD
- Corretor: retira chaves para si ou para cliente que atende, vê as próprias retiradas.
- Cargos responsáveis (SDR, e o cargo novo se criado): veem tudo, registram devoluções, cobram, cadastram os kits e veem as senhas (com registro).
- Gerente, Gerente Administrativo e Administrador: veem tudo e configuram os parâmetros.
- Selfie e senhas são dados sensíveis: acesso somente aos perfis acima, com registro de acesso; selfies guardadas pelo prazo parametrizado (padrão: 12 meses após a devolução) e depois apagadas automaticamente.
Testes (com imóveis, corretores, clientes e números de TESTE):
- Cadastrar o kit de um imóvel de teste com 3 chaves, 1 tag, 1 controle e 2 senhas → senhas mascaradas; revelar com o SDR → registro de visualização.
- Corretor retira para si com selfie pela câmera → mensagem com link; confirmar no link → situação "Retirada confirmada" e só então as senhas chegam por WhatsApp ao número do corretor.
- Retirada para cliente → mensagens e senhas para o número do cliente.
- Tentar retirar o mesmo kit de novo → bloqueado. Tentar usar foto da galeria → não permite.
- Simular vencimento → situação "Atrasada", alerta ao SDR, cobranças automáticas conforme os parâmetros e horário permitido; após X cobranças → Gerente avisado.
- Devolução completa → "Devolvida" e mensagem; devolução faltando a tag → "Devolvida com pendência" e cobrança da tag continua.
- Alterar parâmetros (prazo, cargos, mensagens) e criar o cargo "Controlador de chaves" → novas retiradas seguem a configuração.
- Conferir que a roleta e as demais rotinas continuam funcionando exatamente como antes.
FINALIZAÇÃO
- Inclua a nova rotina nos perfis de acesso (Corretor: retirar e ver as próprias; SDR e cargo novo de controle: controle total, devolução, cobrança, cadastro de kits e senhas; Gerente, Gerente Administrativo e Administrador: tudo e configuração) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (kits, retiradas, devoluções, selfies, senhas, mensagens e notificações de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe, os imóveis reais e os demais dados reais já cadastrados.
