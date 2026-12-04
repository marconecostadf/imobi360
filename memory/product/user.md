# User
- Language: pt-BR. Very detailed, structured spec writer.
- Purpose: internal sales system for own real-estate agency LUH IMÓVEIS (Valparaíso de Goiás/GO). Users: admin, gerentes, supervisores, corretores, SDRs.
- Pending from user: Word template Botânico, Reserva do Vale spreadsheets, Unique template, Vale do Sol rules.
- Casas do Vale: projeto independente dentro da Reserva do Vale, regras próprias (planilha a enviar).
- First real-world tester: a GERENTE (manager) of the team.
- User is owner/admin and also the "gerente master" (approves self-signups).
- Unique: a ficha Urba é impressa e entregue na mesa da Urba para cadastro no CRM deles; não há envio digital para a Urba.
- Preference: every change must be applied to BOTH web and mobile app at once.
- Leads: maioria entra por digitação manual (não vêm de anúncios integrados).
- Leads: SDR cadastra, transcrevendo conversas do WhatsApp.
- Roletas: uma por loteamento no início.
- Equipe real: 11 corretores (Dionelia, Irene, Pollyanna, Jacy, Paula, Priscila, Evandro, Klesia, Jones, Naiara, Iury).
- Cobrança diária da equipe: feita por um gerente ou supervisor (resposta B). Ideia sugerida: painel da equipe para o gestor (resumo do dia da equipe).
- O gerente/supervisor que cobra a equipe já está entre os 11 corretores cadastrados (resposta A).
- Pediu Painel do Gestor, Meta do Dia e Resumo no WhatsApp às 8h (aguardando escolha do provedor de WhatsApp).
- Resumo das 8h: escolheu aviso no celular (push), sem WhatsApp/custo.
- Pediu Resumo do Gestor às 8h e Ranking Semanal.
- App publicado em produção. Pediu Asaas (boletos da entrada da imobiliária, baixa via webhook, comissões liberadas por pagamento, contas a pagar com Pix), mensagens para equipe/clientes, extração LGPD. Dividido em Etapa 1 (sem Asaas) e Etapa 2 (Asaas).
- Asaas: já tem conta ativa; começar pelo Sandbox.
- Comissões: pagas em dia fixo (sexta, parametrizável), só após 7 dias da liberação, na sexta seguinte.
- Pagamento de comissões: manual e Pix Asaas, escolha parametrizável; desconto % da nota no pagamento, parametrizável.
- Perfil novo: "Gerente Administrativo", acima de todos, pode tudo como o master (substituiu a ideia de Gerente Administrativo Financeiro).
- Gerente Administrativo: no começo, só o próprio usuário terá.
- Já tem o service-account.json do Firebase; vai enviar no formulário do novo build Android (Publish → Publish to Play store → Generate new build) depois que a rodada de notificações estiver pronta no app.

- Corretores montam orçamentos principalmente pelo CELULAR (no plantão). Priorizar a experiência mobile do orçamento nos próximos ajustes.
- Orçamento por valor: usado principalmente quando um lote está disponível de verdade, mas NÃO aparece no espelho/disponibilidade do sistema (espelho desatualizado em relação à loteadora).
- Base "Encerrados – pode contatar": cuidada por um SDR dedicado (resposta do usuário). Hoje não há usuário SDR real cadastrado (só admin, 11 corretores, Luciana).
- Turnos do plantão variam por empreendimento (resposta "d").
- SDR: ainda será contratado. Até lá, leads "Aguardando distribuição" e confirmações da Roleta do Plantão ficam com gerente/administrador.
- Presença no plantão: só recebe leads da Roleta do Plantão o corretor que confirmar "estou no plantão".
- Alguns corretores atendem só um ou dois produtos (resposta "A"). O campo "Produtos que vende" precisa ser preenchido por corretor; padrão inicial = todos os produtos.
- Builds e publicação da Emergent parecem sair com código antigo (produção e APK 1.0.11 sem as últimas mudanças). Usuário orientado a abrir chamado no suporte.
- Plantão: Unique 1 corretor por turno; Botânico 2 por turno (pode ser 1).

## Purpose update (Nov 2026)
- Renamed the product from "Central de Vendas" to "Imobi360" (new i360 gold icon).
- Plans to OFFER Imobi360 TO OTHER REAL-ESTATE AGENCIES in the future (SaaS), beyond LUH Imóveis. Steer future suggestions toward multi-imobiliária readiness (separate companies, own branding, plans/billing), but not mid-build.
- Multi-imobiliária decisions (Nov 2026): each agency own products; agencies self-signup; one login per agency; billing later.
- Plantões: busiest shifts (e.g., Botânico weekend) have only 1–2 brokers per turno (Nov 2026). Bulk "same group every weekend" shortcut is low value; manual grid with multi-select is enough.
- Main reason brokers are unavailable for plantão: days reserved for OTHER sales actions (not plantão) — e.g. external actions/events (Nov 2026).
- Contas vinculadas (Nov 2026): rule applies to both GERENTE and GERENTE_ADM.

- Purpose update (Nov/2026): Imobi360 will be offered to other imobiliárias later, but the current priority is "primeiro quero deixar a LUH redonda" (no other imobiliária in view yet). Focus suggestions on LUH's day-to-day operation (escala, CRM, documentos), not multi-tenant onboarding/billing.
- LUH legal: Luciana Alencar Venancio Imobiliária, CNPJ 12.314.900/0001-92, luhimoveis@gmail.com, foro Brasília. Approved adapted Termos/Política texts.
- Uso (Nov/2026): no Unique, a comparação mais comum é vários cenários variando o Ato Urba para mostrar ao cliente o efeito na entrada/parcelas. Comparativo de cenários é peça central de venda.

- LUH trabalha com MAIS DE 5 construtoras/loteadoras que pedem documentos diferentes (resposta sobre modelos de campos do link de cadastro).
- O próprio CORRETOR junta e envia a documentação do cliente para as construtoras (usuário principal da tela Cadastros recebidos).
- Equipe usa MAIORIA ANDROID (resposta durante migração PWA). Priorizar testes de instalação/push no Android; iPhone em segundo plano.
- LUH ainda não tem SDR; vai contratar ou definir alguém (nov/2026).
- Quer presença com GPS e represamento em todas as roletas ligadas à escala.
- LUH tem 3 a 5 locais de plantão.
- Instagram da LUH já é conta profissional e está ligado à página do Facebook (pronto para o guia da Meta).
- Corretores estavam tendo a presença ("Estou no plantão") recusada mesmo estando no stand (motivou a folga de 100 m do GPS, PR #14).
- Uso da escala: a construtora envia, dias antes, os dias e períodos de plantão da próxima semana; o gestor marca essas células na grade manual e usa "Montar automático nos marcados" para preencher.
- A construtora envia os dias/períodos de plantão da próxima semana em PDF.
- Stands: corretores quase não usam 4G (usam Wi-Fi do stand), mas o IP público do Wi-Fi NÃO é fixo (muda). Conferência de rede por IP no PWA geraria falsos avisos.
