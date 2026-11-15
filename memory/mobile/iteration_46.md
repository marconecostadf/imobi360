# Iteration 46 — Central de Notificações (push + dashboard) + Controle de Versão (mobile)

## Built
- **Push (src/push.ts)**: getDevicePushTokenAsync (native) → POST /api/register-push {platform, device_token, nome "<fabricante> <modelo> (<últimos 6>)"}. Denied → POST /push/estado "denied". Token error → /push/estado "erro"+msg; "FirebaseApp is not initialized" → PushError(MSG_FIREBASE "As notificações do app serão ativadas na próxima versão."). Logout removes this device via GET/DELETE /me/dispositivos (matched by stored nome). Old expo-register flow removed.
- **app/_layout.tsx**: module-level setNotificationHandler + Android channel "default" (MAX). Taps route to data.action_url || link || url (listener + getLastNotificationResponseAsync, after login gates). `<PushPrompt>` after login: granted → registers silently on each open; not asked or user.pedir_push → explanation modal "Ativar notificações"; denied with no re-ask → weekly reminder with Linking.openSettings(); Firebase error → "Quase lá" message.
- **app.json**: added plugin ["expo-notifications", {color "#0F3D2E"}] (it was missing). POST_NOTIFICATIONS was already present. No google-services.json, eas.json untouched.
- **Bell (src/components/NotifBell.tsx)**: on every main screen header (HeaderActions + BoasVindas). Panel with 8 most recent, critical icon, lida/não lida, "Marcar todas como lidas", "Ver todas". Tap marks read (POST /notifications/{id}/read) and opens the route.
- **app/notificacoes.tsx**: type chips (from `tipos`), Todas/Não lidas/Lidas, De/Até, search (debounced), "Carregar mais" (page/limit 20), Ligar/WhatsApp kept.
- **Dashboard**: `AvisosImportantes` card (GET /avisos-importantes?versao&plataforma, refetch on focus, hidden when empty), items `aviso-imp-{id}`.
- **Meu perfil › Notificações (`NotifPrefs`)**: device status, Ativar / Registrar / Abrir configurações, "Testar notificação neste aparelho" (POST /push/test), device list with remove, per-type switches (PUT /me/notif-prefs), critical-locked note, silence hours (toggle + Das/Até).
- **Version (src/versao.tsx)**: checked on open, on AppState active and every intervalo_min. Optional → "Nova versão {n} disponível – publicada em {data}" + Atualizar agora / Lembrar depois (until next open). Bloqueado → full block screen with only Atualizar. Android Atualizar → POST /app/versao/{id}/download → opens the direct .apk link and shows INSTRUCAO_APK. Sobre uses the same.
- mapLink: /meus-leads?lead= → /lead/{id}.

## Verified (390×844, admin, Expo web)
- Bell count 11 → panel 8 items → Ver todas. Tipos (8), search "TESTE" = 3, Mensagens filter = 1, Não lidas = 3. Tapping the lead notification → /leads, unread 11→10.
- Perfil: status "Disponível só no app instalado no celular" (web), 8 type switches; Mensagens off + silence 21:30–07:00 → "Preferências salvas", stored in DB.
- Temp version 1.0.1 (ADMIN, web): optional modal (title/date/notes), Lembrar depois hides it, card "Nova versão 1.0.1 do app"; obligatory → "Atualize o app para continuar" with no Lembrar depois.
- Not testable on web: native token, permission prompt, Firebase message, tap-from-push, .apk download (need a device build).

## Cleanup (ids only)
- 3 test notifications, the test version 1.0.1, admin notif_prefs unset, 5 admin sessions from my logins. Real 1.0.4 draft untouched.

## ⚠ Open issue for orchestrator/user
- app.json expo.version = **1.0.0**, but "Versões do App" has a draft **1.0.4 obrigatória (mínima 1.0.4)**. If 1.0.4 is published and the new build still has version 1.0.0, every Android user (including those on the new build) will see the block screen forever. Bump expo.version (and android versionCode) to match before the build. Not changed by me (protected app.json).
