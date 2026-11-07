# Iteration 12 — Quadro de entrada com 3 linhas

## Implemented
- src/components/CalcResult.tsx
  - New `QuadroEntrada` (testIDs quadro-entrada, quadro-entrada-{total|loteadora|imobiliaria}[-valor|-forma|-partes|-divisao], quadro-entrada-aviso): 3 lines in order total → loteadora → imobiliária, rotulo uppercase, valor (null → "—"), forma joined " + ", partes "NOME R$ x · …", divisao_interna only when returned AND can("comissao.ver"), aviso (amber) when present.
  - Rendered at top of "Entrada — composição e parcelas" card (card now shows when quadro OR partes exist; testID entrada-card), before the existing partes list (same as web CalcResult.jsx).
  - "Entrada / ato" stat uses entrada.quadro.total.valor when quadro exists (Unique: 16.699,18 instead of ato 15.699,22).
  - Overflow hardening: label Texts in between-rows flex 1, values flexShrink 0, wrap maxWidth 100%, memória mono lines break-word on web.
- src/components/RuleEditor.tsx
  - Label entrada_imobiliaria_pct (string rule; text input decimal-pad, keeps "2,5" or "", backend validates/stores as text).
  - intermediacao_pct already labeled; numeric rules now use NumInput (keeps typed text so "4,5"/"10,5" can be typed; syncs when value changes externally).
- Used by orcamento/novo, orcamento/[id], proposta/nova (compact), proposta/[id] — all share CalcResult.

## Verified (390px, /api/calc via UI, nothing saved)
- Botânico Q10 L45 (149.963,48 → 114.963,48 campanha), 8%: 9.197,08 / 4.023,72 (GRUPOCAP) / 5.173,36 + divisão interna.
- Vista do Vale QD92 L01 (294.370,88), 10%: 29.437,09 / 0,00 / 29.437,09, IDEAL 14.718,54 · LUH IMÓVEIS 14.718,55.
- Unique 01/14 199.990, 3%, 3x: 16.699,18 / 6.999,66 (5.999,70 no ato + 3 × 333,32) / 9.699,52; Entrada / ato card = 16.699,18.
- Vale do Sol Etapa 1 18/01: total 10.758,00, loteadora/imobiliária "—", aviso "Divisão da entrada não configurada".
- document scrollWidth = 390 on all result screens (no sideways scroll).
- Rules screen: Vale do Sol field accepts "2,5"; Reserva intermediação accepts "10,5" typing. Not saved; DB unchanged.

## Not tested
- Proposta screens with quadro (no clientes in DB; same component).
- Non-comissao.ver profile hiding divisão (backend sem_divisao already strips it; UI also gates by can()).

## Dependencies
- None.
