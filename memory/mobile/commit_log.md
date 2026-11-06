# Mobile commit log

## Iteration 1 — Full Expo app mirroring the web Central de Vendas
- **Commit**: 09759842116a6362a6d3de66f15073f5f16f65e4 (base HEAD; mobile work is in the working tree on top of it, auto-committed by the platform)
- **Date**: 2026-11-06
- **Changes**:
  - Auth: login, esqueci a senha (e-mail + nascimento → senha provisória), criar sua conta (pending approval), trocar senha (forced on first access)
  - Tabs: Painel (by profile), Espelho, Orçamentos, Propostas, Mais
  - Espelho: colored lot cards, filters, price-change arrows, table-change notice, lot detail with Orçar / Reservar / Emitir proposta
  - Orçamentos: novo (params, cenários, memória de cálculo), detalhe (PDF open/share)
  - Reservas list with deadline/approval actions
  - Propostas: emissão, envio WhatsApp/e-mail, assinatura, status changes, PDFs via WebBrowser
  - Clientes/proprietários: list + detail, CEP autofill, document upload/camera with AI reading + conferência
  - Imóveis de terceiros list + detail; Loteamentos list + detail with presentation card and WhatsApp share
  - Notificações (bell) + Expo push registration; Minha equipe; Atividades; Perfil
  - Admin: Usuários (incl. account approvals), Tabelas, Configurações (permissions respected via auth context)
  - Backend additive only: Expo push token register/unregister endpoints in routes_misc.py + send_expo_push in core.py
  - app.json: camera/photo/notification permissions only
- **Files modified**: mobile/app/** (all screens), mobile/src/{api,auth,format,toast,push,ui,theme,pick,hooks}.ts(x), mobile/src/components/{CalcResult,Lots,AuthShell,PasswordForm,Params,AIReader,CardEnvio,RuleEditor,Imovel}.tsx, mobile/app.json, mobile/package.json (yarn add)
- **Web files referenced**: frontend/src/App.js, frontend/src/lib/* (api/auth/format), frontend/src/pages/* (all), frontend/src/components/* (all)
