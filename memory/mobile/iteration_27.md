# Mobile Iteration 27 — Unique: parcelas iguais da diferença até 3%

## Backend change (already done, not touched)
`calc_unique`: diferença até 3% split in N equal parcelas (`dif_parc = [pd] * n_e`), total `dif_tot = pd × n`, rounding goes to saldo. Quadro item detalhe `"N × R$ pd"`, memória 7 `"… ÷ N = N × R$ pd = R$ dif_tot"`, composição/forma via `_grp/_qv` (no `ultima` when all equal).

## Mobile change
- `src/components/CalcResult.tsx`: removed `grupoParcelas` (client grouping that could print "(última R$ …)"). The legacy partes block (only for old results without `quadro`) now lists parcelas one by one, exactly like the web.
- Everything else already renders server text verbatim: quadro `itens[].detalhe`, `forma` (joined with " + ", same as web), composição `qtd × valor` (+ `ultima` only if the server sends it), memória, alertas. Used by novo orçamento, orçamento detail and Emitir proposta.

## Verified (admin, 390px, Unique R$ 199.990,00, Ato 2%)
| Parcelas | Texto | Saldo |
|---|---|---|
| 2 | 2 × R$ 999,95 | R$ 183.990,80 |
| 3 | 3 × R$ 666,63 | R$ 183.990,81 |
| 4 | 4 × R$ 499,98 | R$ 183.990,78 |
| 6 | 6 × R$ 333,32 | R$ 183.990,78 |
No "(última" or "+ 1 ×" in any calc screen. Saved orçamento detail and proposta from orçamento showed the same lines.

## Cleanup
Test cliente + orçamento deleted, orçamento counter restored (127), related audit/notification/activity removed. Users 12. Unique 3%.

## Dependencies
None.
