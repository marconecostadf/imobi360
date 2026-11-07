# Iteration 11 — Escala de plantões + aviso de troca de produto

## Implemented
- app/escala.tsx + src/components/escala/{Minha,Geral,Trocas,Solicitacoes,Montar,Locais,Painel,Dialogs,Grade}.tsx + src/escala.ts
- Product-switch confirm/reset in orcamento/novo.tsx and proposta/nova.tsx (uses ui.confirm → window.confirm on web, Alert on native)

## Notes
- Proposta: like web, only the Loteamento change asks for confirmation (lot change inside the same product does not).
- Select options: opt-0 is the empty "Selecione…" option (allowEmpty). In tests choose opt-1+; products without lots (Brisas, Casas, GARDEN, Vale do Sol parent) show only opt-0.
- Playwright scripts handling dialogs need `import asyncio`.

## Data
- No test data left. GARDEN loteamento is real (requirements.md §Escala).

## Known issues / deferred
- Push on iPhone still needs the user's Expo Project ID.
- No new dependencies this iteration.
