# Mobile Iteration 32 — Entrada pretendida pelo cliente (Unique)

## In mobile (src/components/Params.tsx)
- Unique only: "Entrada pretendida pelo cliente (R$)" (`entrada_pretendida`) + switch "Abater a comissão da imobiliária deste valor" (`abater_comissao`, default off) + hint.
- While `entrada_pretendida > 0`: Ato Urba value input AND %/R$ selector are locked (this round added `disabled` to `Seg`).
- All results (quadro line "Entrada pretendida: R$ X (somente Urba)" / "(comissão abatida deste valor)", Ato/Desconto/Comissão, errors) come from the server calc.

## Verified (admin, 390px, lote 01/14, À VISTA, R$ 19.999,00)
| Switch | Ato Urba | Desconto Urba | Comissão | Total no ato |
|---|---|---|---|---|
| OFF | R$ 19.999,00 (10%) | R$ 19.999,00 | R$ 8.999,55 (à parte) | R$ 28.998,55 |
| ON | R$ 10.499,47 (5,25%) | R$ 9.999,50 (5%) | R$ 9.499,53 | R$ 19.999,00 |
Rapid toggling never blanks the result; switch survives recalculation and reopening a saved quote (detail + Editar); error when the value doesn't cover the commission; not shown on Botânico.

## Cleanup
Test cliente/orçamento and related history/notice/activity entries deleted; orçamento counter restored.

## Note
testing_agent not available to this agent; screenshot_tool used.
