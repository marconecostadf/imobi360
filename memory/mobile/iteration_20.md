# Iteration 20 — Itens 7–10 (checklist por produto, Clientes e Proprietários, Meu CRM, Minha Equipe)

## Implemented
- **Documentos exigidos** (`src/components/DocsExigidos.tsx`; loteamento tab `docs`, only leaf + `config.gerenciar`): toggles Necessário / Obrigatório (requires Necessário) / Cônjuge, estado civil chips (empty = all), add item, Salvar → PUT `/loteamentos/{lid}/documentos-exigidos {itens}`.
- **Clientes e Proprietários** (`app/pessoas.tsx`): one menu entry (`/pessoas`), filter chips `pessoas-filtro-{todos|cliente|proprietario|ambos}`, `PapelTag` (Cliente blue / Proprietário amber), search by name/CPF/phone. Deep link `/pessoas/:id` mapped in format.ts.
- **Person record** (`app/pessoa/[id].tsx`):
  - Tabs `pessoa-aba-cliente/proprietario` + `pessoa-ativo-papel` switch (toggles `tipos`, saved on Salvar).
  - Cliente tab: `produto-interesse-{id}` chips (GET /produtos minus "imoveis") → `produtos_interesse`; vínculos (orçamentos, propostas, compras) from GET /people/{id}/vinculos.
  - Proprietário tab: banco/Pix fields + imóveis vinculados.
  - Checklist: GET /documentos/checklist?produtos=…&estado_civil=…&pessoa_id=…; status pill `checklist-status-{id}` (Anexado / Dispensado / Pendente; obrigatório pendente red); empty state "Selecione o produto de interesse…"; `tipos_documento` feeds "Anexar sem IA".
  - CPF/CNPJ dedup: new record with 11/14 digits → GET /people-por-doc/{doc}; save 409 `cpf_existente` → sheet `cpf-existente-dialog` (abrir / abrir e ativar como … via POST /people/{id}/papel; invisible record → toast).
- **Pickers**: client pickers already `tipo=cliente`; imóvel owner picker now `tipo=proprietario`.
- **Meu CRM** (`app/meu-crm.tsx`, `src/components/crm/Detalhe.tsx`, `src/components/crm/Extras.tsx`):
  - Kanban: horizontal ScrollView with snap columns (width min(screen-56, 340)) + column chips with counts (tap scrolls). Cards: name, phone, product/tipo, último contato, próximo follow-up, follow-up dot (verde No prazo / amarelo Vence hoje / vermelho Atrasado), LeadTimer.
  - Detail sheet `crm-detalhe`: Ligar / WhatsApp / Novo orçamento / Converter em cliente; Situação select → POST /crm/leads/{id}/etapa (backend sets next follow-up); Registrar contato (canal, texto, próximo opcional); Ajustar follow-up; Agendar visita (date+time+local → POST /visita, etapa → Visita agendada) + "Remarcar ou cancelar na Agenda"; anotação + perfil (renda/entrada/região/finalidade) + tipo de imóvel; Encerrar with mandatory motivo (texto for "Outro"); histórico.
  - Encerrados (leads.gerenciar): filters motivo/corretor, painel por corretor, Reativar (corretor or roleta; 409 produto/perfil → "Atribuir mesmo assim").
  - Configurar (config.gerenciar): colunas + prazos, motivos (one per line), lembretes/antecedências → PUT /crm/config.
  - Equipe filter by corretor for managers.
- **Minha Equipe** (`app/equipe.tsx`): badges `equipe-incompleto-*`, `equipe-sem-produtos-*`, `equipe-sem-acesso-*`; button "Completar cadastro"; `AcessoPerfil` in the edit sheet (perfil chips → PUT /equipe/{id}/perfil-atendimento; Gerar acesso when acesso_pendente or no e-mail, enabled only with e-mail + WhatsApp → POST /equipe/{id}/gerar-acesso → credentials sheet). Reset senha hidden for brokers without access.
- **Leads**: "Tipo de imóvel de interesse" in the new-lead form (perfil warnings handled by the existing 409 produto_nao_atendido confirmation).
- **Proposta**: `prop-avisos-docs` banner for Necessário docs; Obrigatório missing docs arrive in `erros` (proposal blocked).

## Notes
- `/leads-corretores` lists only brokers; while none of the 11 brokers has access there's no one to reassign to, and roleta reactivation returns "Nenhuma roleta ativa para o produto; atribua a um corretor" (shown as toast).
- Test client, lead, agenda entry, activities, audit and notifications deleted from MongoDB; users (12) untouched; CRM config and documentos exigidos not saved during tests.
