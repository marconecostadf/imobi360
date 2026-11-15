# Mobile commit log

## Iteration 1 — Full Expo app mirroring the web Central de Vendas
- **Commit**: 09759842116a6362a6d3de66f15073f5f16f65e4 (base HEAD; mobile work is in the working tree on top of it, auto-committed by the platform)
- **Date**: 2026-11-06
- **Changes**:
  - Auth: login, esqueci a senha (e-mail + nascimento → senha provisória), criar sua conta (pending approval), trocar senha (forced on first access)
  - Tabs: Painel (by profile), Espelho, Orçamentos, Propostas, Mais
  - Espelho: colored lot cards, filters, price-change arrows, table-change notice, lot detail with Orçar / Reservar / Emitir proposta
  - Orçamentos: novo (params, cenários, memória de cálculo), detalhe (PDF open/share)
  - Reservas list with deadline/approval actions
  - Propostas: emissão, envio WhatsApp/e-mail, assinatura, status changes, PDFs via WebBrowser
  - Clientes/proprietários: list + detail, CEP autofill, document upload/camera with AI reading + conferência
  - Imóveis de terceiros list + detail; Loteamentos list + detail with presentation card and WhatsApp share
  - Notificações (bell) + Expo push registration; Minha equipe; Atividades; Perfil
  - Admin: Usuários (incl. account approvals), Tabelas, Configurações (permissions respected via auth context)
  - Backend additive only: Expo push token register/unregister endpoints in routes_misc.py + send_expo_push in core.py
  - app.json: camera/photo/notification permissions only
