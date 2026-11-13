# Mobile Iteration 36 — Quadro de parcelas sem o valor total do financiamento (mobile)

## Request
"no quadro de parcelas não incluir o valor total do financiamento na versão mobile" — every loteamento; web and calculations unchanged.

## Change
- `src/components/CalcResult.tsx`: removed the plan-card header text "Total {brl(p.total)}" (the old `st.between` wrapper is gone; header now just icon + title + optional "+ Plano Fácil").
- Kept: plan title, `plano-{id}-subtitulo`, series detail, capitalização, projeção, Composição dos pagamentos (Subtotal / Total geral), quadro da entrada, stats.
- One component covers all screens: Novo orçamento, orçamento detail, Editar (?de=), Emitir proposta (plan picker), proposta detail. Scenario comparison (`cenario-{i}-plano`) never showed a plan total — unchanged.
- `p.total` is still in API data (web/PDF use it); mobile just doesn't display it.

## Verified (admin, 390px)
- Unique 01/14 (PF on): Novo, detail, Editar, Emitir proposta → 0 plan rows contain "Total"; "+ Plano Fácil" + series kept; comparison "150x + Plano Fácil: 24×R$ 1.299,00 + 150×R$ 1.866,76".
- Botânico 01/02: Novo, detail, Editar, Emitir proposta → 0 plan rows with "Total"; "60x mensais / 60 × R$ 4.165,22 …" kept.

## Cleanup
Test cliente + 2 orçamentos (counter → 196), 3 audit, 1 activity, 1 notification deleted. Baselines: audit 1360, activities 598, notifications 194, users 13 (admin + 11 brokers + gerente LUCIANA), orçamentos/propostas 0, lots disponível.
