# Mobile Iteration 6 — Lead pelo WhatsApp com IA, aviso de orçamento aberto, timer de atendimento

## Implemented
- src/components/LeadWhatsApp.tsx — LeadWhatsAppBtn + sheet (Entrada → Conferência/Conversa → salvar/merge → agendar).
- src/components/LeadTimer.tsx — countdown badge (Animated opacity blink when red).
- src/components/EnvioOrcamento.tsx — EnvioOrcamento (quote detail), EnvioBadge, LinksPainel.
- src/components/ConfigExtra.tsx — Estrutura, Mensagens, LeadsCfg tabs for Configurações.
- leads.tsx: timers, ultimo_orc label, motivo, Devolver à roleta, Indicadores (PainelTimer), status filter "timer"; default tab derived (picked || gestor ? consulta : meus).
- lead/[id].tsx: contato on call/WhatsApp, reload on return to foreground, ATENDIDO badge.
- notificacoes.tsx: Ligar/WhatsApp when telefone.

## Backend rules observed (not changed)
- POST /leads/{id}/contato always logs history, but parar_timer only stops the timer when lead.corretor_id == user.id (the responsible broker). Admin/gestor contact does NOT stop it — expected.
- POST /solicitacoes with lead_id only works for the lead's own broker ("Lead não encontrado" otherwise).
- GET /leads/{id} is not "enriched" (no timer_restante_s); detail shows timer text, live badge only on lists.
- Every new link (criar_link) resets orcamento.envio / lead.ultimo_orc to "enviado"; list badge is computed from all links (aberto if any opened; sem_abertura if none opened and last send older than orc_nao_aberto_h).
- /public/orc/{tok}/aberto ignores bot UAs (incl. HeadlessChrome) and the sender/broker when logged in — tests must hit it with a normal phone UA.
- Web EnvioOrcamento also passes TELEFONE_CORRETOR "" (web shows "pelo ."); mobile fixed locally.

## Tested (screenshot tool)
- As broker: timer 01:59:13 → WhatsApp → "ATENDIDO · 1º atendimento … (no prazo)", status Em atendimento, card timer gone.
- Admin: Consulta default tab; VENCIDO label; red blinking (opacity oscillates); timer filter; Indicadores panel; atribuir with motivo; Devolver à roleta (temp roleta) → "Novo · aguardando".
- Lead→SDR request (broker) → admin montar/salvar → SDR WhatsApp with /o/{token} url; quote detail WhatsApp/e-mail/copy link; history; badges Enviado → Aberto (1×/2×) → Sem abertura; open-rate panel 1/1·100% then 2/4·50%; lead card "Orçamento #9: aberto 2×"; broker notification "Orçamento aberto" with Ligar/WhatsApp.
- Configurações: Leads e timer (modo horário shows dias/horas, roleta row), Estrutura (20 comissão inputs), Mensagens — all saved, then restored.
- AI extraction from pasted text, duplicate detection + merge (previous run).

## Cleanup done
- Deleted test broker, lead Mariana Souza, 2 file records, quote #9 + 4 orc_links, request #4, temp roleta, 12 notifications, 9 activities, 5 audit, 6 sessions, 1 password token. Counters orcamentos/solicitacoes reset to 0 (none exist).
- Settings leads_cfg/estrutura/mensagens restored from pre-test backup; GET /config/leads == CFG_PADRAO. 4 published price tables kept; admin is the only user.

## Known / deferred
- 2 tiny .txt objects remain in object storage (central-vendas-luh/leads-tmp/…) — backend has no delete API; DB records removed.
- File picker / camera paths need a real device to verify (web preview only tested pasted text).
- No testing_agent tool available in this mobile agent; verification was via screenshot tool.
