# Mobile iteration 1

## Implemented
- Expo Router app in /app/mobile, Portuguese UI, same backend (`EXPO_PUBLIC_BACKEND_URL` + `/api/...`), same Bearer-token auth as the web (token in AsyncStorage).
- Routes:
  - Auth: `login`, `esqueci-senha`, `criar-conta`, `trocar-senha`
  - Tabs `(tabs)`: `index` (Painel por perfil), `espelho`, `orcamentos`, `propostas`, `mais` (menu filtered by permissions)
  - Stack: `orcamento/novo`, `orcamento/[id]`, `proposta/nova`, `proposta/[id]`, `reservas`, `pessoas`, `pessoa/[id]`, `imoveis`, `imovel/[id]`, `loteamentos`, `loteamento/[id]`, `notificacoes`, `equipe`, `atividades`, `perfil`, `tabelas`, `usuarios`, `configuracoes`
- src: `api.ts` (fetch wrapper + token + 401 handling), `auth.tsx` (user/permissions context), `push.ts` (expo-notifications → POST expo push token), `pick.ts` (camera/gallery/document → base64), `hooks.ts`, `ui.tsx` (Button/Card/Input/Badge/etc.), `theme.ts`, `toast.tsx`, `format.ts` (BRL, dates, CPF/phone masks).

## Web → mobile decisions
- Web sidebar → 4 main tabs + "Mais" menu; admin screens and less-frequent areas live under Mais.
- PDFs opened with expo-web-browser / shared with expo-sharing; WhatsApp via `Linking` wa.me URLs; copy via expo-clipboard.
- Document AI reading: photo/file picked as base64 → same AI endpoint as web → user confirms fields before saving (nothing saved without conferência).
- Web Push (VAPID) kept for the web; mobile uses Expo push tokens (additive backend endpoints, `expo_push_tokens` collection, `send_expo_push` called alongside web push).

## Testing
- Main flows tested via screenshot tool with admin@luhimoveis.com.br / Admin@123 (login, painel, espelho → orçamento, reservas, propostas, pessoas, loteamentos, notificações, admin screens).
- All test data created was removed; the 4 real published price tables (Unique, Botânico, Mirante, Vista) were kept.
- `lint_javascript` on mobile/app: clean.

## Known issues / deferred
- `expo export` fails locally: `hermesc: Syntax error: ")" unexpected` — Hermes compiler binary/arch mismatch in the container. Dev server/preview unaffected; EAS builds compile on their own infra. Not changed (app.json is protected).
- Push only verifiable on a real device (Expo Go / dev build); on web preview expo-notifications warns that token listening is unsupported.
- Inherited from web: e-mails in test environment only reach test addresses; 1ª intermediária date on Unique ficha still "-".

## Dependencies added (yarn)
@react-native-async-storage/async-storage, expo-notifications, expo-device, expo-image-picker, expo-document-picker, expo-sharing, expo-clipboard, expo-web-browser (already present), lucide-react-native. HTTP uses native fetch (no axios).
