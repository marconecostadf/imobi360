# Mobile Iteration 8 — Comprovante de estado civil no checklist

## Implemented
- Checklist de documentos (person form) is backend-driven (same as web PessoaForm.jsx):
  - load(): `checklist_documentos` destructured out of GET /people/{pid} → `ckl` state (never in save body; verified PUT body has no checklist_documentos).
  - useEffect on `p.estado_civil` → GET /documentos/checklist {estado_civil, pessoa_id ('' for new)} → itens.
  - Row = item + descricao + nota; ok = item.ok || allDocs (saved + pending AI) tipo ∈ item.aceita. (Web only uses the aceita match; mobile also honours ok per spec.)
- New doc tipos in the shared DOCS list (AI reader + manual attach picker).

## Backend rules (observed, unchanged)
- Solteiro(a) → "Certidão de nascimento", condicional, nota "Exigida para Unique, Vale do Sol e Reserva do Vale (não exigida no Botânico)".
- Casado(a) → "Certidão de casamento"; Divorciado(a) → "Certidão de casamento com averbação do divórcio" (aceita "Certidão de casamento com averbação"); empty estado civil → no estado-civil row.
- motores (loteamentos) come from pessoa_id/loteamento_id; [] for a person without reservas/propostas.

## Tested (screenshot tool, 390px, admin)
- Temp person Solteiro + API-attached "Certidão de nascimento" → row ✓ with descricao + nota.
- Live change (unsaved): Divorciado → averbação, pendente; Casado → casamento, pendente; back to Solteiro → ✓.
- Picker shows the 8 tipos incl. the 3 new ones. Save as Divorciado → PUT without checklist_documentos, row stays averbação/pendente.
- Not tested: uploading through the app's file picker with a new tipo (same upload code path as before; tipo comes from the picker).

## Cleanup
- Deleted temp person "TESTE Checklist Mobile" + its file record, activity, audit, notification. 8 demo leads (demo_teste) kept; 4 price tables kept; 0 people.
