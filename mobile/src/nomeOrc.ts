// Nome automático do cenário: "QD 05 LT 42 - ENT R$ 50.000 - DESC 3% - ENT 3X - 180X - PF" (espelhado em frontend/src/lib/nomeOrc.js)
const pad = (v: any) => (/^\d+$/.test(String(v ?? "")) ? String(v).padStart(2, "0") : String(v ?? "").toUpperCase());
const rs = (v: any) => `R$ ${Math.round(Number(v) || 0).toLocaleString("pt-BR")}`;
const num = (v: any): number | null => (v === "" || v == null ? null : Number(String(v).replace(",", ".")));

export function nomeAuto({ lot, lote, valorSim, p = {}, res, planoId }: any): string {
  if (!lot) return "";
  const conj = /conj/i.test(lot.organizacao || "");
  const base = valorSim > 0 ? `${(lot.nome || "").toUpperCase()} – VALOR R$ ${Number(valorSim).toLocaleString("pt-BR", { minimumFractionDigits: 2 })}`
    : lote ? `${conj ? "CJ" : "QD"} ${pad(lote.quadra)} LT ${pad(lote.lote)}` : "";
  if (!base) return "";
  const rg = lot.regras || {};
  const out = [base];
  const ev = num(p.entrada_valor);
  const padrao = Number(lot.motor === "unique" ? rg.entrada_urba_pct ?? 3 : rg.entrada_padrao_pct ?? 0);
  // Entrada do nome = valor que o cálculo realmente dá (acompanha o parcelamento da entrada: acréscimo, diferença até 3%).
  // Unique: só a parte da Urba (ato + parcelas da entrada), sem a comissão de 5% da imobiliária.
  const q = res?.entrada?.quadro;
  const entR = lot.motor === "unique" ? (q?.loteadora?.valor ?? res?.entrada?.urba) : (q?.total?.valor ?? res?.entrada?.total);
  if (ev != null && (p.entrada_tipo === "valor" ? true : ev > padrao + 1e-9)) out.push(`ENT ${rs(entR ?? (p.entrada_tipo === "valor" ? ev : 0))}`);
  const ai = res?.entrada;
  if (lot.motor === "unique" && ai?.ato_imob_visivel) {
    const f = (x: any) => `${String(+Number(x || 0).toFixed(2)).replace(".", ",")}%`;
    if (!out.some((x: string) => x.startsWith("ENT R$"))) out.push(`ATO ${f(ai.urba_pct)}`); // sem o % da imobiliária no nome
  }
  const dv = num(p.desconto_valor);
  if (dv != null && dv > 0) out.push(p.desconto_tipo === "pct" ? `DESC ${String(dv).replace(".", ",")}%` : `DESC ${rs(dv)}`);
  else if (lot.motor === "unique" && p.urba_avista && res?.desconto_faixa_pct > 0) out.push(`DESC ${String(+Number(res.desconto_faixa_pct).toFixed(2)).replace(".", ",")}%`);
  if (lot.motor === "unique" && p.desconto_especial && res?.desconto_especial > 0) out.push(`DESC ESP ${rs(res.desconto_especial)}`);
  const ep = Number(p.entrada_parcelas || p.parc_entrada_qtd || 0);
  if (ep > 0) out.push(`ENT ${ep}X`);
  const prazo = lot.motor === "unique" ? Number(p.prazo) : num(p.prazo_direto);
  const pl = res?.planos?.find((x: any) => x.id === planoId);
  const max = Number(rg.prazo_max || 0);
  const anuais = (p.intermediarias || []).some((x: any) => Number(x.total) > 0) || pl?.series?.some((s: any) => /anua|interm/i.test(s.descricao || ""));
  if (prazo && max && prazo !== max) out.push(`${prazo}X${anuais ? " + ANUAIS" : ""}`);
  else if (anuais) out.push(`${max || prazo || ""}X + ANUAIS`.trim());
  if (p.plano_facil) out.push("PF");
  return out.join(" - ");
}

// Chave do cenário para detectar cenários idênticos
export const chaveCen = (c: any) => JSON.stringify({ p: Object.fromEntries(Object.entries(c.params || {}).filter(([k, v]: any) => k !== "_nome_auto" && v !== "" && v != null && v !== undefined).sort()), pl: c.plano_id || null });
