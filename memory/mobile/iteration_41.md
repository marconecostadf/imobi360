# Mobile Iteration 41 — Versões do App, Sobre, Faixa de boas-vindas, Identidade visual, Primeiro acesso obrigatório

## Web → mobile mapping
| Web | Mobile | Endpoints |
|---|---|---|
| components/AvisoVersao.jsx | src/versao.tsx (APP_VERSAO = expo.version from app.json, PLATAFORMA android/ios/web, useVersao, AvisoVersao modal, baixar) mounted in app/_layout.tsx Gate | GET /app/versao?plataforma=&versao= (after mandatory screens), POST /app/versao/{id}/download → link |
| pages/Sobre (route /sobre) | app/sobre.tsx | GET /sobre |
| components/Marca.jsx | src/marca.tsx (useIdentidade cache, Logo escuro/icone with "L" fallback, publicFile) | GET /public/identidade, /api/public/files/{id} |
| components/BoasVindas.jsx | src/components/BoasVindas.tsx + Screen `banner` prop (src/ui.tsx) in (tabs)/index.tsx | meta.role_label |
| pages/CompletarCadastro.jsx (CompletarCadastro, EmAnalise) + CadastroCorretor ExtrasPrimeiroAcesso | app/completar-cadastro.tsx, app/em-analise.tsx, src/components/PrimeiroAcesso.tsx, CadastroCorretor `primeiroAcesso` | GET /me/cadastro-opcoes, POST /me/completar-cadastro, POST /me/photo |
| pages/AprovacoesUsuarios.jsx | app/aprovacoes-usuarios.tsx (menu tile, perm usuarios.aprovar) | GET /usuarios/aprovacoes, POST /users/{id}/aprovar|devolver|recusar, /users/options |

## Details
- Gate: hold screen from `user.cadastro_status` (senha → trocar-senha, completar → completar-cadastro, analise → em-analise); every other route redirects back (backend also 403s).
- Version: mobile sends its app.json version on every platform (web preview included, so the notice can be tested); optional → "Lembrar depois" (session), obrigatória/below versão mínima → full-screen "Atualize o app para continuar" without dismiss. Android/iOS "Baixar" registers the click and opens the Drive direct link; web "Atualizar agora" reloads.
- Sobre: logo, app name, version in use + publication date, situação (App atualizado / Nova versão X – publicada em dd/mm/aaaa + Baixar), notes, plataforma (Android/iOS/Web/PWA), imobiliária (razão social, CNPJ, CRECI, endereço), suporte WhatsApp/e-mail buttons, Termos/Privacidade (configured URL or `${BASE}/termos|privacidade`), user + perfil. Menu: "Sobre" tile + footer "versão X"; Meu perfil: "Sobre o app".
- Banner: #0D3B2A full-width band behind the status bar (paddingTop = safe-area inset), "Olá, {primeiro nome}" (ADMIN without name → Administrador), perfil, today's date (amber), dark logo + bell/avatar at right; dashboard content starts below.
- Identity: AuthShell (login/trocar-senha/completar/análise), dashboard band, Sobre and version notice use the configured logos.
- First access extras: e-mail, perfil de atendimento chips (tipos_imovel), Pix tipo/chave/titular/CPF-CNPJ (backend checks owner), optional photo, Termos/Privacidade checkbox; prefilled from user; "Faltam: …" list; devolvido reason banner; submit label "Enviar para aprovação" / "Salvar e continuar". Em análise: manager contact (+ WhatsApp), Verificar novamente, Sair.

## Web-only (by design)
- Versões do App management (cadastro, Testar link, publicar/suspender, Avisar usuários/Reavisar, painel de atualizações).
- Configurações › Identidade visual upload/recorte/restaurar/histórico and Configurações › Sobre (suporte, termos).

## Verified (390px)
- Test version 1.1.0 (opcional, perfis ADMIN/CORRETOR) inserted as publicada: notice "Nova versão 1.1.0 disponível · Versão 1.1.0 – publicada em 14/11/2026 · você usa a 1.0.0", notes, Atualizar agora + Lembrar depois; Sobre shows the same + Web/PWA, empresa, user. Versão mínima 1.1.0 → "Atualize o app para continuar", no dismiss.
- Temp logo upload → login (auth-logo), band and notice render the image; restored afterwards.
- Band: "Olá, Administrador · Administrador · Sábado, 14 de novembro", 390×140 from y=0.
- Test corretor: temp password → trocar-senha → completar (prefilled name/CPF/e-mail/titular; Faltam list; /espelho redirects back; CEP 75113-090 → Rua Dona Terezona, Anápolis) → Enviar → em-análise. Admin Aprovações: card data, Devolver (motivo) → user sees reason banner, fixes CRECI, resends → Aprovar without superior for Corretor shows backend error "Defina o superior" (as web); approved as Gerente → user lands on dashboard "Olá, TESTE · Gerente".

## Cleanup
Test version + downloads, temp logo files (company logo fields + logo_historico restored to none/[]), test user + 1 password token + 5 sessions, 5 audit, 4 notifications, 4 activities, admin app_versao fields set by the test. Final: users 13, notifications 235, activities 223, audit 1569, app_versoes 0. No real user's cadastro_status touched.
