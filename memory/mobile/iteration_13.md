# Iteration 13 — Ajuste do quadro de entrada

## Implemented
- src/components/CalcResult.tsx → QuadroEntrada({ q }) mirrors web CalcResult.jsx:
  - 3 lines only: total / loteadora (rótulo includes GRUPOCAP|URBA|Proprietária) / imobiliária, label + value both st.bold (14px, same as "GRUPOCAP R$ …" parte rows below).
  - formaParcelada(forma): null when single "… à vista no ato"; else joins with " + " and replaces " à vista no ato" → " no ato". Shown in st.small.
  - Imobiliária partes (IDEAL · LUH IMÓVEIS) only when partes.length > 1 (Reserva), st.small.
  - Removed: loteadora partes line, divisão interna, uppercase labels, boxed/tinted total row.
  - aviso (Vale do Sol) kept.
  - testIDs unchanged: quadro-entrada, quadro-entrada-{total|loteadora|imobiliaria}(-valor|-forma|-partes), quadro-entrada-aviso.
- Entrada parts blocks (entrada-parte-*) untouched (still show divisão for comissao.ver).

## Verified (390px, nothing saved)
- Botânico 8%: 9.197,08 / 4.023,72 / 5.173,36, no extra text.
- Unique C01 L14 3x: forma on total and loteadora; 3% → 16.699,18 / 6.999,66 / 9.699,52.
- Vista do Vale QD92 L01 10%: 29.437,09 / 0,00 / 29.437,09 + IDEAL/LUH line.
- No horizontal scroll.

## Not tested
- Proposta screens (no clientes in DB) — same component.
