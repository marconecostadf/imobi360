# Mobile Iteration 39 — ETAPA 2 (Pedido B): aprovação de propostas, parcelas editáveis, Minhas Vendas, extrato, boletos, contas a pagar

## Web → mobile mapping
| Web | Mobile | Endpoints |
|---|---|---|
| components/ParcelasImob.jsx | src/components/ParcelasImob.tsx (isImob, redistribuir, difImob, parteImob, ParcelasImob) | params.parcelas_imob in /calc, /propostas/validar, /propostas, PUT /propostas/{id} |
| pages/Orcamento.jsx (ParcelasImob below CalcResult) | app/orcamento/novo.tsx | save blocked when difImob ≠ 0 (also server `res.erros`) |
| pages/Propostas.jsx Nova | app/proposta/nova.tsx | button "Enviar para aprovação" (or "Aprovar e emitir (venda)" with propostas.decidir); toast by returned status; parcelas_imob reset when cliente/orçamento/cenário/lote changes |
| Propostas.jsx Detalhe (Decisao, Ajuste, retirar) | app/proposta/[id].tsx + src/components/PropostaDecisao.tsx | POST /propostas/{id}/decisao {acao aprovar/devolver/recusar, motivo}, POST /propostas/{id}/retirar, PUT /propostas/{id} |
| ST/stTone | src/components/financeiro/consts.ts PROP_ST/PROP_TONE (re-exported by (tabs)/propostas.tsx) | — |
| pages/MinhasVendas.jsx | app/minhas-vendas.tsx + src/components/financeiro/ParcelaImob.tsx (Contato, ParcelaImob) | GET /minhas-vendas, GET /vendas/{id}, GET /parcelas/{id}/pix, GET /parcelas/{id}/linha-digitavel, POST /parcelas/{id}/envio |
| pages/MeuExtrato.jsx | app/meu-extrato.tsx | GET /meu-extrato |
| pages/BoletosAGerar.jsx | app/boletos.tsx | GET /boletos-a-gerar, POST /boletos/solicitar, POST /boletos/decidir, PUT /parcelas/{id} |
| pages/ContasPagar.jsx (Lançamentos, Lote do dia, Histórico, Atrasadas) | app/contas-a-pagar.tsx + src/components/financeiro/Contas.tsx | GET /comissoes, /comissoes/exportar, /lotes/preview, POST /lotes, GET /lotes, POST /lotes/{id}/aprovar, DELETE /lotes/{id}, /lotes/{id}/exportar, /comissoes/atrasadas |
| Layout NAV | app/(tabs)/mais.tsx | Minhas Vendas + Meus Boletos e Comissões (vendas.minhas), Boletos a Gerar (boletos.solicitar/aprovar), Contas a Pagar (comissoes.gerenciar) |

## Details
- ParcelasImob mobile: values edited as text with comma; commit on blur/submit → redistributes the following non-edited installments; edited rows amber; "Redistribuir igualmente"; red difference text; readOnly list in proposta detail when parcelas_imob exist.
- Proposal statuses: Aguardando aprovação, Em ajuste (motivo shown; corretor gets "Corrigir e reenviar"), Venda – proposta emitida, Cancelada (motivo = recusa). Corretor: "Cancelar envio para corrigir"; never sees decision/emit. Decider: Aprovar e emitir / Devolver / Recusar (Sheet with required motivo) + Cancelar proposta; Envio shows "Disponível após a aprovação do gerente".
- Minhas Vendas: product groups with qty/value, filters (De/Até dd/mm, Status, Limpar), WhatsApp + call icons next to the client (list and detail), read-only detail Sheet (imobiliária installments with 6 icon actions only when boleto_gerado/vencido; "Aguardando geração de boleto"; "Paga em dd/mm/aaaa"; loteadora read-only; plano; documentos; histórico incl. envios).
- Contas a Pagar mobile: Lançamentos (filters função/status/pessoa/produto/venda/período, totals por status/função/pessoa, Excel/PDF), Lote do dia (date, pendências panel + "Revisei", per-person bruto/nota/retenções/líquido, item checkboxes, Fechar lote), Histórico (export, Aprovar, Desfazer), Comissões em atraso.

## Web-only (by design)
- Contas a Pagar › Parâmetros (config/financeiro), lote payment: "Comprovante do lote"/"Anexar comprovante" and "Pagar via Pix Asaas".
- Integrações (Asaas/push keys, test, sync, log), Regras de comissão por produto (RegrasComissao), Histórico/config de extração already partly in Configurações.

## Verified (390px)
- Test corretor (temporary): menu shows only Minhas Vendas + Meus Boletos e Comissões. Proposta from orçamento Botânico 01/02 with intermediação 5x (R$ 10.240,09): 1ª=500 → 2435,02×3 + 2435,03; 2ª=1500 → 2746,70/2746,70/2746,69; 5ª=100 → "Diferença de R$ 2.646,69 a menos…" + button disabled; Redistribuir resets. Exact 4.500 example verified with the same function in node: 500|1000|1000|1000|1000 → 500|1500|833.33|833.33|833.34. Enviar para aprovação → Aguardando aprovação + banner; Cancelar envio → Em ajuste with motivo → Reenviar.
- Admin: list label; Devolver (motivo) → Em ajuste; Aprovar e emitir → "Venda – proposta emitida", 2 PDFs; Recusar (#35, motivo required) → Cancelada, lote 01/14 disponível. Boletos a Gerar: 5 parcelas aguardando → solicitar 2 → aprovar e gerar (Asaas sandbox) → Boleto gerado; Editar parcela (venc 20/01/2027); solicitar + Recusar → back to aguardando. Contas a Pagar: totals, liberadas filter, Excel 200 xlsx, Lote do dia 27/11 (pendência sem chave Pix), Fechar lote #5 → Aprovar → Desfazer.
- Corretor Minhas Vendas: group total, situação "em dia", WhatsApp client wa.me/5562999990004, detail statuses (Boleto gerado / Paga em 14/11/2026 / Aguardando…), loteadora 0 buttons, boleto PDF sandbox.asaas.com/b/pdf/…, linha digitável copied, WhatsApp message with boleto link + envio logged. Extrato totals Prevista R$ 4.336,15 / Liberada R$ 1.352,79.
- QR Code Pix: Asaas sandbox returns "Você não possui uma chave Pix cadastrada" (sandbox account without Pix key) → app shows the error toast; UI path (Sheet with QR image + copia e cola + copy) is wired as web.

## Cleanup
Asaas sandbox: 2 payments deleted (undoReceivedInCash first), customer cus_000009969713 deleted. DB: test corretor + sessions/tokens, cliente + 8 files, orçamento #203, propostas #34/#35, reservas, 7 fin_parcelas, 5 comissões, lote #5 (desfeito), 23 integracao_log, audit/activities/notifications of the test; counters propostas 33, orçamentos 202, lotes 4; Botânico 01/02 and Unique 01/14 disponível. Remaining new notifications/activities are the scheduled "Resumo do dia" (real).
