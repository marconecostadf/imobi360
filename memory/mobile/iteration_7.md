# Mobile Iteration 7 — Bugs reportados (iPhone / Expo Go)

## Bug 1 — "Ativar avisos" não faz nada
- Reproduced by inspection: manifest served to Expo Go (curl localhost:3001 with expo-platform: ios) → `extra.eas: {}`, scopeKey `@anonymous/...`. No EAS projectId anywhere (app.json has no extra.eas; protected file).
- expo-notifications (SDK 58): getExpoPushTokenAsync requires projectId; Expo Go on Android has no remote push since SDK 53; iOS Expo Go still supports push with a valid projectId.
- Old handler: try { registerPush; /push/test; toast } catch { toast(errMsg) } → only a 3s toast with Expo's raw English error, no progress indicator.
- Fix: PushItem + PushError (see commit_log). Every failure now shows a native Alert + inline red status in pt-BR; success shows Alert + green status and sends a test push.
- To make REAL push arrive: set `EXPO_PUBLIC_EAS_PROJECT_ID=<uuid>` in mobile/.env (project from the user's expo.dev account; `eas init` creates one) and restart mobile — no code change needed. For a standalone/dev build, also put it in app.json extra.eas.projectId and configure APNs/FCM credentials via `eas credentials`. Android needs a development build (Expo Go Android can't receive push).
- Backend verified (unchanged): POST /push/expo-register stores token; send_expo_push posts to https://exp.host/--/api/v2/push/send (reachable; invalid test token → DeviceNotRegistered). DB had 0 expo tokens → no device ever registered.
- User was asked for the EAS project ID → skipped ("assume default"), so push is still not deliverable; app now says so clearly.

## Bug 2 — título cortado
- Screen title was numberOfLines={1}. Now 2 lines. Verified at 340px: "Solicitações de / orçamento" 2 lines, not truncated; other titles unaffected. Sheet titles already 2 lines.

## Tested
- Screenshot tool (web preview, 390 and 340 px): push item shows dialog + inline error (web message); titles wrap.
- NOT tested on a physical iPhone (no device available). No testing_agent tool available to this agent.
- No test data created.
