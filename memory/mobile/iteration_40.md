# Mobile Iteration 40 — Parcelas editáveis da loteadora/construtora + "Aplicar desconto de tabela"

## API (backend/calc.py, by web builder)
- Requests accept `parcelas_lot` ([{valor, vencimento, editada}]) and `aplicar_desconto_tabela` (bool, default true).
- Loteadora part = `parte_loteadora`: parts not imobiliária, not "Ideal", with parcelas → the one with most parcelas (GRUPOCAP, Unique "Parcelas de entrada", Reserva proprietária, Vale do Sol loteadora).
- Errors for edited parcels (zero/negative, date order, sum ≠ part) are in `erros` and also `erros_parcelas`; `descontos_tabela[].aplicado=false` + `desconto_tabela_aplicado` when off.

## Mobile changes
- `src/components/ParcelasImob.tsx`: `acharParte(res, regras, tipo)` (mirrors backend), `difImob(..., tipo)`, `ParcelasImob tipo="imob"|"lot"` (testIDs `parcela(s)-imob-*` / `parcela(s)-lot-*`, title "Parcelas de entrada" kept when name already starts with "Parcelas", "{qtd} × {valor}" only when >1 and equal, difference text "parte da {imobiliária|loteadora/construtora}", shows its `erros_parcelas` lines), new `DescTabela` (Toggle, testID `aplicar-desconto-tabela-switch`).
- `src/components/CalcResult.tsx`: error box only for errors not in `erros_parcelas` (plans stay visible while a parcel sum is wrong); quadro discount line struck/grey + "não aplicado" badge when `aplicado === false`.
- `app/orcamento/novo.tsx`: DescTabela (only if `res.descontos_tabela.length`), lot editor after imob editor, save blocked by either difference (and server erros); Params change other than prazo/intermediárias clears parcelas_imob/lot (web `soPrazo`); toggling the switch clears both edited lists. State saved in cenário params.
- `app/proposta/nova.tsx`: lot editor; DescTabela only without orçamento (orçamento carries its saved state); `extra` sends parcelas_lot and aplicar_desconto_tabela=false; validation deps; send blocked by lot difference; parcel lists reset on cliente/orçamento/cenário/lote change.
- `src/components/PropostaDecisao.tsx` Ajuste: lot editor + both differences block reenviar. `app/proposta/[id].tsx`: read-only lot list when saved.

## Verified (admin, 390px)
- Botânico 10/45 (R$ 149.963,48, Black Friday R$ 35.000), entrada 8%: switch on → 228 × R$ 852,56; off → 228 × R$ 1.112,12, "Desconto Black Friday – R$ 35.000,00 não aplicado" struck; on → 852,56. GRUPOCAP 5x R$ 4.023,72 (804,74×4 + 804,76): 1ª 500 → 4 × 880,93; imobiliária 5.173,36 unchanged; 5ª=100 → red difference, Salvar disabled, 4 plans still visible, no calc-erros box; 5ª=0 → "não use valor zero ou negativo"; Redistribuir → back.
- Unique 01/14 entrada parcelada 4x ("Parcelas de entrada" R$ 999,96 = 4 × 249,99): editing 1ª → saldo R$ 177.291,12 and plans unchanged; switch off → "Desconto da tabela – R$ 8.400,00 não aplicado", Desconto Urba (À VISTA) 3,00% still applied, saldo R$ 184.737,72; saved #207 with aplicar=false → detail / Editar (switch off) / Emitir proposta all show "não aplicado" and same saldo.
- Vale do Sol 18/01 (no table discount): no switch.

## Cleanup
Test cliente + orçamento #207 (counter → 206) + 2 audit / 1 activity / 1 notification deleted. No proposals, no Asaas calls. Counts: orçamentos 0, propostas 0, people 0, users 13, leads 1, audit 1561.
