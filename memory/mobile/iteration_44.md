# Iteration 44 — Nova rodada PARTE 1 (items 5, 8, 10, 6, 3, 4, 9) mirrored in mobile

## Built
- **Imóveis (5)**: app/imoveis.tsx tabs Carteira / Meus imóveis / Imóveis a aprovar (count, only with imoveis.aprovar), GET /imoveis?escopo=…; card badges `imovel-status-*` + `imovel-pub-*` (Aguardando aprovação / Devolvido para ajuste / Recusado); inline load error. app/imovel/[id].tsx: publicacao_label in subtitle, aviso banner (motivo, por, aguardando gerente), Aprovar / Devolver para ajuste / Recusar (Sheet with required motivo) → POST /imoveis/{id}/publicacao {decisao, motivo}; "Salvar e reenviar" for captador on ajuste/recusado; inline `imovel-save-error`. ImovelFotos: per-file failures collected → `imovel-foto-erro` banner (imóvel stays saved).
- **Clientes (8)**: Select gained `search` per option + `searchable` (accent-insensitive name, digits for CPF/phone, count). New src/components/ClienteSelect.tsx (`ClienteSelect`, `clienteOpts`) using backend `rotulo`; "Novo cliente" → /pessoa/novo?tipo=cliente&retorno=1 → on save emits `emitClienteCriado(id)` (src/hooks.ts) + router.back(); picker selects it, `useClientes` reloads. Applied: proposta nova, orçamento novo, reservar/vincular (Lots, novo=false), CardEnvio, imóvel card + proprietário picker, Solicitar orçamento ao SDR, Mensagens (Destinatarios search by name/CPF/phone).
- **Memória de cálculo (10)**: block deleted from src/components/CalcResult.tsx (STEP/memPlano/mono removed); CRI note kept as `calc-cri` (non-compact), like web.
- **Checklist (6)**: src/components/PropChecklist.tsx — `PropChecklist` (Lembrete: solicitar … / Anexado) replaces avisos banner in proposta nova; `DocsPendentes` on proposta detail while aguardando_aprovacao/em_ajuste.
- **Lead próprio + plantão (3, 9)**: src/components/NovoLead.tsx (moved from leads.tsx): proprio → origem "Captação própria do corretor"/"Plantão – {local}", observações, "Lead do plantão" toggle → GET /leads/plantao-hoje, local select, visita agora/agendar (DataHora + local)/sem, observação, "Salvar e cadastrar outro"; web toast texts; inline `lead-save-error`. Only nome+telefone (+local when plantão) required.
- **Transfer (4)**: Consulta rows tag `lead-proprio-*`; non GERENTE/ADMIN (SDR, supervisor) get a lock instead of checkbox for proprio leads + `leads-proprios-aviso`; select-all ignores locked.
- **Por plantão**: src/components/PainelPlantao.tsx (GET /leads-plantao-painel, de/até), tab `tab-leads-plantao` (tabs now in horizontal Chips).
- Config: Toggle `cfg-timer-lead-proprio` (ConfigExtra leads), imóvel approval label renamed like web.

## Verified at 390×844 (temp users from seed_teste_escala.py)
- Ana (CORRETOR): lead próprio → "Lead cadastrado e atribuído a você (lead próprio, sem timer)"; plantão (not escalada → choose local) visitou agora + Salvar e cadastrar outro → "· visita registrada", form reset; agendar 20/11 10:30 → "· visita agendada" (save disabled until date+time); own dup → "Você já tem este lead cadastrado (…)"; Bruno dup → "Este lead já está cadastrado com outro corretor. O gerente foi avisado…" (no data).
- Admin: 3 próprio tags, bulk transfer 2 → Bruno with motivo ("2 lead(s) atribuído(s)"); Por plantão 2 rows (Leads/Visitaram/Agendadas). Supervisor: 1 lock + aviso.
- Imóveis: Ana Meus imóveis 2× "Aguardando aprovação"; blank save → inline error; admin "Imóveis a aprovar (2)", aviso "aguardando TESTE – Gerente Gil", Devolver (motivo required) → Ana sees "Devolvido para ajuste — motivo …" + "Salvar e reenviar"; Aprovar → count cleared.
- Picker: rótulos alphabetical; search CPF/phone/"alvaro" (accent) works; Novo cliente returns selected.
- Proposta: 7 pending (obrigatório) docs → "Lembrete: solicitar …", validação ok, Enviar para aprovação worked (#39); admin detail shows Documentos pendentes + Aprovar e emitir/Devolver/Recusar.
- Memória: Novo orçamento Botânico, Unique, Mirante, Vista, Vale do Sol E1/E2 + proposta detail: no `calc-memoria`, no "Memória de cálculo" text. Brisas/Casas do Vale/GARDEN have no lots in preview (same component); imóveis de terceiros don't use CalcResult.

## Cleanup (by id only)
- 6 TESTE users, their 15 sessions (+4 admin sessions matched by my login timestamps), 3 leads, 2 agenda, 2 imóveis, 4 clients, proposta #39 + reserva, lot Q01 L02 restored from snapshot, counter propostas 39→38, 23 notifications / 14 activities / 14 audit tied to those ids.
- NOT touched: another agent was testing concurrently (TEST_I43UI Corretor user, TEST_I43UI leads, TEST_I43 people/autocadastros, files, their notifications).

## Notes
- DocsExigidos text (web and mobile) still says "Obrigatório = bloqueia a proposta" though it no longer blocks (web not changed; mirrored).
- Raw `npx eslint` shows react-compiler style rules (setState in effect etc.) project-wide; tsc clean; lint tool clean.
