# Mobile iteration 2 — ajustes de orçamento e de acesso

## Implemented
- **Senha com olho**: `Input` prop `password` (eye/eye-off, testID `<id>-toggle`). Used in login, PasswordForm, criar-conta.
- **Reinício ao mudar entrada/desconto**: `Params.set(params, reset)`; FIN_KEYS = entrada_valor/entrada_tipo/desconto_valor/desconto_tipo (+ atalhos). `orcamento/novo` applies `FIN_DEFAULTS` + `prazo = regras.prazo_max || 180`, clears `plano_id`/`res`, toast "Condições recalculadas com a nova entrada/desconto" (throttled 2.5 s). Proposta has no editable params in web/mobile (takes the orçamento's cenário), so the rule is covered through the orçamento.
- **Vencimentos**: "1º vencimento (data livre)" DateInput with `min = today`; Select "Dia dos demais vencimentos" from `lot.regras.dias_vencimento` (Botânico 5/10/18/24, Unique 5/6/9/25; empty = 01–31). The backend generates the following installments on that day.
- **Calendário**: `src/components/DatePicker.tsx` `CalendarButton`: Android `DateTimePickerAndroid.open`, iOS inline picker in a Sheet with Confirmar, web uses a JS month grid (disables days outside min/max/allowedDays). `DateInput` still accepts typing and shows an inline error (`<id>-error`) for blocked dates.
- **Composição dos pagamentos**: `Composicao` in CalcResult (testIDs composicao-card/-loteadora/-imobiliaria/-subtotal/-total, `-divisao` for the internal split). Shown in orçamento, orçamento detail and proposta (compact).
- **Memória Unique**: lines that already start with "N." from the backend are shown as is; other engines are still numbered by the app.
- **Manter conectado**: checkbox on login (checked by default). `api.ts` keeps token/refresh in memory; persists to SecureStore (`cv_token`, `cv_refresh`) only when the session is persistent. On 401, it refreshes once through `/auth/refresh` (shared promise, rotation) and retries. Password never stored.
- **Biometria (native)**: `src/bio.ts` + `src/components/Biometria.tsx`. On enable: LocalAuthentication confirm → POST `/auth/biometria-nativa/register` → `{credential_id, secret}` stored in SecureStore `cv_bio`. Login: confirm → POST `/auth/biometria-nativa/login` (secret rotated each use) → normal session (manter=true). After 3 failures (module-level counter) the button hides and the user must use e-mail/senha. Logout doesn't touch `cv_bio`. The offer sheet appears after a password login (in tabs layout) unless the user already has it or chose "Agora não" (`cv_bio_no_<uid>`). In Meu perfil: on/off toggle + device list (`/auth/webauthn/devices`, shared with web passkeys) with remove.
- **Admin**: user sheet → "Remover biometrias e encerrar sessões" (`/users/{id}/encerrar-acessos`); Configurações › Geral › Sessão e acesso (`/settings/sessao`).

## Backend (additive only)
- `routes_auth.py`: `POST /api/auth/biometria-nativa/register` (auth) and `POST /api/auth/biometria-nativa/login` (public). Records go in `webauthn_credentials` with `kind: "nativo"`, `secret_hash` (sha256), base64url `credential_id`, so the existing device list, device delete and admin "encerrar acessos" already cover them.

## Fixes along the way
- auth: `meta` is set before `user` (on direct deep-link loads, screens using meta.role_label crashed); usuarios uses optional chaining.
- Inputs with a right-side button get `minWidth: 0` so half-width date fields don't overflow on web.

## Testing (screenshot tool, admin@luhimoveis.com.br)
- Eye toggle; login with manter → reload keeps the session; a corrupted access token refreshes on its own; without manter → reload goes back to login; logout clears the tokens.
- Unique C01 L17, entrada 8 %: toast shown; dias select = 05/06/09/25; calendar picks a date; a past date typed is rejected; Composição URBA 8.999,70 + 180 × 2.511,65 / Imobiliária 14.999,50; memória steps 1–7 (Caso 1 values match).
- Configurações prazo saved; admin encerrar acessos on a temp user; native device list + removal (device registered via curl).
- Native biometric prompt can't run in web preview. The backend register/login/rotation was verified with curl.
- Cleanup: temp user, test sessions, credentials, audit entries and challenges were removed. Only the admin is left, and there are still 4 published tables.

## Dependencies
- expo-local-authentication ~58.0.2, @react-native-community/datetimepicker 9.2.1

## Known / deferred
- `expo export` Hermes binary issue in the container is unchanged (see iteration 1).
- Biometrics need a real device or dev build; Face ID needs NSFaceIDUsageDescription (added).
