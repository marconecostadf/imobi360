# Mobile Iteration 26 — Limpar filtros, Percentual mínimo de entrada, regra Ato x mínimo (Unique)

## Limpar filtros (src/components/LimparFiltros.tsx)
Disabled (aria-disabled) when no filter is active; press resets filters to empty/"Todos" (lists reload through their effects).
| Screen | testID | Resets |
|---|---|---|
| Leads › Consulta | leads-limpar-filtros (+ sheet filtro-lead-clear) | status, produto, origem, corretor, de, até |
| Leads › Meus leads | meus-leads-limpar-filtros | status chip → Ativos |
| Agenda | agenda-limpar-filtros | corretor, status |
| Usuários | users-limpar-filtros | busca |
| Clientes e Proprietários | pessoas-limpar-filtros | busca, papel + `?tipo` route param |
| Espelho | espelho-limpar-filtros (+ sheet filter-clear) | quadra, status, valor/área (loteamento kept, like web) |
| Meu CRM | crm-limpar-filtros | corretor → Toda a equipe |
| Encerrados | enc-limpar-filtros | motivo, corretor, de, até (De/Até new on mobile) |
| Solicitações | sol-limpar-filtros | corretor (SDR), loteamento, de, até (filters new on mobile, `GET /api/solicitacoes?…`) |
| Imóveis | imoveis-limpar-filtros | status → Todos |
| Reservas | reservas-limpar-filtros | status → Ativas (default) |
| Atividades | feed-limpar-filtros | evento → Todos |
| Escala › Geral | geral-limpar-filtros | local, período, corretor |
| Escala › Solicitações | escala-sol-limpar-filtros | status, corretor, local, início, fim |
No AsyncStorage-persisted filters exist in mobile (only route params, cleared where used).

## Percentual mínimo de entrada
`app/loteamento/[id].tsx` → `PctMin` at the top of Dados. `PUT /api/loteamentos/{id}/percentual-minimo-entrada {percentual}`; ADMIN/GERENTE only (others read-only). Unique: required (backend also syncs `regras.entrada_urba_pct`).

## Regra Ato x mínimo (Unique) — src/components/Params.tsx
- Ato % on value without discount (backend `entrada.urba_pct`).
- `< mínimo` → À VISTA off + disabled; backend `erros` asks nº de parcelas (blocks Salvar/Imprimir); with parcelas → backend `alertas` "Ato abaixo de 3,00% – diferença de R$ X parcelada em N vezes de R$ Y".
- `≥ mínimo` → À VISTA turns on automatically on transition (or on a new orçamento; not on ?de/?restaurar); broker can turn it off.
- Proposta from orçamento: backend recalculates with saved params; CalcResult shows the same alertas.

## Tests / cleanup
Verified at 390px as admin (see commit_log). Botânico % saved 2,50 then cleared back to null; related audit rows deleted. Unique stays 3,00. No orçamento/proposta/pessoa created. Not tested as Corretor/SDR (real brokers have no access).

## Dependencies
None new.
