# Mobile Iteration 23 — Meta do Dia + Painel do Gestor

## Implemented
- `src/components/crm/Meta.tsx` (new)
  - `MetaDia`: `GET /api/crm/meta-dia` (`corretor_id` when filtered). "X de Y follow-ups", colored progress bar, "N% · faltam H de hoje e A atrasado(s)".
    Visible above "Resumo do dia" when the user is a corretor/SDR (not team view) or when a gestor selects a corretor in the filter (same rule as web: `!equipe || corr`).
  - `PainelGestor`: `GET /api/crm/painel-gestor` → team total card on top + vertical corretor cards (backend sorts by most atrasados, then name). Each card: atrasados badge, daily meta + bar, atrasados list (days late + product). Tap → DetalheCRM (`{...x, crm_etapa: x.crm_etapa || "novo"}` as web).
- `app/meu-crm.tsx`: new aba `gestor`, button "Painel do gestor" for ADMIN/GERENTE/SUPERVISOR with `leads.gerenciar`; MetaDia/PainelGestor refetch on `ver` (bumped on each /crm load → after any sheet action, tab switch, pull-to-refresh).

## Mapping decisions
- Web horizontal columns → mobile vertical card list (readable at 390px).
- Web painel only fetched on mount; mobile also refreshes after actions in the sheet (closing the loop for the gestor).

## testIDs
crm-meta-dia, crm-meta-valor, crm-meta-barra, crm-meta-detalhe, crm-aba-gestor, crm-painel-gestor, painel-totais, painel-corretor-<id>, painel-atrasado-<id>

## Test data
Seeded 4 leads (`teste_meta: true`) for IRENE/JACY; deleted with generated crm_followups (2), notifications (3), activities (3). Users 12 intact.
Not tested logged in as a corretor/supervisor (real brokers have no access; passwords not changed).

## Dependencies
None new (lucide `Gauge` icon).
