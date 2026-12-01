# Correções da entrada do Botânico (para aplicar no Emergent)

Cole este texto no chat do Emergent. As mesmas mudanças estão no PR #1 do GitHub (marconecostadf/imobi360, branch claude/project-thread-n542qy).

## O que mudar

1. **Parcelamento manual ao trocar a entrada** (web `frontend/src/pages/Orcamento.jsx` e app `mobile/app/orcamento/novo.tsx`): quando a entrada ou o desconto mudam (bloco que aplica DEFAULTS / FIN_DEFAULTS), limpe também `parcelas_imob` e `parcelas_lot` (defina como `undefined`). Assim o parcelamento manual é refeito com o valor novo: no Botânico, o GRUPOCAP fica com 1,5% para entrada de 6% e 3,5% para entrada de 8%.
2. **Parcelas de 1 a 6** (GRUPOCAP e imobiliária, no Botânico):
   - Backend `backend/calc.py`, em `calc_botanico`: a quantidade de parcelas da GRUPOCAP e da intermediação deve ficar entre 1 e 6. Um valor negativo ou acima de 6 gera um erro "Parcelas da X: informe de 1 a 6."; vazio ou 0 conta como 1 parcela. Em `DEFAULT_RULES["botanico"]`, `max_parc_intermediacao` passa a ser 6.
   - Backend `_parcelas_edit`: no Botânico, o parcelamento manual com mais de 6 parcelas gera erro.
   - Tela (web e app): "Parcelas GRUPOCAP" deixa de ser campo livre e vira uma lista de 1 a 6. A lista "Qtd. de parcelas da intermediação" também vai só de 1 a 6.
   - No parcelamento manual (componente ParcelasImob, web e app), a lista "Parcelar em" vai de 1 a 6 no Botânico (quando as regras têm max_parc_*). Nos outros loteamentos continua até 12.
3. **Sem o "x"**: as opções dessas listas aparecem como "1", "2" … "6", e não como "1x", "2x".
4. **Entrada em R$ igual ao % marcado** (web `Orcamento.jsx` e app `mobile/src/components/Params.tsx`): no Botânico, ao trocar a entrada de % para R$, use o valor da entrada já calculada (`res.entrada.total`). Exemplo: 6% = R$ 8.269,64. A base da conversão entre % e R$ passa a ser `res.valor_final`, o valor apurado com Black Friday e descontos de tabela, e não mais `valor_base − desconto_negociado`. Hoje a conversão sai com R$ 2.100 a mais, que são 6% dos R$ 35.000 da Black Friday.
5. **Destacar o atalho 6% / 8% em uso**: o botão do % atual fica preenchido (web com `bg-primary text-primary-foreground`, app com `<Chip active>`). O % atual é o digitado no modo %, ou então `res.entrada.pct` (entrada no padrão ou em R$).

## Patch completo (git diff)

