# Iteration 19 — Entrada da tabela, descontos nomeados, sem juros, validade, Imprimir, recálculo sem travar

## Implemented
- **app/orcamento/novo.tsx**
  - Calc engine: `censRef` + `running`/`pending` refs → never two /calc at once; the latest state reruns once. 350 ms debounce. `calculando` → `CalcStatus` + results at opacity 0.7 (never blanked). Request error → `calcErro` "Não foi possível recalcular: … Valores anteriores mantidos." (previous res kept). `calcSeq` still discards responses for an old product/lot.
  - Prefill: `NEW().prefill=false`; the first calc result with `entrada_pct_tabela` fills `entrada_tipo: "pct"`, `entrada_valor: String(pct)` (skipped for `?de=` edit, solicitação, or when the user already typed). Edit prefill and drafts are marked `prefill: true`.
  - Params `set`: identical params → return; FIN reset downgraded when FIN_KEYS didn't change; FIN reset keeps `res`/`plano_id` (no blank). Same plan tap → no-op.
  - Validade: `orc-validade` DateInput (shown when a lot is selected), default/max = today + `regras.validade_orcamento_dias` (isoMais), min today; sent as `validade` in POST/PUT body (`corpo()`).
  - Footer: [Cancelar (edit)] + Imprimir (`orcamento-imprimir-btn`, enabled when client + lot + results without errors) + Salvar ("Salvar" in edit).
- **src/api.ts** `postPdf(path, body, filename)`: web → blob → `window.open`; native → expo/fetch arrayBuffer → base64 → `cacheDirectory` file → `Sharing.shareAsync` (system sheet: print/WhatsApp/save). Errors use the `detail` text.
- **src/components/CalcResult.tsx**: `CalcStatus({calculando, erro, tid})` (testIDs `{tid}-calculando`, `{tid}-erro-rede`); `quadro.descontos` rows `quadro-desconto-N` (rotulo + "− valor") at the top of the quadro; capitalização line without rate; "Taxa das anuais" removed.
- **src/components/Params.tsx**: intermediárias label without rate; `FIN_KEYS` exported; atalho chip with the same % → no-op (value as string).
- **app/proposta/nova.tsx**: validar debounced (300 ms) + seq; previous `val` kept; CalcStatus `prop`; same plan → no-op.
- **app/orcamento/[id].tsx**: `o.vencido` → pill "Vencido" + `orc-vencido-aviso`; buttons "PDF" / "Imprimir" (`orcamento-imprimir-btn`, opens the saved PDF) / "Compartilhar".
- **RuleEditor**: label "Prazo de validade do orçamento (dias)".

## Verified (390px)
See commit_log Iteration 19. Botânico and Unique flows, proposta form, Vencido.

## Notes
- The remaining "% a.m." / "% a.a." text in plan cards/memória is the IPCA/INCC correction projection (index, informative), same as web; no interest rates shown.
- Unique lot C01 L14 shows a "Desconto da tabela – R$ 8.400,00" line from `quadro.descontos` (API data).
- Test client + quote #87 deleted from MongoDB.
