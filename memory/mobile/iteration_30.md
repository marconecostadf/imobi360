# Mobile Iteration 30 — Prazo na aprovação, Aviso ao gerente, Filtros nas listas

## What the web builder had added (verified)
- `src/components/FiltrosLista.tsx`: Situação (Select, "Todas"), De/Até (DateInput dd/mm/aaaa with min/max), warning when Até < De, LimparFiltros (disabled with no filter). `filtrar(items, f, sitDe, dataDe)` filters client-side by local day of `created_at`.
- Orçamentos tab: situações Válido / Aguardando aprovação de desconto / Desconto recusado / Vencido (`o.vencido` from backend) + período; empty "Nenhum orçamento com estes filtros.".
- Propostas tab: Emitida / Assinada / Aprovada pela loteadora / Cancelada + período; empty "Nenhuma proposta com estes filtros.".
- Reservas: situação chips + período; Limpar → "Ativas" and clears dates.
- Aprovar renovação: "Prazo da renovação em minutos (máximo N)" prefilled with `prazo_min`; `prazo_min` sent only when changed; backend validates 0 < x ≤ prazo cheio.

## Fixes this round
- Approve dialog hint "Escolha um prazo menor, se quiser. Em branco = prazo cheio." (web).
- Reservas card "Criada em …" (web).
- FiltrosLista lint (escaped quotes).

## Aviso ao gerente
Backend notifies `reserva.vencendo` (actor = corretor so gerentes/admins get it) with link `/reservas`; mobile `mapLink` → Reservas (tap in Notificações, push tap and cold start via `_layout`). Push on iPhone still depends on the Expo Project ID (not configured).

## Cleanup
All seeded orçamentos/propostas/reservas/cliente and related audit/activities/notifications removed; orçamento counter restored (159); lots Disponível; users 12.

## Dependencies
None.
