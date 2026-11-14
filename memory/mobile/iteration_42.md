# Iteration 42 — Investigation: "Novo lead" missing for CORRETOR on Android (Galaxy A35)

## Result: NOT a layout/safe-area bug. It's caused by permissions (same as the web app). No mobile code changed.

### Reproduction (screenshot tool, Expo web)
- Admin, /leads at 412×915: title "Consulta de leads", `novo-lead-btn` at x16 y124 w320 h48 (top of the scroll content, next to the filter button). Fully visible.
- Admin, /leads at 360×800: `novo-lead-btn` at x16 y124 w268 h48. Fully visible.
- The button is in the first row of the ScrollView content, not a FAB/footer, so the Android bottom nav bar can't cover it. Screen already pads `insets.top` and `insets.bottom + 32`.
- Temporary CORRETOR (teste.ana, seed_teste_escala.py + cadastro fields filled): title **"Meus leads"**, `novo-lead-btn` count 0, `lead-whatsapp-btn-open` shown.

### Root cause
- mobile/app/leads.tsx and frontend/src/pages/Leads.jsx use the same gating: `gestor = can("leads.gerenciar")`. Consulta (with "Novo lead") only shows for gestor; otherwise the screen is "Meus leads".
- Role permissions in the DB (settings.permissions): CORRETOR = leads.ver + leads.whatsapp (no leads.gerenciar). ADMIN/GERENTE/SUPERVISOR/SDR/GERENTE_ADM have leads.gerenciar.
- Backend POST /api/leads: if not origem_ia and no leads.gerenciar → 403 "Sem permissão para cadastrar leads". So brokers can only create leads through "Criar lead a partir do WhatsApp" (IA), which is shown when ia_whatsapp_ativo is on (default True).
- requirements.md line 365: "Consulta de Leads (ADMINISTRADOR, GERENTE, SUPERVISOR e SDR)".
- Other phones probably work because they're signed in with gestor profiles (or the comparison was against the web app as gestor).

### If brokers should register leads manually (product decision, needs backend)
- Backend: allow manual POST /leads for `leads.ver` (the existing `proprio` branch already assigns the lead to the creator, status "atribuido", and starts the timer).
- Web + mobile: add "Novo lead" to MeusLeads (reuse NovoLead sheet in mobile/app/leads.tsx).

### Cleanup
- 6 TESTE users deleted, plus 3 sessions and 1 old login_attempts record. Nothing else referenced them.