```diff
diff --git a/backend/calc.py b/backend/calc.py
index fefe290..68dca03 100644
--- a/backend/calc.py
+++ b/backend/calc.py
@@ -258,6 +258,22 @@ def _indice(regras):
 
 
 # ---------------- BOTÂNICO ----------------
+MAX_PARC_ENTRADA_BOTANICO = 6  # GRUPOCAP e imobiliária: de 1 a 6 parcelas
+
+
+def _qtd_parc_entrada(p, chave, max_regra, rotulo, err):
+    """Quantidade de parcelas da entrada: só positiva, de 1 até 6 (ou o máximo menor da regra)."""
+    lim = max(1, min(int(float(max_regra or MAX_PARC_ENTRADA_BOTANICO)), MAX_PARC_ENTRADA_BOTANICO))
+    v = p.get(chave)
+    try:
+        n = int(float(v)) if v not in (None, "", 0, "0") else 1  # vazio/0 = 1 parcela (comportamento antigo)
+    except (TypeError, ValueError):
+        n = 1
+    if n < 1 or n > lim:
+        err.append(f"Parcelas da {rotulo}: informe de 1 a {lim}.")
+    return max(1, min(n, lim))
+
+
 def calc_botanico(lot, regras, p):
     hoje = parse_date(p.get("data_base")) or date.today()
     mem, alert, err = [], [], []
@@ -273,8 +289,8 @@ def calc_botanico(lot, regras, p):
     sig = regras.get("loteadora_sigla", "GRUPOCAP")
     mem.append(f"Divisão da entrada: intermediação imobiliária = {pct(regras.get('intermediacao_pct', 4.5))} × {brl(final)} = {brl(inter)}; {sig} = {brl(entrada)} − {brl(inter)} = {brl(grupocap)}")
     div = {k: r2(final * float(regras.get(k, 0)) / 100) for k in ("div_corretor_pct", "div_imobiliaria_pct", "div_gerente_pct")}
-    q_l = min(int(p.get("parc_loteadora_qtd") or 1), int(regras.get("max_parc_loteadora", 6)))
-    q_i = max(1, min(int(p.get("parc_inter_qtd") or 1), int(regras.get("max_parc_intermediacao", 8)), 8))
+    q_l = _qtd_parc_entrada(p, "parc_loteadora_qtd", regras.get("max_parc_loteadora"), sig, err)
+    q_i = _qtd_parc_entrada(p, "parc_inter_qtd", regras.get("max_parc_intermediacao"), "intermediação", err)
     partes = [
         {"nome": sig, "valor": grupocap, "extenso": extenso(max(grupocap, 0)),
          "parcelas": parcelas(max(grupocap, 0), q_l, pv, p.get("tipo_pagamento_loteadora") or "Boleto", dia=dia)},
@@ -922,10 +938,13 @@ def parte_loteadora(partes, regras):
     return max(cands, key=lambda x: len(x["parcelas"]), default=None)
 
 
-def _parcelas_edit(res, parte, ps, rotulo):
+def _parcelas_edit(res, parte, ps, rotulo, max_qtd=None):
     """Parcelas editadas pelo usuário: soma deve bater com a parte."""
     if not ps or not parte:
         return
+    if max_qtd and len(ps) > max_qtd:
+        res["erros"].append(f"Parcelas da {rotulo}: no máximo {max_qtd}.")
+        res.setdefault("erros_parcelas", []).append(res["erros"][-1])
     soma = r2(sum(float(x.get("valor") or 0) for x in ps))
     dif = r2(soma - parte["valor"])
     n0 = len(res["erros"])
@@ -1008,8 +1027,9 @@ def calcular(motor, lot, regras, p):
         regras = {**regras, **SEM_DESC_TABELA}
     res = fn(lot, regras, p)
     partes = res["entrada"]["partes"]
-    _parcelas_edit(res, next((x for x in partes if is_imob(x.get("nome"), regras)), None), p.get("parcelas_imob"), "imobiliária")
-    _parcelas_edit(res, parte_loteadora(partes, regras), p.get("parcelas_lot"), "loteadora/construtora")
+    mx = MAX_PARC_ENTRADA_BOTANICO if motor == "botanico" else None
+    _parcelas_edit(res, next((x for x in partes if is_imob(x.get("nome"), regras)), None), p.get("parcelas_imob"), "imobiliária", mx)
+    _parcelas_edit(res, parte_loteadora(partes, regras), p.get("parcelas_lot"), "loteadora/construtora", mx)
     if motor == "unique":
         _alinhar_imob_unique(partes, regras, fmt_d(hoje))
     res["entrada"]["quadro"] = quadro_entrada(motor, res, regras, fmt_d(hoje))
@@ -1040,7 +1060,7 @@ DEFAULT_RULES = {
         "desconto_campanha_validade": "", "taxa_mensal_pct": 0.6, "taxa_anual_pct": 7.2, "anual_pct": 20, "anual_base": "valor_apurado",
         "entrada_padrao_pct": 8, "atalhos_entrada": [6, 8], "entrada_min_pct": 6, "planos": [60, 190, 228], "prazo_max": 228,
         "anual_mensal_qtd": 216, "anual_qtd": 18, "intermediacao_pct": 4.5, "div_corretor_pct": 2.5, "div_imobiliaria_pct": 1.5, "div_gerente_pct": 0.5,
-        "max_parc_loteadora": 6, "max_parc_intermediacao": 8, "indice": "INCC", "periodicidade_correcao": "anual", "projecao_indice_pct": 5.0},
+        "max_parc_loteadora": 6, "max_parc_intermediacao": 6, "indice": "INCC", "periodicidade_correcao": "anual", "projecao_indice_pct": 5.0},
     "reserva_vale": {
         "dias_vencimento": [], "gestora_nome": "IDEAL", "taxa_mensal_pct": 0.5, "taxa_anual_pct": 6.16778, "anual_pct": 28, "anual_base": "saldo_apos_entrada",
         "entrada_padrao_pct": 10, "entrada_min_pct": 10, "planos_sem_juros": [12], "planos": [24, 36, 48, 60, 84, 120, 180, 240], "prazo_max": 240,
diff --git a/frontend/src/components/ParcelasImob.jsx b/frontend/src/components/ParcelasImob.jsx
index a94c6a2..6a31a37 100644
--- a/frontend/src/components/ParcelasImob.jsx
+++ b/frontend/src/components/ParcelasImob.jsx
@@ -10,6 +10,12 @@ export const isImob = (nome, regras) => {
   const n = (nome || "").toLowerCase();
   return (n.includes("imobili") || n.includes("intermedia") || n.includes("luh")) && !n.includes("ideal");
 };
+/** Máximo de parcelas no parcelamento manual: Botânico (tem max_parc_*) vai de 1 a 6; demais até 12. */
+export const maxParcelas = (regras, tipo = "imob") => {
+  if (regras?.max_parc_loteadora == null && regras?.max_parc_intermediacao == null) return 12;
+  const m = Number(tipo === "imob" ? regras.max_parc_intermediacao : regras.max_parc_loteadora) || 6;
+  return Math.max(1, Math.min(6, m));
+};
 const r2 = (x) => Math.round((x + Number.EPSILON) * 100) / 100;
 const iso = (br) => (br && br.includes("/") ? br.split("/").reverse().join("-") : br);
 
@@ -74,7 +80,7 @@ export default function ParcelasImob({ res, regras, value, onChange, readOnly, t
         <p className="text-sm font-semibold">{/^parcelas/i.test(parte.nome) ? parte.nome : `Parcelas da ${parte.nome}`} — {brl(parte.valor)} {iguais && lista.length > 1 && <span className="font-normal text-muted-foreground">({lista.length} × {brl(lista[0].valor)})</span>}</p>
         {!readOnly && <div className="flex items-center gap-2">
           <label className="flex items-center gap-1 text-xs">Parcelar em
-            <select value={lista.length} onChange={(e) => onChange(noDia(parcelar(parte.valor, lista, Number(e.target.value)), dia, diasDe(regras), hojeISO()))} className="rounded border px-1 py-1 text-sm" data-testid={`${G}-qtd`}>{Array.from({ length: 12 }, (_, i) => i + 1).map((n) => <option key={n} value={n}>{n}x</option>)}</select></label>
+            <select value={lista.length} onChange={(e) => onChange(noDia(parcelar(parte.valor, lista, Number(e.target.value)), dia, diasDe(regras), hojeISO()))} className="rounded border px-1 py-1 text-sm" data-testid={`${G}-qtd`}>{Array.from({ length: maxParcelas(regras, tipo) }, (_, i) => i + 1).map((n) => <option key={n} value={n}>{n}x</option>)}</select></label>
           <Button size="sm" variant="outline" type="button" onClick={() => onChange(redistribuir(parte.valor, lista.map((x) => ({ ...x, editada: false }))))} data-testid={`${G}-redistribuir`}>Redistribuir igualmente</Button>
         </div>}
       </div>
diff --git a/frontend/src/pages/Orcamento.jsx b/frontend/src/pages/Orcamento.jsx
index 5182075..b67e806 100644
--- a/frontend/src/pages/Orcamento.jsx
+++ b/frontend/src/pages/Orcamento.jsx
@@ -24,7 +24,16 @@ const atoUrba = (r) => (r?.entrada?.urba_pct != null ? `${brl(r.entrada.urba)} (
 const TIPOS = ["Boleto", "Pix", "Transferência", "Cartão", "Cheque"];
 const n = (v) => (v === "" || v == null ? "" : v);
 const vazio = (v) => v === "" || v == null;
+/** % da entrada em uso: o digitado (modo %) ou o que o cálculo aplicou (vazio = padrão, ou modo R$). */
+const pctEntradaAtual = (motor, p, res) => {
+  if (motor === "unique") return null;
+  if (p.entrada_tipo !== "valor" && !vazio(p.entrada_valor)) return Number(String(p.entrada_valor).replace(",", "."));
+  return res?.entrada?.pct != null ? Math.round(res.entrada.pct * 100) / 100 : null;
+};
 const today = () => new Date().toISOString().slice(0, 10);
+/** Botânico: parcelas da entrada (GRUPOCAP e imobiliária) só de 1 a 6. */
+const maxParcBot = (m) => Math.max(1, Math.min(6, Number(m) || 6));
+const opcoesParc = (n) => Array.from({ length: n }, (_, i) => ({ value: String(i + 1), label: String(i + 1) }));
 const FIN_KEYS = ["entrada_valor", "entrada_tipo", "desconto_valor", "desconto_tipo"];
 const DEFAULTS = { parc_loteadora_qtd: 1, parc_inter_qtd: 1, parc_ideal_qtd: 1, parc_luh_qtd: 1, entrada_parcelas: 0, intermediarias: [], plano_facil: false, sinal_parcelas: "", parc_entrada_qtd: "", entrada_maior: false, entrada_maior_valor: "" };
 
@@ -71,8 +80,13 @@ function Params({ motor, regras, p, set, res }) {
   }, [atoPct]); // eslint-disable-line
   const dias = (regras?.dias_vencimento || []).map(Number);
   const s = (k) => (v) => set({ ...p, [k]: v }, FIN_KEYS.includes(k));
