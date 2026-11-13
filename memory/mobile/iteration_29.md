# Mobile Iteration 29 — Painel de Reservas + Plano Fácil parametrizado (Unique)

## Painel de Reservas (app/reservas.tsx → PainelGestor)
- Visible with `reserva.prorrogar` (gerente/supervisor/ADMIN) on the "Ativas" filter, above the list (same rule as web).
- Active, non-contract reservations grouped by `corretor_name`, sorted by `expires_at` (soonest first; groups follow their soonest item).
- Live remaining time (`useTick` 30 s, `tempoRestante`); red row when remaining ≤ `aviso_min` (backend) or 30/10 min fallback.
- Tap → `/espelho?l={loteamento_id}&lote={lote_id}&t=…`; espelho opens that lot's detail sheet (new `lote` param).

## Plano Fácil (Unique)
- Regras (loteamento › Regras comerciais, edit = `loteamentos.gerenciar`): pf_qtd, pf_valor, taxa_plano_facil_pct (label "— só no plano 24 + 156 (demais prazos: taxa da faixa)"), pf_parcelas_financiamento; change history listed under "Histórico de alterações" (GET regras_historico), same as web.
- Orçamento/proposta: plan rows render server `series` → "24 × R$ 1.299,00 + N × R$ …"; Plano Fácil toggle hint from regras; no hardcoded PF values in mobile. Plan selection follows `prazo` (no special "plano_facil" id anymore).

## Verified values (lote 01/14, Ato 3%, sem À VISTA)
PF on: 36 → 4.244,86 · 48 → 4.045,22 · 60 → 3.509,75 · 120 → 2.066,47 · 156 → 1.824,41 · 180 → 1.605,39. PF off: 180 × R$ 1.674,40.

## Cleanup
All test reservas/cliente/orçamento/history removed; lots Disponível; PF params 24 / R$ 1.299,00 / 0,65%. Note: the "since 14:45" sweep also removed 1 activity + 1 notification created just before my baseline (likely another agent's test run).

## Dependencies
None.
