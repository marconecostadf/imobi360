# PRD — Central de Vendas (LUH IMÓVEIS)

## Original problem statement
See /app/memory/product/requirements.md (full verbatim spec in pt-BR). Decisions: PWA web app (React + FastAPI + Mongo), Claude via Emergent universal key (admin can set own Anthropic key), Resend (Emergent managed), standard layouts until user sends Word/spreadsheet templates. JWT email+password auth with forced change on 1st access. Admin: admin@luhimoveis.com.br / Admin@123.

## Architecture
- Backend: server.py, core.py (db, auth, permissions, audit/notify, storage, email, AI), calc.py (engines Botânico / Reserva do Vale / Unique), seed.py, routes_users/people/loteamentos/comercial/misc.py
- Storage: Emergent object storage (S3-like proxy, endpoint configurable via STORAGE_ENDPOINT)
- Frontend: React pages in src/pages, Layout + Kit components, PWA manifest + sw.js

## Personas
Administrador, Gerente, Supervisor, Corretor, SDR (hierarchy, visibility scoped by subordinates).

## Implemented (2026-11-06) — Phases 1-3
- Auth JWT, lockout, temp password + forced change, first-access link email (no plaintext password by email), users CRUD w/ CPF/CRECI/email uniqueness, hierarchy, inactive block, transfer of clients, Meu perfil (phone/photo)
- Permission matrix per profile (editable), route guards
- People base (cliente/proprietário, union fields, cônjuge rules, ViaCEP + BrasilAPI fallback, bank data), document upload + checklist, AI reading (Claude) with side-by-side review
- Loteamentos initial structure + subdivisions, editable commercial rules, file folders, main photo, presentation card (WhatsApp/copy/image), public page + OG link
- Price tables: xlsx/csv template, AI PDF import, diff preview, admin-only publish, version history, availability rules, divergence check
- Espelho with status colors/badges/filters/counters, lot actions
- Engines with memória de cálculo; Urba mandatory cases match (note: PF Price shows 154 installments = 180−2−24; spec text says 156)
- Orçamento up to 3 scenarios, discount limit → gerente approval, PDF, validity, table-changed warning
- Reservas: simple w/ deadline, limits, extra w/ approval & response deadline, prorrogar, cancel, por contrato, vendido; background expiry + warnings
- Notifications bell, activity feed, audit log, dashboards, settings (company, regions, general, AI key)
- Test data purged (only admin + structure kept)

## Backlog
- P0 Phase 4: proposta/contratos (docx-mailmerge Botânico, Reserva do Vale layout, Unique default), PDFs, email/WhatsApp sending, e-signature, gerente approve/cancel
- P1 Phase 5: imóveis de terceiros + proprietários, comissões, docs/alerts, boleto AI
- P1 Phase 6: Web Push (VAPID) for gerente/admin, richer panels (comissões previstas, retornos do dia)
- P2: Vale do Sol rules/table; Unique "até 3 faixas" de parcelas de entrada; CRI list UI

## Update 2026-11-06 (fases 4-6 + correções)
- Urba Plano Fácil: entrada parcelada + 24×1.299 + 156 mensais (0,65%, capitaliza n_e+24 meses); 3 casos obrigatórios validados (caso 2: entrada 525,97 pela regra de truncamento do simulador oficial; aguardando confirmação).
- Documentos: Botânico usa Word (pré-contrato) via docx-mailmerge+LibreOffice; Reserva do Vale preenche a planilha original de cada subdivisão (Mirante/Brisas/Vista) → PDF; Intermediação LUH (Word) em TODA proposta; admin pode substituir modelos (por loteamento e /api/settings/modelo-intermediacao). Casas do Vale guardado (templates/rv_casas_vista.xlsx), aguardando definição.
- Fases 4, 5 e 6 testadas (iteration_3): 48/49 backend; corrigidos número duplicado (contador + índice único), orçamentos com contador, e-mails em segundo plano, assinatura bloqueada em proposta aprovada (UI), contraste do status, texto do card.
- Backlog: botão de upload do modelo de intermediação na tela Configurações; Casas do Vale; recibo duplicado do Botânico (aguardando usuário).
