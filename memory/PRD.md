# PRD — Central de Vendas (LUH IMÓVEIS)

## Original problem statement
See /app/memory/product/requirements.md (full verbatim spec in pt-BR). Decisions: PWA web app (React + FastAPI + Mongo), Claude via Emergent universal key (admin can set own Anthropic key), Resend (Emergent managed), standard layouts until user sends Word/spreadsheet templates. JWT email+password auth with forced change on 1st access. Admin: admin@luhimoveis.com.br / Admin@123.

## Architecture
- Backend: server.py, core.py (db, auth, permissions, audit/notify, storage, email, AI), calc.py (engines Botânico / Reserva do Vale / Unique), seed.py, routes_users/people/loteamentos/comercial/misc.py
- Storage: Emergent object storage (S3-like proxy, endpoint configurable via STORAGE_ENDPOINT)
- Frontend: React pages in src/pages, Layout + Kit components, PWA manifest + sw.js

## Personas
Administrador, Gerente, Supervisor, Corretor, SDR (hierarchy, visibility scoped by subordinates).

## Implemented (2026-11-06) — Phases 1-3
- Auth JWT, lockout, temp password + forced change, first-access link email (no plaintext password by email), users CRUD w/ CPF/CRECI/email uniqueness, hierarchy, inactive block, transfer of clients, Meu perfil (phone/photo)
- Permission matrix per profile (editable), route guards
- People base (cliente/proprietário, union fields, cônjuge rules, ViaCEP + BrasilAPI fallback, bank data), document upload + checklist, AI reading (Claude) with side-by-side review
- Loteamentos initial structure + subdivisions, editable commercial rules, file folders, main photo, presentation card (WhatsApp/copy/image), public page + OG link
- Price tables: xlsx/csv template, AI PDF import, diff preview, admin-only publish, version history, availability rules, divergence check
- Espelho with status colors/badges/filters/counters, lot actions
- Engines with memória de cálculo; Urba mandatory cases match (note: PF Price shows 154 installments = 180−2−24; spec text says 156)
- Orçamento up to 3 scenarios, discount limit → gerente approval, PDF, validity, table-changed warning
- Reservas: simple w/ deadline, limits, extra w/ approval & response deadline, prorrogar, cancel, por contrato, vendido; background expiry + warnings
- Notifications bell, activity feed, audit log, dashboards, settings (company, regions, general, AI key)
- Test data purged (only admin + structure kept)

## Backlog
- P0 Phase 4: proposta/contratos (docx-mailmerge Botânico, Reserva do Vale layout, Unique default), PDFs, email/WhatsApp sending, e-signature, gerente approve/cancel
- P1 Phase 5: imóveis de terceiros + proprietários, comissões, docs/alerts, boleto AI
- P1 Phase 6: Web Push (VAPID) for gerente/admin, richer panels (comissões previstas, retornos do dia)
- P2: Vale do Sol rules/table; Unique "até 3 faixas" de parcelas de entrada; CRI list UI

## Update 2026-11-06 (fases 4-6 + correções)
- Urba Plano Fácil: entrada parcelada + 24×1.299 + 156 mensais (0,65%, capitaliza n_e+24 meses); 3 casos obrigatórios validados (caso 2: entrada 525,97 pela regra de truncamento do simulador oficial; aguardando confirmação).
- Documentos: Botânico usa Word (pré-contrato) via docx-mailmerge+LibreOffice; Reserva do Vale preenche a planilha original de cada subdivisão (Mirante/Brisas/Vista) → PDF; Intermediação LUH (Word) em TODA proposta; admin pode substituir modelos (por loteamento e /api/settings/modelo-intermediacao). Casas do Vale guardado (templates/rv_casas_vista.xlsx), aguardando definição.
- Fases 4, 5 e 6 testadas (iteration_3): 48/49 backend; corrigidos número duplicado (contador + índice único), orçamentos com contador, e-mails em segundo plano, assinatura bloqueada em proposta aprovada (UI), contraste do status, texto do card.
- Backlog: botão de upload do modelo de intermediação na tela Configurações; Casas do Vale; recibo duplicado do Botânico (aguardando usuário).

## Update 2026-11 (rodada: senha, Casas do Vale, tabelas reais)
- Esqueci a senha (e-mail + nascimento → senha provisória na tela + e-mail, válida 24h, senha atual segue até uso; troca obrigatória) e /equipe (gerente reseta e envia via WhatsApp). Nova permissão usuarios.resetar_senha (ADMIN, GERENTE).
- Arredondamento Urba normal (525,98 / 499,98). Recibo Botânico: pré-contrato e intermediação em PDFs separados.
- Casas do Vale: subprojeto da Reserva do Vale, motor casas_vale parametrizável (modelos, condições normal/especial, desconto promocional, entrada maior), proposta no modelo Excel Casas do Vale.
- Importação de tabelas PDF: leitura direta (tabelas_pdf.py) com fallback IA; disponibilidade lida; comparativo com o motor. Motor calibrado: Botânico anual 2,0170438% e desconto das anuais 7,2% a.a.; Reserva do Vale balões 28% do saldo; Unique usa valor com desconto da tabela. 0 divergências nos 264 lotes.
- Dados de teste apagados (scripts/cleanup_test_data.py); tabelas reais publicadas: Unique 130, Botânico 70, Mirante 3, Vista 61.
- Próximo: autocadastro com aprovação do gerente master.

## Update 2026-11 (autocadastro + aviso de tabela)
- Autocadastro: /criar-conta (link no login) → conta pendente (sem login) → notificação + e-mail ao gerente master (ADMIN principal) → aprova definindo perfil/superior (hierarquia validada) ou recusa. Rate limit por IP (X-Real-IP), CPF/e-mail/CRECI únicos sem vazar existência.
- Aviso de tabela: ao publicar, diff recalculado; lotes alterados recebem preco_anterior; notificação/push a todos os usuários ativos com link /espelho?l=..&aviso=1; banner + diálogo de mudanças (de/para/variação) e selo "antes R$" com seta no card. Endpoint GET /api/avisos-tabela.
- Limpeza (scripts/cleanup_test_data.py) agora preserva loteamentos/lotes/tabelas reais.

## Update 2026-11 (ficha Unique)
- Proposta do Unique agora usa a "Ficha de Fluxo de Pagamento" oficial (templates/unique_ficha.pdf, formulário PDF preenchido e achatado via pypdf) + página de assinaturas + intermediação LUH. Arquivo: ficha_fluxo_pagamento_urba.pdf.

## Update 2026-11 (Rodada: ajustes)
- Olho de mostrar/ocultar senha em todos os campos de senha (PasswordInput).
- Composição dos pagamentos (loteadora/construtora × imobiliária, subtotais e total; divisão interna só nas telas internas) na tela, proposta e PDF do orçamento.
- Orçamento: mudar entrada/desconto recalcula e zera parcelamentos dependentes (aviso na tela).
- Datas: 1º vencimento livre (≥ data do orçamento) digitado ou por calendário; dias de vencimento permitidos por loteamento (regra dias_vencimento: Botânico 05/10/18/24, Unique 05/06/09/25, Reserva/Casas livre); demais parcelas no dia escolhido (último dia do mês quando não existir). DateField com calendário (mês/ano em lista) em todos os campos de data.
- Unique: sequência 1-7 (tabela → entrada Urba sobre tabela → desconto faixa+tabela → valor final → comissão 5% s/ final → ato → saldo) na memória de cálculo. Lotes com desconto impresso na tabela (8) divergem da tabela impressa por seguir essa regra.

## Update 2026-11 (ajustes de acesso)
- Manter conectado: sessões com refresh token rotativo (coleção sessions; detecção de reuso revoga a sessão), prazo máximo configurável pelo ADMIN (Configurações > Sessão, padrão 30 dias); sem marcar, sessão no sessionStorage (fecha com o navegador, máx. 12h). Revogação em desativação, resets, senha provisória, troca de senha (outras sessões) e "Remover biometrias e encerrar sessões".
- Biometria (WebAuthn/passkeys, py_webauthn + @simplewebauthn/browser): oferta após login com senha, botão "Entrar com biometria" no login, ativar/desativar e lista de dispositivos em Meu perfil, 3 falhas → senha. RP ID = hostname da origem.
- Unique: base da entrada Urba = valor final impresso (com desconto da tabela); 130/130 lotes batem com a tabela.

## Update 2026-11 (ordenação do espelho)
- Espelho: quadras/conjuntos e lotes em ordem natural crescente (1, 2, 10; 92A, 92B, 92D) no backend (/api/lots, natkey) e na web (Intl.Collator numeric, filtro de quadra também ordenado).
- Regra permanente: toda mudança deve ser feita nas duas plataformas (web e app de celular).

## Update 2026-11 (Unique definitivo, equipe, leads e agenda)
- Unique/URBA: desconto % = entrada % − comissão %, limitado à entrada Urba paga à vista (params urba_avista / urba_avista_valor); comissão arredondada antes do saldo; modo faixas parametrizável (desconto_modo). 4 casos obrigatórios batem; Botânico/Reserva inalterados; 130 lotes sem divergência (comparativo de tabela usa urba_avista=false).
- Minha equipe: cadastro do corretor (CPF, nascimento, endereço ViaCEP, CRECI, Produto Todos/Focado) — PUT /api/equipe/{uid}/cadastro.
- Autocadastro: só nome/e-mail/senha → troca de senha → completar cadastro (/api/me/completar-cadastro) → "Cadastro em análise"; aprovação/recusa notificam no app, push e e-mail.
- Leads (routes_leads.py): CRUD, consulta com filtros, atribuição em lote com crítica de produto (409 + confirmar exceção), cards do corretor, observações, conversão em cliente.
- Agenda: calendário dia/semana/mês/lista, arrastar = remarcar, status Agendado/Confirmado/Visitou/No show/Remarcou, alertas (1 dia/30 min, configuráveis) e alerta de atraso, indicadores por corretor, card "agendamentos de hoje".
- Novas permissões: leads.gerenciar, leads.ver, agenda.ver, agenda.equipe, equipe.editar.
- Dados de teste removidos; resta só o ADMIN principal + dados reais.
- Backlog: espelhar no app Expo; "planos do sistema" não existe como módulo — confirmar.

## Update 2026-11 (SDR, roleta, estrutura, solicitação de orçamento)
- routes_sdr.py: estrutura da equipe (/api/config/estrutura, 409 com vínculos afetados), mensagens WhatsApp (/api/config/mensagens), cadastro de usuários pela equipe (/api/equipe/usuarios), registro de envio de acesso por WhatsApp, senha provisória com validade (padrão 48h).
- Roleta: CRUD com escopo de equipe, arrastar e soltar, quantidade por vez padrão/individual (vale na próxima volta), prazo de aceite, ausentes, horário, fora do horário fila/SDR, perde a vez, painel e histórico; distribuição automática de leads novos; job de expiração a cada 60s.
- Solicitações de orçamento: corretor → SDR (ou fila), quadro Kanban, orçamento montado pelo SDR fica na carteira do corretor, envio por WhatsApp com link público do PDF, painel e alerta de atraso.
- SDR sem propostas/comissões; divisão interna da comissão oculta (permissão comissao.ver).
- Novas permissões: roleta.gerenciar, orcamento.solicitar, solicitacoes.atender, comissao.ver.
- Limpeza: scripts/cleanup_round_sdr.py (só dados teste.*/TESTE).

## Update 2026-11 (lead WhatsApp IA, orçamento rastreável, timer)
- routes_crm.py: /api/leads/whatsapp/extrair (IA Claude, .txt/.zip/prints), /api/leads/{id}/whatsapp-merge, /api/leads/{id}/contato, /api/leads/reatribuir-roleta, /api/leads-timer-painel, /api/config/leads.
- Links rastreáveis: /api/orcamentos/{id}/links, página pública /o/{token} (/api/public/orc/{token}, /aberto, /pdf), /api/orc-links-painel; push na 1ª abertura e após 24h; alerta de não aberto.
- Timer de atendimento (corrido ou horário; padrão/produto/roleta), aviso em 20%, status vencido, transferência com motivo.

## Update 2026-11 (motor de cálculo v2 – todos os loteamentos)
- Botânico/Reserva/Vale do Sol: VALOR APURADO → ENTRADA → A FINANCIAR → Price (0% = saldo÷n); anuais Price (Botânico 20% do apurado 7,2% a.a.; Reserva 28% do saldo após entrada 6,16778% a.a.). Reserva: entrada = intermediação 50/50 IDEAL/LUH. Vale do Sol: motor padrao (5%, 0%, 300x).
- Unique: entrada Urba 3% do valor sem desconto, desconto por faixa só com Urba à vista, comissão 5% após desconto, entrada parcelada 0,5%, capitalização mensal à taxa do plano, Price no prazo do financiamento (PF 156x). Intermediárias = total abatido do saldo, parcelas Price 0,5% a.m. por período.
- Regras v2 migradas (regras_versao=2), PUT regras faz merge + validação, histórico em GET /api/loteamentos/{id}/regras/historico; orçamento guarda snapshot `regras`, usado pela proposta.
- Testes: backend/tests/test_motor_v2.py (B4, C4, D1, E6 ao centavo); scripts/compare_tabelas.py: 0 divergências em 264 lotes / 1.639 valores.

- Checklist "Comprovante de estado civil": casado → certidão de casamento; união estável → declaração ou certidão de casamento; divorciado → certidão de casamento com averbação (all loteamentos); solteiro → certidão de nascimento only for Unique, Vale do Sol, Reserva do Vale. Without a loteamento it shows as conditional with a note.
- New doc types: Declaração de união estável, Certidão de casamento com averbação, Certidão de nascimento.
- GET /api/documentos/checklist (estado_civil, pessoa_id, loteamento_id); GET /api/people/{pid} adds checklist_documentos.
- 8 demo leads "TESTE – ..." (demo_teste=true, keep) via backend/scripts/seed_demo_leads.py.
- Mobile push/title fixes delegated to Expo specialist.

## 2026-10 Rodada: tabelas do Vale do Sol
- Vale do Sol agora tem 2 subdivisões (motor padrao): Etapa 1 (8 lotes, QD18/19, planos 24/120/180/240/300, entrega 180 dias) e Etapa 2 (97 lotes, QD05/06/08/09/16/17, 24/48/120/180/240/300, entrega 24 meses). As duas têm entrada de 5%, coordenação de 0,5% cobrada à parte, taxa de 0% e correção IPCA + 6% a.a. a cada 12 meses.
- Os planos com anual (180+15, 240+20, 300+25) usam o valor da anual impresso para cada lote (R$ 2.000 ou R$ 2.500). Eles só existem para os lotes das tabelas "com anual".
- Novos arquivos: parser backend/tabelas_vale_sol.py (ignora as linhas ocultas) e scripts/setup_vale_sol.py. A tabela "com anual" é mesclada na tabela da etapa que já existe. O rascunho ganhou o campo `leitura`. Testes em tests/test_vale_sol.py.
- Comparação: 1.255 valores; todas as parcelas iguais; 7 diferenças de 1 centavo no "valor a parcelar".

## 2026-11 Rodada: escala de plantões, ordem alfabética, tabela Botânico, bug troca de produto
- Botânico: o PDF Black Friday é idêntico à v1; o rascunho v2 foi descartado. A campanha agora vale até 30/11/2026.
- Escala de plantões (web + backend):
  - Locais de plantão com 1 ou 2 períodos e número de vagas.
  - Geração automática igualitária ou personalizada, com regras: fixo, recorrente, adicional, restrição de período, indisponibilidade e limite.
  - Corretores Focados têm aviso e exceção; ajuste manual por arrastar ou clique; publicação; modelos de regras.
  - Telas: minha escala (caixinhas ou lista), escala geral com exportação em PDF e imagem.
  - Trocas, cessões e ofertas com aprovação opcional do gerente; ausência com vaga oferecida aos colegas.
  - Solicitações com decisão e prévia dos afetados; painel com histórico; lembrete na véspera.
  - Permissões novas: escala.ver, escala.equipe e escala.gerenciar. Código em routes_escala.py e escala_gen.py; testes em tests/test_escala_gen.py e test_escala_api.py.
- Ordem alfabética (pt, sem diferenciar acento e maiúscula) nas listas de loteamentos e produtos. Novo produto GARDEN, um condomínio de apartamentos de alto padrão, ainda sem tabela.
- Bug corrigido na tela de orçamento: ao trocar o produto, as regras são recarregadas do servidor e as condições reiniciadas, com confirmação; resultados de cálculo antigos são ignorados; ao trocar o lote, o plano é reiniciado. Na proposta, trocar o loteamento limpa o lote e a validação.
- Próxima rodada: quadro de entrada com 3 linhas.

## 2026-11 Rodada: quadro de entrada com 3 linhas
- O cálculo (POST /calc) agora devolve `entrada.quadro` com três linhas: entrada total, entrada da loteadora e entrada da imobiliária. Cada linha traz rótulo, valor, forma de pagamento e as partes; a da imobiliária traz também a divisão interna, e o quadro pode trazer um aviso. A loteadora fica com o centavo do arredondamento.
- Reserva do Vale: a imobiliária recebe a intermediação, 10% do valor apurado (campo intermediacao_pct), dividida entre IDEAL (arredondada para baixo) e LUH (que fica com o centavo). O que passar disso vai para a parte "Proprietária".
- Unique: a entrada total = sinal URBA + parcelas da entrada + comissão.
- Vale do Sol: novo campo entrada_imobiliaria_pct. Vazio = aviso "Divisão da entrada não configurada"; aceita vírgula.
- O quadro aparece na tela de cálculo, na proposta e no PDF do orçamento (o PDF não mostra a divisão interna). Os 3 casos de teste batem no centavo.

## 2026-11 Rodada: Unique – Ato Urba, Desconto Urba, À VISTA, Prazo Máximo
- O Ato Urba tem mínimo de 1% e referência de 3%. Abaixo de 3%, a diferença é dividida nas parcelas da entrada, com o centavo de ajuste na última (campo `entrada.diferenca_urba` e parte "Parcelas da diferença até 3%").
- O botão À VISTA (`urba_avista`, agora precisa ser ligado explicitamente) só fica disponível com Ato Urba a partir de 3%. Ele aplica o Desconto Urba automaticamente pela faixa (`faixas_desconto`); o desconto manual não vale mais para o Unique.
- A entrada mínima de 8% passa a considerar o total pago à Urba (Ato Urba + diferença) mais a comissão.
- O quadro de entrada ganha `quadro.itens` (só no Unique). O campo de prazo agora se chama "Prazo Máximo 180".

## 2026-11 Rodada: ajustes Unique (quadro/botões), troca de loteamento via espelho, rótulo Botânico — DONE (iteration_22)
- Unique quadro: no "Entrada total equivalente"; Desconto Urba right below Ato Urba (calc/memória/PDF/proposta)
- Switches "À VISTA"/"Plano Fácil" (conditions in tooltip), persist across recalcs; <3% Ato Urba disables À VISTA
- Quote detail "Editar" → /orcamento/novo?de=<id> restores params incl. switches
- Changing loteamento in orçamento/proposta → espelho (para, cli) with banner + Voltar (restaurar=1)
- Botânico entrada label "Entrada"

