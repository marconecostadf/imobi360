# Mobile Iteration 31 — Taxa do Plano Fácil igual ao simulador da Urba (Unique)

## Scope
Verification of the web builder's mobile edit (RuleEditor) and of the new server calculation in the mobile app. No mobile code change was needed.

## In mobile
- `src/components/RuleEditor.tsx`: "Taxa do Plano Fácil (% a.m.)" (taxa_plano_facil_pct) and Select "Taxa do Plano Fácil aplicada em" (pf_taxa_modo: `todos` | `faixa`), testID `rule-pf_taxa_modo`. Saved through the existing PUT regras (with history).
- Orçamento/proposta plan lines render server `planos[].series`; Plano Fácil toggle hint from `regras.pf_qtd/pf_valor`.

## Verified (admin, 390px)
| Cenário | Resultado |
|---|---|
| 01/14, Ato R$ 21.039,00, À VISTA (10%), PF on | saldo R$ 118.776,45; 36 × 4.335,41 · 48 × 3.374,50 · 60 × 2.800,27 · 120 × 1.668,90 · 156 × 1.418,04 · 180 × 1.310,08 (+ 24 × R$ 1.299,00) |
| 01/14, Ato 3%, sem À VISTA, PF on | 156 × R$ 1.824,41 |
| Regras | 0,65 / Todos os prazos shown; Só no 24 + 156 + 0,7 saved and reloaded; restored Todos + 0,65 |

## Cleanup
Test regras_historico (4) and audit (2) rows deleted; no other data created.

## Note
testing_agent is not available to this agent; verification by screenshot_tool runs.