- **Files modified**: mobile/app/** (all screens), mobile/src/{api,auth,format,toast,push,ui,theme,pick,hooks}.ts(x), mobile/src/components/{CalcResult,Lots,AuthShell,PasswordForm,Params,AIReader,CardEnvio,RuleEditor,Imovel}.tsx, mobile/app.json, mobile/package.json (yarn add)
- **Web files referenced**: frontend/src/App.js, frontend/src/lib/* (api/auth/format), frontend/src/pages/* (all), frontend/src/components/* (all)


## Iteration 2 — Ajustes de orçamento + ajustes de acesso (manter conectado, biometria)
- **Commit**: ea06fc92c9e8fa86c894e46f1d55aab004ad0200 (base HEAD = web "Ajustes de orçamento e acesso"; mobile changes in working tree on top, auto-committed by platform)
- **Date**: 2026-11-06
- **Changes**:
  - Eye toggle (`Input password`) on all password fields: login, PasswordForm (troca/primeiro acesso/perfil), criar conta
  - Orçamento: entrada/desconto change (incl. atalhos) resets financial params to FIN_DEFAULTS (+ prazo = regras.prazo_max) and clears plano/result; toast "Condições recalculadas com a nova entrada/desconto"
  - "1º vencimento (data livre)" with min = today + "Dia dos demais vencimentos" select limited to regras.dias_vencimento (or 01–31 when empty); removed Unique numeric dia field
  - DateInput: typing dd/mm/aaaa + calendar button (native picker on iOS/Android via @react-native-community/datetimepicker; JS month grid on web), min/max/allowedDays with inline error; birth dates max today; imóvel doc validade min today
  - CalcResult: "Composição dos pagamentos" (loteadora × imobiliária, subtotais, total, divisão interna), memória keeps backend numbering (Unique steps 1–7)
  - Session: tokens in memory; with "Manter conectado" (default checked) token+refresh in SecureStore; auto refresh on 401 with rotation; logout calls /auth/logout and keeps biometrics
  - Native biometrics (expo-local-authentication): offer sheet after password login, "Entrar com biometria" button, 3 failures → e-mail/senha only, toggle + device list in Meu perfil
  - Admin: "Remover biometrias e encerrar sessões" in user sheet; Configurações › Geral › "Sessão e acesso" (prazo dias)
  - RuleEditor: dias_vencimento label + array input that accepts commas
  - Backend additive: POST /api/auth/biometria-nativa/register and /login in routes_auth.py (records in webauthn_credentials with kind "nativo", secret hashed, rotated each use)
  - app.json: NSFaceIDUsageDescription, USE_BIOMETRIC, USE_FINGERPRINT
- **Files modified**: mobile/src/{api.ts,auth.tsx,bio.ts(new),ui.tsx}, mobile/src/components/{DatePicker(new),Biometria(new),CalcResult,Params,PasswordForm,RuleEditor,Imovel}.tsx, mobile/app/{login,criar-conta,esqueci-senha,perfil,usuarios,configuracoes,(tabs)/_layout,orcamento/novo,pessoa/[id]}.tsx, mobile/app.json, mobile/package.json, backend/routes_auth.py
- **Web files referenced**: frontend/src/components/{Biometria,CalcResult,Inputs,Layout,RuleEditor}.jsx, frontend/src/context/Auth.jsx, frontend/src/lib/{api,session}.js, frontend/src/pages/{Login,Orcamento,MeuPerfil,Usuarios,Configuracoes,CriarConta,EsqueciSenha,FirstAccess,PessoaForm,Imoveis,Tabelas}.jsx

## Iteration 3 — Espelho em ordem natural (quadra/conjunto e lote)
- **Commit**: ea06fc92c9e8fa86c894e46f1d55aab004ad0200 (base HEAD; changes in working tree, auto-committed by platform)
- **Date**: 2026-11-06
- **Changes**:
  - `src/format.ts`: `natCmp` (natural compare by digit/non-digit chunks, no Intl dependency on Hermes) + `lotCmp` (quadra, then lote)
  - `app/(tabs)/espelho.tsx`: lots sorted with `lotCmp`; groups built as an ordered array (no object keys — JS reorders integer-like keys such as "92"/"100"); Quadra filter list follows the same order; group testID `espelho-group-<quadra>`
- **Files modified**: mobile/src/format.ts, mobile/app/(tabs)/espelho.tsx
- **Web files referenced**: requirements "Rodada: ordenação do espelho"; backend /api/lots order

## Iteration 4 — Unique definitivo, Botânico, equipe, autocadastro, leads e agenda
- **Commit**: 386826ca7814084f47df2915ee832c7b5379d62a (base HEAD; mobile changes in working tree, auto-committed by platform; backend NOT touched — another agent works on it in parallel)
- **Date**: 2026-11-07
- **Changes**:
  - Unique: switch "Entrada da Urba paga à vista (dá o desconto)" (`urba_avista`, default on) + "Parte da entrada Urba paga à vista" (`urba_avista_valor`, only when entrada parcelada); memória shown as returned (1–7 + Price line)
  - Minha equipe: CadastroCorretor (CPF, nascimento, WhatsApp, CRECI, endereço com CEP automático, Produto Todos/Focado), "cadastro incompleto" tag, perms `equipe.editar` / `usuarios.resetar_senha`; Meu perfil shows nascimento/endereço/produto
  - Autocadastro: signup = nome/e-mail/senha; Gate order trocar-senha → completar-cadastro → em-analise; Usuários pendentes only with cadastro completo (+ endereço/produto)
  - Leads: Consulta (filters sheet, Novo lead, seleção em lote, atribuir, crítica de produto 409 → confirmar exceção) and Meus leads (cards by status color, NOVO highlight, alerta novo contato); Lead detail route with ligar/WhatsApp, converter em cliente (pessoa/novo?lead=), status em atendimento/perdido, agendar (date picker + time picker), status do agendamento, observações, histórico
  - Agenda: Dia/Semana/Mês/Lista, filters (corretor for equipe, status), legend, Agendar, event sheet with status actions + abrir lead, Remarcou with new date/time; Indicadores tab (agenda.equipe); Alertas config (config.gerenciar)
  - Painel: "Seus agendamentos de hoje" (agenda.ver) and month indicators card (agenda.equipe)
  - TimeInput/TimeButton (native time picker; 30-min slot grid on web); s.between style; errMsg reads detail.message
- **Files modified**: mobile/app/{leads,agenda,completar-cadastro,em-analise,lead/[id]}.tsx (new), mobile/app/{_layout,criar-conta,trocar-senha,equipe,perfil,usuarios,pessoa/[id],(tabs)/index,(tabs)/mais}.tsx, mobile/src/{leads.ts(new),api.ts,format.ts,ui.tsx}, mobile/src/components/{AgendaKit(new),CadastroCorretor(new),DatePicker,Params,Biometria}.tsx
- **Web files referenced**: frontend/src/pages/{Leads,Agenda,CompletarCadastro,CriarConta,Equipe,MeuPerfil,Dashboard,ForceChange,PessoaForm,Orcamento}.jsx, frontend/src/components/{LeadDetail,CadastroCorretor,PendentesCadastro,Layout}.jsx, frontend/src/lib/leads.js, frontend/src/App.js

## Iteration 5 — SDR, roleta, estrutura hierárquica e solicitação de orçamento
- **Commit**: 386826ca7814084f47df2915ee832c7b5379d62a (base HEAD; mobile changes in working tree, auto-committed by platform; backend NOT touched)
- **Date**: 2026-11-07
- **Changes**:
  - WhatsAcesso (fillMsg/waUrl/getMensagens/openUrl + EnviarAcessoBtn → POST /users/{id}/acesso-whatsapp) used in Equipe (reset/novo) and Usuários (criar/reenviar acesso)
  - Roleta screen (/roleta, perm roleta.gerenciar): CRUD, produto gate, membros with arrows (replaces web drag), qtd por membro, dias (wrapping chips), horário, fora_horario, painel (fila, da vez, ausente/presente, histórico)
  - Solicitações screen (/solicitacoes): indicadores, board by status, detail sheet (assumir, montar orçamento → /orcamento/novo?sol=&lote=&l=, cancelar, orçamentos with PDF + WhatsApp cliente/corretor, histórico)
  - SolicitarOrcamentoBtn (perm orcamento.solicitar) in lead detail, cliente detail and espelho lot sheet
  - Lead detail: Enviar para roleta, oferta pendente, passagens pela roleta
  - orcamento/novo: solicitação mode (cliente from sol, returns to /solicitacoes?abrir=)
  - CalcResult hides internal commission split per permission; Configurações: estrutura + mensagens
  - Usuários: SUPERIOR_ROLE allows ADMIN, roles_ativos filter, cred carries id/name/phone, WhatsApp access button
  - Fixes: lead/[id].tsx parse error (stray brace), equipe.tsx duplicate msg/imports
- **Files modified**: mobile/app/{roleta,solicitacoes}.tsx (new), mobile/src/components/{WhatsAcesso,SolicitarOrcamento}.tsx (new), mobile/app/{usuarios,equipe,configuracoes,lead/[id],pessoa/[id],orcamento/novo,(tabs)/espelho,(tabs)/mais}.tsx, mobile/src/components/{CalcResult,Lots}.tsx
- **Web files referenced**: frontend/src/pages/{Roleta,Solicitacoes,Usuarios,Equipe,Configuracoes,Orcamento,Espelho,PessoaForm}.jsx, frontend/src/components/{WhatsAcesso,SolicitarOrcamento,LeadDetail,CalcResult,PendentesCadastro}.jsx

## Iteration 6 — Lead pelo WhatsApp com IA, timer de atendimento, links rastreáveis de orçamento
- **Commit**: 7e567fd55d9d54b2c3aa167fdf44b114088ada34 (base HEAD; mobile changes in working tree, auto-committed by platform; backend NOT touched)
- **Date**: 2026-11-07
- **Changes**:
  - LeadWhatsApp (POST /leads/whatsapp/extrair multipart texto + files[]): paste text, pick .txt/.zip/images (document picker), gallery prints, camera; review with yellow uncertain fields + conversation tab; save POST /leads (origem_ia, observacao, anexos, info_comercial, interesse_detalhe) or POST /leads/{id}/whatsapp-merge on duplicado; offers agendamento from suggested next step; shown only with leads.whatsapp AND config ia_whatsapp_ativo
  - LeadTimer: live hh:mm:ss countdown, green/yellow/red-blinking, VENCIDO, pause icon; on cards (Meus leads) and Consulta rows; status filter "timer"; Indicadores tab (GET /leads-timer-painel)
  - Lead detail: POST /leads/{id}/contato on Ligar/WhatsApp, reload after contact AND on AppState→active; ATENDIDO badge + "1º atendimento…" text; interesse_detalhe, info_comercial, anexos
  - Consulta: motivo on atribuir, "Devolver à roleta" (POST /leads/reatribuir-roleta)
  - EnvioOrcamento: tracked links GET/POST /orcamentos/{id}/links (WhatsApp/e-mail/copiar), opening history; EnvioBadge (Enviado / Aberto n× / Sem abertura) on quote list; LinksPainel (GET /orc-links-painel) on quotes + Solicitações; lead card "Orçamento #n: aberto n×/enviado"
  - Solicitações SDR send uses tracked d.url from /solicitacoes/{id}/envio
  - Notificações: Ligar/WhatsApp buttons when n.telefone
  - Configurações: new tabs Estrutura da equipe, Mensagens WhatsApp (missing since iter 5), Leads e timer (GET/PUT /config/leads)
  - Fix: Leads default tab now derived from permissions (admin no longer lands on "Meus leads" when perms load late)
  - Fix: quote WhatsApp text no longer ends "pelo ." (uses own phone when sender is the broker, else drops the empty phrase)
  - api.ts uploadMany(); pick.ts takePhoto(), pickDocuments()
- **Files modified**: mobile/src/components/{LeadTimer,LeadWhatsApp,EnvioOrcamento,ConfigExtra}.tsx (new), mobile/app/{leads,lead/[id],configuracoes,notificacoes,solicitacoes,(tabs)/orcamentos,orcamento/[id]}.tsx, mobile/src/{api.ts,leads.ts,pick.ts}
- **Web files referenced**: frontend/src/components/{LeadTimer,LeadWhatsApp,EnvioOrcamento,Layout,LeadDetail}.jsx, frontend/src/pages/{Leads,Orcamentos,Solicitacoes,Configuracoes,PublicOrc}.jsx

## Iteration 7 — Correções: "Ativar avisos" no iPhone (Expo Go) e títulos cortados
- **Commit**: a638bad8121598699e798e17fbc190c4ede8ba2b (base HEAD; mobile changes in working tree; backend NOT touched)
- **Date**: 2026-11-07
- **Changes**:
  - Root cause push: dev-server manifest has extra.eas = {} (anonymous owner, no EAS projectId) → getExpoPushTokenAsync rejects (ERR_NOTIFICATIONS_NO_EXPERIENCE_ID); UI only had a 3s toast with Expo's English error and no progress → "nada acontece"
  - push.ts rewritten: PushError with pt-BR messages per step (web, simulator, Android+Expo Go unsupported, permission denied → open Ajustes, missing/invalid projectId, Expo server timeout/offline, backend register failure), timeouts on each step, projectId from expoConfig.extra.eas → easConfig → EXPO_PUBLIC_EAS_PROJECT_ID
  - New src/components/PushItem.tsx (Mais tab): spinner + step text, native Alert (window.alert on web) on success/failure, persistent inline status (push-status-ok / push-status-erro), sends /push/test after registering
  - ui.tsx Screen title: numberOfLines 1 → 2 (+ lineHeight, flexShrink) — fixes "Solicitações de orçamento" and all long titles
- **Files modified**: mobile/src/push.ts, mobile/src/components/PushItem.tsx (new), mobile/app/(tabs)/mais.tsx, mobile/src/ui.tsx
- **Web files referenced**: none (mobile-only bugs)

## Iteration 8 — Checklist: Comprovante de estado civil
- **Commit**: a638bad8121598699e798e17fbc190c4ede8ba2b (base HEAD; mobile changes in working tree; backend NOT touched)
- **Date**: 2026-11-07
- **Changes**:
  - pessoa/[id].tsx: checklist now from backend — initial from GET /people/{pid}.checklist_documentos (stripped from form state, never sent on save), refreshed via GET /documentos/checklist?estado_civil=&pessoa_id= whenever estado civil changes (live, before saving)
  - CheckItem row: item, descricao (hidden when equal to item), nota (amber); done when item.ok OR any attached/pending doc tipo ∈ aceita; testIDs checklist-estado-civil(-ok|-pendente|-descricao|-nota), checklist-<slug>
  - DOCS (AIReader.tsx, used by AI reader + "Anexar sem IA"): + Declaração de união estável, Certidão de casamento com averbação, Certidão de nascimento
- **Files modified**: mobile/app/pessoa/[id].tsx, mobile/src/components/AIReader.tsx
- **Web files referenced**: frontend/src/pages/PessoaForm.jsx

## Iteration 9 — Motor de cálculo v2 (todos os loteamentos)
- **Commit**: 88de3c1942df9e7a3cf8731a086dad404fac7048 (base HEAD; mobile changes in working tree; backend NOT touched)
- **Date**: 2026-11-07
- **Changes**:
  - Params.tsx: Unique entrada = "Entrada da Urba (padrão entrada_urba_pct%)"; others "Entrada (padrão entrada_padrao_pct%, mínimo entrada_min_pct%)"; desconto label + hint (Unique faixas_desconto / others limite corretor); prazo label "Prazo do financiamento"; removed urba_avista_valor; intermediárias {qtd, periodicidade, total}; new prazo_direto input for botanico/reserva_vale/padrao
  - orcamento/novo.tsx: failed /calc → {erros:[errMsg]}; Unique reset keeps plano_facil/entrada_parcelas/intermediarias/prazo (as web)
  - CalcResult.tsx: any erros → only the error box; Unique info (entrada.urba_pct, urba, desconto_max_pct, comissão, ato); per-plan capitalização line, taxa_anual line; projection uses taxa_estimada_am; memória adds "Plano escolhido" lines (plan memoria not already in general memória) + saldo capitalizado
  - RuleEditor.tsx: new/renamed labels, hide regras_versao, anual_base select, string-array input; RegrasHistorico (GET /loteamentos/{id}/regras/historico) under the editor in loteamento/[id].tsx
- **Files modified**: mobile/src/components/{Params,CalcResult,RuleEditor}.tsx, mobile/app/orcamento/novo.tsx, mobile/app/loteamento/[id].tsx
- **Web files referenced**: frontend/src/pages/{Orcamento,LoteamentoDetail}.jsx, frontend/src/components/{CalcResult,RuleEditor}.jsx

## Iteration 10 — Vale do Sol (Etapa 1 / Etapa 2): coordenação, planos anuais, pendências de leitura
- **Commit**: addc1830b91735e38df810631fae086f29ac3427 (base HEAD; mobile changes in working tree; backend NOT touched)
- **Date**: 2026-11-07
- **Changes**:
  - CalcResult.tsx: Coordenacao block (pct, valor, "cobrada à parte, não reduz o saldo") after the plans (calc-coordenacao) and inside Composição dos pagamentos (composicao-coordenacao); Composicao gets optional coord prop
  - RuleEditor.tsx: labels planos_anuais, coordenacao_pct, previsao_entrega
  - tabelas.tsx: Preview shows t.leitura.pendentes (leitura-pendentes); history row wraps + file button maxWidth (long PDF names overflowed 390px and scrolled the page sideways)
  - ui.tsx: Btn label flexShrink 1 + textAlign center (long labels wrap inside the button)
  - anual_180/240/300 two-series plans and "plano omitido" alertas already rendered generically — verified
- **Files modified**: mobile/src/components/{CalcResult,RuleEditor}.tsx, mobile/app/tabelas.tsx, mobile/src/ui.tsx
- **Web files referenced**: frontend/src/components/{CalcResult,RuleEditor}.jsx, frontend/src/pages/Tabelas.jsx

## Iteration 11 — Escala de plantões + aviso ao trocar produto
- **Commit**: addc1830b91735e38df810631fae086f29ac3427 (base HEAD; mobile changes in working tree; backend NOT touched)
- **Date**: 2026-11-07
- **Changes**:
  - New screen app/escala.tsx (link "Escala de plantões" in Mais, perm escala.ver) with tabs Minha, Geral, Trocas, Solicitações, Montar, Locais/parâmetros, Painel (components in src/components/escala/*, API helpers in src/escala.ts) — same /api/escala*, /api/escalas*, /api/plantoes/*, /api/plantao-locais endpoints as web
  - orcamento/novo.tsx + proposta/nova.tsx: changing product/subdivision (and lot on orçamento) asks "Ao trocar o produto, as condições do orçamento serão reiniciadas. Deseja continuar?" (web AVISO_TROCA); cancel keeps everything, confirm clears dependent fields and keeps only the client
  - Alphabetical product/loteamento order comes from backend (verified in selects)
- **Verified**: Proposta — select Unique + lote 01/14, switch to Mirante: cancel keeps both, confirm switches and clears lote. Earlier timeout was because Brisas do Vale has 0 lots (no options), not a UI bug. TSC=0, lint clean. No test data left (orçamentos/propostas/escalas/locais empty; GARDEN is a real product)
- **Files modified**: mobile/app/escala.tsx, mobile/src/escala.ts, mobile/src/components/escala/*, mobile/app/(tabs)/mais.tsx, mobile/app/orcamento/novo.tsx, mobile/app/proposta/nova.tsx
- **Web files referenced**: frontend/src/pages/Escala*.jsx, frontend/src/pages/{Orcamento,Proposta*,Tabelas}.jsx

## Iteration 12 — Quadro de entrada com 3 linhas
- **Commit**: addc1830b91735e38df810631fae086f29ac3427 (base HEAD; mobile changes in working tree; backend NOT touched)
- **Date**: 2026-11-07
- **Changes**:
  - CalcResult.tsx: QuadroEntrada (total → loteadora → imobiliária; forma, partes, divisão interna only when returned + comissao.ver, aviso) at top of the Entrada card; "Entrada / ato" = quadro.total.valor; overflow hardening (no sideways scroll at 390px)
  - RuleEditor.tsx: entrada_imobiliaria_pct label + decimal text input ("2,5" or empty); NumInput for numeric rules so decimals (intermediacao_pct 4,5/10,5) can be typed
  - Verified 3 user cases + Vale do Sol aviso to the cent; no quotes saved; rules not saved
- **Files modified**: mobile/src/components/CalcResult.tsx, mobile/src/components/RuleEditor.tsx
- **Web files referenced**: frontend/src/components/CalcResult.jsx, frontend/src/components/RuleEditor.jsx, memory/product/requirements.md (§Próxima rodada: quadro de entrada)


## Iteration 13 — Ajuste do quadro de entrada (só 3 linhas)
- **Commit**: addc1830b91735e38df810631fae086f29ac3427 (base HEAD; mobile changes in working tree; backend NOT touched)
- **Date**: 2026-11-07
- **Changes**:
  - CalcResult.tsx QuadroEntrada: only 3 lines (rótulo with name GRUPOCAP/URBA/Proprietária + value) in st.bold (same style as the parte rows); removed parte repeat line, "à vista no ato", divisão interna (no `interno` prop anymore); forma shown only when parcelada via formaParcelada() (same as web: " à vista no ato" → " no ato"); Reserva IDEAL/LUH line under imobiliária only when partes > 1; plain dividers instead of the bordered box; entrada parts blocks below unchanged
  - Verified 390px: Botânico 8% (9.197,08 / 4.023,72 / 5.173,36, no extra text); Unique C01 L14 3x (no discount 16.999,16 / 6.999,66 / 9.999,50; with 3% 16.699,18 / 6.999,66 / 9.699,52, forma lines on total+loteadora); Vista do Vale QD92 L01 10% (29.437,09 / 0,00 / 29.437,09 + IDEAL 14.718,54 · LUH IMÓVEIS 14.718,55); scrollWidth 390; no quotes saved
- **Files modified**: mobile/src/components/CalcResult.tsx
- **Web files referenced**: frontend/src/components/CalcResult.jsx, memory/product/requirements.md (§Ajuste – quadro de entrada)


## Iteration 14 — Ajuste 2: só o quadro de 3 linhas na entrada
- **Commit**: addc1830b91735e38df810631fae086f29ac3427 (base HEAD; mobile changes in working tree; backend NOT touched)
- **Date**: 2026-11-07
- **Changes**:
  - CalcResult.tsx: entrada parts blocks (entrada-parte-*: nome, valor, extenso, parcelas, green Divisão) render only when r.entrada.quadro is absent (old saved quotes fallback, same as web `!r.entrada?.quadro &&`); with quadro, the Entrada card shows only the 3-line quadro (forma parcelada + IDEAL/LUH kept). Composição dos pagamentos untouched.
  - Verified 390px: Unique C01 L14 3% 3x (16.699,18 / 6.999,66 / 9.699,52 + forma), Botânico 8% (9.197,08 / 4.023,72 / 5.173,36), Vista do Vale QD92 L01 10% (29.437,09 / 0,00 / 29.437,09 + IDEAL/LUH); 0 entrada-parte blocks, composicao-card present, scrollWidth 390; no quotes saved
- **Files modified**: mobile/src/components/CalcResult.tsx
- **Web files referenced**: frontend/src/components/CalcResult.jsx, memory/product/requirements.md (§Ajuste – quadro de entrada, Ajuste 2)


## Iteration 15 — Unique: Ato Urba, Desconto Urba, À VISTA, Prazo Máximo
- **Commit**: c7314bd21f0ab728c1d85cd8d5f7b3188083a48b (base HEAD; mobile changes in working tree; backend NOT touched)
- **Date**: 2026-11-07
- **Changes**:
  - Params.tsx (new `res` prop): Unique label "Ato Urba (mínimo {ato_min_pct}%, padrão {entrada_urba_pct}% do valor do lote sem desconto)" (% or R$); hint param-entrada-equivalente "Ato Urba X% = entrada total Y%" (+ "diferença até 3% parcelada" below ref); manual desconto input removed for Unique, read-only Desconto Urba box (param-desconto-urba, from res.desconto_total + desconto_faixa_pct, faixas hint) only when À VISTA on; toggle "À VISTA" disabled below ref % with hint param-urba-avista-hint, auto-off via useEffect when atoPct drops below; "Prazo Máximo {prazo_max}"; other motors keep Desconto + limite hint
  - novo.tsx: passes res; Unique reset keeps urba_avista; /calc sends urba_avista explicitly (!!) for Unique
  - CalcResult.tsx: quadro.itens rows (quadro-item-N[-rotulo|-detalhe|-valor]) above the 3 lines; old calc-unique-info box only when quadro.itens absent (old quotes), renamed "Ato Urba"
  - RuleEditor.tsx: faixas_desconto "Desconto Urba por faixa de Ato Urba mínimo (%) — À VISTA"; entrada_urba_pct "% de referência do Ato Urba …"
  - Verified 390px C01 L14 (199.990): 2% 3x (switch disabled, ato 3.999,80, diferença 1.999,90 = 666,63+666,63+666,64), 3% (desc 5.999,70, comissão 9.699,52), 4% (7.999,60), 7% (9.999,50), 10%/12% (19.999,00), drop to 2% auto-off, 5% off (no desconto field, valor final 199.990), R$ 13.999,30 → 7%; Botânico/Vista unchanged; no quotes saved
- **Files modified**: mobile/src/components/{Params,CalcResult,RuleEditor}.tsx, mobile/app/orcamento/novo.tsx
- **Web files referenced**: frontend/src/pages/Orcamento.jsx, frontend/src/components/{CalcResult,RuleEditor}.jsx, memory/product/requirements.md (§Rodada: Unique – Ato Urba…)


## Iteration 16 — Unique botões/quadro, troca de loteamento via espelho, rótulo Botânico, Editar orçamento
- **Commit**: d945b3c1ef8d1abb8da3e2a736756421145a55d9 (base HEAD; mobile changes in working tree; backend NOT touched)
- **Date**: 2026-11-08
- **Changes**:
  - Params.tsx: labels "Ato Urba" (Unique) / "Entrada" (Botânico); padrão/mínimo hint only while the field is focused (param-entrada-dica); removed "Ato Urba X% = entrada total Y%" (only "Diferença até 3% parcelada na entrada" below 3%); switches "À VISTA" / "Plano Fácil" with tap/long-press tips (…-label, …-tip); À VISTA disabled hint "À VISTA desligado: Ato Urba abaixo de 3%"; auto-off now driven by the calculated res.entrada.urba_pct (not each keystroke)
  - ui.tsx Toggle: optional `hint` (Info icon, tip text on tap/long-press)
  - CalcResult.tsx: quadro.itens in API order, filters any "Entrada total equivalente" row (old quotes)
  - orcamento/[id].tsx: "Editar" (orc-editar; orcamento.criar and no solicitacao_id) → /orcamento/novo?de=<id>
  - orcamento/novo.tsx: params cli / de (prefill cenarios incl. urba_avista, plano_facil) / restaurar (draft); loteamento change (non-solicitação) → confirm AVISO_ESPELHO when filled → draft + espelho in choose mode; solicitação keeps old in-place switch
  - proposta/nova.tsx: cli / restaurar params; loteamento change → confirm (when lote set) → draft + espelho
  - src/draft.ts (new): in-memory rascunho, AVISO_ESPELHO, irAoEspelho (dismissAll+navigate, or replace when nothing to dismiss → no duplicate stacked screens)
  - (tabs)/espelho.tsx: para/cli/t params; banner espelho-escolha-banner "Escolha o lote para o orçamento|a proposta de {cliente}" + "Voltar ao orçamento|à proposta" (espelho-voltar-orcamento → ?restaurar=1); hides Solicitar orçamento + Emitir proposta; "Orçar"/"Usar na proposta" returns with l/lote/cli; mode kept on filter change; cleared (setParams) when leaving
  - Verified 390px: switches stay on through prazo 120/60/180, plan picks, parcelas, Ato 3→5 (desconto 3%→5%); Ato 2% off+disabled+hint; back to 4% enabled but off; new orçamento both off; Unique+client → Vista → filtered espelho → Orçar → Vista Q92 L01 + same client (1 screen in stack); Voltar restores draft (nome, À VISTA); proposta flow same; Editar prefill (ato 5, prazo 120, both ON, desconto 5%); Botânico "Entrada" + focus hint
  - Test data: TESTE client + 1 quote created for verification, then deleted from DB with their activity/audit/notification rows
- **Files modified**: mobile/src/{draft.ts (new),ui.tsx}, mobile/src/components/{Params,CalcResult}.tsx, mobile/app/orcamento/{novo,[id]}.tsx, mobile/app/proposta/nova.tsx, mobile/app/(tabs)/espelho.tsx
- **Web files referenced**: frontend/src/pages/{Orcamento,Orcamentos,Propostas,Espelho,Tabelas}.jsx, frontend/src/components/Kit.jsx, memory/product/requirements.md (§Rodada: ajustes Unique (quadro/botões)…)


## Iteration 17 — Editar o mesmo orçamento + Outro prazo na Unique
- **Commit**: e33d5cc98d6d9cb9738f4bc42ac243b1017838c7 (base HEAD; mobile changes in working tree; backend NOT touched)
- **Date**: 2026-11-08
- **Changes**:
  - orcamento/novo.tsx: with ?de=<id> title "Editar orçamento #N" (editNum from GET), footer Cancelar (orcamento-cancelar-edicao) + Salvar; save → PUT /api/orcamentos/{id} (same body as POST), toast "Orçamento #N atualizado", router.back() to the same detail (replace if no history)
  - orcamento/[id].tsx: reload on re-focus (useFocusEffect, skips first focus); card "Histórico de edições" (orc-historico: "Última edição: {updated_at} por {editado_por_nome}" + orc-historico-N "{data} · {descricao}"); Editar still hidden for solicitação quotes
  - Params.tsx (Unique): "Outro prazo do plano direto (até {prazo_max} meses)" (param-prazo-direto-unique) → sends prazo_direto and, when ≤ prazo_max, also sets prazo so the plan is auto-selected (same as web); > max → calc returns only the error (CalcResult shows only calc-erros, save disabled)
  - Verified 390px: test quote #40 → Editar (À VISTA ON, ato 5, prazo 120 prefilled) → Cancelar returns; Editar → 150 → plan 150x (0,60% a.m.) selected → Salvar → back on Orçamento #40, still 1 quote in DB, historico 1 entry; Unique 150 → 150x 0,60%; 200 → only "Prazo máximo do plano direto é de 180 meses."
  - Test client + quote deleted from DB (people, orcamentos, activities, audit, notifications)
- **Files modified**: mobile/app/orcamento/{novo,[id]}.tsx, mobile/src/components/Params.tsx
- **Web files referenced**: frontend/src/pages/{Orcamento,Orcamentos}.jsx, memory/product/requirements.md (§Rodada: editar o mesmo orçamento…)


## Iteration 18 — Unique: Plano Fácil só no 24+156, parcelas da entrada < 3%, prazo único
- **Commit**: a03c5442a6199f3d755d929b4a1ecbb49bfbdad6 (base HEAD; mobile changes in working tree; backend NOT touched)
- **Date**: 2026-11-08
- **Changes**:
  - Params.tsx: removed Unique "Outro prazo do plano direto" (param-prazo-direto-unique); "Prazo Máximo {prazo_max}" (param-prazo) is the prazo input. Other motors keep param-prazo-direto
  - novo.tsx (Unique): plano_id included in paramsKey and sent in /calc params (saldo/memória follow the picked plan); per-cenário `want` (plano_facil | String(prazo)) — when want changes (prazo typed / PF toggled) the matching plan is auto-selected, otherwise the user's pick is kept; edit prefill sets want so the saved plan stays. POST/PUT already send cenarios[].plano_id
  - CalcResult.tsx: composição item "N × valor (última X)" when `ultima`; old entrada parts blocks group parcelas by `serie` (grupoParcelas)
  - Plano Fácil plan only in the list when the switch is on (comes from the API)
  - Verified 390px: 199.990 Ato 2%: 3x/4x/6x → "3 parcelas: 2 × R$ 666,63 + 1 × R$ 666,64" / "4 parcelas: 3 × R$ 499,98 + 1 × R$ 499,96" / "6 parcelas: 5 × R$ 333,32 + 1 × R$ 333,30"; composição "3 × R$ 666,63 (última R$ 666,64)" etc.; 299.990 (C01 L17) Ato 3%: 180 × 2.511,65 PF off/on; PF on auto-selects PF (saldo 244.814,80), picking 180x → saldo 275.990,80; prazo 48 → 0,50%, 36 → 0,00%, 200 → only the error; no sideways scroll
  - No test data created (nothing saved)
- **Files modified**: mobile/app/orcamento/novo.tsx, mobile/src/components/{Params,CalcResult}.tsx
- **Web files referenced**: frontend/src/pages/Orcamento.jsx, frontend/src/components/CalcResult.jsx, memory/product/requirements.md (§Rodada: Unique – Plano Fácil só no 24+156…)


## Iteration 19 — Entrada da tabela, descontos nomeados, sem juros, validade, Imprimir, recálculo sem travar
- **Commit**: 58a69b8951fd293da341ea74fd11bb736c5a55a2 (base HEAD; mobile changes in working tree; backend NOT touched)
- **Date**: 2026-11-08
- **Changes**:
  - novo.tsx: calc engine rewritten (debounce 350 ms, single in-flight calc + one rerun with latest state via censRef/running/pending, previous results kept with opacity + CalcStatus "calculando…", request error → "Não foi possível recalcular: … Valores anteriores mantidos."); entrada prefilled once per cenário from res.entrada_pct_tabela (not for ?de= edit or solicitação; NEW().prefill); FIN reset no longer nulls res/plano_id; identical params / same plan → no-op; Validade DateInput (orc-validade, default today + validade_orcamento_dias, min today, max clamp) sent as `validade` in POST/PUT; "Imprimir" (orcamento-imprimir-btn) → POST /orcamentos/preview/pdf; footer [Cancelar]+Imprimir+Salvar
  - api.ts: postPdf(path, body, filename) (web: blob → new tab; native: expo/fetch → base64 → cache file → Sharing sheet)
  - CalcResult.tsx: CalcStatus component; quadro.descontos lines (quadro-desconto-N "Desconto Black Friday – R$ 35.000,00" / − valor) above itens/3 lines; removed capitalização rate and "Taxa das anuais"
  - Params.tsx: intermediárias label without rate; FIN_KEYS exported; atalho chip same % → no-op
  - proposta/nova.tsx: validar debounced 300 ms with seq, keeps previous `val`, CalcStatus (prop-calculando / prop-erro-rede), same plan no-op
  - orcamento/[id].tsx: "Vencido" pill + orc-vencido-aviso "Para gerar proposta, recalcule com a tabela vigente (Editar → Salvar)."; buttons PDF / Imprimir / Compartilhar
  - RuleEditor: "Prazo de validade do orçamento (dias)"
  - Verified 390px: Botânico Q10 L45 prefill 8 → 9.197,08/4.023,72/5.173,36 + Black Friday line; no "a.m."/juros/taxa; same-% clicks 0 calcs; 4 rapid edits → 1 calc, values kept with calculando; aborted /calc → message + values kept, recovers; Imprimir → 200 application/pdf in new tab; Unique prefill 3, plan names "36x…180x", same plan click 0 calcs, saved #87 with validade 15/11/2026; Vencido badge (validade forced in DB); proposta lot change keeps values, aborted validar → message
  - Remaining "% a.m./a.a." text = IPCA/INCC projection (correction index; memória text from backend, same as web)
  - Test client + quote #87 deleted from DB
- **Files modified**: mobile/app/orcamento/{novo,[id]}.tsx, mobile/app/proposta/nova.tsx, mobile/src/api.ts, mobile/src/components/{CalcResult,Params,RuleEditor}.tsx
- **Web files referenced**: frontend/src/pages/{Orcamento,Orcamentos,Propostas}.jsx, frontend/src/components/{CalcResult,RuleEditor}.jsx, memory/product/requirements.md (latest round items 1–6)


## Iteration 20 — Itens 7–10: checklist por produto, Clientes e Proprietários unificado, Meu CRM, Minha Equipe
- **Commit**: 58a69b8951fd293da341ea74fd11bb736c5a55a2 (base HEAD; mobile changes in working tree; backend NOT touched)
- **Date**: 2026-11-09
- **Changes**:
  - NEW src/components/DocsExigidos.tsx + loteamento/[id].tsx tab "Documentos exigidos" (leaf + config.gerenciar): GET/PUT /api/loteamentos/{lid}/documentos-exigidos (Necessário/Obrigatório/Cônjuge toggles, estado civil chips, add item)
  - pessoas.tsx: unified "Clientes e Proprietários" (filters Todos/Clientes/Proprietários/Ambos → /people?tipo=…|ambos, PapelTag colored tags, search name/CPF/phone); mais.tsx single menu entry + "Meu CRM"
  - pessoa/[id].tsx: tabs Cliente/Proprietário with "Ativo como …" switch; Cliente = produtos de interesse chips (/produtos) + vínculos (orçamentos/propostas/compras via /people/{id}/vinculos); Proprietário = banco/Pix + imóveis vinculados; checklist with produtos param + status pill Anexado/Dispensado/Pendente (obrigatório red), tipos_documento for "Anexar sem IA"; CPF existing (people-por-doc on 11/14 digits or save 409 cpf_existente) → sheet "Abrir cadastro existente" / "Abrir e ativar como …" (POST /people/{id}/papel)
  - imovel/[id].tsx owner picker → /people?tipo=proprietario (client pickers already tipo=cliente)
  - NEW app/meu-crm.tsx + src/components/crm/{Detalhe,Extras}.tsx: kanban with configured columns as horizontal snap columns + column chips; card follow-up dot (verde/amarelo/vermelho); detail sheet: situação Select (POST /crm/leads/{id}/etapa), registrar contato, ajustar follow-up, agendar visita (+ link to Agenda for remarcar/cancelar), anotação/perfil/tipo de imóvel, encerrar with mandatory motivo (+ texto for "Outro"), histórico; Encerrados (filters, painel por corretor, reativar corretor/roleta with produto/perfil 409 confirm); admin "Configurar" (colunas, prazos, motivos, antecedências) → PUT /crm/config
  - equipe.tsx: "Cadastro incompleto" / "Focado sem produtos — não recebe leads" / "sem acesso" badges; "Completar cadastro"; AcessoPerfil block (perfil de atendimento chips → PUT /equipe/{id}/perfil-atendimento; "Gerar acesso" only with e-mail + WhatsApp → POST /equipe/{id}/gerar-acesso, shows credentials)
  - leads.tsx: "Tipo de imóvel de interesse" in new-lead form; proposta/nova.tsx shows val.avisos_docs (necessário docs); obrigatório docs come in erros (blocked)
  - Verified 390px: Equipe 11 incompletos / 5 focados sem produtos / 11 sem acesso, gerar acesso disabled without e-mail; Botânico docs tab; CPF dedup → ativar Proprietário; checklist Botânico statuses; filters 1/1/1/1 (person with both roles), phone search; CRM: etapa change auto follow-up + green dot, contato, visita (→ Visita agendada), encerrar Outro, Encerrados painel, reativar roleta error "Nenhuma roleta ativa…" shown, Configurar opened (not saved)
  - Test client + lead (+ agenda, activities, audit, notifications) deleted; users 12 intact; no config saved
- **Files modified**: mobile/app/{pessoas,meu-crm,equipe,leads}.tsx, mobile/app/pessoa/[id].tsx, mobile/app/loteamento/[id].tsx, mobile/app/imovel/[id].tsx, mobile/app/proposta/nova.tsx, mobile/app/(tabs)/mais.tsx, mobile/src/format.ts, mobile/src/components/DocsExigidos.tsx, mobile/src/components/crm/{Detalhe,Extras}.tsx
- **Web files referenced**: frontend/src/pages/{MeuCRM,Pessoas,PessoaForm,Equipe,Leads,LoteamentoDetail,Imoveis,Propostas}.jsx, frontend/src/components/{DocsExigidos,Layout}.jsx, backend routes_meucrm.py / routes_people.py / routes_equipe



## Iteration 21 — Logotipo da LUH (Configurações → Imobiliária)
- **Commit**: 5b4ce6739b162d182a8ae1835614f90c014f6b14 (base HEAD; mobile changes in working tree; backend NOT touched)
- **Date**: 2026-11-09
- **Changes**:
  - NEW src/components/LogoEmpresa.tsx: dashed card "Logotipo da LUH" (company-logo-card) with the web copy, preview (company-logo-preview, expo-image via fileUrl) or "Nenhum logotipo enviado" (company-logo-vazio), "Enviar logotipo"/"Trocar logotipo" (company-logo-enviar), "Remover" (company-logo-remover)
  - Picker: native Alert Galeria/Arquivo (ImagePicker quality 1 / DocumentPicker type png/jpeg/webp); web → DocumentPicker
  - Client validation: mime (picker or extension) in png/jpeg/webp and size ≤ 3 MB (picker size, else measured via blob) → inline company-logo-erro + toast "Formato não aceito. Envie PNG, JPG ou WEBP de até 3 MB."
  - POST /api/settings/company/logo (multipart `file`, via upload()) → toast "Logotipo enviado — já sai nos orçamentos e propostas impressos"; DELETE /api/settings/company/logo → "Logotipo removido"; reload /settings/company
  - configuracoes.tsx Empresa: section shown only for user.role === "ADMIN"; old minimal logo button removed
  - Verified 390px (web preview): GIF and 3.2 MB file → error; 791 B PNG → preview + "Trocar logotipo"; Remover → empty state
  - Cleanup: logo_id null; test file records soft-deleted (is_deleted); logotipo audit entries removed; 6 price tables untouched
- **Files modified**: mobile/app/configuracoes.tsx, mobile/src/components/LogoEmpresa.tsx
- **Web files referenced**: frontend/src/pages/Configuracoes.jsx, backend/routes_misc.py



## Iteration 22 — Resumo do dia no Meu CRM
- **Commit**: 67f2834e90a8de5e310136a6d4355bf185728da1 (base HEAD; mobile changes in working tree; backend NOT touched)
- **Date**: 2026-11-09
- **Changes**:
  - NEW src/components/crm/ResumoDia.tsx: card at top of the kanban (crm-resumo-dia) → GET /api/crm/resumo-dia (?corretor_id when filtered). Header "Resumo do dia" + "<weekday>, dd/mm · N item(ns) | tudo em dia" (crm-resumo-total) from backend `data` (Brasília date); 3 sections Atrasados (red, "nome · N dia(s) · corretor"), Follow-ups de hoje (amber, "HH:MM · nome · produto"), Visitas de hoje (green, "HH:MM · lead · local/produto"); times converted to Brasília (UTC−3) without relying on device tz; corretor name only when "Toda a equipe"
  - Tap item → opens DetalheCRM for that lead (visits use lead_id); not on board → toast "Lead fora do quadro atual"
  - Ocultar/Mostrar (crm-resumo-toggle) stored in AsyncStorage key `crm-resumo-<Brasília date>` (only that day)
  - meu-crm.tsx: `ver` counter bumped on every /crm load → resumo refetches after situação change, contato, follow-up, visita, encerrar (all call reload) and pull-to-refresh
  - Fix: /leads-corretores + /crm/config effect now waits for user (on direct load the corretor filter list was empty)
  - Scope: CORRETOR/SDR restricted server-side to own leads; GERENTE/ADMIN see team + Corretor filter
  - Verified 390px as admin with seeded leads: 3 items, 2 dia(s) atraso, 16:30/15:00 Brasília; hide persisted after reload; tap opens sheet; etapa → Em contato removed atrasado (3→2); registrar contato removed hoje (2→1); filter IRENE → only visita
  - Cleanup: 3 test leads, 1 agenda visit, 3 notifications, 3 activities deleted; users 12 intact
- **Files modified**: mobile/app/meu-crm.tsx, mobile/src/components/crm/ResumoDia.tsx
- **Web files referenced**: frontend/src/pages/MeuCRM.jsx (ResumoDia), backend/routes_meucrm.py (/crm/resumo-dia)



## Iteration 23 — Meta do Dia + Painel do Gestor (Meu CRM)
- **Commit**: 9f2a6a20c0aead868dc3d1e9b60f61a5a62c0140 (base HEAD; mobile changes in working tree; backend NOT touched)
- **Date**: 2026-11-09
- **Changes**:
  - NEW src/components/crm/Meta.tsx:
    - MetaDia (crm-meta-dia): GET /api/crm/meta-dia (?corretor_id) → "X de Y follow-ups" (crm-meta-valor), progress bar (verde ≥100, amarelo ≥50, vermelho), "N% · faltam H de hoje e A atrasado(s)" (crm-meta-detalhe). Shown above Resumo do dia for corretor (not team view) or when gestor picks a corretor in the filter (web rule `!equipe || corr`)
    - PainelGestor (crm-painel-gestor): GET /api/crm/painel-gestor → team total card (painel-totais) + vertical list of corretor cards (painel-corretor-<id>) in backend order (most atrasados first): name, "N atrasado(s)" badge, "Meta do dia: X de Y (P%) · hoje pendentes H", bar, atrasado items "nome · N dia(s)" + product (painel-atrasado-<id>, 48px) → open DetalheCRM
  - meu-crm.tsx: aba "gestor" + button "Painel do gestor" (crm-aba-gestor, ADMIN/GERENTE/SUPERVISOR with leads.gerenciar); both components refetch on `ver` (every /crm load: after any sheet action and pull-to-refresh)
  - Verified 390px admin with seeded leads: no meta on "Toda a equipe"; IRENE → 0 de 3 → contato on hoje → 1 de 3 (33%); painel totais 1 de 4, IRENE (2) before JACY (1) before zeros, 11 cards; tap atrasado opens sheet; contato from painel → IRENE 1 atrasado, 2 de 3, totais 2 de 4
  - Cleanup: 4 test leads, 2 crm_followups, 3 notifications, 3 activities deleted; users 12
- **Files modified**: mobile/app/meu-crm.tsx, mobile/src/components/crm/Meta.tsx
- **Web files referenced**: frontend/src/pages/MeuCRM.jsx (MetaDia, PainelGestor), backend/routes_meucrm.py (/crm/meta-dia, /crm/painel-gestor)



## Iteration 24 — Resumo do dia às 8h (push) + Configurar + toque no aviso abre Meu CRM
- **Commit**: 9f2a6a20c0aead868dc3d1e9b60f61a5a62c0140 (base HEAD; mobile changes in working tree; backend NOT touched)
- **Date**: 2026-11-09
- **Changes**:
  - NEW src/components/crm/Resumo8h.tsx (inside Resumo do dia card when "Toda a equipe"/own view, like web `!corr`): GET /api/crm/resumo-8h → Toggle "Receber este resumo todo dia às {hora} no celular" (PUT /api/crm/resumo-8h {receber}); "{n} dispositivo(s) com avisos ativos" (web + app) or amber hint to enable avisos; "Envio automático desligado pelo ADMINISTRADOR" when ativo_geral false; "Enviar teste agora" (POST /api/crm/resumo-8h/teste → toast with device count or "salvo nos avisos do sistema…"); native-only "Ativar avisos neste celular" (registerPush; shows the existing clear error when EAS project ID is missing). Refetches on `ver`
  - Extras.tsx ConfigCRM: Toggle "Enviar resumo do dia automaticamente" (resumo_ativo) + TimeInput "Horário do resumo do dia (push)" (resumo_hora, default 08:00) → PUT /api/crm/config
  - _layout.tsx: notification tap handling now also covers cold start (getLastNotificationResponseAsync), dedups by request identifier, and defers navigation until logged in and past hold screens (pending ref); backend data.link "/meu-crm" → mapLink → /meu-crm
  - No EAS project ID added (pushProjectId still reads app config / EXPO_PUBLIC_EAS_PROJECT_ID only)
  - Verified 390px admin: toggle on→off persisted (resumo_8h false), teste → notification created + toast, 0 devices hint; Configurar off + 07:30 → card "às 07:30" + "desligado pelo ADMINISTRADOR"
  - Restored: settings crm_cfg doc deleted (did not exist before → defaults true/08:00), admin resumo_8h true; test notification + activity + config.crm audit deleted (notifications back to 62); users 12
- **Files modified**: mobile/app/_layout.tsx, mobile/src/components/crm/{Resumo8h,ResumoDia,Extras}.tsx
- **Web files referenced**: frontend/src/pages/MeuCRM.jsx (Resumo8h, ConfigCRM), backend/routes_meucrm.py (/crm/resumo-8h*, resumo8h_tick, enviar_resumo), backend/core.py (send_expo_push data.link)



## Iteration 25 — Ranking Semanal + Resumo do Gestor + push abre Painel do Gestor
- **Commit**: ac85aca75970e46fa80786791e297ed7b497bdcf (base HEAD; mobile changes in working tree; backend NOT touched)
- **Date**: 2026-11-09
- **Changes**:
  - Meta.tsx: Ranking (crm-ranking-semanal) at top of PainelGestor → GET /api/crm/ranking-semanal?semana=N (0–12); "Follow-ups concluídos · dd/mm a dd/mm (esta semana)" (ranking-periodo), "Semana anterior" (disabled at 12) / "Próxima" (disabled at 0), rows posição º + nome + bar (relative to max) + count (ranking-<id>, ranking-qtd-<id>); refetches on `ver`
  - Resumo8h.tsx: when `s.gestor` → block crm-resumo-gestor: Toggle "Receber às {hora} o resumo da equipe (atrasados e visitas)" (PUT /api/crm/resumo-gestor {receber}) + "Testar resumo da equipe" (POST /api/crm/resumo-gestor/teste → toast "Resumo da equipe enviado aos seus avisos")
  - meu-crm.tsx: reads `aba` search param (useLocalSearchParams) for initial tab and on change (render-time state adjust, no effect); `gestor` tab only rendered if user is gestor. Push data.link "/meu-crm?aba=gestor" → mapLink keeps query → opens Painel do Gestor; cold start + deferred-until-login already handled in _layout (iteration 24); sino list uses the same mapLink
  - Verified 390px admin with 6 seeded crm_followups: /meu-crm?aba=gestor opens painel directly; this week 1º IRENE 3, 2º JACY 1, 3º others 0 (ties share position); previous week EVANDRO 2; 13 clicks stop at 10/08–16/08 (12 weeks) with button disabled; gestor toggle off saved; teste → "Resumo da equipe" notification; tapping it in Notificações → /meu-crm?aba=gestor with painel
  - Cleanup: 6 crm_followups, 1 notification, 1 activity deleted; admin `resumo_gestor` unset (was absent); crm_cfg absent; users 12, notifications 62
- **Files modified**: mobile/app/meu-crm.tsx, mobile/src/components/crm/{Meta,Resumo8h}.tsx
- **Web files referenced**: frontend/src/pages/MeuCRM.jsx (Ranking, Resumo8h gestor block, aba param), backend/routes_meucrm.py (/crm/ranking-semanal, /crm/resumo-gestor*, enviar_resumo_gestor link)



## Iteration 26 — Limpar filtros + Percentual mínimo de entrada + regra Ato x mínimo (Unique)
- **Commit**: b35a253079f462916351e9529dfe150452b43990 (base HEAD; mobile changes in working tree; backend NOT touched)
- **Date**: 2026-11-09
- **Changes**:
  - NEW src/components/LimparFiltros.tsx (ghost pill, FilterX icon, aria-disabled when no filter active, 44px)
  - Limpar filtros added: Leads Consulta (leads-limpar-filtros + sheet button renamed "Limpar filtros", disabled when none), Meus leads (meus-leads-limpar-filtros), Agenda (agenda-limpar-filtros), Usuários (users-limpar-filtros), Clientes e Proprietários (pessoas-limpar-filtros; also clears ?tipo route param via router.setParams), Espelho (espelho-limpar-filtros, now also resets status chip; sheet "Limpar filtros"), Meu CRM corretor (crm-limpar-filtros), Encerrados (enc-limpar-filtros + NEW De/Até filters like web), Solicitações (NEW filters Corretor [SDR]/Loteamento/De/Até like web + sol-limpar-filtros; options accumulated), Imóveis (imoveis-limpar-filtros), Reservas (reservas-limpar-filtros → back to default "Ativas"), Atividades feed (feed-limpar-filtros), Escala Geral (geral-limpar-filtros), Escala Solicitações (escala-sol-limpar-filtros)
  - loteamento/[id].tsx Dados: PctMin "Percentual mínimo de entrada (%)" (lot-pct-min-input, 2 decimals on blur, comma ok) + "Salvar %" → PUT /api/loteamentos/{id}/percentual-minimo-entrada; editable only role ADMIN/GERENTE (others read-only + note); Unique: hint "Referência do Ato Urba no orçamento", empty blocked client-side with backend message
  - Params.tsx (Unique): mirrors web — effect on atoPct: below min → À VISTA off (switch disabled); reaching ≥ min (or new orçamento already ≥ min, not ?de/?restaurar) → À VISTA on automatically; broker can switch off. Error/alert texts come from backend calc (erros block saving; alert "Ato abaixo de 3,00% – diferença de R$ X parcelada em N vezes de R$ Y" in calc-alertas). Proposta from orçamento already shows backend alertas via CalcResult
  - Verified 390px admin: all 15 Limpar buttons disabled→enabled→reset+disabled; Unique Ato 3% → À VISTA on; 2% → off+disabled, erro pedindo parcelas (R$ 1.999,90), 3x → alerta R$ 666,63; 4% → auto on; manual off persists at 5%; 2%→3% auto on. PctMin Unique 3,00 + empty blocked; Botânico 2,50 save → reload → cleared back
  - Cleanup: Botânico percentual back to null; 2 audit rows removed; Unique 3% intact; no orçamentos/propostas/pessoas created; users 12
- **Files modified**: mobile/app/{leads,agenda,usuarios,pessoas,imoveis,reservas,atividades,solicitacoes,meu-crm}.tsx, mobile/app/(tabs)/espelho.tsx, mobile/app/loteamento/[id].tsx, mobile/src/components/{LimparFiltros,Params}.tsx, mobile/src/components/crm/Extras.tsx, mobile/src/components/escala/{Geral,Solicitacoes}.tsx
- **Web files referenced**: frontend/src/components/LimparFiltros.jsx, pages/{Leads,Agenda,Espelho,MeuCRM,Pessoas,Solicitacoes,Usuarios,LoteamentoDetail,Orcamento}.jsx; backend calc.py (calc_unique alert), routes_loteamentos.py (percentual-minimo-entrada), core.py



## Iteration 27 — Unique: parcelas iguais da diferença até 3% (texto único do servidor)
- **Commit**: 590f71d84d25e038f84e2391446f12c086735ae3 (base HEAD; mobile change in working tree; backend NOT touched)
- **Date**: 2026-11-10
- **Changes**:
  - CalcResult.tsx: removed client-side `grupoParcelas` (built "N × R$ x (última R$ y) a partir de …"); legacy partes list (only when no quadro) now lists each parcela like web ("1ª R$ x em dd/mm/aaaa (Boleto) · …")
  - Audit: quadro itens `detalhe`, quadro `forma` (joined with " + " exactly like web formaParcelada), composição `qtd × valor` (+ server `ultima` only if sent), memória, alertas all come verbatim from server; orçamento detail, novo orçamento and proposta all use CalcResult → no other client grouping
  - Verified 390px admin, Unique lote R$ 199.990,00 (Q01 L14), Ato 2%: 2x "2 × R$ 999,95" saldo 183.990,80; 3x "3 × R$ 666,63" saldo 183.990,81; 4x "4 × R$ 499,98" saldo 183.990,78; 6x "6 × R$ 333,32" saldo 183.990,78 — quadro item, forma total/loteadora, composição, memória 7/9, alerta; no "(última" / "+ 1 ×" anywhere. Saved orçamento detail (cen 3x/4x) and Emitir proposta from orçamento (cen 1/2) identical
  - Cleanup: test cliente + orçamento #128 deleted, counter orcamentos back to 127, audit/notification/activity removed; counts back to baseline (audit 1183, act 413, notif 99, users 12); lot still disponível; Unique 3%
- **Files modified**: mobile/src/components/CalcResult.tsx
- **Web files referenced**: frontend/src/components/CalcResult.jsx; backend/calc.py (calc_unique dif_parc/dif_tot, _grp/_qv/_forma)



## Iteration 28 — Verify/fix "Nota dos 0,5% (Unique) e Reserva com/sem cliente" (mobile code written by web builder)
- **Commit**: f71b4574924fb08e69b0c9a704624a307e7ad5a9 (base HEAD; mobile changes in working tree; backend NOT touched)
- **Date**: 2026-11-13
- **Reviewed (web builder changes)**: CalcResult `it.nota`; Lots.tsx ResBadge texts, ReservarSheet Sem/Com cliente + renovação (409 "RENOVACAO:" → justificativa box, "Enviar ao gerente"), VincularClienteSheet, podeVincular; espelho detail "Vincular cliente"; reservas.tsx vincular/renovação/justificativa; dashboard ResRow; RuleEditor MinutosInput; format.tempoRestante
- **Fixes**:
  - Live countdown: NEW `useTick(ms=30000)` in src/hooks.ts; used in ResBadge (espelho card + detail + reservas), reservas ResCard ("Vence … (em X)") and dashboard ResRow
  - RuleEditor MinutosInput: switching unit now only changes the display (30 min ↔ 0,5 h) like web (before it re-interpreted the number, e.g. 30 min → 30 h); `conv` declared before use; syncs when value changes
  - ReservarSheet label "Com cliente cadastrado" (web text)
- **Verified 390px admin**: Unique Ato 2% 4x → "Parcelas da diferença até 3%" "4 × R$ 499,98" R$ 1.999,92 + italic note (quadro-item-1-nota), saldo R$ 183.990,78, no note at 3%. Espelho Unique: 01/17 Sem cliente → "Reservado sem cliente – vence em 30 min" → 65 s later "29 min"; 01/18 Com cliente → "Reservado – TESTE RESERVA CLIENTE – vence em 2h" → "1h59"; Vincular cliente on lot → "vence em 2h". Renovação: cancel + reserve same lot → justification box, button disabled until text → "renovação: aguardando gerente · sem cliente"; Reservas Aprovar (01/18 → ativa 30 min) / Recusar (01/17 → Encerradas "RENOVAÇÃO · RECUSADA"); Vincular cliente in Reservas → "vence em 2h", history lines. Regras: 30 min / 2 horas / 10 / 30 min shown; 45 min + 3 h saved → new reserva 45 min while running one kept 16:00; 0 and -5 rejected with backend message
- **Cleanup**: 5 reservas deleted; lots 01/14, 01/17, 01/18 back to Disponível (reserva fields null, historico []); Unique regras back to 30/120 + 2 regras_historico rows removed; test cliente deleted; 13 audit / 8 activities / 8 notifications removed → baselines (reservas 0, people 0, audit 1222, act 500, notif 133, rh 232, users 12)
- **Files modified**: mobile/src/hooks.ts, mobile/src/components/{Lots,RuleEditor}.tsx, mobile/app/reservas.tsx, mobile/app/(tabs)/index.tsx
- **Web files referenced**: frontend/src/pages/{Espelho,Reservas,Dashboard}.jsx, components/{RuleEditor,CalcResult}.jsx, lib/api.js (tempoRestante, useTick); backend routes_comercial.py, routes_loteamentos.py, seed.py, calc.py



## Iteration 29 — Painel de Reservas + Plano Fácil parametrizado (Unique)
- **Commit**: 1da9b05f051dd4702af14e1a5a60382a26096be2 (base HEAD; mobile changes in working tree incl. web-builder pre-edits; backend NOT touched)
- **Date**: 2026-11-13
- **Web-builder pre-edits reviewed**: reservas.tsx PainelGestor + testID `reserva-card-{q}-{l}`; RuleEditor label "Taxa do Plano Fácil (%) — só no plano 24 + 156 (demais prazos: taxa da faixa)"; orcamento/novo.tsx `want = String(prazo)` (no separate "plano_facil" plan id)
- **Changes (this round)**:
  - reservas.tsx PainelGestor: rows are Pressable (44px) → `/espelho?l={loteamento_id}&lote={lote_id}&t=` opens lot detail; red (#FEE2E2/#991B1B) when remaining ≤ aviso_min (fallback 30/10); `urg`/`lotHref` module-level; live via useTick; count muted; testIDs painel-reservas-gestor, painel-corretor-{nome}, painel-reserva-{q}-{l}, painel-tempo-{q}-{l}
  - (tabs)/espelho.tsx: new `?lote=` param → opens the lot sheet once lots load (ref + effect)
  - Plano Fácil text already comes from server `planos[].series` ("{qtd} × {valor} + {prazo} × {parcela}") and Params hint from `regras.pf_qtd/pf_valor` → no hardcoded values in mobile
- **Verified 390px admin**: lote 01/14 Ato 3% sem À VISTA, PF on: 36 → 24 × R$ 1.299,00 + 36 × R$ 4.244,86; 48 → + 48 × R$ 4.045,22; 60 → + 60 × R$ 3.509,75; 120 → + 120 × R$ 2.066,47; 156 → + 156 × R$ 1.824,41; 180 → + 180 × R$ 1.605,39; PF stays on after recalcs; off → 36 × R$ 5.110,86 … 180 × R$ 1.674,40 (no 156). Regras: pf_qtd 24, pf_valor 1299, taxa 0,65, pf_parcelas_financiamento 156; pf_valor 1399 → orçamento shows 24 × R$ 1.399,00 (36 → R$ 4.178,19); restored 1299; history cards shown. Painel: IRENE (5 min, red) first, Administrador LUH 01/14 30 min, 01/17 2h; ticks 5→4 / 30→29 after 62 s; tap → espelho with Lote 17 sheet. Saved orçamento (01/17, PF, 156) detail and Emitir proposta: 24 × R$ 1.299,00 + 156 × R$ 2.922,78 (= tabela impressa)
  - Cleanup: 3 reservas, test cliente, orçamento #158 (counter → 157), pf_valor history (2), audit 7 / activities 5 / notifications 6 since 14:45 deleted; lots 01/14, 01/17, 01/18 Disponível; PF 24 / 1299 / 0,65; users 12
- **Files modified**: mobile/app/reservas.tsx, mobile/app/(tabs)/espelho.tsx (+ web-builder edits in orcamento/novo.tsx, RuleEditor.tsx)
- **Web files referenced**: frontend/src/pages/{Reservas,Orcamento}.jsx, components/{RuleEditor,CalcResult}.jsx; backend calc.py, routes_loteamentos.py, routes_comercial.py (_aviso_min)



## Iteration 30 — Prazo na aprovação da renovação, Aviso ao gerente, Filtros nas listas (verification of web-builder mobile edits)
- **Commit**: f2a253ce5cbaca94b1dd99e8b8d7796c62ab5585 (base HEAD; mobile changes in working tree; backend NOT touched)
- **Date**: 2026-11-13
- **Reviewed (web builder)**: NEW src/components/FiltrosLista.tsx (Situação Select + De/Até DateInput dd/mm/aaaa with min/max + "Até anterior a De" warning + LimparFiltros; `filtrar` by local day of created_at); (tabs)/orcamentos.tsx (Válido/Aguardando aprovação de desconto/Desconto recusado/Vencido via `vencido`), (tabs)/propostas.tsx (Emitida/Assinada/Aprovada pela loteadora/Cancelada), empty states "Nenhum orçamento com estes filtros." / "Nenhuma proposta com estes filtros."; reservas.tsx period filter (semSituacao, Limpar → "Ativas" + clears dates), approve renovação with prazo_min (prefilled with full prazo; sent only when changed)
- **Fixes**: FiltrosLista lint (escaped quotes); reservas approve dialog hint "Escolha um prazo menor, se quiser. Em branco = prazo cheio." (web text, testID reserva-prazo-aprovacao); ResCard "Criada em dd/mm/aa hh:mm" (web parity, reserva-criada-{q}-{l})
- **Verified 390px admin** (seeded 3 orçamentos #160–162, 4 propostas 9001–9004, renovação 01/14): orçamento situações each isolate the right one, "Aguardando…" → empty-state text; De 05/11 → #160,#161; De 05/11–Até 10/11 → #161; Até 01/11 < De → DateInput warning "Data não pode ser anterior a 05/11/2026."; Limpar resets + disabled; propostas 4 situações + período; Reservas approve: prefill 30, 0 and 31 rejected ("O prazo deve ser maior que zero e no máximo 30 min"), 15 → "vence em 15 min", history "aprovada … prazo 15 min", Painel 15 min; Reservas De 14/11 → "Nenhuma reserva.", Limpar → Ativas + dates cleared + disabled. "Reserva vencendo" notice (real, cron, "… de Administrador LUH vence em até 10 min") tapped in Notificações → /reservas showing the reserva (red in Painel); push uses same mapLink (link "/reservas") incl. cold start
- **Cleanup**: 3 reservas, 3 orçamentos (counter → 159), 4 propostas, test cliente, 10 audit / 6 activities / 6 notifications deleted; lots Disponível; baselines restored (3 `usuario.acesso_gerado` audit rows from another agent left untouched); users 12
- **Files modified**: mobile/src/components/FiltrosLista.tsx, mobile/app/reservas.tsx (+ web-builder edits in (tabs)/orcamentos.tsx, (tabs)/propostas.tsx)
- **Web files referenced**: frontend/src/components/FiltrosLista.jsx, pages/{Orcamentos,Propostas,Reservas}.jsx; backend routes_comercial.py (decidir prazo_min, reserva.vencendo notify)



## Iteration 31 — Verify "Correção: taxa do Plano Fácil igual ao simulador da Urba (Unique)"
- **Commit**: 2a9bfcba35e1bea7cc73147a065edb209d6f9704 (base HEAD; web-builder mobile edit in working tree; backend NOT touched)
- **Date**: 2026-11-13
- **Reviewed (web builder)**: RuleEditor.tsx label "Taxa do Plano Fácil (% a.m.)" + new key `pf_taxa_modo` "Taxa do Plano Fácil aplicada em" rendered as Select (rule-pf_taxa_modo): "Todos os prazos (igual ao simulador da Urba)" / "Só no 24 + 156; demais à taxa da faixa". Plan lines come from server `series` (no PF values hardcoded in mobile). No mobile code change needed this round
- **Verified 390px admin**: lote 01/14, Ato R$ 21.039,00 (Seg R$), À VISTA on, Desconto Urba R$ 19.999,00 (10%), PF on, saldo R$ 118.776,45 → 36 × 4.335,41; 48 × 3.374,50; 60 × 2.800,27; 120 × 1.668,90; 156 × 1.418,04; 180 × 1.310,08 (all after 24 × R$ 1.299,00). Ato 3% sem À VISTA, PF on → 156 × R$ 1.824,41. Regras: 0,65 + "Todos os prazos…" shown; saved "Só no 24 + 156" + 0,7 → reload shows both; restored "Todos os prazos" + 0,65
- **Cleanup**: 4 regras_historico + 2 audit rows from the test deleted; regras todos/0,65/24/1299; no orçamentos/reservas/pessoas created; baselines (rh 233, audit 1275, act 542, notif 157, users 12)
- **Note**: the testing_agent subagent is not available in this mobile agent's toolset; verification done with screenshot_tool
- **Files modified**: none this round (web-builder edit kept: mobile/src/components/RuleEditor.tsx)
- **Web files referenced**: frontend/src/components/RuleEditor.jsx; backend calc.py, seed.py



## Iteration 32 — Verify "Entrada pretendida pelo cliente – abater ou não a comissão (Unique)"
- **Commit**: 48811509c31da4e28eb440ac3007fc64ad1de65d (base HEAD; mobile changes in working tree; backend NOT touched)
- **Date**: 2026-11-13
- **Reviewed (web builder)**: Params.tsx Unique-only box (param-entrada-pretendida-box): Input "Entrada pretendida pelo cliente (R$)", Toggle "Abater a comissão da imobiliária deste valor" (param-abater-comissao, default off), hint (param-entrada-pretendida-hint); Ato Urba input locked while pretendida > 0. Quadro texts/erros come from server (calc.py)
- **Fix**: Seg gained `disabled`; Ato Urba %/R$ selector (param-entrada-tipo) now also locked while entrada pretendida is filled (web disables the select too)
- **Verified 390px admin** (lote 01/14 R$ 199.990,00, À VISTA on, pretendida 19999): OFF → "Entrada pretendida: R$ 19.999,00 (somente Urba)", Ato Urba R$ 19.999,00 (10%), Desconto Urba R$ 19.999,00 (10%), comissão R$ 8.999,55 "– cobrada à parte…", total R$ 28.998,55. ON → "(comissão abatida deste valor)", Ato Urba R$ 10.499,47 (5,25%), Desconto R$ 9.999,50 (5%), comissão R$ 9.499,53, total R$ 19.999,00. 4 rapid toggles: quadro never blank, ends correct; switch kept after À VISTA off/on recalc; 5000 ON → "Entrada pretendida menor ou igual à comissão…" error; cleared → Ato editable again. Saved orçamento (2 cenários on/off): detail + Editar (?de=) restore value and switch per cenário. Botânico: no pretendida field
- **Cleanup**: test cliente + orçamento #173 (counter → 172) + 2 audit + 1 activity + 1 notification deleted; baselines (audit 1301, act 557, notif 167, users 12)
- **Note**: testing_agent is not available to this agent; verification via screenshot_tool
- **Files modified**: mobile/src/components/Params.tsx
- **Web files referenced**: frontend/src/pages/Orcamento.jsx; backend/calc.py



## Iteration 33 — Verify "Correção: entrada pretendida pelo próprio campo Ato Urba (Unique)"
- **Commit**: e8d7c3502841432db265e00b0aaeb83b5c5a91ef (base HEAD; mobile changes in working tree; backend NOT touched)
- **Date**: 2026-11-13
- **Reviewed (web builder)**: Params.tsx — separate "Entrada pretendida pelo cliente (R$)" input removed; Ato Urba input no longer locked; Toggle "Abater a comissão da imobiliária deste valor" (param-abater-comissao) right below Ato Urba (Unique only); hint param-abater-comissao-hint when on. Server derives `entrada_pretendida` from Ato Urba (calc.py `ep = urba if abater or ≠ default`)
- **Fixes**: removed leftover `disabled={uni && Number(p.entrada_pretendida) > 0}` on the %/R$ Seg (old saved params could still lock it); hint now shows effective Ato with % ("(R$ 10.499,47 · 5,25%)")
- **Verified 390px admin** (lote 01/14, À VISTA): no pretendida field; Ato editable; Seg works; y order Ato 606 → switch 680 → Desconto box 726. Default 3% → no "Entrada pretendida" line. R$ 19.999 OFF → line "(somente Urba)", Ato 19.999,00 (10%), Desconto 19.999,00, comissão 8.999,55 à parte, total 28.998,55; ON → "(comissão abatida deste valor)", hint R$ 10.499,47 · 5,25%, Desconto 9.999,50 (5%), comissão 9.499,53, total 19.999,00; 4 rapid toggles no blank; switch kept when changing to 10% (same results); 10% OFF same as R$ OFF. Saved quote (cen R$ ON / 10% OFF): detail + Editar restore values and switch. Botânico: no switch, no line
- **Cleanup**: test cliente + orçamento #186 (counter → 185), 2 audit, 1 activity, 1 notification deleted; baselines (audit 1332, act 584, notif 183, users 12)
- **Note**: testing_agent not available to this agent; screenshot_tool used
- **Files modified**: mobile/src/components/Params.tsx
- **Web files referenced**: frontend/src/pages/Orcamento.jsx; backend/calc.py




## Iteration 34 — Verify "Título dos planos com Plano Fácil ligado (Unique)"
- **Commit**: 62b5f7193eaf2b29fb3a58068de79b8baa02c884 (base HEAD; mobile changes in working tree; backend NOT touched by mobile agent)
- **Date**: 2026-11-13
- **Reviewed (web builder)**: CalcResult.tsx — plan title `plano-{id}-titulo` (term only) + `plano-{id}-subtitulo` "+ Plano Fácil" from server `subtitulo`; memória "Plano escolhido — {nome} {subtitulo}"
- **Fix**: orcamento/novo.tsx cenário comparison line now appends subtitulo ("150x + Plano Fácil: 24×R$ 1.299,00 + 150×R$ 1.866,76"); testID `cenario-{i}-plano`
- **Verified 390px admin** (lote 01/14): OFF → 36x…180x + custom 150x, no rate/no line; ON → same titles + "+ Plano Fácil" (156x added), detail in body; OFF again → line gone. Saved orçamento #192 detail, Editar comparison, Emitir proposta (validar) all correct
- **Cleanup**: test cliente + orçamento #192 (counter → 191), 2 audit, 1 activity, 1 notification deleted; baselines (audit 1344, act 591, notif 189, users 12)
- **Note**: testing_agent not available to this agent; screenshot_tool used
- **Files modified**: mobile/app/orcamento/novo.tsx (plus web-builder edit kept: mobile/src/components/CalcResult.tsx)
- **Web files referenced**: frontend/src/components/CalcResult.jsx, frontend/src/pages/Orcamento.jsx; backend/calc.py, docs.py, routes_comercial.py



## Iteration 35 — Verify "Quando a chave Abater a comissão pode ser ligada (Unique)"
- **Commit**: 474d3344b3f7832c56986eb1421b7c6bfaf80ef6 (base HEAD; mobile changes in working tree; backend NOT touched by mobile agent)
- **Date**: 2026-11-13
- **Reviewed (web builder)**: Params.tsx — switch disabled unless server `entrada.abater_disponivel` (Ato Urba > max faixa % × lote = R$ 19.999,00); hint `param-abater-comissao-indisponivel`; auto-off effect when unavailable
- **Fix**: src/ui.tsx Toggle label greyed when disabled
- **Verified 390px admin** (lote 01/14, À VISTA): empty/3% & R$ 19.999 disabled (28.998,55 comissão à parte); R$ 25.000 enabled, ON → 15.500,47 + 9.499,53 = 25.000,00; ON → R$ 15.000 auto off/disabled, 15.000 + 9.499,53 = 24.499,53; 12,5% enabled; ON → cleared field auto off
- **Cleanup**: nothing saved; counts unchanged (audit 1357, act 598, notif 194, users 13 incl. gerente LUCIANA)
- **Note**: testing_agent not available to this agent; screenshot_tool used
- **Files modified**: mobile/src/ui.tsx (plus web-builder edit kept: mobile/src/components/Params.tsx)
- **Web files referenced**: frontend/src/pages/Orcamento.jsx; backend/calc.py



## Iteration 36 — Quadro de parcelas sem o valor total do financiamento (mobile only)
- **Commit**: 7507a80fb5144d6970d12e9e43423856d63a7668 (base HEAD; mobile change in working tree; web/backend NOT touched)
- **Date**: 2026-11-13
- **Change**: CalcResult.tsx plan card no longer shows "Total R$ …" (all loteamentos); title, "+ Plano Fácil", series, capitalização, projeção, composição kept
- **Verified 390px admin**: Unique 01/14 (PF on) + Botânico 01/02 — Novo, saved detail, Editar, Emitir proposta: 0 plan rows with "Total"; comparison unchanged
- **Cleanup**: test cliente + 2 orçamentos (counter → 196), 3 audit, 1 activity, 1 notification deleted; baselines (audit 1360, act 598, notif 194, users 13)
- **Files modified**: mobile/src/components/CalcResult.tsx
- **Web files referenced**: frontend/src/components/CalcResult.jsx (unchanged)



## Iteration 37 — ETAPA 1 itens 9/10/11: Mensagens para Equipe/Clientes + Extração de Clientes/Leads
- **Commit**: c48ab30d7376f2ab7a19e69b193bedfa6f07d07e (base HEAD; mobile changes in working tree; web/backend NOT touched)
- **Date**: 2026-11-14
- **Changes**: full message editor (tipo, título, texto+variáveis, fotos upload, link, destinatários todos/específicos/filtros from lists incl. equipe_de, agendamento aniversário/datas (dd/mm, todo ano)/dia do mês/dia da semana/única+agora, horário, vigência, ativa, canais), preview, teste, enviar agora, histórico, excluir, WhatsApp de hoje (open + mark enviado), aniversariantes with warning; extraction filters (lists + dd/mm dates), mask toggle (locked for non-admin), column select/reorder, saved models (load/save/delete), preview table, Excel/CSV/PDF via new `postDownload`; Extração de Clientes hidden for SDR
- **Verified 390px admin**: see iteration_37.md
- **Cleanup**: own test data deleted, 6 default models restored from backup; web-builder TEST_iter36 audit rows left to that session
- **Files modified**: mobile/app/mensagens.tsx, mobile/app/extracao.tsx, mobile/app/(tabs)/mais.tsx, mobile/src/api.ts, mobile/src/components/mensagens/{consts.ts,styles.ts,Editor.tsx,Destinatarios.tsx,Agendamento.tsx,Fotos.tsx,Listas.tsx}, mobile/src/components/extracao/{consts.ts,Filtros.tsx,Colunas.tsx,Modelos.tsx,Previa.tsx}
- **Web files referenced**: frontend/src/pages/Mensagens.jsx, frontend/src/pages/Extracao.jsx, frontend/src/components/Layout.jsx; backend/routes_mensagens.py, routes_extracao.py



## Iteration 38 — Ícones de foto/PDF/imagem sem descrição (mirror web)
- **Commit**: c48ab30d7376f2ab7a19e69b193bedfa6f07d07e (base HEAD; mobile changes in working tree; web/backend NOT touched)
- **Date**: 2026-11-14
- **Changes**: Btn `iconOnly` (label → accessibilityLabel, centered 48×48); icon-only on Orçamento PDF/Imprimir/Compartilhar, Solicitações PDF, Card Baixar imagem, Imóvel Enviar fotos (Camera), Escala geral PDF (on Limpar filtros row), Lead WhatsApp Arquivo/Prints/Foto, Mensagens photo tile (Camera); Extração export keeps text
- **Fix**: Solicitações PDF no longer depends on nonexistent `public_token`; opens `/orcamentos/{id}/pdf` like web
- **Verified 390px admin**: every icon opens/uploads (PDFs 200 application/pdf), widths even
- **Cleanup**: test cliente/solicitação/orçamento/imóvel/photo + logs deleted; counters restored
- **Files modified**: mobile/src/ui.tsx, mobile/app/orcamento/[id].tsx, mobile/app/solicitacoes.tsx, mobile/src/components/{CardEnvio.tsx,Imovel.tsx,LeadWhatsApp.tsx,escala/Geral.tsx,mensagens/Fotos.tsx}
- **Web files referenced**: frontend/src/pages/{Orcamentos.jsx,Solicitacoes.jsx,LoteamentoDetail.jsx,Imoveis.jsx,Mensagens.jsx}, frontend/src/components/escala/EscalaGeral.jsx



## Iteration 39 — ETAPA 2 (Pedido B) mobile parity
- **Commit**: c48ab30d7376f2ab7a19e69b193bedfa6f07d07e (base HEAD; mobile changes in working tree; web/backend NOT touched)
- **Date**: 2026-11-14
- **Changes**: editable parcelas da imobiliária (auto-recalc, highlight, Redistribuir, red difference, blocks save/send) in Novo orçamento / Emitir proposta / Ajuste; proposal approval flow (Enviar para aprovação, Aguardando aprovação, Em ajuste + motivo, Recusar/Devolver/Aprovar e emitir, Cancelar envio, reenviar); Minhas Vendas (groups, filters, WhatsApp/call, detail with boleto/QR/copia e cola/linha/WhatsApp/e-mail); Meus Boletos e Comissões; Boletos a Gerar (solicitar/aprovar e gerar/recusar/editar); Contas a Pagar (lançamentos+totais+export, lote do dia, histórico aprovar/desfazer, atrasadas); menu entries
- **Web-only**: Parâmetros financeiros, pagamento do lote (comprovantes / Pix Asaas), Integrações, Regras de comissão
- **Verified 390px**: admin + temporary test corretor, Asaas sandbox boletos (see iteration_39.md)
- **Cleanup**: Asaas sandbox charges + customer deleted; all test DB data removed; counters restored
- **Files**: mobile/src/components/{ParcelasImob.tsx,PropostaDecisao.tsx,financeiro/{consts.ts,ParcelaImob.tsx,Contas.tsx}}, mobile/app/{minhas-vendas.tsx,meu-extrato.tsx,boletos.tsx,contas-a-pagar.tsx}, mobile/app/proposta/{nova.tsx,[id].tsx}, mobile/app/orcamento/novo.tsx, mobile/app/(tabs)/{propostas.tsx,mais.tsx}
- **Web files referenced**: frontend/src/components/{ParcelasImob.jsx,PixCard.jsx}, frontend/src/pages/{Propostas.jsx,Orcamento.jsx,MinhasVendas.jsx,MeuExtrato.jsx,BoletosAGerar.jsx,ContasPagar.jsx}, frontend/src/components/Layout.jsx; backend/routes_financeiro.py, routes_propostas.py, calc.py



## Iteration 40 — Parcelas editáveis da loteadora/construtora + "Aplicar desconto de tabela"
- **Commit**: 42b44fa68017aa81314d4693fcaf6c85be0ef541 (base HEAD; mobile changes in working tree; web/backend NOT touched)
- **Date**: 2026-11-14
- **Changes**: ParcelasImob generalized (tipo imob/lot, acharParte = backend parte_loteadora, per-tipo testIDs, erros_parcelas lines), DescTabela switch; CalcResult keeps plans visible for parcel-only errors and strikes "não aplicado" discounts; Novo orçamento / Emitir proposta / Ajuste wired (parcelas_lot, aplicar_desconto_tabela, blocks, resets)
- **Verified 390px admin**: Botânico 852,56 ↔ 1.112,12; GRUPOCAP 500 → 4 × 880,93; Unique Urba parcels edit keeps saldo; state saved (#207) and carried to proposta; Vale do Sol no switch
- **Cleanup**: test cliente + orçamento #207 + logs deleted; counter 206
- **Files modified**: mobile/src/components/{ParcelasImob.tsx,CalcResult.tsx,PropostaDecisao.tsx}, mobile/app/orcamento/novo.tsx, mobile/app/proposta/{nova.tsx,[id].tsx}
- **Web files referenced**: frontend/src/components/{ParcelasImob.jsx,CalcResult.jsx}, frontend/src/pages/{Orcamento.jsx,Propostas.jsx}; backend/calc.py



## Iteration 41 — Versões do App, Sobre, Boas-vindas, Identidade visual, Primeiro acesso obrigatório
- **Commit**: 613fdec1d1c586551b4bc765727bc671f7aaacf2 (base HEAD; mobile changes in working tree; web/backend NOT touched)
- **Date**: 2026-11-14
- **Changes**: version check + notice/block (src/versao.tsx, Gate); Sobre screen + menu tile/footer + Meu perfil link; dashboard welcome band (Screen `banner`); configured logos (src/marca.tsx) in AuthShell/band/Sobre/notice; Gate by cadastro_status; first-access extras (e-mail, perfil de atendimento, Pix, foto, termos) + devolvido reason + faltando; Em análise manager contact; Aprovações de usuários screen
- **Web-only**: Versões do App management, Identidade visual upload/histórico, Configurações › Sobre
- **Verified 390px**: admin + temporary test user (see iteration_41.md)
- **Cleanup**: test version, temp logos (restored), test user/sessions/tokens + logs, admin app_versao fields
- **Files**: mobile/src/{versao.tsx,marca.tsx,ui.tsx}, mobile/src/components/{BoasVindas.tsx,PrimeiroAcesso.tsx,CadastroCorretor.tsx,AuthShell.tsx}, mobile/app/{sobre.tsx,aprovacoes-usuarios.tsx,completar-cadastro.tsx,em-analise.tsx,_layout.tsx,perfil.tsx}, mobile/app/(tabs)/{index.tsx,mais.tsx}
- **Web files referenced**: frontend/src/components/{AvisoVersao.jsx,BoasVindas.jsx,Marca.jsx,CadastroCorretor.jsx}, frontend/src/pages/{CompletarCadastro.jsx,AprovacoesUsuarios.jsx}; backend/routes_app.py, core.py, routes_users.py



## Iteration 42 — Investigation: "Novo lead" hidden for CORRETOR (Android Galaxy A35)
- **Commit**: 977e2ca3a9ebff8c929a9af6955ec1155b6e3405 (no code changes)
- **Date**: 2026-11-14
- **Finding**: not a layout or safe-area bug. Admin at 412×915 and 360×800 shows `novo-lead-btn` fully visible at y=124 (top of the content, not a FAB). CORRETOR lacks `leads.gerenciar`, so both mobile and web show "Meus leads" without "Novo lead". The backend also returns 403 for manual POST /leads without leads.gerenciar. Brokers create leads only via "Criar lead a partir do WhatsApp".
- **Pending decision**: let brokers create leads manually (backend permission change + Novo lead in Meus leads on web and mobile)
- **Cleanup**: 6 TESTE users + 3 sessions + 1 login_attempts deleted
- **Files modified**: none (memory only)
- **Web files referenced**: frontend/src/pages/Leads.jsx; backend/routes_leads.py, core.py



## Iteration 43 — Verify corretor "Novo lead" in Meus leads + inline save error
- **Commit**: 4843f334dc6ea1347f222e141f8668fcf681c0c7 (base HEAD; web builder's leads changes + this fix in working tree)
- **Date**: 2026-11-14
- **Verified**: CORRETOR at 412×915 / 360×800: button visible (top of content), save → "Lead cadastrado e atribuído a você — timer iniciado", Atribuído + timer; duplicate phone → 409 message; admin Consulta de leads unchanged
- **Fix**: NovoLead shows API error inline (Banner `lead-save-error`) because the toast is hidden under the Modal sheet
- **Cleanup**: test users/lead/sessions removed; audit trimmed 320 (≈319 older "TESTE" entries, unrecoverable)
- **Files modified**: mobile/app/leads.tsx
- **Web files referenced**: frontend/src/pages/Leads.jsx; backend/routes_leads.py, core.py, seed.py



## Iteration 44 — Nova rodada PARTE 1 (5, 8, 10, 6, 3, 4, 9)
- **Commit**: e2deb482531ea06f64ce60e2617c7141f2566ec2 (base HEAD; mobile changes in working tree)
- **Date**: 2026-11-14
- **Changes**: Imóveis tabs/escopo + aprovar/devolver/recusar with motivo + inline save/photo errors; ClienteSelect (rotulo, search name/CPF/phone, Novo cliente returns selected) in all client pickers; Memória de cálculo deleted from CalcResult; proposta checklist reminder + docs pendentes on approval; NovoLead próprio/plantão (visita agora/agendar, Salvar e cadastrar outro); próprio lock for non-gerente transfers; Por plantão panel; timer_lead_proprio toggle
- **Files**: mobile/app/{imoveis.tsx,imovel/[id].tsx,leads.tsx,mensagens.tsx,configuracoes.tsx,pessoa/[id].tsx,proposta/nova.tsx,proposta/[id].tsx,orcamento/novo.tsx}, mobile/src/{ui.tsx,hooks.ts}, mobile/src/components/{ClienteSelect.tsx,NovoLead.tsx,PainelPlantao.tsx,PropChecklist.tsx,CalcResult.tsx,Imovel.tsx,Lots.tsx,CardEnvio.tsx,SolicitarOrcamento.tsx,ConfigExtra.tsx,mensagens/Destinatarios.tsx}
- **Web files referenced**: frontend/src/components/{ClienteSelect.jsx,CalcResult.jsx,SolicitarOrcamento.jsx}, frontend/src/pages/{Imoveis.jsx,Leads.jsx,Propostas.jsx,Orcamento.jsx,PessoaForm.jsx,Espelho.jsx,LoteamentoDetail.jsx,Configuracoes.jsx}; backend routes_{imoveis,leads,crm,people,propostas}.py
- **Cleanup**: by id only; concurrent agent's TEST_I43* data left untouched



## Iteration 45 — Nova rodada PARTE 2 (1, 2, 7, 12, logo 11)
- **Commit**: e2deb482531ea06f64ce60e2617c7141f2566ec2 (base HEAD; mobile changes in working tree)
- **Date**: 2026-11-14
- **Changes**: Transformar em cliente + BuscarLead + duplicate offer/vincular + lead history + CRM CLIENTE badge; AutoLinkBtn + Autocadastros list/review (validar/devolver); DocsLote (multi upload, IA suggestion, tipo/titular, pages, replace, delete); Minha Equipe Acessos (status filter, individual/bulk/so_passo, WhatsApp list); Logo fallback /api/public/logo
- **Files**: mobile/app/{autocadastros.tsx,autocadastro/[id].tsx,pessoa/[id].tsx,equipe.tsx,lead/[id].tsx,meu-crm.tsx,(tabs)/mais.tsx}, mobile/src/{marca.tsx,format.ts}, mobile/src/components/{AutoLinkBtn.tsx,LeadCliente.tsx,DocsLote.tsx,EquipeAcessos.tsx,crm/Detalhe.tsx}
- **Web/backend referenced**: backend/routes_rodada2.py, routes_leads.py



## Iteration 46 — Central de Notificações + Controle de Versão
- **Commit**: f7a1a3709be0440eae0b75a12dc96371eabe987a (base HEAD; mobile changes in working tree)
- **Date**: 2026-11-15
- **Changes**: native device token → /register-push, /push/estado reporting (denied/erro/Firebase message), module-level handler + MAX channel, tap → action_url; PushPrompt (explanation/weekly denied reminder); bell panel; Notificações filters/search/paging; Avisos importantes card; Perfil Notificações (status, ativar, testar, aparelhos, push por tipo, silêncio); version check on open/foreground/interval, optional modal + block screen, .apk instruction; expo-notifications plugin added to app.json
- **Files**: mobile/app/{_layout.tsx,notificacoes.tsx,perfil.tsx,sobre.tsx,(tabs)/index.tsx,app.json(plugin)}, mobile/src/{push.ts,versao.tsx,ui.tsx,auth.tsx,format.ts}, mobile/src/components/{NotifBell.tsx,PushPrompt.tsx,NotifPrefs.tsx,AvisosImportantes.tsx}
- **Backend referenced**: routes_notif.py, routes_app.py, core.py (NOTIF_TIPOS/CRITICOS)
- **Open**: app.json version 1.0.0 vs draft 1.0.4 obrigatória — bump before build