## 2026-11 Rodada: editar o mesmo orçamento e outro prazo na Unique — DONE (iteration_23)
- PUT /api/orcamentos/{id}: updates in place (same id/numero/links), historico + audit "orcamento.editado"
- Unique "Outro prazo do plano direto" (param prazo_direto, ≤ prazo_max)

## 2026-11 Rodada: Unique – Plano Fácil só no 24+156, parcelas da entrada < 3%, prazo único — DONE (iteration_24 + fix)
- PF only changes the "Plano Fácil – 24 + 156" plan (shown only when on); other plans unchanged
- Entrada series grouped as "N × valor (última X)"; dates aligned to due day
- "Outro prazo" removed; "Prazo Máximo 180" is the prazo (1..max); calc/orçamento use selected plano_id for saldo/memória

## 2026-11 Rodada: entrada/desconto pré-preenchidos, sem taxa, imprimir, validade, refresh — DONE (iteration_25 + fixes)
- Item 6: no blank/refresh, same-click no-op, serialized debounced calc, "calculando…", errors keep previous values (orçamento + proposta)
- Entrada % prefilled from printed plan (entrada_pct_tabela); named table discounts (quadro.descontos) in screen/PDF; campanha from AI upload + PUT /tabelas/{tid}/campanha
- Rates hidden in plan names/memória/índice/PDF; Imprimir (POST /orcamentos/preview/pdf); validade field (body.validade) + Vencido

## 2026-11 Itens 7–10 — DONE (iteration_26 + fixes)
- 7: Documentos exigidos per loteamento (GET/PUT /loteamentos/{lid}/documentos-exigidos), checklist by produtos de interesse (Pendente/Anexado/Dispensado, cônjuge), proposta blocks obrigatórios
- 8: Clientes e Proprietários unified (/pessoas, filter, abas, papel on/off, CPF existente dialog, vínculos)
- 9: Meu CRM kanban (/meu-crm; routes_meucrm.py): etapas, follow-ups auto, visitas w/ lembretes+avisos imobiliária, encerrados+reativar, perfil de atendimento, plantão follow-ups
- 10: scripts/setup_equipe_real.py — test users removed, 11 real corretores (incomplete, no access yet)

## 2026-11 Logotipo no PDF — DONE (web)
- Configurações → Imobiliária → "Logotipo da LUH": enviar/trocar/remover (PNG/JPG/WEBP ≤3MB, normalized to PNG); DELETE /api/settings/company/logo
- Logo printed on orçamento PDF (Imprimir/preview, saved, public link) and generated proposal docs (pré-contrato, registro de assinaturas)

## 2026-11 Resumo do Dia (Meu CRM) — DONE (web)
- GET /api/crm/resumo-dia?corretor_id= → {data, followups_hoje, atrasados(dias_atraso), visitas_hoje}; card on top of Meu CRM (ocultar/mostrar per day), click opens lead

## 2026-11 Painel do Gestor e Meta do Dia — DONE (web)
- Contacts logged in crm_followups (previsto_para); GET /api/crm/meta-dia, GET /api/crm/painel-gestor (ADMIN/GERENTE/SUPERVISOR, team via hierarchy)
- Meu CRM: "Meta do dia" card (concluídos de previstos) + tab "Painel do gestor" (atrasados side by side per corretor)
- Pending: which of the 11 corretores is gerente/supervisor (promote in Usuários + set superior of the team)

## 2026-11 Resumo do dia às 8h (push) — DONE (backend + web)
- resumo8h_tick (once/day/user, crm_cfg resumo_ativo/resumo_hora, user resumo_8h opt-out; skips acesso_pendente) → notify() = in-app + web push + Expo push
- GET/PUT /api/crm/resumo-8h, POST /api/crm/resumo-8h/teste; Meu CRM toggle + "Enviar teste agora"; Configurar: horário/ativo
- iPhone app push depends on Expo Project ID (not provided yet)

## 2026-11 Resumo do Gestor e Ranking Semanal — DONE (backend + web)
- resumo_gestor_tick at resumo_hora for ADMIN/GERENTE/SUPERVISOR (opt-out resumo_gestor): team atrasados by corretor + visitas; POST /api/crm/resumo-gestor/teste, PUT /api/crm/resumo-gestor
- GET /api/crm/ranking-semanal?semana=N (Mon–Sun BRT, distinct lead/day contacts on due follow-ups); card in Painel do gestor with week navigation

## 2026-11 Limpar filtros, % mínimo de entrada, regra Ato x entrada mínima (Unique) — DONE (iteration_27 + fixes)
- LimparFiltros component on Leads (consulta + meus), Agenda, Solicitações, Usuários, Pessoas (clears ?papel), Espelho, Meu CRM, Encerrados
- loteamento.percentual_minimo_entrada (PUT /api/loteamentos/{lid}/percentual-minimo-entrada, GERENTE/ADMIN); Unique = 3.00, synced both ways with regras.entrada_urba_pct
- Unique: Ato ≥ min auto-liga À VISTA (broker can turn off); Ato < min: off, parcelas required, alert "Ato abaixo de X% – diferença de R$ … parcelada em N vezes de R$ …"

## 2026-09 – Unique: sem acréscimo de 0,5% no parcelamento da diferença do Ato
- calc_unique: Ato Urba < % mínimo (3%) → diferença (lote sem desconto × 3% − Ato) ÷ N, sem acréscimo; Ato ≥ 3% mantém 0,5%.
- Quadro/partes/composição/memória/saldo atualizados; ficha PDF Unique soma diferença + entrada parcelada por parcela.
- Memória de cálculo sem numeração duplicada.

## 2026-09 – Unique: parcelamento da entrada sempre "quantidade × valor único"
- Parcelas da diferença até 3% iguais: round(diferença ÷ N, 2); exibição "N × R$ x" (tela, memória, PDF, proposta, vencimentos).
- Saldo a financiar usa o total efetivamente parcelado (N × valor); sem parcela de ajuste.

## 2026-09 – Nota dos 0,5% (Unique) e Reserva com/sem cliente (todos os loteamentos)
- Unique: nota no quadro explicando que os 0,5% não se aplicam com Ato Urba < 3%.
- Reserva SEM cliente (padrão 30 min) e COM cliente cadastrado (padrão 2h); avisos 10/30 min; parametrizável por loteamento em minutos/horas (ADMIN).
- POST /api/reservas cliente_id opcional + justificativa; POST /api/reservas/{id}/vincular-cliente; contrato exige cliente.
- Prazos gravados na reserva (mudança de config não afeta reservas em andamento).
- Renovação do mesmo lote pelo mesmo corretor: tipo "renovacao" pendente com justificativa → gerente aprova/recusa.
- Histórico no lote (lots.historico) e na reserva. Web + mobile.

## 2026-09 – Plano Fácil parametrizado em qualquer prazo (Unique) + Painel de Reservas
- pf_qtd/pf_valor em Configurações (ADMIN), histórico em regras_historico; orçamentos guardam snapshot.
- Plano Fácil ligado → todos os planos "24 × R$ 1.299,00 + Nx"; taxa do Plano Fácil (0,65%) em TODOS os prazos, igual ao simulador da Urba; parâmetro pf_taxa_modo ("todos" | "faixa") editável pelo ADMIN.
- Painel de Reservas (gerente) em /reservas, web + mobile: ativas por corretor, ordenadas por vencimento, com tempo restante.

## 2026-09 – Prazo na aprovação, Aviso ao gerente, Filtros nas listas
- POST /api/reservas/{id}/decidir aceita prazo_min (só renovação; 0 < prazo ≤ prazo cheio); aviso proporcional.
- Aviso "Reserva vencendo" também ao GERENTE do corretor (push web/Expo).
- Filtros situação + período (data de criação) + "Limpar filtros" em Orçamentos, Propostas e Reservas (web + mobile).

## 2026-09 – Entrada pretendida pelo cliente (Unique)
- Params entrada_pretendida (R$) + abater_comissao (bool). OFF: Ato Urba = valor; comissão à parte. ON: Ato Urba = valor − comissão (faixa de desconto conferida iterativamente).
- Quadro/memória/PDF do orçamento/proposta (observações) mostram "Entrada pretendida: R$ X (somente Urba | comissão abatida deste valor)". Web + mobile.
- Correção: entrada pretendida digitada no próprio Ato Urba (% ou R$); chave "Abater a comissão" abaixo do campo; linha "Entrada pretendida" só quando o valor difere do padrão ou a chave está ligada.
- Título dos planos Unique sempre "{n}x"; com Plano Fácil ligado, linha "+ Plano Fácil" abaixo (subtitulo), em tela/PDF/proposta, web + mobile.
- Chave "Abater a comissão" só habilita com Ato Urba digitado > faixa máxima (10%) do lote sem desconto; desliga sozinha abaixo disso (entrada.abater_disponivel/abater_limite/abater_aplicado). Web + mobile.

## ETAPA 1 (2026-11): implemented
- Unique, Plano Fácil ON: the term is the number of financing installments after the 24 PF installments. Only 24+term ≤ 180 is shown (up to 156x). Prazo >156 gives a warning. PF OFF shows every plan including 180x. Item-12 blocks removed. Lot 01/14, Ato 21.039, discount 10%: 36x = 24×1.299 + 36×5.577,83; 156x = 24×1.299 + 156×1.824,41.
- Mobile installment board no longer shows the financing total.
- Chave Pix (broker/admin, validation, history, manager notified): web Perfil/Usuários, mobile Perfil.
- Mensagens Equipe/Clientes (models, schedules, app/push/e-mail, manual WhatsApp list, test send, history, birthdays, LGPD consent + unsubscribe link): web full; mobile list/actions.
- Extração Clientes/Leads (filters, columns, models, Excel/CSV/PDF, masking, scope, alert on large extractions): web full; mobile preview.
## Backlog
- P1: ETAPA 2.
- P2: UI for the extraction history and config; dd/mm/aaaa calendars in Mensagens/Extração; selects instead of raw ID fields in the Mensagens clientes filters; export and message editor on mobile.

## ETAPA 1 web wrap-up + icons round, web (2026-11-14)
- Photo, PDF and image buttons are icon-only, centered, with title/aria-label (Orçamento, Escala geral, Loteamento card, public quote, Imóvel photos, Mensagens photo, Solicitações).
- /extracao: extraction history (friendly filter labels) plus admin config (alert limit, broker can extract). Extração and Mensagens use dd/mm/aaaa DateInput. Client-message filters use selects.
- Pending: the mobile side of the icons round (another developer), ETAPA 2.

## ETAPA 2 (2026-11-14): backend + web done, mobile pending
- Flow: the corretor sends the proposta for approval (lote reserved during approval). The gerente approves, which emits it and makes it a VENDA; he can also return it for adjustment or refuse it. On approval the system records the parcelas (imobiliária / loteadora / plano) and the commissions as "Prevista". No boletos are generated at that point.
- Boletos a Gerar: solicitar → aprovar/recusar → generate in Asaas (immediately or X days before the due date). Editing a parcel returns it to approval. Every parcel has a history.
- Editable parcelas da imobiliária: automatic recalculation of the following ones, a red difference warning, and saving/sending blocked until the sum matches.
- Commission rules per product (corretor, captador, supervisor, gerente, diretor; percentage or fixed; choice of base). Botânico rule: 2.5% / 0.5%. DIRETOR level toggled in Estrutura. GERENTE_ADM profile has full powers.
- Asaas webhook with token, idempotent: payment → parcel paid + commissions released; overdue; refund/chargeback reversal (debit if the commission was already paid). Manual sync plus the weekly check.
- Contas a Pagar: entries, totals, Excel/PDF export, lote do dia with the pendências box, approval, payment by manual receipt or Pix via Asaas, lote history, report of overdue commissions, payment parameters (day, carência, minimum, % nota, retenção, payment method, multa/juros).
- Minhas Vendas (grouped by product, WhatsApp/call icons, boleto PDF, Pix QR, copia e cola, linha digitável, WhatsApp/e-mail send). Extract in Meus Boletos e Comissões. Integrações page: Asaas, Push, log.
- Pending: mobile mirror; regras de comissão for imóveis de terceiros; Pix key on the Asaas sandbox account (QR Pix returns "sem chave Pix").

## Editable loteadora parcels + "Aplicar desconto de tabela" (2026-11-14), web + backend
- params.parcelas_lot [{valor, vencimento ISO, editada}] works like parcelas_imob (picks the non-imobiliária part with the most parcels: Botânico GRUPOCAP, Unique "Parcelas de entrada", proprietária/loteadora on the others). The two splits are independent. A sum mismatch, a zero value or dates out of order add erros (and erros_parcelas), which blocks save/send. Financing does not change.
- params.aplicar_desconto_tabela (default true): when false, table discounts (lot desconto_tabela, campaign/pre-sale) are removed. descontos_tabela[].aplicado=false shows struck through on screen and is left out of the PDF.
- Mobile: mirror the new params and fields (descontos_tabela[].aplicado, erros_parcelas).

## App versions / Sobre / Welcome banner / Visual identity / Mandatory first access (2026-11-14), backend + web
- routes_app.py: app_versoes (Drive link → direct download link with confirm=t, real link test, publishing blocked until "Link ativo", per-profile release, notify / re-notify pending users with push+panel+optional e-mail+assisted WhatsApp, dashboard with updated/pending/downloads, daily link check), GET /app/versao (records the version in use), /sobre, /public/identidade, /settings/identidade/{principal|escuro|icone} (PNG/JPG/SVG ≤5MB, crop, auto icon, history, restore as a stack).
- First access: core.cadastro_status (senha/completar/analise) blocks every API outside LIBERADO_SEM_CADASTRO. Required fields include e-mail, perfil_atendimento, Pix and terms acceptance. Approval by the gerente for his own team (usuarios.aprovar) or by the master; Devolver with motivo; screen /aprovacoes-usuarios. Users created via POST /users start pending. ADMIN principal exempt. Setting general.exigir_reaprovacao_incompletos (default false).
- Mobile: mirror these (send versao/plataforma=android to /api/app/versao; download via /api/app/versao/{id}/download; the cadastro_status gate; welcome banner).

## Fix: broker registers leads by hand (2026-11-14)
- New permission leads.cadastrar, on for CORRETOR (default and saved profiles, migration migrar_permissoes_leads). POST /api/leads without leads.gerenciar: the lead is assigned to the broker, the timer starts, and a duplicate phone/e-mail returns 409.
- "Novo lead" button (meus-novo-lead-btn) on "Meus leads", web and mobile (mobile/app/leads.tsx), reusing the NovoLead form.

## Nova rodada (12 itens) — PARTE 1: items 5, 8, 10, 6, 3, 4, 9 (2026-11-14), backend + web
- Root cause, item 5 (web and app): the 11 real brokers were created with superior_id=None (scripts/setup_equipe_real.py), so manager_of() returns nothing. The gerente does not see or get notified about a broker's pending imóvel; only the ADMIN does. There was no "Imóveis a aprovar" screen. The app's save is the same as the web's (same API, errors shown in a toast).
- Item 5: publicacao pendente|ajuste|recusado|aprovado; imóvel.gerente_id. GET /imoveis?escopo=meus|aprovar|carteira. POST /imoveis/{id}/publicacao {decisao: aprovar|devolver|recusar, motivo} (motivo required for devolver/recusar; same team, or ADMIN; pendente only). Captador resend → pendente. Notifications at each step.
- Startup recovery (backend/recuperacao.py, idempotent): fixes imóveis (publicacao/status/lists/captador_name/gerente_id plus a one-time notification for pending ones) and people (nome from nome_completo/razao_social/lead, tipos, owner_id from created_by/lead), and marks proprio leads. Audit "sistema.recuperacao".
- Item 8: GET /people returns `rotulo` (name – CPF ***.xxx.xxx-** – (61) 9****-1234), alphabetical (pt collation). Web ClienteSelect has a search box and "Novo cliente" (/clientes/novo?retorno=…&cli=). Root cause: the code reads `nome` correctly on web and mobile; production records must be missing the name/owner/tipos or have an unlinked hierarchy → recovery.
- Item 10: "Memória de cálculo" removed from CalcResult (web) and from the orçamento PDF. CRI kept as a separate note.
- Item 6: missing documents no longer block validar/emitir; avisos_docs "Lembrete: solicitar …"; checklist card; proposta.docs_pendentes shown to the gerente.
- Item 3: a broker's own lead: origem "Captação própria do corretor" or "Plantão – {local}", proprio=true, no roleta, timer only if leads_cfg.timer_lead_proprio (default false). Duplicate with another broker → 409 without data, plus a notification to his gerente.
- Item 4: only GERENTE/ADMIN transfer proprio leads (atribuir/reatribuir-roleta); a transfer sets proprio=false; origin notified with de/para/motivo; audit lead.transferido.
- Item 9: LeadIn.plantao {local_id, visita {modo agora|agendar, inicio, observacao}}; GET /leads/plantao-hoje; visit created (visitou + follow-up / agendado + lembretes); GET /leads-plantao-painel; "Por plantão" tab; "Salvar e cadastrar outro".
- Mobile (to mirror): Imóveis tabs and decisions, the new endpoints above, the plantão form, the rotulo picker, and removing the memória section from mobile CalcResult.
- PARTE 2 pending: items 1, 2, 7, 11, 12.

