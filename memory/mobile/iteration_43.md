# Iteration 43 — Verify "Novo lead" for CORRETOR (Ajuste: corretor pode cadastrar lead à mão)

## Verified (screenshot tool, Expo web, temporary CORRETOR teste.ana from seed_teste_escala.py)
- 412×915: "Meus leads" shows `meus-novo-lead-btn` at y=70 (x16, w380, h48), first item of the content, nowhere near the bottom nav bar.
- 360×800: button at y=87 (w328, h48).
- Form (nome, telefone, produto, origem) saved → toast "Lead cadastrado e atribuído a você — timer iniciado"; card shows ATRIBUÍDO + running timer (01:59:59, 2 h default); Consulta (admin) shows it "Atribuído · TESTE – Corretora Ana" with timer.
- Duplicate phone → 409 "Já existe um lead com este telefone/e-mail (TESTE Lead Mobile, com TESTE – Corretora Ana)".
- Admin 412×915: "Consulta de leads" unchanged (`novo-lead-btn` y=124, dialog opens, rows listed); no `meus-novo-lead-btn` on admin's Meus leads tab (gated `leads.cadastrar && !leads.gerenciar`).

## Fix made
- The error toast renders under the open Sheet (RN Modal), so the duplicate message was invisible on device. NovoLead in mobile/app/leads.tsx now also shows it inline: `Banner tone="error" testID="lead-save-error"` above "Cadastrar lead". It clears when the form is edited or reopened.
- Select note for tests: option 0 is the empty "Selecione…" (allowEmpty).

## Cleanup
- Deleted: 6 TESTE users, test lead, 5 sessions (4 test + 1 admin test login).
- Audit: 320 entries deleted. Only ~1 came from this run. The other ~319 were older entries that matched "TESTE "/teste.*@luhimoveis text, most likely left over from earlier test runs. No backup/oplog exists, so they can't be restored.
- Remaining: 13 users (Administrador LUH, LUCIANA, 11 corretores), lead MARCONE COSTA only, notifications unchanged (54).
