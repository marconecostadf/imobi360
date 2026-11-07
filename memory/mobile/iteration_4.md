# Mobile iteration 4 — Unique definitivo, Botânico, equipe, autocadastro, leads e agenda

## Routes added
- `/leads` (Consulta + Meus leads; tabs when the user has both `leads.gerenciar` and `leads.ver`)
- `/lead/[id]` (detail; it replaces the web LeadDetail sheet; notification links `/leads/<id>` or `/leads?lead=` go through `mapLink`)
- `/agenda` (Calendário: dia/semana/mês/lista; Indicadores tab when `agenda.equipe`; Alertas when `config.gerenciar`)
- `/completar-cadastro`, `/em-analise` (Gate holds: must_change_password → pending && cadastro_completo === false → pending)
- Menu "Mais": Leads (`leads.gerenciar`|`leads.ver`), Agenda (`agenda.ver`), Minha equipe (`usuarios.resetar_senha`|`equipe.editar`). The NAV perm can be an array.

## Web → mobile decisions
- Lead detail is a full screen, not a sheet. Agenda status actions open an inline form under the buttons, so there is never a modal on top of a modal.
- Web drag-and-drop rescheduling → mobile uses "Remarcou" with a new date and time (the same backend `POST /agenda/{id}/status` remarcado). Both are "reschedule by editing".
- Week view is a list grouped by day; Day view is a 07–21 hourly grid; Month view is a 7×6 grid with dots (status colour, or broker colour in the team agenda). Tapping a day opens the Day view.
- Date and time: `DataHora` = DateInput (min today) + TimeInput. `toIso(date, time)` uses the device's local time, like the web `new Date("dT t")`.
- Colours: LEAD_STATUS / AG_STATUS hex values in `src/leads.ts` (Agendado blue, Confirmado lime, Visitou green, No show red, Remarcou orange); `corDe` = same palette as the web.
- Product critique: `POST /leads/atribuir` 409 `{code:"produto_nao_atendido", message}` → "Atenção" sheet → `confirmar_excecao: true`.
- Botânico: it was already on the shared espelho Tile model, grouped by `organizacao` ("Quadra") in natural order (iteration 3). Nothing changed.

## Verified (screenshot tool)
- Equipe: CEP 70040-010 autofill, Focado Unique saved → "Focado: Condomínio Unique…".
- Leads: new lead (Botânico/Instagram) → batch-select → assign to the focused broker → critique "Este corretor não atende o produto Residencial Horizontal Botânico." → exception confirmed (row shows "exceção (Administrador LUH)").
- Lead detail: scheduled tomorrow 10:30 (time slot) → Confirmado → Remarcou to +2 days 15:00 (original marked "Remarcou", new one "Agendado"); observação; histórico lists every change.
- Agenda: month dots, list, week, event sheet, indicators. As broker: only own leads/agenda, no Consulta, no corretor filter, no indicators/config, painel "Seus agendamentos de hoje".
- Signup: nome/e-mail/senha → login (e-mail prefilled) → Troque sua senha ("Senha atual") → Complete seu cadastro (backend demands CRECI) → Cadastro em análise.
- Unique C01 L17 at 8 %: à vista → saldo 267.441,08 / 180 × 2.433,84 (Caso 1); switch off → 275.990,80 / 2.511,65 (Caso 1-A); the "Parte à vista" field appears when entrada is parcelada.

## Cleanup
- Only my own test data was deleted: 2 test users, the lead, 2 agenda items, their notifications/activities/audit, password token and test sessions. 4 published tables were kept.
- NOTE: during this iteration the backend agent was creating its own test data in parallel (other users, leads, roletas, solicitações). I left it alone.

## Known / deferred
- The backend restarted (startup error "roles.SDR conflict") while the other agent was working; it recovered on its own.
- "Próxima rodada" (SDR, roleta, solicitação de orçamento) is not in mobile yet.
