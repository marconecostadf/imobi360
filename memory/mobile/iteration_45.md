# Iteration 45 — Nova rodada PARTE 2 (items 1, 2, 7, 12 + logo from item 11)

## DB check
- LUCIANA ALENCAR VENANCIO (luhimoveis@gmail.com) present: GERENTE, active, approved. Not touched.

## Built
- Item 1: "Transformar em cliente" on lead detail and Meu CRM detail. It opens /pessoa/novo?lead= prefilled, with banner `pessoa-lead-origem`. Meu CRM detail has "Ver cliente"; the CRM card shows a CLIENTE badge `crm-card-cliente-*`. New cliente form: `BuscarLead` (GET /leads-conversao; converted leads disabled with "já é cliente"). On create, a duplicate check (GET /people-duplicados) opens `pessoa-duplicado-sheet` with "Abrir cadastro existente" or "Abrir e vincular o lead" (POST /leads/{id}/vincular-cliente). It is hidden when the existing CPF dialog is open. Client file: `LeadHistorico` (GET /people/{id}/lead-historico).
- Item 2: `AutoLinkBtn` (POST /autocadastros, opens whatsapp_url) on client form (nome+telefone or lead), client file (pessoa_id), lead detail and CRM detail. New screens: app/autocadastros.tsx (status chips, default Recebido) and app/autocadastro/[id].tsx (editable dados/cônjuge/endereço, docs, "Validar e cadastrar" → pessoa, "Devolver ao cliente" with motivo → WhatsApp). Menu entry "Autocadastros" (pessoas.editar); notification links mapped.
- Item 7: `DocsLote` in the client file: gallery multi, repeated camera shots and PDFs queued, then POST /documentos/lote (sugerir_ia). Each document has a thumbnail, "IA sugere" confirm, Tipo and De quem é pickers (PUT), Adicionar página, Substituir and Excluir, plus a "Tipo não informado" banner. ("/ler" isn't wired; the AI suggestion arrives with the batch upload.)
- Item 12: `EquipeAcessos` = Minha Equipe tab "Acessos e primeiro login" (usuarios.gerenciar). Status filter chips with counts, individual send, "Acesso já ativo" + "Reenviar passo a passo" (so_passo), bulk "todos_pendentes" behind a confirm. A result sheet has one "Abrir WhatsApp" per broker.
- Item 11: Logo falls back to /api/public/logo (/api/public/icone for the icon), then to the "L" seal.

## Verified at 390×844 (seed_teste_escala users)
- Ana: Transformar em cliente → prefilled → saved (lead convertido, cliente_id). Client file shows history, link button, docs (2 batch docs; classified one → "Classificado: RG/CNH", warning count 2→1). Buscar lead shows "já é cliente". Duplicate CPF → existing-CPF dialog.
- Autocadastros: 2 recebidos; Devolver (motivo) → toast + WhatsApp opened; Validar after editing profissão → pessoa created with the corrected value; the lead history shows the link event.
- Admin Acessos: filters with counts (18 total). Fictitious Carla: Não enviado → Enviar → "Enviado", logged "por Administrador LUH (WhatsApp)". Fictitious Ana: Aprovado → "Acesso já ativo" + Reenviar passo a passo → result with Abrir WhatsApp. No real broker was sent anything; bulk was never pressed.
- Meu CRM card shows CLIENTE.

## Cleanup (ids only)
- 6 users, 9 sessions (incl. 2 admin sessions from my logins), 2 leads, 2 people, 2 autocadastros, 2 files, 3 activities, 6 audit, 4 notifications.
- 2 tiny PNG blobs remain in object storage (central-vendas-luh/pessoas/4a0b8818…/). Their DB records are deleted and nothing references them.
- Test-seed pitfall: users.perfil_atendimento must be a list (["Todos"]); a string crashes Minha Equipe.
