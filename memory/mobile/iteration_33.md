# Mobile Iteration 33 — Entrada pretendida pelo próprio campo Ato Urba (Unique)

## State after this round (src/components/Params.tsx)
- No separate "Entrada pretendida pelo cliente (R$)" field. The Ato Urba field (% or R$) is the client's intended entrada; always editable; %/R$ selector always enabled.
- Unique only: switch "Abater a comissão da imobiliária deste valor" (`abater_comissao`) directly below Ato Urba; when on, hint "Valor digitado = total do cliente; Ato Urba efetivo = valor − comissão (R$ X · Y%)" from `res.entrada.urba` / `urba_pct`.
- Server builds the "Entrada pretendida: … (somente Urba)" / "(comissão abatida deste valor)" quadro line only when the value differs from the default or the switch is on.

## Fixes
- Removed leftover lock of the %/R$ selector tied to `entrada_pretendida`.
- Hint shows the effective Ato Urba percentage.

## Verified (admin, 390px, lote 01/14, À VISTA)
| Ato | Switch | Ato Urba | Desconto | Comissão | Total |
|---|---|---|---|---|---|
| R$ 19.999 or 10% | off | R$ 19.999,00 (10%) | R$ 19.999,00 | R$ 8.999,55 à parte | R$ 28.998,55 |
| R$ 19.999 or 10% | on | R$ 10.499,47 (5,25%) | R$ 9.999,50 (5%) | R$ 9.499,53 | R$ 19.999,00 |
No blanking on rapid toggles; state kept on recalc and saved quote; absent on Botânico.

## Cleanup
Test cliente/orçamento + related history removed; counter restored.
