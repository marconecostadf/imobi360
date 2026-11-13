# Mobile Iteration 35 — Quando a chave "Abater a comissão" pode ser ligada (Unique)

## Server contract (backend/calc.py, by web builder — not touched here)
- `entrada.abater_limite` = valor do lote sem desconto × maior `faixas_desconto[].entrada` (10%) → R$ 19.999,00 on lote 01/14.
- `entrada.abater_disponivel` = Ato Urba filled AND Ato Urba (R$ or % converted) > limite. `abater_aplicado` = switch on AND disponível (server ignores the switch otherwise).

## Mobile state (src/components/Params.tsx, web-builder edit kept)
- Switch `param-abater-comissao` value = `abater_comissao && abDisp`, disabled when `!abDisp`.
- Hint `param-abater-comissao-indisponivel`: "Disponível quando o Ato Urba (entrada pretendida) for maior que {max}% do valor do lote (R$ X)".
- Effect: if the result says unavailable while `abater_comissao` is on → sets it false (auto-off).
- Fix this round (src/ui.tsx): Toggle label greyed (C.muted) when `disabled` (the spec asks for "acinzentado"; also applies to the locked À VISTA toggle).

## Verified (admin, 390px, lote 01/14, À VISTA on)
| Ato Urba | Switch | Result |
|---|---|---|
| default 3% / empty | disabled, hint shown | total R$ 15.699,22 |
| R$ 19.999,00 | disabled | total no ato R$ 28.998,55, comissão R$ 8.999,55 à parte |
| R$ 25.000,00 | enabled → on | Ato Urba R$ 15.500,47 (7,75%) + comissão R$ 9.499,53 = R$ 25.000,00 |
| → R$ 15.000,00 | auto off + disabled | R$ 15.000,00 + R$ 9.499,53 = R$ 24.499,53 |
| 12,5% | enabled → on | R$ 24.998,75 total; Ato R$ 15.499,22 |
| R$ 30.000 on → cleared | auto off + disabled | back to default R$ 15.699,22 |

## Cleanup
No orçamento/proposta saved during testing; counts unchanged (audit 1357, activities 598, notifications 194, users 13 = admin + 11 brokers + gerente LUCIANA ALENCAR VENANCIO, orçamentos 0, propostas 0, price_tables 6).
