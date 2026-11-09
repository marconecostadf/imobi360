# Mobile Iteration 24 — Resumo do dia às 8h

## Implemented
- `src/components/crm/Resumo8h.tsx` (new), rendered at the bottom of the "Resumo do dia" card when no corretor is filtered (web: `!corr`).
  - `GET /api/crm/resumo-8h` → `{ativo_geral, hora, receber, dispositivos_web, dispositivos_app, ultimo_envio}`
  - Switch "Receber este resumo todo dia às {hora} no celular" → `PUT /api/crm/resumo-8h {receber}`
  - Device count (web + app) or hint to enable avisos (Menu › Ativar avisos no celular); native-only button "Ativar avisos neste celular" → `registerPush()` (clear message if EAS project ID missing)
  - "Envio automático desligado pelo ADMINISTRADOR" when `ativo_geral` false
  - "Enviar teste agora" → `POST /api/crm/resumo-8h/teste` (creates a real "Resumo do dia" notification + push to registered devices)
- `src/components/crm/Extras.tsx` ConfigCRM: switch `resumo_ativo`, TimeInput `resumo_hora` (saved via `PUT /api/crm/config`).
- `app/_layout.tsx`: push tap → `data.link` → `mapLink` → router.push; now handles cold start (`getLastNotificationResponseAsync`), dedup by identifier, waits for login/hold screens before navigating. Resumo push link is `/meu-crm`.

## Push status
- Expo Project ID NOT configured (none added). Until `EXPO_PUBLIC_EAS_PROJECT_ID` / `extra.eas.projectId` is set, devices can't register Expo tokens; the test send still records the notification in the sino.

## testIDs
crm-resumo-8h, crm-resumo-8h-toggle, crm-resumo-8h-dispositivos, crm-resumo-8h-desligado, crm-resumo-8h-teste, crm-resumo-8h-ativar, crm-cfg-resumo-ativo, crm-cfg-resumo-hora

## Test cleanup
crm_cfg settings doc removed (absent before), admin `resumo_8h` back to true, test notification/activity/audit removed. Users 12.

## Dependencies
None new.
