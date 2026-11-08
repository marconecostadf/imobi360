# Iteration 17 — Editar o mesmo orçamento + Outro prazo na Unique

## Implemented
- **app/orcamento/novo.tsx**
  - `?de=<id>`: GET prefill (already existed) + `editNum` → title "Editar orçamento #N".
  - Footer in edit mode: "Cancelar" (`orcamento-cancelar-edicao`, back to the detail) + "Salvar orçamento".
  - Save: `PUT /api/orcamentos/{id}` with the same body as POST → toast "Orçamento #N atualizado" → `router.back()` (or `replace(/orcamento/{id})` if there's no history). No new quote is created.
- **app/orcamento/[id].tsx**
  - `useFocusEffect` reload when coming back (first focus skipped).
  - Card `orc-historico` "Histórico de edições": `orc-historico-ultima` ("Última edição: {updated_at} por {editado_por_nome}") + `orc-historico-N` ("{data} · {descricao}"; descricao already contains the user's name).
  - "Editar" (`orc-editar`) still hidden when `solicitacao_id`.
- **src/components/Params.tsx** (Unique)
  - `param-prazo-direto-unique` "Outro prazo do plano direto (até {prazo_max} meses)": digits only; sets `prazo_direto` and, when ≤ prazo_max, `prazo` too, so novo.tsx's `want = String(prazo)` auto-selects the plan with that id (e.g. "150").
  - > prazo_max: backend returns erro "Prazo máximo do plano direto é de 180 meses."; CalcResult shows only calc-erros; save disabled.
  - Not kept across FIN_KEYS resets (same as web); the prazo stays.

## Verified (390px)
- Quote #40 (test) → Editar → prefilled (À VISTA ON, ato 5, prazo 120) → Cancelar returns to the detail → Editar → 150 → 150x (0,60% a.m.) auto-selected → Salvar → back on Orçamento #40; DB still 1 quote (#40) with 1 historico entry; card shows it.
- New Unique orçamento: 150 → 150x 0,60% selected; 200 → only the error.
- No horizontal scroll.

## Cleanup
- Test client and quote #40 deleted from MongoDB (people, orcamentos, activities, audit, notifications). 0 people / orçamentos / propostas left.
