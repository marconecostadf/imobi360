# Iteration 14 — Ajuste 2 do quadro de entrada

## Implemented
- src/components/CalcResult.tsx: inside the "Entrada — composição e parcelas" card, the entrada parts blocks (testID entrada-parte-<nome>) now render only when `r.entrada.quadro` is missing. New results (calc, validar, new quotes) show only the 3-line QuadroEntrada; old saved quotes without quadro still show the old blocks (never left without entrada info).
- Card still renders when quadro OR partes exist.
- Composição dos pagamentos (composicao-card) unchanged.

## Verified (390px, nothing saved)
- Unique C01 L14, 3% desconto, entrada 3x: 16.699,18 / 6.999,66 / 9.699,52 with forma lines.
- Botânico 8%: 9.197,08 / 4.023,72 / 5.173,36.
- Vista do Vale QD92 L01 10%: 29.437,09 / 0,00 / 29.437,09 + IDEAL 14.718,54 · LUH IMÓVEIS 14.718,55.
- 0 entrada-parte blocks; no horizontal scroll.

## Not tested
- Old saved quote without quadro (none in DB) — fallback by code path only.
- Proposta screens (no clientes) — same component.
