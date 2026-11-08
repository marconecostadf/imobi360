# Iteration 18 — Unique: Plano Fácil só no 24+156, parcelas da entrada < 3%, prazo único

## Implemented
- **src/components/Params.tsx**: Unique "Outro prazo do plano direto" removed. "Prazo Máximo {prazo_max}" (`param-prazo`) is the only prazo input (1..prazo_max; the backend returns "Prazo do plano direto deve ser de 1 a 180 meses (Prazo Máximo das Configurações)." above that). Botânico/Reserva/padrão keep `param-prazo-direto`.
- **app/orcamento/novo.tsx** (Unique only):
  - `paramsKey` includes `plano_id`; `/calc` params include `plano_id` when set → saldo/memória follow the selected plan (e.g. PF on but 180x picked → saldo without Plano Fácil).
  - Cenário field `want` (NEW() has `want: null`): "plano_facil" when the switch is on, else String(prazo). After each calc: if want changed → select that plan; else keep the user's pick if still listed; fallbacks String(prazo), first plan.
  - Edit prefill (`?de=`) sets `want` from the saved params so the saved plano_id is kept.
- **src/components/CalcResult.tsx**:
  - Composição (Lado) value: "N × valor (última X)" when `ultima` present; value text can wrap (flexShrink 1, right-aligned).
  - `grupoParcelas()`: the entrada parts blocks (only for old quotes without quadro) group parcelas with the same `serie` into "N × valor (última X) a partir de …".
- The quadro detail texts ("3 parcelas: 2 × R$ 666,63 + 1 × R$ 666,64") and the PF plan name "Plano Fácil – 24 + 156 (0,65% a.m.)" come from the API as is.

## Verified (390px, nothing saved)
- C01 L14 199.990, Ato 2%: 3x / 4x / 6x give exactly 3 / 4 / 6 parcels with the expected values in both the quadro and the composição.
- C01 L17 299.990, Ato 3%: 180 × R$ 2.511,65 with PF off and on; PF on → PF auto-selected (saldo 244.814,80); 180x picked → saldo R$ 275.990,80.
- Prazo 48 → 48x (0,50% a.m.); 36 → 36x (0,00% a.m.); 200 → only the error, save disabled.
- PF plan absent while the switch is off. No horizontal scroll.

## Test data
- None created.
