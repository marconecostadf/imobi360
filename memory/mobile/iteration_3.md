# Mobile iteration 3 — ordenação do espelho

## Implemented
- Natural ascending order everywhere in the Espelho: block groups, Quadra filter options and the lots inside each group.
- `natCmp(a, b)` in `src/format.ts` compares digit chunks as numbers and text chunks as upper-case text ("1" < "2" < "10"; "92" < "92A" < "92B" < "93A" < "100"). It doesn't use `Intl.Collator`, so the order is the same on Hermes, iOS, Android and web.
- Groups are an array of `[quadra, lots]` built from the sorted list. Don't go back to `reduce` into an object: integer-like keys ("92", "102") would jump ahead of "92B" etc.

## Verified (screenshot tool, admin)
- Vista do Vale: groups and filter list are 92, 92B, 92C, 92D, 93A, 93B, 93C, 102A, 102B; lots in 92 are 01, 02, 12, 13…
- Botânico: 01→15. The real data has 14 quadras, with no 11 and nothing past 15. Lots are in order.
- Unique: 01→07, with lots 14, 17, 18, 19, 23…
- A Node check of `lotCmp` on shuffled /api/lots data gives exactly the backend order for all three.
- Test sessions were removed; only the admin is left, and there are still 4 published tables.
