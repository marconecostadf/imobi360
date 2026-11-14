# Mobile Iteration 38 — Ícones de foto, PDF e imagem sem descrição (espelho do web)

## Request (verbatim)
"aonde tiver icone de foto, pdf e imagem, coloque so os icones sem descrição, centralizados e justificados"

## Change
- `src/ui.tsx` Btn: new `iconOnly` prop → hides the text, keeps `label` as `accessibilityLabel` (+ `accessibilityRole="button"` on every Btn), style `btnIcon` (min 48×48, icon centered, no gap).
- Applied (icon-only, rows share width evenly / standalone 48×48):
  | Screen | Buttons |
  |---|---|
  | app/orcamento/[id].tsx | PDF, Imprimir, Compartilhar PDF (3 equal flex cells, 114px each at 390) |
  | app/solicitacoes.tsx | PDF of each orçamento (ghost, 48×48) |
  | src/components/CardEnvio.tsx (Loteamento › Card) | Baixar imagem (48×48 next to "Copiar") |
  | src/components/Imovel.tsx (Imóvel › Fotos) | Enviar fotos → Camera icon (web uses Camera) |
  | src/components/escala/Geral.tsx | Compartilhar PDF, now on the "Limpar filtros" row (right) |
  | src/components/LeadWhatsApp.tsx | Arquivo / Prints / Foto (3 equal cells) |
  | src/components/mensagens/Fotos.tsx | add-photo tile now Camera icon (was already icon-only + label) |
- Kept text: Extração Excel/CSV/PDF (formats), Novo orçamento "Imprimir" (web keeps text, no icon), Emitir proposta, document upload "Foto ou arquivo" (web unchanged), proposta document rows (names needed).
- Parity fix found during verification: Solicitações PDF button depended on `o.public_token`, which the backend never sets → button never appeared. Now always shown and opens `/orcamentos/{id}/pdf` (authenticated), exactly like web `openBlob`.
- Mobile has no public quote page (PublicOrc is web-only).

## Verified (admin, 390px)
- Orçamento #203 detail: 3 icons 114×48, aria PDF/Imprimir/Compartilhar PDF; each opens `/orcamentos/{id}/pdf` → 200 application/pdf.
- Solicitação #1 detail: PDF icon 48×48 → 200 application/pdf.
- Loteamento Unique › Card: Copiar text + image icon 48×48; on web shows the "use o print da tela" toast (native shares the PNG; unchanged).
- Imóvel › Fotos: camera icon 48×48 → file chooser → photo uploaded (PRINCIPAL).
- Escala › Geral: PDF icon right of Limpar filtros → /api/escala/geral.pdf 200 application/pdf.
- Leads › Criar lead a partir do WhatsApp: 3 icons 111×48, Prints → chooser → t.png listed.
- Mensagens › Nova: camera tile aria "Adicionar foto".

## Cleanup
Test cliente, solicitação #1 (counter → 0), orçamento #203 (counter → 202), imóvel + its photo file record, 3 audit / 3 activities / 3 notifications deleted. Final: orçamentos 0, solicitações 0, imóveis 0, people 0, users 13, leads 1 (MARCONE COSTA), mensagens 6, audit 1416, activities 620, notifications 194, files 45; lote 01/14 disponível.
