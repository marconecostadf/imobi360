# Mobile Iteration 5 — SDR, roleta, hierarquia, solicitação de orçamento

## Implemented
- /roleta (Roleta de leads): list, editor (nome, produto, ativa, membros via "Adicionar à roleta" + setas ↑↓ for order, qtd por vez padrão/por membro, prazo de aceite, perde a vez, dias, horário, fora do horário), Painel (polls 30s).
- /solicitacoes: indicators (tempo médio, fora do prazo, por SDR, por corretor), status columns as chips, cards, detail sheet with assumir / montar orçamento per lote / cancelar / orçamentos (PDF, WhatsApp cliente & corretor with editable text) / histórico.
- SolicitarOrcamentoBtn in lead detail, cliente, espelho lot sheet.
- WhatsApp access sharing (EnviarAcessoBtn) in Equipe and Usuários.
- Usuários parity: ADMIN may be superior; roles_ativos respected.

## Tested (screenshot tool, admin)
- Roleta create + painel; Usuários create SDR with ADMIN superior → cred sheet → WhatsApp link (api.whatsapp.com with 55 + phone + filled template); cliente → Solicitar orçamento → board → detail → Montar orçamento → saved → status "Em elaboração" and orçamento linked.
- All test data removed (user, cliente, roleta, solicitação, orçamento, notifications, password tokens, audit); counters orcamentos/solicitacoes reset to 0; 4 price tables kept.

## Known / deferred
- Roleta order uses arrows instead of drag-and-drop (mobile UX choice).
- Corretores-disponíveis list empty in this DB (only admin exists).
