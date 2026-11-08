# Iteration 16 — Unique botões/quadro, troca de loteamento via espelho, rótulo Botânico, Editar

## Implemented
- **Params.tsx**
  - Entrada label: Unique "Ato Urba", Botânico "Entrada", others unchanged ("Entrada (padrão X%, mínimo Y%)").
  - Hint `param-entrada-dica` (Unique: "Mínimo 1%, padrão 3% do valor do lote sem desconto"; Botânico: "Padrão 8%, mínimo 6%") shown only while the entrada field has focus.
  - `param-entrada-equivalente` now only "Diferença até 3% parcelada na entrada" when Ato < 3%.
  - Toggles "À VISTA" (tip "Dá o Desconto Urba (a partir de 3% de Ato Urba)") and "Plano Fácil" (tip "24 × R$ 1.299,00"); tip via tap/long-press on label (`param-urba-avista-label/-tip`, `param-plano-facil-label/-tip`).
  - Disabled hint `param-urba-avista-hint`: "À VISTA desligado: Ato Urba abaixo de 3%" (amber).
  - Auto-off uses the calculated `res.entrada.urba_pct` (debounced calc), so typing "10" doesn't switch off at "1".
- **ui.tsx Toggle**: optional `hint` prop.
- **CalcResult.tsx**: quadro itens rendered in API order; rows "Entrada total equivalente" filtered (old saved quotes).
- **orcamento/[id].tsx**: "Editar" (`orc-editar`), hidden when `solicitacao_id` or without orcamento.criar.
- **orcamento/novo.tsx**: `?de=` prefill (cliente, loteamento, lote, cenários incl. urba_avista/plano_facil), `?cli=`, `?restaurar=1`; loteamento change → espelho (solicitação keeps in-place switch with AVISO_TROCA). Switches persist through every reset (reset keeps urba_avista/plano_facil); off only on manual, new orçamento, loteamento change.
- **proposta/nova.tsx**: `?cli=`, `?restaurar=1`; loteamento change → espelho (confirm only when lote set, like web).
- **src/draft.ts**: in-memory draft (web uses sessionStorage), `AVISO_ESPELHO`, `irAoEspelho(router, lid, para, cli)` → `dismissAll()+navigate` (or `replace` if nothing to dismiss) to avoid duplicated stacked screens.
- **(tabs)/espelho.tsx**: choose mode via `para`/`cli`/`t` params; banner + Voltar; hides Solicitar orçamento / Emitir proposta; Orçar/"Usar na proposta" carry `cli`; mode cleared via setParams on leaving.

## Verified (390px)
All requested cases (see commit_log Iteration 16). Single novo/proposta screen in stack after round trips.

## Notes
- Reloading the browser directly on a tab URL (/espelho?...) redirects to Painel (pre-existing deep-link behaviour, in-app navigation unaffected). Tests navigate via UI.
- No delete API for people/orçamentos: test client + quote removed directly from MongoDB (people, orcamentos, activities, audit, notifications).
