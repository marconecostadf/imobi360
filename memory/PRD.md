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
