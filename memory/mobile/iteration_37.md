# Mobile Iteration 37 — ETAPA 1 itens 9, 10 e 11: Mensagens (Equipe/Clientes) e Extração (Clientes/Leads)

## Web → mobile mapping
| Web | Mobile | Endpoints |
|---|---|---|
| pages/Mensagens.jsx (publico equipe/clientes) | app/mensagens.tsx?publico=… (&aba=whatsapp/aniversariantes) | GET/POST/PUT/DELETE /mensagens, POST /mensagens/fotos, GET /public/msg-foto/{id}, POST /mensagens/preview, POST /mensagens/{id}/teste, POST /mensagens/{id}/enviar-agora, GET /mensagens/{id}/historico, GET /mensagens-whatsapp, POST /mensagens-whatsapp/{id}/enviado, GET /mensagens-aniversariantes |
| pages/Extracao.jsx (base clientes/leads) | app/extracao.tsx?base=… | GET /extracao/{base}/colunas, POST /extracao/{base}/preview, POST /extracao/{base}/exportar, GET/POST /extracao/{base}/modelos, DELETE /extracao/modelos/{id} |
Lists: /users/options, /people?tipo=cliente, /loteamentos, /crm/config (colunas, motivos, tipos_imovel).

## Files
- app/mensagens.tsx (rewritten): card list (status pill, schedule text, photos), Nova mensagem, Editar (hidden for CORRETOR/SDR on client models, as backend 403s), Pré-visualizar, Enviar teste para mim, Enviar agora, Histórico, Excluir (non-models, confirm). Tabs: Mensagens / WhatsApp de hoje (n) / Aniversariantes.
- src/components/mensagens/: consts.ts (AG, SEM, PERFIS, TIPOS_CLI, VARS, NOVA, agTxt, dataLabel), styles.ts, Editor.tsx (Sheet; tipo incl. comemorativas, título, texto, variáveis, fotos, link, destinatários, agendamento, ativa, canais e-mail/WhatsApp, preview + salvar), Destinatarios.tsx (todos / específicos with search+chips / filtro: equipe = perfis + "Equipe de" gerente/supervisor (`equipe_de`); clientes = Selects for produto, situação CRM, corretor (hidden for own-client roles), cidade (from clients), motivo, comprou loteamento), Agendamento.tsx (tipo; horário; aniversário + avisar equipe; datas via DateInput dd/mm/aaaa + "Repetir todo ano" → mm-dd; dias do mês 1–31; dias da semana; única: enviar agora or date + time → `aaaa-mm-ddTHH:MM`; vigência início/fim), Fotos.tsx (pickFile camera/gallery → upload /mensagens/fotos; remove ×), Listas.tsx (WhatsHoje opens wa.me + marks enviado; Aniversariantes with missing-birth-date warning + "não aceita mensagens"; Preview; Historico).
- app/extracao.tsx (rewritten): Clientes/Leads chips (SDR forced to leads), Filtros, Colunas, Modelos, Pré-visualizar, Excel/CSV/PDF export.
- src/components/extracao/: consts.ts (FILTROS same as web, option sources, MIME), Filtros.tsx (2-col grid, dates full-width DateInput, LimparFiltros, Mascarar toggle locked when `mascarar_obrigatorio`), Colunas.tsx (chips + ordered list with up/down 44px buttons), Modelos.tsx (carregar / salvar / excluir), Previa.tsx (total + horizontal table, 50 rows).
- src/api.ts: new `postDownload(path, body, filename, mime)` (web: PDF opens tab, others download; native: cache file + share sheet); `postPdf` now delegates to it.
- app/(tabs)/mais.tsx: `hideFor: "SDR"` on Extração de Clientes (web Layout parity) + filter.

## Verified (admin, 390px)
- Equipe: 3 models listed (Datas 31/12, 24/12 todo ano; Aniversário). New msg: perfis CORRETOR, datas 05/12/2026 + 20/12 (todo ano), 10:30 → preview "Olá Administrador, reunião da equipe LUH Imóveis em 13/11/2026." → saved card "Datas: 05/12/2026, 20/12 (todo ano) · 10:30". Aniversariantes: 10 without birth date warned; LUCIANA 18/07/1972.
- Clientes: tipo list incl. comemorativas; photo upload OK; link; filter lists (cidade Anápolis, CRM etapas); específicos via search; Enviar agora → WhatsApp de hoje (1) with text + link + photo URL + "responda SAIR"; Abrir conversa → api.whatsapp.com/send?phone=5562999990001 and status → enviado; Enviar teste → history shows teste + whatsapp lines; edit → dia do mês 1/15/31 + pausada, dia da semana Seg/Sex, única 20/12/2026 14:45 + vigência — all saved and shown.
- Extração Clientes: masked CPF ***.982.247-** by default; admin can unmask (52998224725); columns deselect + reorder; preview "1 registro(s)"; model save + load restores filters/columns; xlsx (5078 B), csv (header in chosen order, masked), pdf tab; period 01/11–30/11/2026 via dd/mm. Leads: motivos list, preview MARCONE COSTA.

## Notes / known
- Backend lead filter `roleta` compares the lead's `roleta` object to a string (never matches) — kept as text input like web; reported, not changed.
- "Enviar teste para mim" on client messages tries e-mail to the user; history showed `email · falhou` (backend e-mail delivery), app shows it as returned.
- Corretor-only views (own clients) rely on backend scope; UI hides corretor filter and model edit for CORRETOR/SDR. Not logged in as a corretor (admin-only test credentials).

## Cleanup
Deleted my test messages, envios, uploaded photo record, extraction model/exports, test client and their audit/activity/notification rows; the 6 default models were restored from the pre-test backup. Final: mensagens 6 (models), envios 0, extracao_modelos 0, extracoes 0, people 0, users 13, leads 1 (MARCONE COSTA), orçamentos 0. Remaining audit/activity rows from "TEST_iter36 …" and the web builder's own message/extraction tests belong to the parallel web-builder session (not touched).