-  const baseEnt = motor === "unique" ? res?.valor_base : res ? res.valor_base - (res.desconto_negociado || 0) : null;
+  // Botânico: a entrada é % do valor apurado (já com Black Friday/descontos) = valor_final do cálculo
+  const baseEnt = motor === "unique" ? res?.valor_base : motor === "botanico" ? res?.valor_final : res ? res.valor_base - (res.desconto_negociado || 0) : null;
   const trocaTipo = (k, kv, base) => (t) => set({ ...p, [k]: t, [kv]: t === p[k] ? p[kv] : converter(p[kv], p[k] || (k === "desconto_tipo" ? "valor" : "pct"), base) }, true);
+  const pctEnt = pctEntradaAtual(motor, p, res);
+  const trocaTipoEnt = (t) => (motor === "botanico" && t === "valor" && p.entrada_tipo !== "valor" && res?.entrada?.total != null && pctEnt != null && Math.abs(pctEnt - (Math.round((res.entrada.pct ?? -1) * 100) / 100)) < 0.005
+    ? set({ ...p, entrada_tipo: t, entrada_valor: String(res.entrada.total) }, true) // R$ = exatamente o valor do % marcado
+    : trocaTipo("entrada_tipo", "entrada_valor", baseEnt)(t));
   return (
     <div className="grid gap-3 sm:grid-cols-2">
       <Field label={motor === "unique" ? "Ato Urba" : motor === "botanico" ? "Entrada" : `Entrada (padrão ${regras?.entrada_padrao_pct ?? "-"}%, mínimo ${regras?.entrada_min_pct ?? "-"}%)`}
@@ -80,7 +94,7 @@ function Params({ motor, regras, p, set, res }) {
         <div className="flex gap-1">
           {p.entrada_tipo === "valor" ? <MoneyInput value={n(p.entrada_valor)} onChange={s("entrada_valor")} testid="param-entrada-valor" />
             : <Input type="number" step="any" value={n(p.entrada_valor)} onChange={(e) => s("entrada_valor")(e.target.value)} placeholder="padrão da tabela" data-testid="param-entrada-valor" />}
-          <select className="rounded-md border px-2 text-sm" value={p.entrada_tipo} onChange={(e) => trocaTipo("entrada_tipo", "entrada_valor", baseEnt)(e.target.value)} data-testid="param-entrada-tipo"><option value="pct">%</option><option value="valor">R$</option></select>
+          <select className="rounded-md border px-2 text-sm" value={p.entrada_tipo} onChange={(e) => trocaTipoEnt(e.target.value)} data-testid="param-entrada-tipo"><option value="pct">%</option><option value="valor">R$</option></select>
         </div>
         {vazio(p.entrada_valor) && <p className="mt-1 text-[11px] font-semibold text-amber-800" data-testid="param-entrada-padrao">Entrada vazia: usando o padrão da tabela ({motor === "unique" ? uRef : res?.entrada_pct_tabela ?? regras?.entrada_padrao_pct ?? "-"}%)</p>}
         {motor === "unique" && res?.entrada?.parcelar_imob_disponivel && (
@@ -99,7 +113,7 @@ function Params({ motor, regras, p, set, res }) {
         {motor === "unique" && !abDisp && res?.entrada?.abater_limite != null && <p className="mt-1 text-[11px] text-muted-foreground" data-testid="param-abater-comissao-indisponivel">Disponível quando o Ato Urba (entrada pretendida) for maior que {abMax}% do valor do lote ({brl(res.entrada.abater_limite)})</p>}
         {motor === "unique" && p.abater_comissao && abDisp && <p className="mt-1 text-[11px] text-muted-foreground" data-testid="param-abater-comissao-hint">Valor digitado = total do cliente; Ato Urba efetivo = valor − comissão{res?.entrada?.urba != null ? ` (${brl(res.entrada.urba)})` : ""}</p>}
         {motor === "unique" && atoPct != null && <p className="mt-1 text-[11px] text-muted-foreground" data-testid="param-entrada-equivalente">{atoPct < uRef ? `Diferença até ${uRef}% parcelada na entrada` : ""}</p>}
-        {regras?.atalhos_entrada && <div className="mt-1 flex gap-1">{regras.atalhos_entrada.map((a) => <button key={a} type="button" className="rounded-full border px-2 text-xs" onClick={() => { if (p.entrada_tipo === "pct" && String(p.entrada_valor ?? "") === String(a)) return; set({ ...p, entrada_tipo: "pct", entrada_valor: String(a) }, true); }} data-testid={`atalho-entrada-${a}`}>{a}%</button>)}</div>}
+        {regras?.atalhos_entrada && <div className="mt-1 flex gap-1">{regras.atalhos_entrada.map((a) => <button key={a} type="button" aria-pressed={pctEnt != null && Math.abs(pctEnt - Number(a)) < 0.005} className={`rounded-full border px-2 text-xs ${pctEnt != null && Math.abs(pctEnt - Number(a)) < 0.005 ? "border-primary bg-primary font-semibold text-primary-foreground" : ""}`} onClick={() => { if (p.entrada_tipo === "pct" && String(p.entrada_valor ?? "") === String(a)) return; set({ ...p, entrada_tipo: "pct", entrada_valor: String(a) }, true); }} data-testid={`atalho-entrada-${a}`}>{a}%</button>)}</div>}
       </Field>
       {motor === "unique" && <AtoImob p={p} set={set} res={res} />}
       {motor === "unique" ? (p.urba_avista && podeAvista ? (
@@ -119,9 +133,8 @@ function Params({ motor, regras, p, set, res }) {
       <NativeSelect label={dias.length ? "Dia dos demais vencimentos" : "Dia dos demais vencimentos (livre)"} value={p.dia_vencimento || ""} onChange={s("dia_vencimento")}
         options={(dias.length ? dias : Array.from({ length: 31 }, (_, i) => i + 1)).map((d) => ({ value: String(d), label: `Dia ${String(d).padStart(2, "0")}` }))} placeholder="Padrão" testid="param-dia-venc" />
       {motor === "botanico" && <>
-        <TextField label={`Parcelas ${regras.loteadora_sigla} (até ${regras.max_parc_loteadora})`} type="number" value={p.parc_loteadora_qtd} onChange={s("parc_loteadora_qtd")} testid="param-parc-loteadora" />
-        {vazio(p.parc_loteadora_qtd) && <p className="-mt-2 text-[11px] font-semibold text-amber-800 sm:col-span-2" data-testid="param-parc-loteadora-vazio">Parcelas vazias: o cálculo usa 1 parcela</p>}
-        <NativeSelect label="Qtd. de parcelas da intermediação" value={String(p.parc_inter_qtd || 1)} onChange={(v) => s("parc_inter_qtd")(Number(v))} options={Array.from({ length: Math.min(8, Number(regras.max_parc_intermediacao) || 8) }, (_, i) => ({ value: String(i + 1), label: `${i + 1}x` }))} testid="param-parc-inter" />
+        <NativeSelect label={`Parcelas ${regras.loteadora_sigla} (1 a ${maxParcBot(regras.max_parc_loteadora)})`} value={String(p.parc_loteadora_qtd || 1)} onChange={(v) => s("parc_loteadora_qtd")(Number(v))} allowEmpty={false} options={opcoesParc(maxParcBot(regras.max_parc_loteadora))} testid="param-parc-loteadora" />
+        <NativeSelect label="Qtd. de parcelas da intermediação" value={String(p.parc_inter_qtd || 1)} onChange={(v) => s("parc_inter_qtd")(Number(v))} allowEmpty={false} options={opcoesParc(maxParcBot(regras.max_parc_intermediacao))} testid="param-parc-inter" />
         <NativeSelect label="Tipo pgto. loteadora" value={p.tipo_pagamento_loteadora} onChange={s("tipo_pagamento_loteadora")} options={TIPOS} testid="param-tipo-loteadora" />
         <NativeSelect label="Tipo pgto. intermediação" value={p.tipo_pagamento_inter} onChange={s("tipo_pagamento_inter")} options={TIPOS} testid="param-tipo-inter" />
       </>}
@@ -406,7 +419,7 @@ export default function Orcamento() {
                 if (reset && FIN_KEYS.every((k) => String(params[k] ?? "") === String(c.params[k] ?? ""))) reset = false;
                 if (reset) {
                   const keep = lot.motor === "unique" ? { plano_facil: params.plano_facil, entrada_parcelas: params.entrada_parcelas, urba_avista: params.urba_avista, intermediarias: params.intermediarias, prazo: params.prazo } : {};
-                  upd(tab, { params: { ...params, ...DEFAULTS, prazo: lot.regras?.prazo_max || 180, ...keep } });
+                  upd(tab, { params: { ...params, ...DEFAULTS, prazo: lot.regras?.prazo_max || 180, ...keep, parcelas_imob: undefined, parcelas_lot: undefined } }); // nova entrada/desconto muda o valor de cada parte: o parcelamento manual antigo não vale mais
                   toast.info("Condições recalculadas com a nova entrada/desconto", { id: "recalc", duration: 2500 });
                 } else {
                   const soPrazo = Object.keys({ ...params, ...c.params }).every((k) => ["prazo", "intermediarias", "parcelas_imob", "parcelas_lot"].includes(k) || JSON.stringify(params[k]) === JSON.stringify(c.params[k]));
diff --git a/mobile/app/orcamento/novo.tsx b/mobile/app/orcamento/novo.tsx
index dc987de..b429767 100644
--- a/mobile/app/orcamento/novo.tsx
+++ b/mobile/app/orcamento/novo.tsx
@@ -255,7 +255,7 @@ export default function NovoOrcamento() {
               }
               const keep = lot.motor === "unique" ? { plano_facil: params.plano_facil, entrada_parcelas: params.entrada_parcelas, urba_avista: params.urba_avista, intermediarias: params.intermediarias, prazo: params.prazo } : {};
               // Mantém o resultado anterior na tela até o novo cálculo chegar (nada some).
-              upd(tab, { params: { ...params, ...FIN_DEFAULTS, prazo: lot.regras?.prazo_max || 180, ...keep } });
+              upd(tab, { params: { ...params, ...FIN_DEFAULTS, prazo: lot.regras?.prazo_max || 180, ...keep, parcelas_imob: undefined, parcelas_lot: undefined } }); // nova entrada/desconto: parcelamento manual antigo não vale mais
               notifyRecalc();
             }} />
           </Card>
diff --git a/mobile/src/components/Params.tsx b/mobile/src/components/Params.tsx
index 8e23fab..e5170a6 100644
--- a/mobile/src/components/Params.tsx
+++ b/mobile/src/components/Params.tsx
@@ -8,6 +8,9 @@ import { C, F } from "@/src/theme";
 import { Btn, Chip, DateInput, Input, Select, Toggle, s, todayISO } from "@/src/ui";
 import { MoneyInput, converter } from "@/src/components/RodadaCrm";
 
+/** Botânico: parcelas da entrada (GRUPOCAP e imobiliária) só de 1 a 6. */
+const maxParcBot = (m: any) => Math.max(1, Math.min(6, Number(m) || 6));
+const opcoesParc = (n: number) => Array.from({ length: n }, (_, i) => ({ value: String(i + 1), label: String(i + 1) }));
 const TIPOS = ["Boleto", "Pix", "Transferência", "Cartão", "Cheque"];
 const n = (v: any) => (v === "" || v == null ? "" : String(v));
 const FIN_KEYS = ["entrada_valor", "entrada_tipo", "desconto_valor", "desconto_tipo"];
@@ -75,8 +78,14 @@ export function Params({ motor, regras, p, set, res }: { motor: string; regras:
   const dias: number[] = (regras?.dias_vencimento || []).map(Number);
   const sv = (k: string) => (v: any) => set({ ...p, [k]: v }, FIN_KEYS.includes(k));
   const nv = (k: string) => (v: string) => set({ ...p, [k]: v.replace(",", ".") }, FIN_KEYS.includes(k));
-  const baseEnt = uni ? res?.valor_base : res ? res.valor_base - (res.desconto_negociado || 0) : undefined;
+  // Botânico: a entrada é % do valor apurado (já com Black Friday/descontos) = valor_final do cálculo
+  const baseEnt = uni ? res?.valor_base : motor === "botanico" ? res?.valor_final : res ? res.valor_base - (res.desconto_negociado || 0) : undefined;
   const trocaTipo = (k: string, kv: string, base?: number) => (t: string) => set({ ...p, [k]: t, [kv]: t === p[k] ? p[kv] : converter(p[kv], p[k] || (k === "desconto_tipo" ? "valor" : "pct"), base) }, true);
+  const vz = (v: any) => v === "" || v == null;
+  const pctEnt = uni ? null : p.entrada_tipo !== "valor" && !vz(p.entrada_valor) ? Number(String(p.entrada_valor).replace(",", ".")) : res?.entrada?.pct != null ? Math.round(res.entrada.pct * 100) / 100 : null;
+  const trocaTipoEnt = (t: string) => (motor === "botanico" && t === "valor" && p.entrada_tipo !== "valor" && res?.entrada?.total != null && pctEnt != null && Math.abs(pctEnt - (Math.round((res.entrada.pct ?? -1) * 100) / 100)) < 0.005
+    ? set({ ...p, entrada_tipo: t, entrada_valor: String(res.entrada.total) }, true) // R$ = exatamente o valor do % marcado
+    : trocaTipo("entrada_tipo", "entrada_valor", baseEnt)(t));
   const I = (k: string, label: string, testID: string) => <View style={s.half}><Input label={label} keyboardType="numeric" value={n(p[k])} onChange={nv(k)} testID={testID} />{["parc_loteadora_qtd", "parc_ideal_qtd", "parc_luh_qtd"].includes(k) && (p[k] === "" || p[k] == null) && <Text style={[s.p, { color: C.warning }]} testID={`${testID}-vazio`}>Parcelas vazias: o cálculo usa 1 parcela</Text>}</View>;
   const inter = p.intermediarias || [];
   const setInter = (i: number, patch: any) => set({ ...p, intermediarias: inter.map((x: any, j: number) => (j === i ? { ...x, ...patch } : x)) });
@@ -85,7 +94,7 @@ export function Params({ motor, regras, p, set, res }: { motor: string; regras:
       <View style={s.row}>
         {p.entrada_tipo === "valor" ? <MoneyInput style={s.flex} label={rotEntrada} value={n(p.entrada_valor)} onChange={sv("entrada_valor")} testID="param-entrada-valor" />
           : <Input style={s.flex} label={rotEntrada} keyboardType="numeric" value={n(p.entrada_valor)} onChange={nv("entrada_valor")} placeholder="padrão da tabela" testID="param-entrada-valor" onFocus={() => setFoco(true)} onBlur={() => setFoco(false)} />}
-        <View style={{ paddingTop: 20 }}><Seg value={p.entrada_tipo} onChange={trocaTipo("entrada_tipo", "entrada_valor", baseEnt)} opts={[["pct", "%"], ["valor", "R$"]]} testID="param-entrada-tipo" /></View>
+        <View style={{ paddingTop: 20 }}><Seg value={p.entrada_tipo} onChange={trocaTipoEnt} opts={[["pct", "%"], ["valor", "R$"]]} testID="param-entrada-tipo" /></View>
       </View>
       {(p.entrada_valor === "" || p.entrada_valor == null) && <Text style={[s.p, { color: C.warning }]} testID="param-entrada-padrao">Entrada vazia: usando o padrão da tabela ({uni ? pctTxt(uRef) : res?.entrada_pct_tabela ?? regras?.entrada_padrao_pct ?? "-"}%)</Text>}
       {uni && res?.entrada?.parcelar_imob_disponivel && (
@@ -101,7 +110,7 @@ export function Params({ motor, regras, p, set, res }: { motor: string; regras:
       {foco && (uni || motor === "botanico") && <Text style={[s.p, s.muted]} testID="param-entrada-dica">{dicaEntrada}</Text>}
       {uni && atoPct != null && atoPct < uRef && <Text style={[s.p, s.muted]} testID="param-entrada-equivalente">Diferença até {pctTxt(uRef)}% parcelada na entrada</Text>}
       {uni && <AtoImob p={p} set={set} res={res} />}
-      {regras?.atalhos_entrada && <View style={s.row}>{regras.atalhos_entrada.map((a: number) => <Chip key={a} label={`${a}%`} onPress={() => { if (p.entrada_tipo === "pct" && String(p.entrada_valor ?? "") === String(a)) return; set({ ...p, entrada_tipo: "pct", entrada_valor: String(a) }, true); }} testID={`atalho-entrada-${a}`} />)}</View>}
+      {regras?.atalhos_entrada && <View style={s.row}>{regras.atalhos_entrada.map((a: number) => <Chip key={a} label={`${a}%`} active={pctEnt != null && Math.abs(pctEnt - Number(a)) < 0.005} onPress={() => { if (p.entrada_tipo === "pct" && String(p.entrada_valor ?? "") === String(a)) return; set({ ...p, entrada_tipo: "pct", entrada_valor: String(a) }, true); }} testID={`atalho-entrada-${a}`} />)}</View>}
       {uni ? (p.urba_avista && podeAvista && (
         <View style={st.ro} testID="param-desconto-urba-box">
           <Text style={s.label}>Desconto Urba (À VISTA, automático)</Text>
@@ -122,9 +131,10 @@ export function Params({ motor, regras, p, set, res }: { motor: string; regras:
       <Select label={dias.length ? "Dia dos demais vencimentos" : "Dia dos demais vencimentos (livre)"} value={p.dia_vencimento ? String(p.dia_vencimento) : ""} onChange={sv("dia_vencimento")}
         options={(dias.length ? dias : Array.from({ length: 31 }, (_, i) => i + 1)).map((d) => ({ value: String(d), label: `Dia ${String(d).padStart(2, "0")}` }))} placeholder="Padrão" testID="param-dia-venc" />
       {motor === "botanico" && <View style={s.grid2}>
-        {I("parc_loteadora_qtd", `Parcelas ${regras.loteadora_sigla} (até ${regras.max_parc_loteadora})`, "param-parc-loteadora")}
+        <Select style={s.half} label={`Parcelas ${regras.loteadora_sigla} (1 a ${maxParcBot(regras.max_parc_loteadora)})`} value={String(p.parc_loteadora_qtd || 1)} onChange={(v) => sv("parc_loteadora_qtd")(Number(v || 1))} allowEmpty={false}
+          options={opcoesParc(maxParcBot(regras.max_parc_loteadora))} testID="param-parc-loteadora" />
         <Select style={s.half} label="Qtd. parcelas intermediação" value={String(p.parc_inter_qtd || 1)} onChange={(v) => sv("parc_inter_qtd")(Number(v || 1))} allowEmpty={false}
-          options={Array.from({ length: Math.min(8, Number(regras.max_parc_intermediacao) || 8) }, (_, i) => ({ value: String(i + 1), label: `${i + 1}x` }))} testID="param-parc-inter" />
+          options={opcoesParc(maxParcBot(regras.max_parc_intermediacao))} testID="param-parc-inter" />
         <Select style={s.half} label="Pgto. loteadora" value={p.tipo_pagamento_loteadora} onChange={sv("tipo_pagamento_loteadora")} options={TIPOS} testID="param-tipo-loteadora" />
         <Select style={s.half} label="Pgto. intermediação" value={p.tipo_pagamento_inter} onChange={sv("tipo_pagamento_inter")} options={TIPOS} testID="param-tipo-inter" />
       </View>}
diff --git a/mobile/src/components/ParcelasImob.tsx b/mobile/src/components/ParcelasImob.tsx
index 11d5490..54adcd3 100644
--- a/mobile/src/components/ParcelasImob.tsx
+++ b/mobile/src/components/ParcelasImob.tsx
@@ -11,6 +11,12 @@ export const isImob = (nome: string, regras: any) => {
   const n = (nome || "").toLowerCase();
   return (n.includes("imobili") || n.includes("intermedia") || n.includes("luh")) && !n.includes("ideal");
 };
+/** Máximo de parcelas no parcelamento manual: Botânico (tem max_parc_*) vai de 1 a 6; demais até 12. */
+export const maxParcelas = (regras: any, tipo: Tipo = "imob") => {
+  if (regras?.max_parc_loteadora == null && regras?.max_parc_intermediacao == null) return 12;
+  const m = Number(tipo === "imob" ? regras.max_parc_intermediacao : regras.max_parc_loteadora) || 6;
+  return Math.max(1, Math.min(6, m));
+};
 const r2 = (x: number) => Math.round((x + Number.EPSILON) * 100) / 100;
 const iso = (br: string) => (br && br.includes("/") ? br.split("/").reverse().join("-") : br);
 type Parc = { valor: number | string; vencimento: string; editada: boolean; data_ajustada?: boolean };
@@ -81,7 +87,7 @@ export function ParcelasImob({ res, regras, value, onChange, readOnly, tipo = "i
     <View style={st.box} testID={G}>
       <Text style={s.bold}>{/^parcelas/i.test(parte.nome) ? parte.nome : `Parcelas da ${parte.nome}`} — {brl(parte.valor)}</Text>
       {iguais && lista.length > 1 && <Text style={[s.p, s.muted]} testID={`${G}-resumo`}>{lista.length} × {brl(lista[0].valor)}</Text>}
-      {!readOnly && <Select label="Parcelar em" value={String(lista.length)} allowEmpty={false} options={Array.from({ length: 12 }, (_, i) => ({ value: String(i + 1), label: `${i + 1}x` }))} onChange={(v) => onChange?.(noDia(parcelar(parte.valor, lista, Number(v)), dia, diasDe(regras), hojeISO()))} testID={`${G}-qtd`} />}
+      {!readOnly && <Select label="Parcelar em" value={String(lista.length)} allowEmpty={false} options={Array.from({ length: maxParcelas(regras, tipo) }, (_, i) => ({ value: String(i + 1), label: `${i + 1}x` }))} onChange={(v) => onChange?.(noDia(parcelar(parte.valor, lista, Number(v)), dia, diasDe(regras), hojeISO()))} testID={`${G}-qtd`} />}
       {!readOnly && <Btn small variant="outline" label="Redistribuir igualmente" onPress={() => onChange?.(redistribuir(parte.valor, lista.map((x) => ({ ...x, editada: false }))))} testID={`${G}-redistribuir`} style={{ alignSelf: "flex-start" }} />}
       {lista.map((x, i) => (
         <View key={i} style={[st.row, x.editada && st.editada]} testID={`${T}-${i}`}>
```
