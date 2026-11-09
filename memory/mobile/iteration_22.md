# Mobile Iteration 22 — Resumo do dia (Meu CRM)

## Implemented
- `src/components/crm/ResumoDia.tsx` (new), rendered at the top of the kanban tab in `app/meu-crm.tsx`.
  - Endpoint: `GET /api/crm/resumo-dia` (`corretor_id` when a corretor is chosen) → `{data, atrasados[dias_atraso], followups_hoje, visitas_hoje}`.
  - Sections: Atrasados (days late), Follow-ups de hoje (time), Visitas de hoje (time + local). Times shown in Brasília (UTC−3, computed manually).
  - Tap → opens lead sheet (DetalheCRM); visit items use `lead_id`.
  - Ocultar/Mostrar remembered per day: AsyncStorage `crm-resumo-YYYY-MM-DD` (backend Brasília date).
  - Refresh: `ver` counter in meu-crm increments on each `/crm` load; every action in DetalheCRM calls `reload` → summary refetches.
- Bug fix: corretor filter options were empty on direct URL load (effect ran before auth); effect now depends on `user?.id`.

## Permissions
- CORRETOR/SDR: backend forces own leads. GERENTE/ADMIN (leads.gerenciar, not SDR): whole team or the "Corretor" filter.
- Not tested logged in as a corretor (the 11 real brokers have no access; their passwords were not changed).

## testIDs
crm-resumo-dia, crm-resumo-total, crm-resumo-toggle, crm-resumo-atrasados, crm-resumo-hoje, crm-resumo-visitas, resumo-atrasado-<id>, resumo-hoje-<id>, resumo-visita-<id>

## Test data
Seeded 3 leads + 1 visit directly in DB (`teste_resumo: true`); all deleted along with generated notifications/activities. Users: 12 (admin + 11 brokers).
Note: audit rows "TEST_Resumo 1-3" (00:43) came from another agent's web test, not touched.

## Dependencies
None new.
