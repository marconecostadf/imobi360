# Mobile Iteration 9 — Motor de cálculo v2

## API facts (backend unchanged)
- /calc Unique: entrada {total, pct, urba, urba_pct, comissao, ato, partes}; desconto_max_pct; each plan {id, nome, taxa_mensal, memoria[], series[], saldo_capitalizado, capitalizacao{meses,taxa_mensal,saldo_capitalizado}, projecao{indice, taxa_estimada_am, ultima_parcela_estimada}}. Top-level memoria already has steps 1–13 for the params (incl. capitalização when PF/entrada parcelada); plan memoria has steps 10–11 for that plan.
- Botânico/Reserva: plan ids 60/190/228/anual (Botânico), 12/24/.../240/baloes (Reserva); anual plan has taxa_anual + "Anuais (Price)" series; prazo_direto adds an extra direct plan.
- Botânico has an automatic campaign "Black Friday" R$ 35.000 (desconto_campanha_valor) — the B4 "desconto R$ 35.000" IS this campaign; don't type it again.
- Validation errors come back with HTTP 200 + erros + planos; mobile shows only erros (spec), web shows errors-only only when no planos.
- Rules PUT accepts full or partial body; each changed field → regras_historico {id, loteamento_id, campo, de, para, usuario, em}.

## Verified in app (390px, admin, no quotes saved)
| Caso | Esperado | App |
|---|---|---|
| E6.1 Unique 199.990 PF à vista | 156 × 1.824,41; capitalizado 178.523,80 | ✓ |
| E6.3 desc 3%, 3x + PF | 156 × 1.778,67; 27 meses; 174.047,26 | ✓ |
| E6.5 299.990 desc 3% 180x | 180 × 2.433,84 | ✓ |
| B4 lote 149.963,48 (campanha 35.000) 8% | 228 × 852,56; 216 × 684,73 + 18 × 2.318,87 | ✓ |
| B4 GRUPOCAP apurado 183.702,73 8% | 60×3.362,50; 190×1.493,23; 228×1.362,33; 216×1.094,14+18×3.705,37 | ✓ |
| B4 GRUPOCAP 6% | 60×3.435,60; 190×1.525,69; 228×1.391,95; 216×1.124,53+18×3.705,37 | ✓ |
| Reserva (Mirante 179.000, 10%, saldo 161.100) | 12×13.425,00; 24×7.140,05; 240×1.154,17; 220×870,53+20×3.986,46 | ✓ |
- prazo_direto 120 on Botânico → extra "120: 120 × 1.602,58" plan.
- Botânico entrada 3% → only error box (2 messages), no plans/stats/memória.
- Rules editor (Unique): new keys shown, regras_versao hidden; change validade 7→8 → history row "Validade do orçamento (dias) · De 7 · Para 8"; restored to 7.

## Not tested
- Vale do Sol (motor padrao): no available lots in DB.
- Proposals: use the same CalcResult (no separate params); not re-run.

## Cleanup
- No quotes/proposals created. Removed my 2 regras_historico rows; Unique regras identical to pre-test backup. 8 demo leads, 4 price tables kept.
