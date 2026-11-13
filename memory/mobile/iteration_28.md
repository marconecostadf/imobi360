# Mobile Iteration 28 — Nota dos 0,5% (Unique) + Reserva com/sem cliente (verification round)

The web builder had already edited mobile code; this round verified it in the Expo web preview (390px, admin) and fixed gaps.

## Fixes
- `src/hooks.ts` → `useTick(ms = 30000)` (web `useTick`); used in `ResBadge` (espelho cards/detail, Reservas), Reservas `ResCard`, dashboard `ResRow` → live "vence em X min / 1h40".
- `src/components/RuleEditor.tsx` → `MinutosInput`: unit switch converts the display only (value in minutes unchanged), same as web; syncs on external value change.
- `src/components/Lots.tsx` → "Com cliente cadastrado" label (web text).

## Verified
- Unique Ato 2%, 4x: "4 × R$ 499,98" (R$ 1.999,92) with the short 0,5% note under "Parcelas da diferença até 3%"; saldo R$ 183.990,78.
- Sem cliente → "Reservado sem cliente – vence em 30 min" (countdown ticks); Com cliente → "Reservado – {NOME} – vence em 2h" (→ 1h59).
- Vincular cliente (lot detail and Reservas) → deadline 2h from linking.
- Renovação same broker/same lot → justification required → gerente Aprovar/Recusar in Reservas.
- Regras per loteamento: prazos/avisos in minutos/horas; 45 min / 3 h apply to new reservas only; 0 / negative rejected ("Prazos e avisos de reserva devem ser maiores que zero (em minutos)").

## Cleanup
All test reservas, cliente, history (audit/activities/notifications/regras_historico) removed; lots back to Disponível; Unique prazos 30 min / 2 h. Users 12.

## Known
- Reservas card testID is `reserva-card-{quadra}-{quadra}-{lote}` (duplicated quadra) — kept identical to the web testID.

## Dependencies
None.