## Nova rodada (12 itens) — PARTE 2: items 1, 2, 7, 11, 12 (2026-11-14), backend + web (routes_rodada2.py)
- Item 1: "Transformar em cliente" (lead, Meu CRM); BuscarLead on /clientes/novo (GET /leads-conversao); prefill ?lead=; duplicate check GET /people-duplicados plus POST /leads/{id}/vincular-cliente; "Histórico do lead" card (GET /people/{id}/lead-historico); CRM card "cliente" badge.
- Item 2: autocadastro: POST /autocadastros → link (og preview via /api/public/link), mensagem, whatsapp_url; public /cadastro/:token (GET/POST /public/autocadastro/{tok}, /documentos); anti-bot honeypot plus a 5s minimum, timed from the server GET; LGPD; spouse plus regime required when married (stored in conjuge.regime_casamento). /autocadastros page: validar (CPF merge only within the user's scope) and devolver. Config: GET/PUT /config/autocadastro.
- Item 7: MultiDocs: /people/{id}/documentos/lote (AI type/titular suggestion), PUT …/{fid}, …/paginas, …/substituir, …/ler.
- Item 11: /public/logo, /public/icone, /public/contato; header and footer on public pages; favicon; og:image fallback to the logo; e-mail template logo plus {{RODAPE_EMPRESA}}. Logo and contacts are not configured yet (Configurações → Imobiliária).
- Item 12: GET /equipe/acessos (status), POST /equipe/enviar-acesso {user_ids|todos_pendentes|so_passo} (48h temp password, e-mail, WhatsApp link, acesso_envios, summary notification); GET/PUT /config/acesso-mensagem; /passo-a-passo page plus PDF.
- "Documentos exigidos" text: Obrigatório no longer blocks the proposta (web plus mobile string).
- Tests: tests/test_iter43_parte2.py 19/19; report iteration_43. Test data cleaned.
- Backlog: merge the old "Mensagens" access template with the new one; Conferir dialog masks and an "Expirados" filter; mobile mirror of PARTE 2.

## Rodada: Central de Notificações + correção do Controle de Versão (2026-11-15), backend + web
- Diagnosis (before): VAPID keys and sw.js existed (icon.svg, no device list or prefs); the bell was hidden without notificacoes.ver and had 50 items, no per-item read and no history page; notify() had no type, dedupe, delivery record or retry; the app used the Expo push API (/push/expo-register); the Integrações counter read the wrong collection (expo_tokens). Version: web read localStorage and the server replaced an empty installed version with the latest PUBLISHED one, so there was never a difference; "Atualizar" only wrote the new number into localStorage.
- core.notify: tipo (8 categories), critico, chave dedupe (6h), canais, push_status; db.push_fila with retries (2^n min, 5x) via processar_fila_push plus fila_job (30s); prefs (push_off per tipo; critical events ignore it), silêncio, integracoes.push_ativo; entregar_push = Web Push + legacy Expo + Emergent relay (EMERGENT_PUSH_KEY placeholder until build).
- routes_notif.py: feed with filters, read/read-all, notif-prefs, push/subscribe (device), push/estado, register-push (relay), me/dispositivos, push/test, push/status, push/painel, push/pedir-ativacao, avisos-importantes.
- Version: APP_VERSION in frontend/src/version.js plus platform (web/pwa/ios_pwa); /app/versao never substitutes a version; versions have plataformas; any newer obrigatória version blocks; check interval (app-versoes-config); modal or blocking screen; SW update + cache clear + reload.
- Web: bell for everyone, /notificacoes, Avisos importantes, Meu perfil → Notificações, permission prompt, Integrações push painel, LUH icon-192.png.
- Tests: tests/test_iter44_notificacoes.py 12/12; report iteration_44.
- 2026-11-15: embedded version set to 1.0.4 (mobile/app.json expo.version; frontend/src/version.js APP_VERSION). Draft 1.0.4 kept as RASCUNHO, obrigatória, mínima 1.0.4. Logic check on a temporary DB: when published, 1.0.4 is not blocked and 1.0.0 is blocked (android/pwa/web).
- 2026-11-15: versão alinhada a 1.0.5 (app.json, version.js, rascunho real 1.0.5 obrigatória, mínima 1.0.5).

## Rodada: autocadastro — primeiro nome + cargo, e aviso de cadastro finalizado (2026-11-15), web + mobile
- core.remetente / cargo_usuario / primeiro_nome; users.genero (F/M) in Meu perfil and Usuários; auth payload has primeiro_nome and cargo. {PRIMEIRO_NOME_USUARIO} {CARGO_USUARIO} work in autocadastro, orçamento, card do loteamento (old "Aqui é {corretor}" templates migrated), mensagens (aniversário default), imóvel card, proposta, boleto/Pix and devolução (web and mobile fillMsg/apresentacao).
- enviar_auto: critical notification "{nome} finalizou/reenviou o cadastro – confira e valide", link /autocadastro/{id} (web route opens Conferir; mobile mapLink); Avisos importantes until validar/devolver; history on autocadastro, lead and pessoa; lembrete_auto_job (lembrete_horas, default 24) reminds the sender and notifies the GERENTE (critical).
- GERENTE_ADM already had ALL permissions; the button is disabled only on a new client without name + WhatsApp, and now shows a hint (web and mobile).
- Tests: tests/test_iter45_autocadastro_cargo.py 12/12; report iteration_45.

## Rodada: datas, sexo, telefone com país, maiúsculas, intermediação Botânico (2026-11-15), web + mobile
- Phones: digits/only_digits keep "+CC" for foreign numbers and drop "+55" (BR stays 10-11 digits); waNum/wa_num are used for every wa.me link; PhoneField (web) and PhoneInput (mobile) have a country select; maskPhone is country-aware.
- Uppercase in client, autocadastro and lead forms (except e-mail/pix); the backend uppercases nome and conjuge.nome (people, leads, autocadastro).
- Sexo select: Feminino / Masculino / Prefiro não informar; users.genero accepts N (neutral cargo).
- Autocadastro: dd/mm/aaaa dates (DateInput), regime as a select, recado normalized.
- Botânico: param-parc-inter is a 1x..8x select; calc clamps to 8.
- Tests: tests/test_iter46_formatos_telefone.py 14/14 plus iter45; report iteration_46.

## Rodada: Orçamento — nome do PDF, sem totais, quadro de entrada (2026-11-15), web + mobile
- nome_pdf_orc (Orcamento_{Emp}_{Q|C}{quadra}_L{lote}_{Cliente}_{dd-mm-aaaa}.pdf) in Content-Disposition on all PDF endpoints, pdf_nome on the orçamento and public payload, and PDF title; web download uses it, mobile share/postPdf too.
- PDF: removed the plan totals, subtotals and TOTAL GERAL, and the loteadora/imobiliária rows of the entrada box; the screens (web and mobile) now show only the Entrada total.
- The web "Aplicar desconto de tabela" toggle already existed (production was on an older build); verified ON 852,56 → OFF 1.112,12.
- Tests: tests/test_iter47_orc_pdf_nome.py 9/9; report iteration_47.

## Rodada 11 ajustes — PARTE A (2026-11-15): items 3, 8, 9, 10, 11 (web + mobile)
- Item 3: clicking a proposta row opens it; "Voltar à lista" keeps filters and scroll (mobile card tap already existed).
- Item 8: Extração shows the list under the filters (auto, live, total, quick search, sort, pagination, selection → export of selected, row opens lead/client); Extração de Clientes is blocked for CORRETOR (menu, route, backend 403).
- Items 9/10: routes_leads_edit.py: GET /leads/{id}/edicao, PUT /leads/{id}/editar (CORRETOR own lead, phone lock trava_horas=12 or crm_etapa≠novo; others by scope; duplicate check 409/gerente warned; history; broker notified), solicitar-telefone / pedido-telefone/decidir (GERENTE/ADMIN), editar-lote, config/leads-edicao. Notes (observacoes list) stay on their own routine.
- Item 11: OfertaInstalacao (mobile browser only: apk steps from /app/apk-atual or PWA; iPhone steps; "Agora não" = 3 days; menu and Meu perfil button), events /app/instalacao-evento, report /app/instalacao-relatorio on Versões do App.
- PARTE B pending: items 1 (quick owner registration), 2 (commission split in Configurações), 4 (central country/phone config + storing +55 in the international format + address country), 5 (company address with CEP), 6 (version-nagging report + postpone limit), 7 (single session — needs the auth integration playbook).
- Tests: iteration_48 (backend 20/20; the observacoes 422 bug and 2 ReferenceErrors were fixed).

## Rodada 11 ajustes — PARTE B (2026-11-15): items 1, 2, 4, 5, 6, 7 (web + mobile)
- New module backend/routes_rodada11b.py (registered FIRST in server.py so /settings/sessao-unica is not swallowed by /settings/{key}).
- Item 1: POST /proprietarios/rapido (duplicate check by phone/CPF/email → 409 pessoa_existente, usar_id activates the owner role); people.cadastro_incompleto; imóvel shows the "Cadastro incompleto" badge + Completar cadastro + owner autocadastro link (/autocadastros tipo=proprietario, adapted message; validation clears the incomplete flag).
- Item 2: /config/divisao-comissao (default split + split per property type, sum = 100); captação only gets the comissão inicial (pct/valor); _comissao returns partes; PUT/DELETE /imoveis/{id}/divisao (GERENTE/ADMIN, history + notification to the captador); snapshot divisao_venda when the status becomes vendido. When no setting is saved yet (e.g. production), it falls back to the old general split (30/40/30).
- Item 4: /config/regional (países, masks, default country, exigir DDD); PhoneField/PhoneInput use the masks; País field in imóvel and company addresses. DEFERRED: converting stored phones to +55 international (storage unchanged; wa.me already prefixes 55) and País in client/broker address forms.
- Item 5: company endereco_obj with CEP autofill + phone/WhatsApp/site; the composed endereco string feeds Sobre, e-mail footer, PDFs and public pages.
- Item 6: /app/versao-evento (exibido/adiado/atualizar/bloqueio_exibido; installation confirmed automatically), postpone limit (adiamentos_max 3 / adiamentos_dias 7 → blocked), /app-versoes/relatorio-usuarios, GET/PUT /app-versoes-config.
- Item 7: single session (default ON for every role, exceptions per role in Configurações → Sessões). Login returns 409 sessao_ativa → "Entrar aqui" (forcar). Old sessions are revoked with the "outro aparelho" message, the old device gets a push, the user gets an e-mail, push subscriptions are cleared, and biometrics on other devices are suspended until re-enabled. Also /sessoes-ativas, /sessoes/{id}/encerrar, /me/sessoes, and the sessoes_hist history.
- Tests: iteration_49 (31/31 backend incl. iter48; web 95% → login message on full reload fixed). The setup script (tests/ui_setup_iter48.py) is now self-contained and the tests send forcar.

## Round: Pix "Usar meu CPF/nome" + orçamento por valor (2026-11-15, web + mobile)
- PixCampos (web components/PixCampos.jsx, mobile src/components/PixCampos.tsx): "Usar meu CPF" (CNPJ for PJ) / "Usar meu nome", "Confirmado – mesmo titular do cadastro" badge, warning + blocked save when the titular differs. Used in Meu perfil/Usuários (PixCard), first access, and proprietário forms (bancario.pix_tipo/pix/pix_titular/pix_titular_doc).
- Backend: _pix_valida also checks the name (accent/case-insensitive); PUT /pix-liberacao/{usuario|pessoa}/{id} (ADMIN = gerente master); people Pix validated (PJ exempt), with history + "Pix de proprietário alterado" notification.
- Orçamento por valor: /calc and /orcamentos accept valor_simulacao without lote_id (virtual lot, no table/campaign discount); simulacao flag in the PDF (filename Orcamento_{Emp}_SIMULACAO_{Cliente}_{data}.pdf), detail, list, public link, e-mail and notifications; a proposal from a simulation is blocked (asks for the lot in the espelho). Web/mobile: "Valor para cálculo (R$)" field below the product; the lot select is disabled while a value is typed or when there are no lots.
- Tests: iteration_50 (backend 19/19; the web TDZ crash and the discount reset were fixed after the report).

## Round: Entrada – parcelas com valor total (2026-11-15, web + mobile)
- calc.parcelas_somadas → quadro.parcelas {ato, lista[n, vencimento, loteadora, imobiliaria, total], total_entrada, resumo}: loteadora + imobiliária summed per due date (ato on its own row). quadro.total.forma is rebuilt from the summed rows, and the Unique "Entrada pretendida" detail shows the real ato.
- Web/mobile ParcelasEntrada block (composition in small text on screen); the PDF shows totals only (Ato, Parcela N, TOTAL DA ENTRADA) and drops the "Entrada — parte" table; the header Entrada uses total_entrada. ParcelasImob got "Parcelar em Nx" (web + mobile), so the commission can be split.
- The PDF "Composição dos pagamentos" table (loteadora vs intermediação) is kept as before; to be confirmed with the user.
- Tests: iteration_51 (9/9 backend; web flows pass).

## Bug fix (2026-11-15): 500 on Imóveis de terceiros with old/incomplete data (production)
- Root cause: _valores/_comissao used float() on old values ("R$ 50.000,00", "5,5", "", None, comissao/situacao None), and the detail read x["pessoa_id"] from old owners that had no id.
- Fix: tolerant num() in routes_imoveis; dict guards in _comissao/divisao_do/divisao_cfg; owners normalized in the detail; web/mobile camposTipo handle tipo null; the address no longer shows "/undefined".
- Regression test: backend/tests/test_imoveis_dados_antigos.py (with and without the divisão setting).

## Bug fix (2026-11-15): 500 on "Aprovar e emitir" for old proposals (production)
- Reproduced in preview with an old-format proposal (values saved as text "R$ ...", no envios/quadro/composicoes/tipo/inicio, commission rule "2,5") via notification → proposal → Aprovar e emitir: brl/r2 crashed in docs.campos (TypeError str __round__), then KeyError 'inicio'; the web detail also crashed (undefined.map on missing lists).
- Fix: calc.num/normaliza_numeros (r2 accepts text); routes_propostas.compat() normalizes proposals on read (lists, dicts, numbers); _efetivar normalizes before docs/sale; gerar_documentos failures are logged and fall back without aborting the approval; docs.campos tolerant (.get); gerar_venda uses num() for commission rules; web/mobile CalcResult no longer shows "(undefined)".
- Regression tests: backend/tests/test_proposta_antiga.py (seed/clean scripts in tests/), test_imoveis_dados_antigos.py.

## Round: CRM Encerrado x Descartar + Operações CRI removed (2026-11-15, web + mobile); item 1 (entrada somada) verified
- Encerrar (rule A): the lead leaves the broker (corretor_id None; encerrado.corretor_id/nome kept), optional "Recontatar em" (recontato_job notifies SDR/gerente on the date), shown in "Encerrados – pode contatar" for SDR/GERENTE/ADMIN; reactivation assigns first, then clears (no orphans). The startup migration takes existing encerrados out of the brokers' profiles.
- Descartar (rule B, routes_saidas.py): status aguardando_descarte, descarte_pendente (hidden for everyone except GERENTE/ADMIN via lead_scope + extraction), notification to gerente/admin; /leads-descarte page (web + mobile) with excluir (minimal record in leads_excluidos, LGPD anonymization for "pediu para não ser contatado"), encerrar or reativar+atribuir/roleta, batch actions; the requester is notified. Reasons are editable (crm_cfg.motivos_descarte).
- Panel /crm/saidas-painel (encerrados x descartados per broker/reason/period, from the lead's "saidas" history, which survives reactivation and exclusion). Extraction shows "Encerrado"/"Aguardando análise de descarte" + reason. /users/options?role= filter.
- CRI: removed from calc, CalcResult (web/mobile), the AI import prompt and the PDF parser; the startup migration unsets regras.cri_operacoes / lots.cri / price_tables.cri.
- Tests: iteration_52 (+ fixes) → test_iter52 14/14.

## Round: update notices and biometrics only on the phone (2026-11-15)
- Web: version.ehCelular(); on the computer AvisoVersao sends plataforma=desktop (backend /app/versao returns sempre_atualizado, no nova/bloqueio) and only runs a silent SW update (SKIP_WAITING + reload on controllerchange, checked every 30 min). Phones/PWA keep the notice, the postponements and the block.
- Painel/relatório: atualizados × pendentes only for mobile; desktop users = "Web – sempre atualizado"; avisar/reavisar skip desktop users.
- Biometrics: hidden on the computer (login button, invite after login, Meu perfil); backend refuses registration from a desktop UA; startup migration recuperacao.biometria_computador marks desktop WebAuthn credentials desativada_computador (login refused). The native Expo app is always mobile (unchanged).

## 2026-11-15 — Pasta fixa do Drive para os APKs
- Versões do App: card "Pasta do Drive dos APKs" (GET/PUT /api/app-versoes/pasta, settings id=pasta_apk) com Salvar/Abrir pasta; atalho para a pasta no formulário de nova versão.
- Link de pasta é recusado como link de versão (exige o link do ARQUIVO .apk); download no celular continua direto no APK da versão atual.
- Mobile Expo: sem mudança (já baixa direto via /api/app/versao/{id}/download). Versão do código 1.0.10.

## 2026-11-15 — Download do único APK da pasta fixa
- Pasta fixa pré-preenchida (migração idempotente no startup, settings pasta_apk) com o link do usuário; editável em Versões do App + "Testar pasta".
- Backend lê a pasta pública via drive.google.com/embeddedfolderview (sem chave) e usa o ÚNICO .apk dela em /app/versao/{id}/download, /app/apk-atual e avisos; fallback = link próprio da versão. Link da versão agora opcional.
- Pendência do usuário: compartilhar a pasta como "Qualquer pessoa com o link – Leitor" (hoje está privada).

## 2026-11-16 — Distribuição roleta/corretor direto + Roleta do Plantão
- Perms novas leads.distribuir e roleta.plantao (SDR, SUPERVISOR, GERENTE, DIRETOR, ADMIN; migradas). Botão Distribuir (roleta ou corretor direto com busca) na consulta, ficha e cadastro de lead (web + mobile). Histórico "Atribuição direta"; ordem da roleta inalterada.
- Roleta do Plantão (backend/roleta_plantao.py): uma por empreendimento; participantes = escala publicada do dia/horário (locais do empreendimento) + ajustes do turno (retirar/incluir/voltar, com motivo); virada de turno zera ajustes e pede confirmação a SDR/gerentes (reenvio único após N min); 1 corretor só = atribuição direta; fora do plantão / sem roleta = Aguardando distribuição + aviso SDR/gerente. Corretor vê só "participando/não participando".
- Teste: iteration_53 100%; /tmp/rp_test.py 19/19.

## 2026-11-16 — Firebase google-services.json
- mobile/google-services.json (projeto luh-imoveis, pacote com.emergent.luhimoveis.rrafk1) + app.json android.googleServicesFile. expo-notifications mantido; eas.json intocado; versão 1.0.10.

## 2026-11-16 — Celulares registrados, aviso do plantão, leads aguardando
- GET /api/push/celulares (+ pedir-ativacao) para ADM/gerente (integracoes.gerenciar ou equipe.editar): tela "Celulares registrados" web /celulares e mobile /celulares.
- Aviso do Plantão: no início de cada turno (sync da Roleta do Plantão) cada corretor escalado recebe push "está/não está na roleta" (ou "único corretor"); retirar/incluir manual também avisa. Evento roleta.plantao_turno (crítico).
- GET /api/leads-aguardando (leads.distribuir): aba "Aguardando distribuição" em Leads + aviso no painel, com botão Distribuir em cada lead (web + mobile).
- /tmp/rp_test.py 25/25 PASS.

## 2026-11-16 — Lembrete do plantão e alarme de espera
- lembrete_tick: push ao corretor 30 min antes de cada plantão publicado (1 vez, plantoes.lembrete_em).
- espera_tick: lead aguardando distribuição >15 min → push a gerente/ADM/SDR (1 vez por espera; leads.aguardando_desde/alarme_espera_em, zerados ao distribuir). Lista "Aguardando" mostra "esperando há X min · gerente avisado" (web + mobile).
- Ajuste: tempos parametrizáveis em Configurações › Leads e timer (GET/PUT /api/config/alertas-plantao, settings alertas_plantao; padrão 30/15, 5–240 min); alarme de espera repete a cada intervalo enquanto o lead não for distribuído (leads.alarmes_espera).

## 2026-11-16 — Presença no plantão
- POST /api/plantoes/{pid}/presenca ("Estou no plantão": plantão em andamento ou o próximo dentro do tempo do lembrete), GET /api/plantao/meu-hoje, GET /api/plantao/presenca-hoje (gestores). Gerente/ADM avisados ao confirmar.
- Só entra na Roleta do Plantão quem confirmou presença (ou incluído pelo gerente; confirmar participando sem presença = inclusão manual). Ao confirmar, entra no fim da fila e recebe leads em espera.
- Aviso ao escalado sem presença no início do turno ("NÃO vai receber os leads de forma automática") e lembrete com botão "Estou no plantão" no próprio aviso (web NotifItem / mobile NotifBell; presenca_ok esconde o botão). Card no painel do corretor; painel "Presença no plantão hoje" para gestores.
- Testes manuais em /app/backend/tests/manual (pr_test 11/11, rp_test 29/29); iteration_54 corrigido.

## 2026-11-16 — Push Android direto pelo Firebase
- backend/fcm.py: upload do service-account.json em Integrações (só ADMIN; validado no Google, guardado criptografado com Fernet derivado do JWT_SECRET em settings firebase_sa, nunca exibido; substituível), aviso se project_id != luh-imoveis, POST /api/integracoes/firebase/testar (push de teste ao celular do admin).
- Envio do app SOMENTE via FCM HTTP v1 (core.entregar_push → fcm.push_app); relay Emergent removido do envio e do /register-push (agora guarda o token nativo). Tokens UNREGISTERED removidos. Sem mudança no app (1.0.10 já registra o token).

## 2026-11-16 — BUG orçamento por valor (sem lote)
- Causa: no Novo Orçamento, escolher o empreendimento chamava irAoEspelho (redireciona ao espelho) e o campo de valor ficava bloqueado até haver empreendimento na tela (disabled={!lid}); existe no código atual (web e app).
- Correção: seletor de modo "Por lote (espelho)" / "Por valor informado (sem lote)"; no modo valor o empreendimento fica na tela, valor com máscara R$, lote bloqueado, troca de empreendimento reinicia campos; rótulo "POR VALOR INFORMADO – sem lote". Campanha/desconto de tabela vigente agora entra no modo valor (backend não força mais aplicar_desconto_tabela=False); botão continua desligando.
- Conferido: Unique 199.990 PF 24×1.299+156×1.824,41; Botânico 149.963,48 8% 228×852,56 (desligado 1.112,12); Vale 294.370,89 240×1.898,07.

## 2026-11-16 — Desconto promocional temporário (cadastro do loteamento)
- PUT /api/loteamentos/{lid}/promocao (ADMIN/GERENTE): regras.promocao {ativa,nome,tipo valor|pct,valor,inicio,fim} + regras.desconto_max_corretor {tipo,valor}. Card na aba Dados (web + mobile).
- calc._aplicar_promocao: vigente só entre início e fim; substitui a campanha da tabela; entra sozinha (por lote e por valor), botão desliga; não soma com o desconto do corretor (vale o maior, com alerta).
- Máximo do corretor cadastrado: BLOQUEIA (sem aprovação) com "Você extrapolou o limite de desconto. O máximo permitido neste loteamento é X" em /calc, orçamento e proposta; ADMIN/GERENTE sem limite. Sem máximo cadastrado = regra antiga de aprovação.
- tests/manual/promo_test.py 12/12.

## 2026-11-16 — Mensagem "notificações na próxima versão" removida (1.0.11)
- App: erro "FirebaseApp is not initialized" não abre mais janela; vai silencioso para /push/estado.
- Web/app "Celulares registrados": novo status "Erro no app do celular" com o motivo (só para quem gerencia).
- Versão 1.0.11 (app.json + version.js); google-services.json, googleServicesFile, expo-notifications e eas.json mantidos.

## 2026-11-16 — Rodada 7 itens · Parte 1: bug da chave Pix (item 7)
- Causa: tela não recarregava o cadastro após salvar (histórico vinha fresco, chave vinha da lista antiga); cadastro "Minha equipe" descartava o Pix; só ADMIN podia gravar Pix de outro.
- Correção: Pix no cadastro do corretor (web+app) gravado junto com o histórico na mesma operação; validação por tipo no campo; Gerente da equipe, Financeiro e Administrador podem alterar; tela recarrega após salvar.
- Pendente (próximas partes): itens 1 Produtos, 2 excluir lead, 3 lead que entra novamente, 4 roleta sequencial/aleatória, 5 Crie a sua conta, 6 horário de notificações.

## 2026-11-16 — Rodada 7 itens · Partes 2–5 concluídas
- Produtos (renomeação de textos e permissões "Ver produtos"); Crie a sua conta com crítica completa e sem troca de senha após aprovação.
- Excluir lead em cascata (ADMIN), com venda/boletos Asaas (cancelamento real testado no sandbox), comissões, lote liberado, log em /lead-exclusoes/log (visível em Leads para descarte).
- Lead que entra novamente: sem duplicar; card vermelho; transferência automática/pendente com 3 opções do gerente e observação do corretor; reativação; deep link ?lead=.
- Roleta sequencial/aleatória com regra da rodada; "Produtos que vende".
- Horário de notificações (padrão 08–18), resumo push, religação/bloqueio no plantão (escala + roleta), faixa vermelha, aviso a gerente/SDR, "Fora – notificações desligadas".
- Perfis: leads.excluir (ADMIN), leads.transferencia_decidir (Gerente/Admin), roleta.forma (SDR/Gerente/Admin) — migração seed migrar_permissoes_7itens.
- Testes: iteration_55 + scripts em backend/tests/manual.

## 2026-11-17 — Rodada acesso do admin + relógio noturno + nova senha + clonar acesso + Unique < 3%
- Restauro ÚNICO do admin principal na próxima implantação (marcador admin_restore_2026_11; senha = ADMIN_PASSWORD; troca obrigatória no 1º login). Bloqueado "reenviar acesso/resetar senha" na própria conta (causa da perda de acesso); confirmação antes de resetar outros.
- Nova senha: confirmação "Deseja realmente criar uma nova senha?" + aviso verde de sucesso (web e app).
- Relógio dos leads: horário noturno configurável (padrão 18:00–09:00) — lead atribuído à noite começa a contar no fim da janela.
- Clonar acesso (sempre levando): usuário → usuários; perfil → perfil novo; perfil novo → usuários. Perfis personalizados na matriz de permissões.
- Unique: Ato Urba < 3% com entrada parcelada → comissão da imobiliária parcelada junto (mesmas datas, soma por parcela).
- Logo no celular: identidade renovada ao voltar para o app/aba, sem cache longo; Sobre do app mostra versão embutida + código do build (src/build-info.ts).
- Testes: iteration_56.

## 2026-11-17 — Login limpa campos ao tocar + "Atualizar versão" na aba Conta
- Login (web e app): tocar em E-mail ou Senha apaga o conteúdo (inclusive preenchimento automático).
- Aba Conta (app: Menu → Conta; web/PWA: menu lateral → Conta): "Atualizar versão" mostra instalada × mais recente; Android baixa o APK da pasta fixa do Drive (rotina do Atualizar agora); web/PWA limpa cache e recarrega. Versão mantida 1.0.11.

## 2026-11-18 — Kanban colorido (opção)
- Meu CRM (web e app): seletor "Kanban: Normal | Colorido" (salvo no aparelho). Colorido = cores translúcidas pelo momento: verde novo, vermelho vencido/atrasado (ou timer esgotado), amarelo vence hoje, azul-claro em contato, índigo visita agendada, verde-água visitou, laranja negociação, violeta proposta, fúcsia vendido, cinza outras. Legenda na tela. Alertas "Entrou novamente"/"Transferência pendente" mantêm borda vermelha forte + selo.

## 2026-11-18 — Fix Unique: parcelas Urba + imobiliária juntas
- Causa: com Ato ≥ 3% e comissão parcelada em "Parcelar em Nx", as datas da imobiliária partiam de hoje/outro dia e não coincidiam com as da Urba; a soma só junta o mesmo dia → linhas separadas.
- Regra nova (Unique): parcelas da imobiliária vencem nas MESMAS datas das parcelas da Urba (excedentes seguem mês a mês). Uma linha por parcela, composição em letra menor na tela; PDF/link só total. Vale em orçamento e proposta (web + app). Ficha PDF Unique usa os totais.

## 2026-11-18 — Orçamento busca o lead
- Busca do orçamento (web + app) mostra LEADS e CLIENTES juntos com etiqueta [Lead]/[Cliente]; escopo: corretor vê os dele, gerente os da equipe (visible_owner_ids). Endpoint GET /api/orcamento-leads; orçamento aceita lead_id (cliente_id vazio).
- Emitir proposta de orçamento de lead → abre "Transformar em cliente" (rotina existente, dados do lead preenchidos) e volta para a proposta; converter_lead grava o cliente em todos os orçamentos do lead. validar devolve 400 code lead_sem_cliente.

## 2026-11-18 — Botão "Orçar" no lead + orçamentos dentro do lead
- Botão "Orçar" no card do Kanban, no detalhe do Meu CRM e no detalhe do lead (web + app): abre Novo orçamento com o lead (ou o cliente, se já convertido) escolhido.
- Seção "Orçamentos" dentro do lead: produto, quadra/lote ou "Simulação por valor", valor(es) por cenário, data, corretor, status, badge de abertura do link (Não enviado/Enviado/Aberto N×/Sem abertura — rastreado via orc_links) e botão "Reenviar" por WhatsApp (novo link rastreável; só p/ válidos e dentro da validade). Lista respeita o escopo de orçamentos do usuário.
- Fix crítico: GET /api/public/orc/{tok} estava ligado à função errada (422) — links públicos de orçamento não abriam; corrigido.
- Mensagem do WhatsApp (web) agora igual ao app: sem "pelo ." quando falta o telefone; simulação sem "lote -/-".

## 2026-11-18 — Lembrete de link de orçamento não aberto
- links_tick: lembrete único ao corretor quando o link (WhatsApp/e-mail) não é aberto no prazo de Configurações (orc_nao_aberto_h, padrão 24h, 1–720). Respeita o horário de notificações do corretor (espera a faixa abrir). Ignora link copiado, orçamento vencido/não válido, link já aberto ou reenviado depois.
- Notificação abre /orcamentos/<id>?reenviar=1: banner vermelho "O cliente ainda não abriu" + "Reenviar pelo WhatsApp" num toque (telefone do último envio → cliente → lead). Web + app.

## 2026-11-18 — Rodada 11 itens (v1.0.11)
- Nome automático do orçamento/cenário; até 4 cenários; cenário repetido bloqueado; PDF comparativo (paisagem, nome "A x B")
- Autocadastro: RG/CNH + órgão/UF, validação CPF, checklist de documentos pendentes (selo "documentação pendente")
- Kanban: preferência de cores salva no servidor por usuário
- Espelho "Todos"; Origens do Lead configuráveis (5 iniciais + migradas, histórico/origem_original, troca em lote)
- Aniversários: config + aviso diário aos gestores, card no dashboard
- Escala: prioridade entre escalas, conflitos (verificar/resolver), restrições de dias (corretor pendente / gerente imediata), dias da semana, vagas por turno (Unique 1; Botânico 2 aceita 1)
- Teste: iteration_62 (20/21 + fix do mover manual); dados de teste limpos
- Complemento: telefone com país + máscara no autocadastro (cliente e cônjuge) gravado em E.164 (+55...); "Verificar conflitos" não altera escala PUBLICADA sem prévia + confirmação (rascunho ajusta direto; job diário/publicação só avisam o gerente); Restrições lista só escalas ativas; test_iter62 sequencial 20/20

## 2026-11-18 — Rodada impressão + turnos + quantidade (v1.0.12)
- IMPRIMIR (web iframe/print; mobile expo-print nativo Android/AirPrint) em orçamento (prévia e salvo), proposta (Via do cliente), espelho (grade/lista + filtros), tabela; rodapé "Impresso em … por … · Página X de Y"; histórico/impressoes; ajuda "Impressão" (inclui impressora por cabo no roteador, Mopria/plugin, adicionar por IP)
- Escala: preferência de turno % (aprovada/pendente, obrigatória), grade quantidade por dia × turno (número/TODOS), exceções por período com regerar; gerador com TODOS/faltas/preferência; avisos manuais (fora da preferência, acima/abaixo da quantidade); indicadores na grade e Manhã/Tarde por corretor
- Versão 1.0.12 (app.json + frontend/src/version.js); testes iteration_63 (11/11) + regressão iteration_62 (20/20)

## 2026-11-18 — Prioridade das escalas
- Definida a prioridade padrão das 3 escalas existentes: 1) GARDEN, 2) BOTANICO DOMINGO, 3) BOTANICO SEMANA (editável em Escala → Locais). Plantões gerados/publicados não alterados (44 antes/depois, idênticos). Unique e Reserva não criadas.

