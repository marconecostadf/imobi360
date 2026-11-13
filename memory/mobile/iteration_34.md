# Mobile Iteration 34 — Título dos planos com Plano Fácil ligado (Unique)

## Server contract (backend/calc.py, by web builder — not touched here)
- Unique plans: `nome` is always just the term ("36x", "48x", "60x", "120x", <Prazo Máximo>x, "156x" (PF term), "180x"). No rate, no "24 × R$ … +" text.
- When Plano Fácil is on, each plan carries `subtitulo: "+ Plano Fácil"`; absent when off. Series (24 × R$ 1.299,00 + N × R$ …) stay in `series` (plan body).
- PDFs (orçamento table, proposta "Plano" field/obs) append the subtitulo server-side.

## Mobile state
- `src/components/CalcResult.tsx` (web builder edit, kept): title `plano-{id}-titulo` + green line `plano-{id}-subtitulo` under it; "Plano escolhido — {nome} {subtitulo}:" in memória. Used by Novo orçamento, orçamento detail, Emitir proposta and proposta detail.
- Fix this round: `app/orcamento/novo.tsx` cenário comparison ("Plano escolhido" line) now shows "150x + Plano Fácil: 24×R$ 1.299,00 + 150×R$ 1.866,76"; added testID `cenario-{i}-plano`.

## Verified (admin, 390px, Unique lote 01/14)
- PF OFF (Prazo Máximo 150): titles 36x/48x/60x/120x/150x/180x only, no subtitle, single series.
- PF ON: same titles + "+ Plano Fácil" under each (156x added by PF term), body "24 × R$ 1.299,00 + N × R$ …". OFF again → line gone.
- Saved orçamento #192 (cen PF ON 150 / PF OFF 180): detail shows subtitle only on cenário 1; Editar comparison lines correct; Emitir proposta (validar from orçamento) shows titles + subtitle.
- Calculations unchanged.

## Cleanup
Test cliente + orçamento #192 (counter → 191), 2 audit, 1 activity, 1 notification removed. Baselines: audit 1344, activities 591, notifications 189, users 12 (admin + 11 brokers), orçamentos 0, propostas 0.
