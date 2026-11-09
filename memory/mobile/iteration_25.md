# Mobile Iteration 25 — Ranking Semanal + Resumo do Gestor

## Implemented
- `src/components/crm/Meta.tsx` → `Ranking` at the top of `PainelGestor`
  - `GET /api/crm/ranking-semanal?semana=N` (N = 0..12; Monday–Sunday in Brasília, computed by backend) → `{inicio, fim, ranking[{corretor_id, corretor_nome, concluidos, posicao}]}`
  - Header with period ("esta semana" when N = 0), "Semana anterior" / "Próxima", rows: position, name, bar (relative to the week's max), count.
- `src/components/crm/Resumo8h.tsx` → gestor block (only when `GET /api/crm/resumo-8h` returns `gestor: true`)
  - Switch "Receber às {hora} o resumo da equipe (atrasados e visitas)" → `PUT /api/crm/resumo-gestor {receber}`
  - "Testar resumo da equipe" → `POST /api/crm/resumo-gestor/teste`
- `app/meu-crm.tsx` → `?aba=gestor|encerrados` opens that tab (initial + when params change while the screen is open). Gestor tab only rendered for ADMIN/GERENTE/SUPERVISOR with leads.gerenciar.

## Push routing
- Backend sends `data.link = "/meu-crm?aba=gestor"` for "Resumo da equipe".
- `_layout.tsx` (iteration 24) handles tap (foreground/background) + cold start via `getLastNotificationResponseAsync`, waits for login, then `router.push(mapLink(link))` → `/meu-crm?aba=gestor`.
- Expo Project ID still NOT configured (no fake one added) → real device push untested; routing verified via deep link and the in-app Notificações list.

## testIDs
crm-ranking-semanal, ranking-periodo, ranking-anterior, ranking-proxima, ranking-<id>, ranking-qtd-<id>, crm-resumo-gestor, crm-resumo-gestor-toggle, crm-resumo-gestor-teste

## Test cleanup
Seeded 6 `crm_followups` (`teste_rank`) → deleted; test "Resumo da equipe" notification + activity deleted; admin `resumo_gestor` unset (absent before). Users 12.

## Dependencies
None new.