## 2026-11-18 — Painel da Roleta em Fila ou Caixinhas (v1.0.13)
- Novo painel (todas as roletas): Fila de atendimento / Caixinhas (Kanban: Próximo, Na fila, Já recebeu, Fora da roleta) com preferência salva no servidor (/me/prefs/roleta); arrastar (web DnD; mobile segurar-e-arrastar + ▲▼) para reordenar, incluir/retirar do turno, devolver a vez; trava com a distribuição; atualização a cada 5s com aviso "A ordem foi alterada por X"; histórico antes/depois; ordem volta à padrão na nova rodada (Plantão sempre; demais conforme "Manter a ordem alterada")
- Permissão nova roleta.ordem (SDR, Supervisor, Gerente, Diretor, Admin); corretor vê só a própria posição (/roletas-minha-posicao)
- Testes: iteration_64 + correções (nova rodada restaura ordem já no 1º lead; editor não desfaz a ordem do painel; posição do corretor retirado) — 47/47 backend (iter62/63/64)

## 2026-11-18 — Espelho: produto preferencial (v1.0.15)
- Estrela ao lado do seletor do espelho (web + app): um só produto preferencial por usuário, salvo no servidor (users.produto_preferencial); espelho abre nele; aparece em 1º com ★; corretor só produtos que vende (focado inclui sub-produtos), demais perfis qualquer ativo; invalidação automática com aviso único; editável em Meu perfil
- Endpoints GET/PUT /api/me/produto-preferencial (permissão espelho.ver). Testes iteration_65: 9/9 backend + UI web

## 2026-11-18 — Escala: só o primeiro nome
- Grade da escala (Escala geral, Montar, imagem exportada) web + app e PDF geral mostram só o primeiro nome (nomesCurtos/nomes_curtos); se dois corretores tiverem o mesmo primeiro nome, acrescenta a inicial do sobrenome; nome completo no tooltip (web). Listas de gestão (solicitações, conflitos, restrições, preferências) mantêm o nome completo.

## 2026-11-18 — Excluir escalas já geradas
- DELETE /api/escalas/{id}: rascunho direto; publicada exige confirmar=true (409 com nº de plantões e corretores a avisar), motivo opcional; cancela trocas pendentes, registra auditoria e avisa (push + painel) corretores com plantões futuros. Botão "Excluir escala" na escala publicada (web + app).

## 2026-11-18 — Escalas (rascunho/salvas/publicação/pendências) + CORREÇÃO controle de versão
- Escalas: draft → Escalas salvas → publish to Escala Geral; changes to a published escala go to a working copy ("Publicada – alterações pendentes"); only GERENTE_ADM/ADMIN can apply or delete a published escala (server-side 403 for the other roles).
- Version: web build writes public/version.json (prebuild); PWA only gets update notices for versions already deployed in the web build; Atualizar checks version.json, reloads, retries once after clearing SW/caches, then shows "Feche o app e abra novamente". /app/versao no-store. Publish blocked if android versao_apk ≠ numero, or if a pwa/web version is above the deployed build (read by the server from /version.json). Drive download link gets &nocache. Mobile reports native versionName/versionCode (expo-application).
- Data: 1.0.14 registered as the current version (1.0.5 kept). Code stays 1.0.15 for the next build.

## 2026-11-19 — Aceite com cadastro incompleto + CORREÇÃO Editar escala
- Approval allowed with incomplete cadastro: "CADASTRO INCOMPLETO" badge, list of missing fields, confirmation dialog. Minimum data: name, e-mail and WhatsApp. CRECI is optional at signup; it is required on first access.
- First access: a mandatory "Complete seu cadastro" screen with the system locked (only Sair). Progress autosaves (/me/cadastro-rascunho). On completion: "Cadastro concluído com sucesso", the approver is notified, plus audit and historico_cadastro. Reminder to the approver after N days (default 3, editable on Aprovações).
- Edit escala: parameters snapshot saved on the escala (legacy escalas fall back to the current config, nothing written). "Editando: nome – situação" banner. "Salvar alterações (sem regerar)" via PUT /escalas/{id}/config. "Gerar novamente" asks for confirmation and can regenerate selected days only; past days are kept. "Editar" button in Escala Geral. Published escala: pending changes (copy) also carry header/params; aplicar copies them to the original.

## 2026-11-19 — CORREÇÃO: "Aprovar" button for incomplete cadastro
- Cause: production still runs the old code (button only shown for complete cadastro + API 400). In preview, the Usuários/Minha Equipe pending list hid incomplete users, and the dashboard alert/notification ignored them.
- Fix: Aprovar/Recusar always shown for every pending user (Aprovações, Usuários, Minha Equipe; web + app), with the CADASTRO INCOMPLETO badge, the missing fields, and a "Confirmar aprovação/Cancelar" dialog. Disabled with "Faltam dados mínimos para aprovar: …" when name, e-mail or phone is missing (API returns 400 with the same message). Signup notifies the main admin; the dashboard alert counts incomplete users. CRECI is marked optional on signup.

## 2026-11-19 — CORREÇÃO: "Aprovar" disabled
- Cause: the minimum data included phone. Legacy/self-signup records with an empty phone (or the number stored in another field, e.g. `whatsapp`) disabled the button. The reason was only shown as a separate line above the form, and the Usuários dialog had no reason shown when no superior was chosen or available.
- Fix: minimum = name + e-mail only (WhatsApp moves to "Complete seu cadastro"). The reason is always shown next to the disabled button (+ tooltip). The Usuários dialog explains "Escolha o superior" / "Não há superior ativo para este perfil". The legacy `whatsapp`/`telefone` field is displayed.

## 2026-11-19 — CORREÇÃO: escala period validation
- Cause: on regeneration of a published escala (working copy), the original was compared as if it were another escala. The old code in production sent no escala_id for published escalas, so it was treated as a new escala. "Salvar alterações" also ran the check.
- Fix: the period check only runs when creating (gerar without escala_id) or duplicating. It never runs on edit, regenerate (all or selected days), date change, parameters or aplicar. Publish excludes own id + working copy/original. The same escala id is always updated.

