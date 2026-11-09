# Mobile Iteration 21 — Logotipo da LUH

## Implemented
- `src/components/LogoEmpresa.tsx` (new): mirrors web `Configuracoes.jsx` → Empresa logo card.
  - Preview / "Nenhum logotipo enviado", "Enviar logotipo" ↔ "Trocar logotipo", "Remover".
  - Accepts only PNG/JPG/WEBP ≤ 3 MB; otherwise shows "Formato não aceito. Envie PNG, JPG ou WEBP de até 3 MB." (inline + toast).
  - Native: choose Galeria or Arquivo; web: file picker.
  - Endpoints: `POST /api/settings/company/logo` (multipart field `file`), `DELETE /api/settings/company/logo`, reload `GET /api/settings/company`.
- `app/configuracoes.tsx`: Imobiliária tab renders `<LogoEmpresa>` only for `user.role === "ADMIN"`.

## testIDs
company-logo-card, company-logo-preview, company-logo-vazio, company-logo-erro, company-logo-enviar, company-logo-remover

## Verification
- 390px web preview as admin: invalid GIF and 3.2 MB file rejected with the exact message; small PNG uploaded → preview shown; Remover → empty state.
- Cleanup: settings.company.logo_id = null, test file records soft-deleted, logotipo audit rows deleted.

## Dependencies
None new (expo-image-picker, expo-document-picker already installed).

## Known issues
None.
