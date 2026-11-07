# Mobile Iteration 10 — Tabelas do Vale do Sol

## API facts (backend unchanged)
- Vale do Sol (parent, motor padrao, 0 lots) → subdivisions "Vale do Sol – Etapa 1" (2d4975fc…, 8 lots) and "Vale do Sol – Etapa 2" (bc4b4b80…, 97 lots, QD 05/06/08/09/16/17). Selectors list them as "Vale do Sol › Vale do Sol – Etapa N" (leaf logic already handled it).
- /calc padrao: coordenacao {pct 0.5, valor}; plans 24/120/180/240/300 (Etapa 2 also 48) + anual_180/240/300 with series [Mensais (mensal), Anuais (13ª parcela) (anual)]; anual value comes from the lot table (E1 18-01: R$ 2.000; E2 16-01: R$ 2.500).
- Saldo < anuais total → those anual plans omitted + alerta "Plano 180x + 15 anuais não disponível: o saldo (…) não cobre as anuais da tabela (…)" (no erro).
- Composições do not include coordenação (shown separately, outside Total geral).
- Table review (Preview) is only shown for status rascunho; leitura.pendentes = [{pagina, quadra, lote, area, motivo}]. Published table df271576 (Etapa 1 v2) has 3 pendentes.

## Verified in app (390px, admin, nothing saved)
- Etapa 1 QD18 L01 (R$ 215.160; entrada 10.758; saldo 204.402): 24×8.516,75 · 120×1.703,35 · 180×1.135,57 · 240×851,68 · 300×681,34 · 180×968,90+15×2.000 · 240×685,01+20×2.000 · 300×514,67+25×2.000; Coordenação 0,5% R$ 1.075,80 (plans + composição). Composição of anual_180 shows Entrada, Mensais 180×968,90, Anuais 15×2.000 (1º venc. 07/11/2027 · anual).
- Etapa 2 QD16 L01 (R$ 207.953,90): 24×8.231,51 · 48×4.115,75 · 120×1.646,30 · 180×1.097,53 · 240×823,15 · 300×658,52 · anual 180×889,20/240×614,82/300×450,19 + n×2.500; Coordenação R$ 1.039,77. All equal to the API output.
- Entrada 90% on E1 → 3 alerts, anual plans removed, 5 plans left, no error box.
- Espelho selector lists both Etapas; Etapa 2 shows 25 QD16 cards.
- Rules (Etapa 1): labels for planos_anuais / coordenacao_pct / previsao_entrega rendered.
- leitura.pendentes: verified by marking table df271576 as rascunho ONLY in the browser (Playwright response rewrite, no DB change) → banner with 3 lines.

## Cleanup
- Nothing created; 0 quotes; 8 demo leads; price tables unchanged (all publicada).