## 2026-11-19 — Unique: ATO IMOB (Ato Urba < 3%)
- calc_unique: ato_imob_valor/ato_imob_tipo params, range 0..commission (default = same % as the Ato Urba, over the final value). The rest of the commission is parcelled with the Urba entrada (same qty and dates, rounding on the last parcel). Locked = full commission when there are no entrada parcels; clamp + alert when the commission drops. Saldo unchanged.
- The commission parte gets the Ato Imob (serie ato_imob, "Ato Imob" in the composição/PDF) + parcels on Urba dates. Quadro: "Ato: Urba X + Imob Y = Total Z" and "n × (Urba + Imob)".
- Web/mobile: ATO IMOB field (%/R$) appears only when Ato Urba < 3%, blocks values above the commission with a message, and syncs when clamped. Auto name "… - ATO 2% - IMOB 2% - …".

## 2026-11-19 — Pré-contrato Botânico + Contrato de Corretagem
- docs_precontrato.py: ReportLab frente/verso (PRÉ-CONTRATO) + corretagem PÁGINA 001/002, auto-fit to 1 page each, no logos/status. Data comes from the system ("-" when missing + 409 dados_faltando unless forcar).
- Editable templates (precontrato_textos.py initial text, settings modelo_doc_*): versions + restore + preview. The proposta freezes modelos_versao at first generation. Permission modelos_doc.editar.
- Division: corretor = intermediação × corretor pts / total % (cents go to the imob). Per-proposta exception (propostas.decidir, with motivo), blocked after the sale. Financeiro uses the same division.
- Web/mobile: Configurações → Modelos de documentos; proposta card with 3 buttons + print + division. Botânico header IMPRIMIR = pré-contrato + contrato. Signatures registry page appended once someone has signed.

## 2026-11-19 — Intermediação in all products + WhatsApp signing (fixes)
- The contract is generated independently of the other documents (a Proposta de compra/xlsx failure no longer drops it). No contract when the imobiliária part is R$ 0,00 (400 on direct generation). Without a split: imobiliária = full total, corretor "-", plus a warning.
- soffice is not installed in preview or in the deploy image (emergent.yml has only the base image, nothing installs LibreOffice), so the xlsx-based "Proposta de compra"/ficha URBA fall back.
- Preview DB: only Botânico has a split (regras_comissao). The user's "ADICIONEI" is probably in production.

## 2026-11-19 — Rebrand to Imobi360
- "Central de Vendas" → "Imobi360" in web/PWA, the Expo app (app.json name), backend texts/e-mails and EMAIL_FROM_NAME. Icon i360: favicon.ico, icon-192/512, apple-touch, manifest, app icon/adaptive/splash. Package, slug, eas.json and google-services unchanged. The company logo and documents are unchanged.

## 2026-11-19 — i360 icon in notifications
- Web push: icon = /icon-192.png (i360) always (no longer the company logo); badge = /badge-96.png (white i360 silhouette).
- Android: expo-notifications icon ./assets/images/notification-icon.png (white on transparent) + gold color #C9A227; FCM android.notification icon "notification_icon" + color. Requires a new APK build.

