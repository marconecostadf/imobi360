# Iteration 15 — Unique: Ato Urba, Desconto Urba, À VISTA, Prazo Máximo

## Implemented
- src/components/Params.tsx (Unique only; other motors unchanged)
  - `res` prop (current cenário result). atoPct = res.entrada.urba_pct ?? field % (empty → entrada_urba_pct) ?? null (R$ before calc).
  - podeAvista = atoPct >= entrada_urba_pct (3). useEffect turns urba_avista off when atoPct drops below.
  - Label "Ato Urba (mínimo X%, padrão 3% do valor do lote sem desconto)", % / R$ segmented.
  - Hint `param-entrada-equivalente`: "Ato Urba X% = entrada total (X + comissao_pct)%" (+ " · diferença até 3% parcelada na entrada").
  - Manual desconto input removed for Unique; read-only `param-desconto-urba-box` ("Desconto Urba (À VISTA, automático)", value + %, faixas hint) only when À VISTA on.
  - Toggle `param-urba-avista` label "À VISTA (dá o Desconto Urba)" / "À VISTA", disabled below 3% + hint `param-urba-avista-hint`.
  - Prazo label "Prazo Máximo {regras.prazo_max}".
- app/orcamento/novo.tsx: `res={c.res}` to Params; reset keeps urba_avista; POST /calc sends `urba_avista: !!params.urba_avista` for Unique (missing = off).
- src/components/CalcResult.tsx: `quadro.itens` rendered above the 3 lines (testIDs quadro-item-N, -rotulo, -detalhe, -valor; valor null → no value). calc-unique-info box only for old results without quadro.itens.
- src/components/RuleEditor.tsx: labels faixas_desconto, entrada_urba_pct (same as web).

## Verified (390px, lote C01 L14 R$ 199.990, nothing saved)
- 2% + 3x: switch disabled + hint; ato 3.999,80; diferença 1.999,90 (666,63 + 666,63 + 666,64).
- 3% À VISTA: Desconto Urba 5.999,70 (3%), comissão 9.699,52.
- 4% → 7.999,60; 7% → 9.999,50 (5%); 10% and 12% → 19.999,00 (10%).
- Dropping 12% → 2% switches À VISTA off automatically; 5% off → no desconto field, valor final 199.990,00.
- R$ 13.999,30 → "Ato Urba 7% = entrada total 12%".
- Botânico 8% / Vista do Vale 10% unchanged (Desconto input + limite hint, no itens, same 3 lines).
- Rules screen label shows "Desconto Urba por faixa de Ato Urba mínimo (%) — À VISTA".
- No horizontal scroll.

## Notes / not done
- Proposta screen has no params form on mobile (or web), so the "Prazo Máximo" label applies only to the orçamento form.
- Lint: pre-existing import/first warnings in novo.tsx (unchanged).