## 2026-11-20 — Multi-imobiliária
- tenant.py: TenantDB proxy (filter + stamp imobiliaria_id on every data collection; global technical collections listed in GLOBAIS). Context set in get_current_user/issue_session; public /api/public/* routes adopt the tenant of the record found by token; unscoped settings → LUH.
- Idempotent migration at startup: creates imobiliaria "luh" and only adds imobiliaria_id='luh' where missing (+ index). Counts before: /app/memory/migracao_contagens_antes.json; mongodump in /app/memory/backup_pre_multi.
- Jobs: one task per active agency (server.iniciar_jobs_imobiliaria); push queue/version jobs are global. Legacy seed/migrations run in the LUH context.
- Public signup /cadastro-imobiliaria (web+app) → pending + agency ADMIN; owner (main LUH admin) area /imobiliarias: approve/suspend (motivo, sessions revoked)/reactivate, e-mail. Agency name shown in the sidebar/footer.
- Known: numbering counters are global (shared sequence); some public texts/logo still default to LUH.

## 2026-11-20 — Convite, marca por imobiliária, numeração própria, página Imobi360
- Convite: imobiliarias.convite (código); GET /api/imobiliaria/convite, POST /api/imobiliaria/convite/novo, GET /api/public/convite/{code}; signup com `convite` entra na imobiliária do link. Card "Convite de corretores" em Aprovações (web + app); campo de convite no "Crie a sua conta" do app.
- Marca: middleware aplica ?imob= às rotas de marca (identidade/logo/icone/contato/link/convite) e devolve X-Imobiliaria nas páginas públicas; links de clientes de outras imobiliárias levam ?imob=; nome_marca/marca_txt/nome_da no core; MarcaTxt/nomeMarca no web; app usa imob do usuário.
- Numeração: proximo_numero — LUH usa counters 'propostas'/'orcamentos' (inalterados); demais 'col:<tid>' a partir de 1; índice único (imobiliaria_id, numero).
- Página pública /imobi360 (sem preços), link na tela de login (web e app).

## 2026-11-20 — Correção: corretor fora da escala/roleta (caso KLESIA)
- Causa: "Minha Equipe › Editar" marcava cadastro_completo mas não limpava incompleto_aprovado → excluído de /escala/corretores e da roleta.
- Correção: PUT /equipe/{uid}/cadastro limpa incompleto_aprovado quando nada falta (+cadastro_concluido_em, histórico "Cadastro concluído (pelo gestor)", audit); perfil_atendimento ausente vira ["Todos"].
- Escala › Montar (web+app): GET /escala/corretores?fora=true mostra excluídos em cinza com motivo; badge em Minha Equipe (web+app).
- Startup idempotente: libera users com incompleto_aprovado+cadastro_completo e cadastro_faltando vazio (só muda essa marca); loga quantidade.

## 2026-11-20 — Escala manual + sem plantão + VALIDAR + presença + roleta "Exige presença"
- escala_manual.py: POST /escalas/manual, /escalas/{eid}/colocar (multi-célula, mover via de_plantao_id, alerta sem bloquear), /plantoes/{pid}/retirar, /escalas/{eid}/sem-plantao (+/desmarcar), /escalas/{eid}/completar, GET /escalas/{eid}/validar (erros/alertas; publicar/aplicar usam a mesma validação via escala_ciclo.verificacao).
- Presença por escala (presenca {exigir, antes_min, reenvio_min, aviso_gerente_min}); roleta_plantao.presenca_tick (pedido, reenvio, alerta ao gerente), POST /plantoes/{pid}/presenca-gestor (perm escala.presenca_confirmar), janela de marcação usa antes_min da própria escala.
- Roleta exige_presenca (existentes = Não; Roleta do Plantão mantém o "Estou no plantão"); normais com Sim: só presentes recebem (_avancar, painel, kanban, minha-posição).
- Web GradeManual.jsx / mobile GradeManual.tsx (dias × turnos, arrastar/tocar, seleção múltipla, sem plantão, completar, VALIDAR painel). Varredura "Central de Vendas" → Imobi360 (inclui textos salvos em settings.mensagens).

## 2026-11-20 — CORREÇÃO: roleta revertida ao estado anterior (commit f348cce)
- Revertidos: routes_sdr.py, roleta_painel.py, roleta_plantao.py, Roleta.jsx, PresencaPlantao.jsx (web), roleta.tsx, PresencaPlantao.tsx (app) — idênticos a f348cce.
- Removidos: exige_presenca (código + campo nas roletas), presença por escala (PresencaCfg, escala.presenca, presenca_tick, /plantoes/{pid}/presenca-gestor), perm escala.presenca_confirmar (código + perfis), PresencaHoje na Escala Geral.
- Mantidos: nome Imobi360, grade manual, sem plantão, VALIDAR, Completar vagas.
- Testes iter78: 27/27 backend + UI Caixinhas (arrastar, retirar, incluir) OK; dados de teste removidos.

## 2026-11-20 — Indisponibilidades (escala)
- Mesma coleção escala_restricoes (restrições antigas migradas → tipo "semana", turno "dia"): tipo semana/periodo/datas, turno dia/manha/tarde, escalas (locais), motivo, obs, status (pendente/aprovada/recusada), histórico; PUT para editar; perm escala.indisponibilidades.
- Regra obrigatória: gerador nunca escala (turno-aware); manual colocar devolve code=indisponivel e só coloca com confirmar (exceção no histórico); VALIDAR e verificar (conflitos) acusam; trocas do corretor bloqueadas.
- Impacto em escala publicada: avisa o gerente com substituto sugerido entre os participantes (não retira).
- Web: aba Indisponibilidades (calendário multi-datas), seção em Minha Equipe › Editar, ícone na grade manual; app: idem (long-press no corretor da grade).

## 2026-11-20 — Exclusão de escala + Lixeira; Locais: "mesmo corretor nos dois plantões" (v1.0.15)
- EXCLUIR ESCALA (Salvas + tela da escala, web e app): rascunho com confirmação simples; publicada com janela de impacto, modos "somente dias futuros" e "escala inteira", motivo obrigatório e palavra EXCLUIR. Trocas pendentes são canceladas, corretores e o gerente responsável são avisados, e há registro na auditoria.
- Lixeira de escalas (escalas_lixeira): prazo editável (lixeira_dias, padrão 30 dias, só o ADMIN altera), limpeza automática ao vencer, RESTAURAR (volta como rascunho, bloqueada se o período estiver ocupado) e Excluir definitivamente (ADMIN).
- Novas permissões: escala.excluir_rascunho, escala.excluir_publicada, escala.excluir_total, escala.restaurar, escala.local_um_plantao.
- Locais: parâmetro um_plantao_por_dia (DESLIGADO por padrão, migração idempotente). Vale no gerador (inclusive dias "Todos", divididos entre os turnos), na montagem manual (exceção só pelo Gerente/Admin, flag excecao_dois), nas trocas (bloqueadas para o corretor) e no VALIDAR (erro, ou alerta quando há exceção). Ao ligar, lista os conflitos já existentes com sugestão de substituto.
- Roleta não alterada (git diff f348cce vazio no código da roleta). Testes: iteration_81, 13/13 após as correções.

## 2026-11-20 — Indisponibilidade nas Restrições individuais da escala (v1.0.15)
- Montagem: "+ Indisponibilidade" por corretor (Restricoes com escopo; mesma base escala_restricoes). Abrangência "somente esta escala/local" (padrão) ou "todas". Ícone de dias indisponíveis no período. "Retirar e sugerir substituto" mediante confirmação (POST /escalas/{eid}/retirar-indisponivel).
- Permissão escala.indisp_escala (Gerente, Admin, Supervisor), validada contra uma escala em montagem.

## 2026-11-20 — Contas vinculadas (mesmo CPF/telefone) (v1.0.15)
- contas_vinculadas.py: no máximo 2 usuários por CPF/telefone, sendo 1 de gerência (GERENTE ou GERENTE_ADM) + 1 de outro cargo, com e-mail diferente. A regra é aplicada na criação e edição de usuário, no signup e no _cadastro.
- Endpoints GET /users/vinculo-check e GET /users/{id}/vinculadas. Seção "Conta vinculada" em Usuários e em Minha Equipe (web e app). Aniversários sem duplicar a mesma pessoa (agrupados por CPF).
- Recuperação de senha é só por e-mail; não existe recuperação por telefone.

## 2026-11-20 — Locais: chave "mesmo corretor nos dois plantões" movida para Parâmetros (v1.0.15)
- Só mudou a tela: a chave saiu do editor do local e foi para a seção Parâmetros, com uma chave por local. Salva pela mesma rota PUT /plantao-locais/{id}, com as mesmas regras e permissão (escala.local_um_plantao).

## 2026-11-20 — Percentual manhã/tarde, inversão, regras quebradas e plantões vagos (v1.0.15)
- Preferência de período (antes "Restrição") ganhou percentual de 1 a 100%, arredondado para baixo, com prévia na tela. Sem percentual (ou 100%) continua obrigatória. O gerador faz o rebalanceamento por troca no mesmo dia e penaliza o mesmo corretor nos dois turnos.
- Inversão manhã/tarde automática quando a mesma turma se repete em dias seguidos. Também há botão "Inverter" no VALIDAR (POST /escalas/{id}/inverter).
- Regras quebradas: para cada uma, regra, onde, quem e motivo concreto. Aparecem no resumo, num ícone na grade, numa lista separada no VALIDAR, no histórico e na confirmação de publicação. Alteração manual que quebra regra exige motivo (pede_motivo; POST /plantoes/{pid}/quebra).
- Plantões vagos: avisos "vaga_aberta" e seção "PREENCHER MANUALMENTE". Na grade, "VAGA ABERTA" e "+ Preencher vaga". GET candidatos separa disponíveis, com quebra e indisponíveis; "Manter vago" exige motivo. Quando uma escala publicada fica com vaga, o Gerente recebe aviso com link.
- "+ REGRA › Indisponibilidade" abre o formulário de INDISPONIBILIDADES (sem botão separado).
- Testes iter84/85 passam.

## 2026-11-20 — Correção da inversão manhã/tarde, variação de duplas, percentual uniforme (v1.0.15)
- Pontuação do gerador: "mesmo corretor nos dois turnos do dia" pesa mais que as regras de evitar. Desempate por par_score (prefere duplas diferentes) e depois sorteio aleatório.
- _pos_ajustes: inversão (também contra o dia anterior de outra escala e contra dias mantidos em "Gerar novamente", via _vizinhos), depois quantidade e sequência uniforme do percentual (_seq_alvo) sem desfazer inversão, e por fim uma verificação final. Quando não dá, vira regra quebrada.
- Aviso "duplas" (variação) e "Dupla repetida no período". O colocar manual avisa quando a turma se repete sem inverter. A prévia do percentual mostra a sequência prevista.
- Prioridade: inversão acima do percentual (com 2 corretores, o percentual vira regra quebrada).

## 2026-11-21 — Datas e períodos de exclusão + KLESIA (diagnóstico) + máscara CPF no Pix (v1.0.15)
- Locais › Parâmetros: "Datas e períodos de exclusão (sem plantão)" (data, período com dias da semana, várias datas; dia todo/manhã/tarde; motivo). Filtros vigentes/futuras/encerradas. Permissão escala.local_exclusoes (Gerente, Gerente Adm, Admin). Coleção local_exclusoes, módulo backend/local_exclusoes.py.
- Gerador/manual/completar: exclusão = quantidade 0, então essas vagas não contam no equilíbrio nem no percentual. Colocar/incluir/atribuir: bloqueado. VALIDAR: ERRO "exclusao". Incluir em data com corretores: 409, depois confirmar (retira os plantões, avisa push+painel, grava no histórico da escala e do local). Remover: a vaga volta em aberto.
- -x-x-x-x-x-x-x- em cinza com o motivo: grade da montagem (automática e manual), Escala Geral (grade e lista), Minha escala, PDF. Web e app.
- Força de trabalho: todo usuário de Minha Equipe que não está nela aparece em cinza com o motivo exato, inclusive na lista de arrastar da grade manual. Motivos: perfil, ativo indefinido ou inválido, falta de campos, ou motivo não identificado. Botão "Diagnosticar" em Minha Equipe (Admin) via GET /api/users/{uid}/diagnostico-escala (somente leitura). As regras de elegibilidade não mudaram.
- Chave Pix tipo CPF e CPF/CNPJ do titular com máscara (o valor continua salvo só com dígitos).
- Testes: tests/teste_exclusoes.py, tests/diag_klesia.py, tests/test_iter87_exclusoes_api.py; iteration_87 100%.

## 2026-11-21 — Escala Geral a partir de hoje (v1.0.15)
- Escala Geral (web e app): na semana ou no mês atual, a exibição começa no dia de hoje (Semanal, Mensal e Lista; também no PDF e na imagem). As setas continuam navegando por semana ou mês inteiro, e períodos passados ou futuros aparecem completos.

## 2026-11-21 — Termos de Uso e Política de Privacidade + botão de aceite (v1.0.15)
- Textos aprovados (literais) em backend/termos_padrao.py. Na LUH: Luciana Alencar Venancio Imobiliária, CNPJ 12.314.900/0001-92, luhimoveis@gmail.com, foro Brasília/DF. Novas imobiliárias usam o nome, CNPJ e e-mail delas. Preenchimento automático e idempotente só em campos vazios (na inicialização e no primeiro acesso a /sobre ou /public/identidade); texto existente nunca é sobrescrito.
- /termos e /privacidade mostram "Última atualização". Alterar os textos em Configurações cria uma nova versão (com confirmação antes de salvar).
- Aceite: cadastro_status "termos" (web e app) para quem não aceitou a versão vigente. Tela com links + "Li e aceito" chamando POST /api/termos/aceitar, que grava termos_aceitos_em, termos_versao_aceita e o histórico termos_aceites. Esse aceite conta para o cadastro completo. As caixas de aceite do cadastro e do autocadastro continuam e também registram a versão.
- Testes: tests/teste_termos.py (12/12); iteration_88 100%.

## 2026-11-21 — Erro na escala do Botânico + mensagens claras + log de erros (v1.0.15)
- O erro não foi reproduzido com o Botânico do preview. Causas que geram o erro genérico: prioridade não inteira em qualquer local (quebrava gerar, VALIDAR e a lista de locais de TODAS as escalas) e quantidade por dia malformada. Agora a leitura é tolerante (escala_gen.num/prio_de, qtd_padrao) e mostra avisos claros. Dados válidos funcionam como antes.
- Gerar confere tudo antes e devolve todos os problemas de uma vez (400 escala_problemas com o que, onde, como e link).
- Middleware escala_erros.capturar: erro inesperado em rota de escala devolve 500 com código ESC-XXXX, grava em escala_erros e avisa o Admin no painel.
- Web e app: quadro de erro estruturado (ErroEscala) com botão Abrir e detalhes técnicos só para o Admin. Configurações › "Log de erros – Escalas" com filtros e coluna tipo.
- Testes: tests/teste_erros_escala.py (13/13), diag_botanico.py; iteration_89 100%.

## 2026-11-21 — Orçamento: WhatsApp e e-mail do cliente preenchidos automaticamente (v1.0.15)
- GET /api/orcamento-contato?cliente_id|lead_id devolve o WhatsApp (E.164) e o e-mail do cadastro. OrcIn ganhou cliente_whatsapp, cliente_email e atualizar_cadastro; o contato é gravado no orçamento, e o cadastro do cliente ou lead só é atualizado com "Sim", com registro no histórico.
- Ao abrir orçamentos antigos com cliente e esses campos vazios, eles são preenchidos pelo cadastro e gravados. O envio (WhatsApp/e-mail) e o reenvio usam esses campos.
- Web e app (ContatoOrcamento): preenchimento ao escolher ou trocar o cliente (com aviso se havia algo digitado), dica "Cliente sem … no cadastro" e pergunta "Atualizar também no cadastro do cliente?" ao salvar (padrão Não). Os cálculos não mudaram. Usa a permissão existente orcamento.criar.
- Testes: tests/teste_orc_contato.py (11/11); iteration_90 100%.

## 2026-11-21 — Tudo o que vai ao cliente usa o ícone/logo da imobiliária (v1.0.15)
- backend/marca_cliente.py gera, a partir do logo cadastrado (e de novo quando ele muda), o ícone quadrado (/api/public/icone/{32|180|192|512}.png), a prévia de link 1200×630 (/api/public/og.png) e o /api/public/manifest.webmanifest (start_url = a página pública aberta). Sem logo, as imagens trazem o nome da imobiliária em texto e o Admin recebe um aviso no painel (1 por dia). /api/public/logo e /api/public/icone não redirecionam mais para /icon.svg, que não existia.
- Prévia de link no servidor (previa_html): og:title "[agência] – [assunto]", og:site_name, og:image e tags twitter. Vale para o link do orçamento (/o, "Seu orçamento QD x LT y"), documentos/assinatura, autocadastro e loteamento. /api/public/link só aceita destinos públicos e limita o tamanho de t/d.
- Páginas públicas (usePublicMarca): ícone da aba, apple-touch, manifesto e título com a agência; voltam ao Imobi360 ao sair. Assinar e Termos sem logo mostram o nome da agência.
- E-mails ao cliente com send_email(cliente=True): remetente = agência, logo com ?imob, "Enviado por [agência]". Os e-mails internos não mudaram.
- Sem alteração: pré-contrato, contrato de intermediação, telas internas, roleta e cálculos.
- Testes: tests/teste_marca_cliente.py (14/14), tests/test_iter92_marca_publica.py (28/28); iterations 91–92.

## Rodada (nov/2026): Unique parcelar Imob, R$ travado, Follow-up padrão, Transferir lead, coluna TODOS, link de convite, excluir/desativar produto
- Unique: entrada.parcelar_imob_disponivel / param parcelar_imob (SIM padrão; NÃO = comissão integral no ato). Saldo não muda.
- Campo de moeda R$ (MoneyInput web/app) para entrada, desconto e Ato Imob; conversão % ↔ R$ pelo valor-base do cálculo.
- backend/rodada_crm.py: follow-up padrão (settings followup_padrao, lead.fu_padrao, fu_eventos, tick a cada 10 min), /crm/leads/{id}/fu-padrao, /followups/relatorio|atrasados, /leads/transferir (mesma equipe = mesmo gerente não nulo), /crm/todos, /loteamentos/{id}/impacto|desativar|reativar|excluir, /produtos-excluidos/{id}/leads.
- Permissões novas: followup.config, followup.equipe, leads.transferir, crm.todos, produtos.excluir, produtos.excluir_vinculados (migração seed migrar_permissoes_fu_crm).
- Link de convite no topo de /usuarios (web e app).
- Testes: tests/test_iter96_rodada_crm_produtos.py (iteration 96).

## 2026-11-22 – Rodada Hierarquia/Avaliações/Menu/Sessões/Fileiras/Marca/Nome de guerra/Endereço
- Hierarquia: Gerente Adm > Diretor > Gerente (posição apenas; manager_of() intacto)
- Avaliações (web+app): agendamento, convocação de superiores (aceitar/recusar), agenda, lembretes configuráveis, situações, parecer, converter em captação
- Menu web recolhível + hover sobreposto (prefs do usuário)
- Sessões: corretor 1 PC + 1 celular; demais sem limite; aviso de novo acesso / "Não fui eu"; listas de sessões; regra em Configurações
- Fileiras do Kanban (criar/renomear/ordenar/remover com migração; fileiras do sistema)
- "LUH" fixo trocado pelo nome da empresa (calc.py intacto); nome de guerra em orçamentos/cenários/envio/página pública; endereço do lote em destaque nos PDFs
- Testes: iteration_99 (19/19 backend + regressões 93/94); bug de push/biometria apagados corrigido
- Pendente/decidir: inativar fileira sem migrar leads; recusa sem motivo; capitalização do nome de guerra de nomes em MAIÚSCULAS; troca de senha após "Não fui eu"
- 2026-11-22 fixes: Configurar CRM column removal follows Fileiras rule (sistema protegido, 409 confirmar + migração); datas dd/mm/aaaa em Avaliações (web+app); confirmação em "Encerrar sessão"; recusa com motivo opcional; test_iter78 corrigido (11/11)
- 2026-11-22 Bug Botânico 2 vagas: diagnóstico (grade/exceção de quantidade menor que as vagas é a causa reproduzida); Diagnóstico da geração (POST /api/escala/diagnostico, somente leitura, web+app); aviso qtd_menor na geração; grade mostra valor real + "Limpar grade / usar vagas do período"; motivos de vaga aberta incluem cota/limite/fixo. Regra do gerador inalterada. iteration_100 8/8.
- Backlog: atualizar testes antigos de escala (test_escala_gen personalizado, test_escala_api, iter66/67).
- 2026-11-22 Rodada Botânico provas + Importação + Termômetro + Validação roleta + Campo maior CRM:
  - Causa Botânico: escala gerada antes da mudança de vagas; recalc só atualizava "necessario". Agora completa as vagas (rascunho direto; publicada via alterações pendentes + aviso aos gestores); grade mostra "VAGA ABERTA – PREENCHER MANUALMENTE"; Roleta do Plantão mostra escalados "aguardando confirmação". Provas: memory/product/prova_botanico_etapa3.txt, tests/manual/provas_botanico*.py
  - Importação de planilha (xlsx/xls/csv) web+app, desfazer 24h, relatório, follow-up ≤20/dia útil; Termômetro (selo, filtros, histórico, relatório, lembrete, extração); roleta critica só participantes marcados; NotaField/NotaInput (6→15 linhas, Expandir, 5000, ver mais)
  - iteration_101: 19/20 → corrigido (filtro extração), reinclusão de membro validada
- Backlog: mobile relatório do termômetro; campo maior na conclusão de agenda do app; filtro termômetro na extração do app
- 2026-11-23 Controle de chaves (web+app): menu Chaves (painel, retirar com selfie pela câmera, devolver, kits com senhas cifradas + registro de visualização, histórico), página pública /chave/:tok de confirmação, senhas só após confirmação, lembrete/atraso/cobranças/escalonamento parametrizáveis, cargo Controlador de chaves, LGPD selfies. WhatsApp: SEM envio automático — mensagens prontas "Enviar pelo WhatsApp" (wa.me); plugar provedor em chaves.provedor_enviar(). iteration_102 15/15 + correções.
- Backlog chaves: app sem seletor de outro corretor na retirada e sem cadastro de kit (só web); objetos de selfie no storage não são apagados fisicamente (só marcados).
- 2026-11-23 Chaves gaps: core.purge_file() apaga o CONTEÚDO do arquivo no storage (storage não tem DELETE: sobrescreve com 0 bytes) + is_deleted/conteudo_apagado_em; usado na retenção LGPD da selfie, troca e exclusão da foto do kit. tests/manual/chaves_purge_orphans.py limpou 17 arquivos de teste órfãos. App: retirada para cliente/terceiro com corretor responsável (seletor p/ responsáveis), telefone E.164 validado, selfie só câmera. Testes chaves 17/17 + roleta 11/11.

- 2026-11-23 Rodada Botânico 2ª vaga + CRM + Materiais: causa = VAGO criado só na cópia "alterações pendentes" (publicada mostrava VAGA ABERTA até aplicar) + Completar/regerar-exceção sem plantões gravados (mesmo corretor manhã/tarde). Corrigido: preenchimento automático ao aumentar quantidade (rascunho direto; publicada na cópia + aviso), banner "Há alterações pendentes – Aplicar alterações" (Montar/Escala Geral), grade "VAGA PREENCHIDA NAS ALTERAÇÕES PENDENTES", mesmas entradas no Completar, relatório de conformidade. Meu CRM: barra de rolagem superior (web), "Importar Planilha", Orçar/Ver orçamento (lista + Novo orçamento). Materiais (materiais.py, mat_* coleções): cadastro, retirada com selfie+link, transferência com recebimento/recusa/divergência, devolução bom/avariado/perdido, cadeia de posse, painel, histórico + Excel/PDF, correção pelo Admin; menu "Chaves e Materiais" web+app. Testes: iter102 17/17, iter103 6/6, iter104 4/4, roleta 11/11.
- 2026-11-23 Follow-up canal + resultado: fu_efetividade.py (fu_contatos), CANAL UTILIZADO + RESULTADO DO CONTATO obrigatórios no follow-up padrão (Concluído/Não consegui contato) e no Registrar contato; Ligar/WhatsApp preenchem o canal; "Não atendeu" reagenda p/ dia útil seguinte; atualizar resultado do WhatsApp com log; termômetro após contato; relatório "Efetividade do follow-up" (Meu CRM, web+app, Excel/PDF; corretor vê o próprio, gestores a equipe); listas editáveis em Configurações > Follow-up padrão (perm followup.canais_config). Testes iter105 6/6 + regressões 48/48.
- 2026-11-23 Orçamento impresso/PDF/enviado/link simplificado (routes_comercial._simples, _orc_pdf, _orc_pdf_comp): só valor do lote, desconto ("—"), valor com desconto, plano de parcelamento (ato, parcelas com total pago, total da entrada) e plano de financiamento (mensais, anuais/intermediárias, Plano Fácil, índice de correção); cabeçalho mantido + contato do corretor; comparativo com mesmas linhas, "—" e negrito nas diferenças. Tela e cálculos intactos. Teste iter106 4/4; testes antigos do layout (iter94 ×3, iter6 pdf) marcados como substituídos.
- 2026-11-23 Proposta – datas do plano: bloco "DIA DE VENCIMENTO" + "1ª parcela após o ato" (DatasPlano web/app, lib datasPlano) aplica o mesmo dia mês a mês nas caixas loteadora e imobiliária (Unique imob segue Urba), último dia em meses curtos, aviso; datas editáveis com marca "ajustada manualmente" preservada (Reaplicar pergunta); validação inline de dia permitido, data anterior e ordem; "Parcelar em" segue o dia; financiamento recebe dia_vencimento (routes_propostas aceita o override no orçamento). Valores iguais (125 conferidos). Testes iter107 2/2.
- 2026-11-23 E2E real (tests/e2e_proposta_datas.py, em processo com notify/e-mail/push bloqueados e Asaas travado em sandbox): Botânico dia 18 + 1 parcela ajustada (24) e Unique de orçamento emitidos; datas conferidas no pré-contrato, ficha Urba, contrato de intermediação e boletos sandbox (dueDate = vencimento); valores iguais. Tudo apagado (propostas, reservas, parcelas, comissões, orçamento, cliente, PDFs, cobranças e cliente Asaas, contadores restaurados).
- 2026-11-23 Importação – telefone: tel_import.py (corrigir → E.164, países, DDDs válidos, 9 inicial, zero de operadora; DDD padrão em Configurações > Importação ou do telefone da empresa, padrão 61), bloco COMPLEMENTO DO TELEFONE, crítica com campos inválidos editáveis na linha (nome/telefone/data/termômetro), ignorar linha, filtro só erros, contador, aviso antes de confirmar, histórico original × corrigido (edicoes_log), "Corrigir e importar as rejeitadas" (/importacoes/{id}/rejeitadas), relatório com contagens; duplicidade pelo telefone corrigido (formato interno + telefone_e164). "Corrigir telefones de importações anteriores" (prévia/edição/conflitos; permissão nova leads.corrigir_tel_equipe p/ Supervisor, Gerente, Gerente Adm, Diretor, Admin). Lead.telefone segue no formato interno (DDD+número) e telefone_e164 em E.164. Web + app (components/ImportarPlanilha). Testes iter108 3/3 + UI; item 1 re-verificado (iter107 2/2 + E2E sandbox).
- 2026-11-23 Proposta – datas orientadas pelo dia de vencimento: datas_proposta.ajustar_datas (só na emissão de proposta, só datas): Plano Fácil logo após a última parcela da entrada; 1º pagamento do financiamento no mês seguinte à última parcela da entrada/PF (nunca antes da data original do motor); param data_financiamento editável (validada > última entrada e dia permitido); séries seguintes/anuais mantêm o deslocamento da regra do produto. Campo "DATA DO 1º PAGAMENTO DO FINANCIAMENTO" (web+app), recálculo ao mudar dia/quantidade, botão "Reaplicar o dia de vencimento em todas". Testes iter109 7/7 + UI + E2E sandbox (PDFs/contrato/boletos), tudo apagado.
- 2026-11-24 Versões do App: fonte única APP_VERSION (frontend/src/version.js = 1.0.25) → public/version.json e mobile/app.json (scripts_version.js no prestart/prebuild). Painel mostra build web implantado, versão real do APK da pasta (lida do arquivo com pyaxmlparser, cache por arquivo), versão que vale por plataforma e alerta quando diferem; publicar só Android (botão no formulário); trava do build web mantida; publicar Android bloqueia se o APK da pasta for de outra versão. Testes iter110 3/3.
- 2026-11-24 Roleta "LIGAR À ESCALA" (roleta_escala.py): campo escala {ativo, locais, participantes todos|marcados} na roleta comum; verificação ao salvar (publicada cobrindo hoje / rascunho / sem escala / local de outro produto com confirmação; aviso de término < N dias); distribuição só para quem está de plantão agora (membros fora_plantao; via_escala p/ escalados fora da lista); fora do plantão: aguardar+aviso | todos | roleta reserva (Configurações > Roleta ligada à escala); escala_tick avisa "Roleta X sem escala para hoje"; histórico/distribuição com local e turno; tela com selo, período, turno, de plantão, próxima troca; painel "Fora – não está de plantão". Perms roleta.escala (quem tem roleta.gerenciar) e roleta.escala_config (Gerente, Gerente Adm, Admin). Web + app. E2E tests/e2e_roleta_escala.py 20/20; regressão roleta igual ao baseline (22 ok, 5 falhas e 19 erros pré-existentes).
- 2026-11-24 Escolha do WhatsApp: users.whatsapp_pref {celular auto|whatsapp|business|perguntar, computador web|app} (whats_pref.py, perm usuarios.whatsapp_pref p/ Gerente, Gerente Adm, Admin). Web: lib/whats.js intercepta todo wa.me/window.open com usuário logado (Android: intent com pacote com.whatsapp/.w4b + fallback; iPhone: wa.me; PC: WhatsApp Web ou app whatsapp:// com fallback Web); seção WHATSAPP QUE USO em Meu perfil e no cadastro do usuário. App: módulo nativo local modules/whats-detect (Kotlin, queries no manifest) detecta instalados e abre direto; Linking.openURL de wa.me passa por src/whats.ts; regras puras em src/whatsDecidir.ts (8/8). Versão 1.0.26 (fonte única) – precisa gerar APK novo.

## 2026-11-25 — Rodada Escala (local pelo produto, diagnóstico, editar manualmente, prova roleta×escala, avisos de plantão)
- Montagem: seletor PRODUTO → locais do produto (1º por prioridade marcado) + parâmetros atuais; botão "Montar escala" no local; aviso + atalho p/ produto sem local.
- Diagnóstico: só participantes; "Mostrar também os não participantes" (cinza, motivo).
- Aba "Editar escala manualmente" (filtros produto/local/período → grade); SUBSTITUIR (GET /api/plantoes/{pid}/substitutos: Disponíveis/Com alerta/Impedidos) e RETIRAR; crítica "[Corretor] já está no plantão [local] em [data] das [hh:mm] às [hh:mm]".
- Roleta: "Quem recebe agora?" (GET /api/roletas/{rid}/quem-recebe, com simulação; não distribui).
- Avisos de plantão (plantao_avisos.py): véspera (hora param., padrão 18h) + X horas antes (padrão 2h), liga/desliga, log (plantao_avisos), sem duplicidade, fura faixa de horário, aviso ao Gerente em falha; aba "Avisos de plantão" (relatório 7 dias + log). Substitui o lembrete antigo da véspera.
- Permissões novas: roleta.quem_recebe, escala.avisos. Prova: backend/tests/e2e_escala_rodada.py (75 OK).
- Pendente: telas no app mobile (Expo) não incluídas nesta rodada.

## 2026-11-25 — Controle de versão pelo build implantado (1.0.29)
- Diagnóstico: código/site no ar em 1.0.26 (version.js nunca subiu) × APK 1.0.29 (versionName definido no gerador do APK); trava de publicação comparava com /version.json → erro.
- Agora: scripts_version.js gera build_id + hashes no build; backend version_build.py (GET /api/version) atribui o número a cada build novo (base 1.0.29 em src/version.js, depois +1 por deploy; registro db.builds_web). Footer/Sobre usam o número do build carregado; banner "Nova versão disponível – Atualizar" (NovaVersao.jsx) quando o build_id muda.
- Versões do App: número travado = build; publicar faltantes (POST /api/app-versoes/{vid}/publicar-faltantes); mensagem "já publicada em todas"; aviso "alterações ainda não implantadas"; alerta diz qual lado (APK/site) está desatualizado; versionCode = maj*1000+min*100+patch.
- versoes.gerenciar só ADMIN (inclusive perfil GERENTE_ADM). mobile/app.json 1.0.29 / versionCode 1029.
- Teste: backend/tests/e2e_versao_build.py (17 OK).

## 2026-11-26 — Versões do App: bug "Nova versão" desabilitado sem motivo + passo a passo
- Causa: botão desabilitado quando já existia registro da versão do build (ou build não lido), só com tooltip; produção: build 1.0.29 + APK 1.0.30 (code 153) + registro 1.0.29 → travado sem mensagem e sem caminho para publicar o APK.
- Agora: motivo sempre visível (versao-nova-motivo); card "Passo a passo" (VersoesGuia.jsx: Conferir / Publicar / Avisar); APK à frente → "Publicar X só no Android" (backend aceita número = APK quando só Android). Teste: backend/tests/e2e_versoes_prod.py (11 OK) + 15 estados de tela.

## 2026-11-26 — Roleta "Ligar à escala": aceita escala publicada vigente OU futura
- Causa: verificar() exigia inicio <= hoje <= fim; escala Unique 01/12–31/12 consultada em 26/11 → bloqueio.
- Agora: aceita publicada que cubra hoje ou futura (aviso "A escala começa em dd/mm; até lá a roleta não distribui pela escala"); bloqueio com "Não encontrei escala publicada para [produto] / [local] em [data]... Escalas encontradas: [...]"; ao salvar mostra a escala vinculada (toast + card). Distribuição/geração inalteradas.
- Testes: backend/tests/e2e_ligar_escala.py (16 OK), e2e_escala_rodada.py (75 OK).

## 2026-11-26 — Agendamento: status do agendamento anterior antes de agendar de novo
- POST /api/agenda recusa (409 agendamento_vencido + lista) enquanto houver agendamento do lead no passado ainda "Agendado"; GET /api/leads/{lid}/agendamentos-vencidos; remarcar_de liga o antigo ao novo (remarcado_para/remarcado_de + histórico "remarcado para [data]").
- Janela obrigatória web (AgendaVencida.jsx, montada no App) e app (mobile/src/components/AgendaVencida.tsx); usada por Agenda, ficha do lead (CRM/kanban), LeadWhatsApp (web e app). Status pelo endpoint existente /agenda/{aid}/status (relatórios/histórico/follow-up inalterados).
- Testes: backend/tests/e2e_agenda_vencida.py (14 OK); UI web 4/4; regressão escala/roleta OK.

## 2026-11-26 — Busca no sistema, busca em Permissões, ordem pessoal do kanban, apagar coluna
- BUSCAR NO SISTEMA no cabeçalho (web/PWA: BuscaSistema.jsx + lib/buscaSistema.js, Ctrl+K, recentes, filtrado por permissão; app: lupa no HeaderActions, mobile/src/buscaSistema.ts). Sem acento/maiúsculas, parte da palavra, singular/plural.
- Permissões: busca + grupo + filtro permitidas/não permitidas por perfil (Configuracoes.jsx, lib/grupoPerm.js).
- Kanban: ordem pessoal (users.kanban_ordem; GET/PUT /api/crm/minha-ordem), arrastar cabeçalho / mover esq-dir, Restaurar ordem padrão (web e app).
- Apagar coluna (perm crm.colunas_apagar: GERENTE_ADM, DIRETOR, ADMIN): GET/POST /api/crm/colunas/{cid}/apagar; destino obrigatório se tiver leads, confirmação, protegidas (Novo, Proposta, Vendido e nomes de descarte/perdido/convertido), histórico por lead, log (audit + crm_cfg.colunas_apagadas). Testes: backend/tests/e2e_kanban_colunas.py (23 OK); UI web 100%.

## 2026-11-26 — Kanban: busca de cliente (nome/telefone) + zoom da área do kanban
- GET /api/crm/buscar (kanban_colunas.py): mesma visibilidade do /crm, varre todos os leads do escopo; nome sem acento/ordem/parte + apelido; telefone com/sem +55, DDD e 9, final do número, todos os telefones. Destaque no card.
- Web: KanbanBusca.jsx (busca + zoom 50–100% via CSS zoom só no kanban, salvo por usuário/dispositivo). App: KanbanBusca.tsx (busca fixa no topo; zoom estreita as colunas + pinça, limite 100%).
- Testes: backend/tests/e2e_kanban_busca.py (20 OK), UI web 100%.

## 2026-11-27 — Kanban: NORMAL/REDUZIDO + filtro por produto
- KanbanModo.jsx / mobile KanbanModo.tsx: botão duplo (salvo por usuário/dispositivo), card reduzido (nome, telefone+WhatsApp, termômetro, produto, status quando houver, sem Orçar), seta ▼/▲ por card.
- Filtro por produto na linha do termômetro (lista de /produtos ativos; corretor "focado": os que vende ou com lead), regras Todos/soma/retira, contadores com termômetro e busca, aplicado também na coluna TODOS e no total da busca; salvo por usuário/dispositivo.
- Teste de UI web: 100%.

## 2026-11-27
- Menu com ordem pessoal (web/app, prefs.menu_ordem) + Kanban Fixar/Resumo (localStorage por aparelho).
- Autocadastros: botão ENVIAR LINK DO AUTOCADASTRO (Copiar link / WhatsApp), registro canal/enviado_para, status enviado→aberto→preenchido.

## 2026-11-27 – Plano em etapas: ETAPA 1
- Testes de regressão roleta/escala (backend/regressao/, banco isolado <DB>_regressao), página /regressao (Admin), bloqueio na publicação de versão, histórico regressao_execucoes.

## 2026-11-27 – ETAPA 2
- Marca TESTE (teste=true): tenant.py filtra listas/contagens/agregações; sessão de teste (usuário teste ou X-Modo-Teste) grava marcado e não notifica/envia e-mail a reais; tela /dados-teste (Admin) com levantamento, marcar/desmarcar, apagar só marcados + log.

## 2026-11-27 – ETAPA 3
- Autocadastros: botão usa mensagem pronta "Olá! Segue o link para você fazer o seu cadastro: [link]" (origem=tela_autocadastro); outras telas mantêm a de Configurações. Teste tests/e2e_etapa3_autocadastro.py 13/13.

## 2026-11-27 – ETAPA 4
- Ficha de avaliação (web /avaliacoes/:id/ficha + app /avaliacao-ficha/[id]): dados, documentação, 16 cômodos com fotos por linha, endereço/CEP/GPS, preços com diferença colorida, rascunho/concluir/reabrir, offline (IndexedDB/AsyncStorage+arquivos) com envio sem duplicar, PDF com logo (só este PDF) + link público 7 dias. backend/avaliacao_ficha.py; teste tests/e2e_etapa4_ficha.py 17/17.

## 2026-11-27 – ETAPA 5
- Tickets "Preço a estudar" (backend/aval_tickets.py): abre ao concluir ficha com preço a estudar, aviso diário 9h, >5 dias URGENTE crítico, Gerente+Gerente Adm.+Diretor; descarte 60 dias (aviso dia 53, exclusão dia 60, registro mínimo), retornar, aprovar como captação (imóvel aguardando_autorizacao). Abas em /avaliacoes + badge no menu. Teste tests/e2e_etapa5_tickets.py 31/31.

## 2026-11-27 – Plano em etapas
- Etapa 6 (Imóveis de terceiros: código, autorização/exclusividade, parceiro, site, aviso a todos, Tenho cliente) – backend/imoveis_terceiros.py, tests/e2e_etapa6_imoveis.py (45 OK)
- Etapa 7 (Central de notificações: prioridade urgente/normal/informativa, preferências de push, só no resumo, resumo diário dos gerentes 08:00) – backend/notif_central.py, pages/ResumoDiario.jsx, tests/e2e_etapa7_notif.py (32 OK); regressão 136/0
- Pendente: alinhar permissões do DIRETOR = GERENTE_ADM na config salva (Configurações → Permissões)
- Etapa 8 (LGPD: aceite com data/hora/IP, acessos sensíveis, CPF mascarado, exportar/excluir titular; Backup diário no Object Storage do Emergent em área separada, retenção 30 dias, restauração de teste em banco separado) – backend/lgpd_backup.py, components/Lgpd.jsx, tests/e2e_etapa8_lgpd_backup.py (33 OK)
- Permissões do DIRETOR copiadas do GERENTE_ADM no preview (antes salvo em /app/memory/permissoes_antes_etapa8.json)
- Etapa 9 (Novidades da versão: janela uma vez por usuário/perfil, Ver depois, histórico em Sobre, edição pelo Admin, novidades das Etapas 1–9 guardadas para a próxima versão publicada) – backend/novidades.py, components/Novidades.jsx, tests/e2e_etapa9_novidades.py (22 OK)
- Etapa 10 (Painel do Diretor: funil cumulativo, filtros, tempos, indicadores, ranking por conversão, listas clicáveis, Excel/PDF; Diretor=Gerente Adm.=visão geral, Gerente só equipe; TESTE fora dos números reais) – backend/painel_diretor.py, pages/PainelDiretor.jsx, tests/e2e_etapa10_painel.py (39 OK)
- Etapa 11 (Local da escala com 2 períodos: quantidade de corretores no dia; 1 = mesmo corretor manhã e tarde, dia inteiro conta como 1 plantão; troca/retirada/indisponível/aviso tratam o dia inteiro; locais reais pré-preenchidos com a regra atual) – escala_gen wrappers, routes_escala.par_dia_inteiro, tests/e2e_etapa11_local_dia.py (15 OK) + e2e_etapa11_extra_t1.py (6 OK); regressão 142/0
- PLANO EM ETAPAS concluído (Etapas 1–11)
- Rodada 2026-11-28: (1) "Invalid time value" corrigido: validação de data/hora na tela e no servidor (400 com mensagem clara), "Data inválida – corrigir", gravação ISO com fuso de Brasília, telas Agenda/LeadDetail/MeuCRM/RodadaCrm/LeadWhatsApp/Leads; aba Admin "Diagnóstico de datas" (somente leitura) – diag_datas.py; tests/e2e_item1_datas.py (16 OK). (2) Interesses (filtros do kanban) – interesses.py, InteressesCfg, campo no lead com histórico, kanban por interesse, importação, filtro no Painel do Diretor e Efetividade; tests/e2e_itens23.py. (3) Flyers + Mensagens padrão + envio do follow-up em 2 passos + métricas por flyer/mensagem – flyers.py, components/FlyersMsgs.jsx (37 OK no total itens 2+3). Regressão 142/0.
- Backlog: app nativo Android (Expo) com compartilhamento direto do flyer; ORÇAR exigir produto para interesse não-produto (hoje o produto continua obrigatório no cadastro)
- Rodada 2026-11-28 (escala): ofertas/trocas/cessões do corretor que sai do plantão (retirado, substituído, ausência, plantão excluído, escala alterada/regerada, desmarcado da escala, inativado) são excluídas automaticamente, com registro no histórico e aviso ao interessado – escala_ofertas.py; gerentes (Gerente, Ger. Adm/Diretor, Admin) excluem oferta com motivo obrigatório (lista de trocas, grade "OFERTADO", central de notificações com VER/EXCLUIR OFERTA); nova oferta avisa os gerentes (NORMAL); Admin vê e confirma exclusão das órfãs antigas. tests/e2e_ofertas_escala.py 19 OK; regressão 142/0.
- Rodada 2026-11-29 (propostas): ALTERAR PROPOSTA com versões v1..vn, comparação antes×depois, motivo obrigatório, volta para "Aguardando aprovação" quando já emitida/assinada/aprovada; aprovada pela loteadora e cancelada só Admin; trava de edição (20 min); PDFs anteriores "SUBSTITUÍDO – versão n"; cobranças: valor pago abatido na nova versão, boletos não pagos cancelados SÓ com confirmação ("Cancelar e gerar novamente"); EXCLUIR lógico (sem pago, não aprovada) com motivo, libera lote, histórico do cliente; CANCELAR (Gerente/Ger.Adm/Diretor/Admin, também aprovada) com confirmação de boletos – proposta_alteracao.py, components/PropostaAcoes.jsx; tests/e2e_proposta_alteracao.py 31 OK; regressão 142/0.
- Rodada 2026-11-29 (link de cadastro / ambientes / impressão do orçamento):
  - Link de cadastro: tela "CAMPOS DO FORMULÁRIO" (20 campos, Nome/Telefone fixos, obrigatório/opcional), MODELOS da empresa (padrão por tipo de link e por produto), validade 48h (devolvido também 48h), formulário público só com os campos marcados (servidor ignora o resto; cônjuge exigido se casado e marcado), link fecha após envio/expiração. Base temporária: converter (limpa dados) ou descartar com motivo (apaga dados/arquivos, mantém histórico), avisos 6h/2d/5d/7d antes e exclusão em 30d. Cadastro TESTE gera só avisos TESTE – backend/cadastro_link.py, routes_rodada2.py, components/CamposFormulario.jsx
  - Conversão: cliente existente achado por CPF ou últimos 11 dígitos do telefone (igual à conferência); telefone igual + CPF diferente → nunca troca sozinho: mostra a diferença e o usuário escolhe "Atualizar este cliente" ou "Criar novo cliente" (histórico registra a troca)
  - Cadastros recebidos: tipo do link, modelo usado, "expira em Xh", filtro Descartados, diálogo de descarte com motivo obrigatório
  - Configurações → Mensagens → Link de autocadastro: validade do link (horas) e prazo da base temporária (dias) – só Gerente Adm./Diretor/Admin
  - Avaliação: DETALHAR por cômodo (comuns + específicos; quarto "É suíte" abre banheiro da suíte), itens gerais, problemas, % preenchido; PDF/descrição só com o preenchido; opções editáveis em Configurações → Avaliação – Opções (Ger. Adm./Diretor/Admin) – backend/aval_opcoes.py, components/AvalDetalhes.jsx
  - Orçamento: validade = último dia do mês às 23:59 de Brasília; PLANO FÁCIL (1 a 24) antes de FINANCIAMENTO (25 a N) na tela e no PDF; PDF comparativo com linhas fixas ("—" quando não se aplica)
  - Testes: tests/e2e_link_avaliacao_orc.py (31 OK), tests/e2e_tel_cpf_conversao.py (7 OK), iterations 131/132, regressão 142/0
- Backlog: índice/campo normalizado para busca por telefone (hoje regex), aviso de erro ao carregar a lista de autocadastros
- Migração para PWA (2026-11-29):
  - Etapa 1: diagnóstico entregue (o que o PWA tem/falta; funções do APK → PWA; link da pasta do APK no Drive)
  - Etapa 2 (PWA completo): manifest completo (Imobi360, #0D5C3A, ícones maskable, atalhos), botão INSTALAR APLICATIVO no cabeçalho com passo a passo por aparelho (Android, iPhone, Chrome/Edge, Safari Mac, dica Firefox) e endereço de produção luh-imoveis.emergent.host (REACT_APP_PROD_URL); oferta do celular instala o PWA (não oferece mais o APK); central de notificações com "Notificações ativas neste aparelho" + "Enviar notificação de teste"; gerente avisado 1x/dia de corretor sem notificações em nenhum aparelho; alerta fixo de avaliação não enviada + push a cada 3h enquanto houver pendência; armazenamento persistente; contador no ícone; service worker versionado por build; app instalado abre sem internet com o último usuário; cabeçalho cabe em 390px – backend/pwa.py, components/InstalarApp.jsx, EsteAparelho.jsx, PendenciasOffline.jsx
  - Sessão do corretor: iPad/tablet = COMPUTADOR (regra no código e na regressão: grupo "Sessão do corretor", suíte 142 → 161)
  - Impressão padronizada (aprovada): "Baixar PDF" do novo orçamento só baixa e usa o arquivo do IMPRIMIR (com rodapé); botões PDF do detalhe e de Solicitações usam o arquivo do IMPRIMIR; PDF da avaliação e autorização de venda imprimem pelo mesmo caminho do orçamento (conteúdo e logos sem mudança)
  - Testes: tests/e2e_pwa_etapa2.py (8 OK), iteration_133, regressão 161/0
  - Pendente Etapa 3: WhatsApp × Business no 1º acesso, flyer, sessão em aparelho real, câmera/galeria/GPS com explicação; Etapa 4: encerrar APK
  - Etapa 3 (2026-11-29): 1º acesso pelo app instalado no Android pergunta uma vez qual WhatsApp usa (Business / WhatsApp / perguntar sempre; "Escolher depois" adia por 1 dia) e grava em "WhatsApp que uso"; iPhone: o aparelho decide; flyer no celular sem compartilhamento de arquivo baixa e abre o WhatsApp escolhido (não o WhatsApp Web); explicação antes do pedido de câmera (só no celular) e de localização, com instrução para liberar quando bloqueado; mensagens de erro do GPS; sessão PWA conferida (regressão 161/0); /perfil sem rolagem lateral em 390px – components/EscolhaWhats.jsx, PermissaoExplica.jsx; testes iteration_134
  - Etapa 4 + FINALIZAÇÃO (2026-11-29): APK encerrado – versões só web/PWA (Android recusado, sem pasta do Drive/link/teste de link, guia de publicação com confirmação em 2 cliques); APK antigo vê só "Este aplicativo foi substituído. Toque para instalar o Imobi360" (abre o PWA em APP_PUBLIC_URL) e as demais chamadas recebem 410 (liberados só login, versão, meta, sobre e termos); download de APK não é mais oferecido; "Como instalar o Imobi360" no login e em Sobre; permissões novas (app.instalar, notif.teste, avaliacao.alerta_offline para todos; equipe.aviso_sem_push para Gerente/Ger. Adm./Diretor/Admin; versoes.gerenciar só Admin) + migração pwa_v1; aviso de corretor sem notificações para gerente da equipe e para Ger. Adm./Diretor/Admin; limpeza dos registros TESTE (283) – tests/e2e_pwa_etapa4.py (13 OK), iteration_135, regressão 161/0
  - Pendente do usuário: retirar o APK da pasta do Google Drive (https://drive.google.com/drive/folders/1ZZSgz0uU4NrYQKv3s3WOpmv3iVraxUTC); fazer Deploy e publicar a versão pelo passo a passo


## 2026-11-29 – Captação + Roleta ligada à escala: ETAPA 0 (implementada)
- Substituída a opção "fora do plantão" (aguardar/todos/reserva). No horário da escala recebem só os escalados com "Estou no plantão" confirmado (GPS dentro do raio do local). Fora do horário vale a ordem normal da roleta, com contador próprio. Vale para TODAS as roletas ligadas à escala.
- Represamento (backend/represados.py): ninguém presente → o lead fica REPRESADO e os gerentes recebem aviso imediato, repetido a cada X min (configurável). As decisões LIBERAR PARA A ROLETA (sem os faltosos; vale para o turno) e CONTINUAR REPRESANDO ficam registradas. Quando alguém marca presença, o represado é distribuído na hora.
- Presença: GPS × lat/lng/raio do local. "Localização falhou" → presença pendente até o gerente aprovar ou recusar. Local sem GPS → presença aceita e a administração é avisada.
- Telas: card de Represados no Dashboard; botão grande ESTOU NO PLANTÃO com o selo "NO PLANTÃO até"; caixa GPS em Locais; regra nova na configuração; Quem recebe mostra modo, presenças e represados; Painel do Diretor tem "Leads por horário da escala" (escala × fora, mapa de calor, represados, sem TESTE).
- Regressão: 177 verificações, 0 falhas (eram 161). O testing agent (iter136) corrigiu o GPS de Locais que não era gravado. Dados TESTE removidos.

## 2026-11-29 – Captação ETAPA 1 (estrutura comum, Triagem SDR, Integrações, passo a passo Meta)
- backend/captacao.py: entrada comum para todos os canais, com 4 origens novas. Duplicidade pelos últimos 11 dígitos do telefone ou pelo id do Instagram: não duplica, registra o contato e avisa o responsável. Mapeamento de origem (formulário, campanha, anúncio, link ou código → produto) → roleta; o aviso ao corretor mostra a origem em destaque. Sem mapeamento → Triagem SDR.
- Triagem: fila; o primeiro que abre fica com a triagem (trava vence no prazo ou pode ser liberada). Ações: Atender, Definir produto e enviar para a roleta (com opção de criar o mapeamento), Encaminhar e Descartar (motivo obrigatório). Os SDRs são avisados (URGENTE); sem SDR ativo, ou após 15 min sem ação (parâmetro), os gerentes são avisados. Métricas da triagem no Painel do Diretor.
- Tela /integracoes-captacao: status dos canais, Testar e Simular lead de TESTE (nunca mexe em roleta ou lead real), webhook, token de verificação, URL de exclusão de dados, configuração, mapeamentos e passo a passo da Meta. Webhook oficial: verificação e assinatura (o processamento dos eventos fica para as Etapas 3 e 4). Callback de exclusão de dados da Meta (LGPD).
- Perfis: triagem.atuar (SDR e gestão); triagem.mapear (Gerente e acima); captacao.integracoes e captacao.mapeamento (Gerente Adm/Diretor/Admin). Migração captacao_v1.
- Regressão: 217 verificações, 0 falhas (grupo novo "Captação", 40 verificações). Testing agent iter137: tudo passando, com os ajustes aplicados.

## 2026-11-29 – Ajuste pontual: escala "MANTER VAGO" → "--X--"
- Plantão mantido vago aparece como "--X--" (antes "VAGO" / "Vago (confirmado)") na grade de montagem, na escala geral (grade e lista), no PDF e no app antigo. Só o texto exibido mudou: o plantão continua status "vago", sem corretor, com vago_confirmado e motivo (relatórios, roleta ligada e trocas reconhecem a vaga como antes).
- Regressão: 219 verificações, 0 falhas (+2 casos de "manter vago").

## 2026-11-29 – Ajuste pontual 2: todo "VAGO" da escala → "--X--"
- Grade de montagem (o selo vermelho "VAGA ABERTA" agora mostra "--X--", com o botão "+ Preencher vaga" mantido), escala geral (grade e lista: "--X--", vermelho se aberto, cinza se mantido vago; ausência avisada fica "--X-- (nome)"), PDF ("--X--" em vermelho) e app antigo. Só o texto exibido mudou; históricos e resumos de alterações continuam como antes.
- Regressão: 219/0.

## 2026-11-30 – Bug: número de versão desencontrado (produção)
- Causa: o build_id era sorteado (data + aleatório) a cada execução de scripts_version.js (prebuild E prestart). O mesmo código montado mais de uma vez (build + start, ou réplicas) gerava 2 build_ids, e cada um ganhava um número (1.0.37 e 1.0.38). O banner "Nova versão" usava o número do version.json lido pelo servidor; o botão/tela usava o número do bundle do aparelho. Reproduzido no preview (antes: mensagem 1.0.37 × botão 1.0.38, banner falso).
- Correção: build_id = hash do conteúdo do código do app (mesmo código → mesmo id → mesmo número em todo lugar). Mudança só de backend atualiza o hash do build existente. Builds substituídos não contam na numeração. Novo POST /api/app-versoes/ajustar-numero (Administrador, em Versões do App → "Ajustar número"): o build implantado recebe o número informado (maior que a última publicada) e os builds pulados ficam substituídos (aparelho ainda neles mostra a vigente e recebe "Nova versão" certa).
- Regressão: 230/0 (grupo novo "Versão – um número só", 11 verificações).

## 2026-11-30 – Ajuste: formulário de cadastro do cliente (data, RG/CNH, fotos)
- Data invertida reproduzida: na tela Conferir cadastro (Autocadastros) a data de nascimento aparecia "1990-03-15" (campo de texto mostrando a data gravada). Agora usa o campo de data dd/mm/aaaa com calendário. O formulário do cliente já estava em dd/mm/aaaa. Gravação continua igual.
- RG/CNH: placeholder "123456 SSP/DF" na conferência; no formulário do cliente, exemplo "123456 SSP/DF" + placeholder "123456" no número (órgão e UF seguem nos campos próprios).
- Fotos: miniaturas no formulário do cliente (após enviar) e na conferência. Ao tocar, a foto abre em tela cheia, com X para fechar; tocar fora ou ESC também fecha (só a foto, a conferência fica aberta). Componente FotoAmpliada.jsx.
- Regressão 230/0; dados TESTE apagados.

## 2026-11-30 – Ajuste: reserva, propostas e espelho (itens 1–4)
- 1: "Marcar vendido" só com proposta EMITIDA (emitida/assinada/aprovada) ligada à reserva. Backend retorna 400 com mensagem; no card o botão fica desabilitado, com aviso.
- 2: card da reserva tem "Emitir proposta" (abre a proposta já com o lote e o cliente) ou "Proposta nº X" se já existir. GET /reservas traz a proposta.
- 3: Propostas: busca pelo nome do cliente (ignora acentos e maiúsculas).
- 4: Espelho abre em "Todos" (vendidos visíveis, com "Vendido · cliente" no card). O detalhe do lote vendido mostra cliente, corretor, data da venda e "Ver proposta". Ao escolher lote para proposta/orçamento continua só "Disponível".
- Item 5 (cancelar vendido/reservado pelo espelho): regras enviadas para aprovação, NÃO implementado.
- Regressão 234/0 (grupo novo "Reserva – marcar vendido só com proposta emitida").
- 2026-11-30 – Item 5 implementado: POST /api/lots/{id}/cancelar. Pode: Gerente, Gerente Adm/Diretor e Admin (corretor não); motivo obrigatório; proposta "Aprovada pela loteadora" só o Admin. Com proposta, usa o mesmo fluxo do Cancelar proposta (boletos só com confirmação). Comissões não são apagadas: ficam "venda cancelada – revisar" (selo em Contas a Pagar). Lote volta direto a Disponível. Histórico no lote, na reserva e na proposta + auditoria + aviso ao corretor e aos gerentes. Botão "Cancelar reserva/venda" no detalhe do lote do espelho. Regressão 245/0.

## 2026-12-01 – Captação ETAPA 2: Links de contato do WhatsApp
- backend/captacao_links.py: CRUD /api/captacao/links (perm captacao.links: Gerente, Gerente Adm, Diretor, Admin), imagem opcional, QR code PNG (/api/public/contato/{slug}/qr.png). Página pública /contato/{slug} pede nome + WhatsApp + aceite LGPD. "FALAR NO WHATSAPP" cria o lead pela entrada comum (origem "WhatsApp – Link de contato" + campanha), manda para a roleta do produto ou para a Triagem (link sem produto) e abre wa.me do corretor sorteado com a mensagem pronta. Represado, triagem ou sem corretor → número central. Telefone existente → não duplica, abre o responsável e o avisa. Contadores de acessos e leads por link (duplicado não conta). Link de TESTE: lead nasce TESTE e só usuários TESTE são avisados.
- Tela "Links de contato" (menu). Integrações mostra o canal link como conectado quando há link ativo + número central.
- Regressão 255/0 (+10 no grupo Captação). E2E no preview com link TESTE ok; dados TESTE apagados.

## 2026-12-01 – Correções da entrada do Botânico (arquivo do usuário, diff aplicado)
- Reproduzido antes: 6% → R$ dava R$ 15.753,45 com campanha ativa (base = valor de tabela − desconto negociado), mas o cálculo usava R$ 13.653,45 (diferença R$ 2.100,00). 7 parcelas GRUPOCAP eram cortadas em 6 sem aviso; a intermediação aceitava 8; −1 era aceito.
- Aplicado (patch sem conflito): parcelas de 1 a 6 com erro "informe de 1 a 6" (calc_botanico, _parcelas_edit, DEFAULT_RULES), listas 1–6 sem "x" (web e app). Ao trocar entrada/desconto, o parcelamento manual é limpo. No Botânico, % ↔ R$ usa o valor final / res.entrada.total. O atalho 6%/8% em uso fica destacado.
- Antes × depois (84 casos, 3 lotes reais Botânico + Unique): só os 9 casos de parcelas inválidas mudaram; Unique 0 diferenças. Script tests/manual/cmp_entrada_botanico.py.
- Regressão 262/0 (+7, grupo "Botânico – entrada: parcelas de 1 a 6"). App (tsc) sem erros nos arquivos alterados.

## 2026-12-01 – Ajuste do GitHub: parcelamento manual em R$ com 2 casas
- Patch patch-parcelas-2casas.diff aplicado sem conflito (commit 97d5b2a da branch claude/project-thread-n542qy). Web: valor da parcela no MoneyInput (R$ 3.938,36). App: milhar e 2 casas. "Parcelar em" sem "x". Só apresentação. Regressão 262/0; build web ok; tsc do app sem erro no arquivo.

## 2026-12-01 – Ajuste do GitHub 2: novo orçamento com valor liberado
- patch-valor-liberado.diff (commit 649ea5a) aplicado sem conflito, web + app. "Valor para cálculo" sempre liberado; sem empreendimento mostra "Escolha o empreendimento para calcular". Com valor digitado, escolher o empreendimento fica na tela e calcula. Salvar, imprimir e PDF exigem cliente + empreendimento. Cálculo inalterado. Conferido na tela; regressão 262/0.

## 2026-12-01 – Ajuste do GitHub 3: tabelas de preço aceitam PDF no mesmo botão
- patch-tabela-pdf.diff (PR #2, bd4aeb9) aplicado sem conflito em routes_loteamentos.py e Tabelas.jsx. O tipo do arquivo decide a leitura: XLSX/CSV → planilha; PDF/imagem → leitura do PDF (IA se preciso); outro tipo → erro claro. Sem seletor de método; botão "Enviar PDF ou planilha".
- Teste em loteamento TESTE: XLSX e PDF de 3 lotes viraram rascunhos, valores iguais; TXT recusado. Nada publicado; dados TESTE apagados (2 rascunhos, 2 arquivos, 1 loteamento). Regressão 262/0.

## 2026-12-01 – Ajuste do GitHub 4: excluir orçamentos automaticamente (lógico)
- patch-excluir-orcamentos.diff (PR #3, eec14ab) aplicado sem conflito nos 10 arquivos. orc_limpeza.py roda a cada 10 min e marca excluido/excluido_em/excluido_motivo + histórico, sem apagar do banco. Vencidos há mais de 5 dias e os que viraram venda (na emissão da proposta) saem das listas, do CRM, do cliente, do lead e do link/PDF público. Protegidos: orçamento de proposta aguardando aprovação ou em ajuste. Venda, Painel do Diretor e métricas continuam lendo o registro.
- 1ª execução no preview: 0 orçamentos ocultados (o preview tem 0 orçamentos). Regressão 273/0 (grupo novo, 11 verificações com dados TESTE).

## 02/12/2026 – Sincronização do GitHub (main até 936b5db)
- Aplicados 6 commits em ordem: busca no menu, BuscaCliente com lista na simulação, reserva vencida/cancelada volta ao preço do mês, tabelas aceitam vários arquivos, espelho sem "antes R$", Orçamento→Simulação nos textos.
- Conflito único: backend/regressao/run.py (linha nova somada à lista local). Ajuste local: busca por CPF/telefone consulta o servidor porque a lista vem mascarada (LGPD), web e app.
- Regressão 277/0.

## 02/12/2026 – Sincronização do GitHub 2 (main até b8292ce)
- 180e549: lote fora da tabela publicada sai do espelho/PDF/totais (reservado fica até a reserva acabar; vendido conta nos totais; nada apagado; volta se reaparecer; não reserva).
- b8292ce: só a última tabela de cada produto fica (rascunho anterior e versão vigente anterior excluídos com arquivos). Lixeira do Gerente Adm. não aplicada.
- Sem conflitos. Nova regressão regressao/tabela_ultima.py; total 291/0.

## 02/12/2026 – Sincronização do GitHub 3 (943c093) – escalas vinculadas
- escala_vinculo.py: vincular/desfazer/listar (mesmo produto, dois sentidos, cadeia). Roleta ligada à escala e Roleta do Plantão leem os plantões das escalas publicadas vinculadas (turno, próxima troca, quem recebe).
- Etapa 0 mantida: tudo passa por plantao_agora/turno_atual (presença GPS no raio do local do próprio plantão, represamento, contador fora do horário). Sem vínculo o filtro é idêntico.
- Sem conflitos textuais. Regressão nova regressao/escala_vinculo.py (21 checks); total 312/0.

## 02/12/2026 – Sincronização do GitHub 4 (c45d667) – GPS do plantão
- Locais: coordenadas/raio/quem coletou/mapa, "Coletar localização de novo", "Alterar raio" (PUT /plantao-locais/{id}/localizacao, raio 20–5000 m, histórico).
- Estou no plantão: tolerância pela precisão (até 100 m), mensagem com raio e precisão, tentativa guardada e enviada no pedido ao gerente; local sem coordenadas usa as do empreendimento.
- Sem conflitos. Regressão nova regressao/gps_presenca.py (17) + check do raio na roleta_escala; total 329/0.

## 03/12/2026 – Sincronização do GitHub 5 (até 4e7c797)
- 59e729f estado civil/regime de bens/máscara CPF; e7d5ddf aviso de documentos + confirmação; ed00227 Agendar no WhatsApp (histórico); f8da66b corretor responsável obrigatório para gestor + Trocar corretor (comissões pagas → revisar); 4e7c797 localização do produto por GPS (alimenta o plantão).
- Sem conflitos textuais. Adaptação: GERENTE_ADM incluído nos gestores do corretor responsável. Campos/modelos do autocadastro, link 48h e base temporária mantidos.
- Regressão nova regressao/sync5.py (24); total 353/0.

## 03/12/2026 – Sincronização do GitHub 6 (4d7b88d)
- Localização do produto no topo da tela do produto (todas as abas, web e app); rota aceita também quem tem loteamentos.gerenciar/escala.gerenciar. Sem conflitos; regressão 355/0.

## 03/12/2026 – Sincronização do GitHub 7 (5ce5289) – ponto do plantão
- Plantão no produto usa SEMPRE a localização do produto (ponto antigo do local ignorado); avulso/"Plantão fora do produto" usa ponto próprio. Mensagem curta, ponto usado visível, gerente avisado e "Corrigir ponto: usar onde o corretor está" (grava no produto ou no local, com histórico, e confirma a presença).
- Regressões GPS reescritas (roleta_escala/escala_vinculo põem a coordenada no produto; gps_presenca 29 checks). Total 367/0.
- Ajuste local: cartão de Escala → Locais empilha no celular (antes estourava 430 px em 390).

## 04/12/2026 – Sincronização do GitHub 8 (até 71c3703)
- Presença guarda IP público/tipo de conexão (SSID/BSSID no app Android), compara com redes conhecidas do local; divergência → 409 "conferir no Google Maps" + aviso aos gerentes; rede aprendida em presença GPS ok, aprovação do gerente ou "Corrigir ponto". GPS no navegador acompanha até 20 s.
- Grade manual: "Montar automático nos marcados" (só células marcadas, só corretores escolhidos, origem auto_selecao).
- Adaptações locais: coleta de IP/rede/GPS registrada no log de LGPD (acessos_sensiveis, ação "coletou"; filtro novo na tela LGPD); testes antigos ajustados (assinatura com request, erro em objeto); texto da rede sem "· ·". netinfo instalado no mobile (tsc ok).
- Regressão nova regressao/sync8.py (21); total 388/0.

## 04/12/2026 – Ajuste: presença só GPS, rede apenas registrada, conferência no Google Maps ao coletar o ponto
- Backend: removidos o 409 "rede divergente", o aviso roleta.presenca_rede e a marca rede_divergente; a rede (IP/Wi-Fi) é só registrada (presença + log LGPD) e aprendida em toda presença confirmada pelo GPS. Mensagens neutras.
- Web: componente ConferirPonto (abrir Google Maps → "Conferi, salvar ponto", Coletar de novo, Cancelar) no "Coletar localização" do produto, no "Coletar localização" de local avulso/fora do produto, no "Usar minha localização" do editor e no "Corrigir ponto". App nativo: mesma conferência na coleta do produto.
- Regressão sync8 atualizada; total 388/0.

## 04/12/2026 – Sincronização do GitHub 9 (até cecfa52)
- 179fe32: Meu CRM – filtro "Todos os corretores" sempre visível para gestor, contagem, Limpar filtros, nome do corretor no cartão (web e app).
- cecfa52: importação de leads – ajuste automático do telefone (país/DDD/9) conta à parte e "não é erro"; "+" ou "00" antes de número brasileiro aceito.
- Sem conflitos. Ajuste local: diálogo de importação cabe em 390 px. Regressão nova regressao/sync9.py (11); total 399/0.

## 05/12/2026 – Sincronização do GitHub 10 (até 6ca19f3)
- 6633af5: importação – Arquivo e Corretor de destino alinhados (mesma altura), mantido o ajuste local de 390 px (conflito resolvido à mão).
- 6ca19f3: ROTINA TEMPORÁRIA PRESENCA_SO_COLETA = True (roleta_plantao.py): "Estou no plantão" não critica distância nem internet; confirma (via gps/gps_coleta, fora_raio) e manda ao Gerente Adm./Admin as coordenadas, ponto, distância e dentro/FORA com links. Ajuste local: rede aprendida só dentro do raio sem depender da divergência; painel do gerente mostra "GPS a X m … FORA do raio · onde ele estava".
- Regressão: runner aceita flag por grupo; GPS exato (False): roleta_escala, escala_vinculo, gps_presenca, sync8; com True: roleta_escala, escala_vinculo e novo gps_so_coleta (14). Total 471/0. Voltar à crítica: PRESENCA_SO_COLETA = False.

## 06/12/2026 – Sincronização do GitHub 11 (62f9efb)
- "Estou no plantão": sem posição → "Ligue a localização (GPS) do celular e toque de novo." (web e app; app checa se o serviço está ligado antes). PRESENCA_SO_COLETA continua True. Sem conflitos; 390 px ok; regressão 471/0.

## 06/12/2026 – Sincronização do GitHub 12 (1cb5c5b) – subdivisões no cadastro do produto
- Criar subdivisão (herda cidade/UF/loteadora/coligada/proprietária/endereço/localização/contatos), colocar produto existente como subdivisão, tirar; um nível; principal com tabela/lotes não recebe; PUT /loteamentos/{id}/principal com auditoria.
- Ajuste local: produto já em uso (roleta, local de plantão, mapeamento de origem, link de contato, leads, preferência de produto de usuários) NÃO vira subdivisão (mensagem pede migrar antes) — nada muda para produtos existentes.
- Regressão nova regressao/sync12.py (17); total 488/0.

## 06/12/2026 – Sincronização do GitHub 13 (ebbe04f) – subdivisão de produto em uso
- Substitui a trava local: produto em uso → 409 com contagem + (local) lista com nomes e aviso do ponto; confirmado (migrar=true) leva roletas, locais de plantão, links, mapeamentos, leads (guardam subdivisao_id/nome), foco de corretores, modelos e interesses para o principal; registro em subdivisao_migracoes + auditoria com os ids.
- Ajustes locais: diálogo de confirmação (MigrarSubdivisao.jsx) em vez de window.confirm; principal sem localização herda a do produto (histórico) para o GPS do plantão continuar igual; toast com tudo o que foi levado.
- Regressão nova regressao/sync13.py (20): roleta (Etapa 0), escalas vinculadas, presença GPS no ponto herdado e Roleta do Plantão funcionando no principal; sync12 atualizado. Total 509/0.
