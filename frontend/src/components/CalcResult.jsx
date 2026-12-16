import { Fragment } from "react";
import { brl } from "@/lib/api";
import { Card } from "@/components/Kit";
import { AlertTriangle, XCircle } from "lucide-react";
import { useAuth } from "@/context/Auth";
import { PlanosChips, PlanoDetalhe, EvolucaoParcela } from "@/components/SimulacaoCelular";

const Lado = ({ b, tid, interno }) => (
  <div className="rounded-lg border p-3" data-testid={tid}>
    <p className="mb-2 text-xs font-bold uppercase tracking-wide">{b.nome}</p>
    {b.itens.map((x, i) => (
      <div key={i} className="border-b py-1.5 text-xs last:border-0">
        <div className="flex justify-between gap-2"><span>{x.descricao}</span><span className="tabular font-semibold">{x.qtd} × {brl(x.valor)}{x.ultima != null ? ` (última ${brl(x.ultima)})` : ""}</span></div>
        {x.datas?.length > 1 ? (
          <div className="flex justify-between gap-2 text-muted-foreground"><span data-testid={`${tid}-datas`}>Vencimentos: {x.datas.join(" · ")}</span><span className="tabular">{brl(x.total)}</span></div>
        ) : (
          <div className="flex justify-between text-muted-foreground"><span>{x.qtd > 1 ? "1º venc." : "Venc."} {x.vencimento}{x.periodicidade && x.qtd > 1 ? ` · ${x.periodicidade}` : ""}</span><span className="tabular">{brl(x.total)}</span></div>
        )}
        {interno && x.divisao && <p className="text-[11px] text-emerald-800" data-testid={`${tid}-divisao`}>Divisão interna: {Object.entries(x.divisao).map(([k, v]) => `${k} ${brl(v)}`).join(" · ")}</p>}
      </div>
    ))}
    <div className="mt-2 flex justify-between text-sm font-bold"><span>Subtotal</span><span className="tabular" data-testid={`${tid}-subtotal`}>{brl(b.subtotal)}</span></div>
  </div>
);

export const Composicao = ({ c, interno = true }) => (!c ? null : (
  <Card className="p-4" data-testid="composicao-card">
    <h4 className="mb-3 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Composição dos pagamentos</h4>
    <div className="grid gap-3 md:grid-cols-2">
      <Lado b={c.loteadora} tid="composicao-loteadora" interno={interno} />
      <Lado b={c.imobiliaria} tid="composicao-imobiliaria" interno={interno} />
    </div>
    <div className="mt-3 flex justify-between rounded-lg bg-secondary px-3 py-2 font-bold"><span>Total geral</span><span className="tabular" data-testid="composicao-total">{brl(c.total)}</span></div>
  </Card>
));

const formaParcelada = (f) => (f?.length > 1 || (f?.length === 1 && !f[0].endsWith("à vista no ato")) ? f.map((x) => x.replace(" à vista no ato", " no ato")).join(" + ") : null);

/** Nome curto da loteadora para a composição ("Urba", "GRUPOCAP"...). */
export const nomeLot = (q) => { const m = q?.loteadora?.rotulo?.match(/\(([^)]+)\)\s*$/)?.[1]; return m === "URBA" ? "Urba" : m || "Loteadora"; };
/** Linhas da entrada parcelada: Ato, Parcela 1, 2... com total (loteadora + imob) e a composição; null se não houver parcelamento. */
export const linhasEntrada = (q) => {
  const p = q?.parcelas;
  if (!p?.lista?.length) return null;
  const L = nomeLot(q);
  const comp = (d) => `(${L} ${brl(d.loteadora)} + Imob ${brl(d.imobiliaria)})`;
  const lin = [...(p.ato ? [{ k: "ato", rot: `Ato – ${p.ato.vencimento}`, d: p.ato }] : []), ...p.lista.map((d) => ({ k: d.n, rot: `Parcela ${d.n} – ${d.vencimento}`, d }))].map((x) => ({ ...x, total: `TOTAL ${brl(x.d.total)}`, comp: comp(x.d) }));
  const lot = lin.reduce((s, x) => s + x.d.loteadora, 0), imob = lin.reduce((s, x) => s + x.d.imobiliaria, 0);
  return { lin, total: brl(p.total_entrada), comp: comp({ loteadora: Math.round(lot * 100) / 100, imobiliaria: Math.round(imob * 100) / 100 }) };
};

const Comp = ({ d }) => (d.loteadora > 0 && d.imobiliaria > 0 ? <span className="tabular block text-[11px] text-muted-foreground">Loteadora {brl(d.loteadora)} + Imobiliária {brl(d.imobiliaria)}</span> : null);

/** Parcelas da entrada juntas: cada vencimento com o TOTAL (loteadora + imob) em negrito e a composição menor. */
export const ParcelasEntrada = ({ p, q }) => {
  const e = linhasEntrada(q);
  if (e) return (
    <div className="border-b py-2 text-sm" data-testid="entrada-parcelas-somadas">
      <p className="mb-1 font-semibold">Parcelas da entrada</p>
      {e.lin.map((x) => (
        <div key={x.k} className="py-1" data-testid={`entrada-parcela-${x.k}`}><span>{x.rot} – </span><b className="tabular" data-testid={`entrada-parcela-${x.k}-total`}>{x.total}</b><span className="tabular ml-2 text-[11px] text-muted-foreground" data-testid={`entrada-parcela-${x.k}-comp`}>{x.comp}</span></div>
      ))}
      <div className="mt-1 border-t pt-1" data-testid="entrada-total-entrada"><b>TOTAL DA ENTRADA – <span className="tabular">{e.total}</span></b><span className="tabular ml-2 text-[11px] text-muted-foreground" data-testid="entrada-total-entrada-comp">{e.comp}</span></div>
    </div>
  );
  return !p ? null : (
  <div className="border-b py-2 text-sm" data-testid="entrada-parcelas-somadas">
    <p className="mb-1 font-semibold">Parcelas da entrada parcelada{p.resumo && <span className="tabular ml-2 font-bold" data-testid="entrada-parcelas-resumo">{p.resumo}</span>}</p>
    {p.ato && <div className="flex justify-between gap-2 py-1" data-testid="entrada-parcela-ato"><span>Ato (sinal à vista) · {p.ato.vencimento}<Comp d={p.ato} /></span><span className="tabular font-semibold">{brl(p.ato.total)}</span></div>}
    {p.lista.map((d) => (
      <div key={d.vencimento} className="flex justify-between gap-2 py-1" data-testid={`entrada-parcela-${d.n}`}><span>{d.n}ª · {d.vencimento}<Comp d={d} /></span><span className="tabular font-semibold">{brl(d.total)}</span></div>
    ))}
    <div className="mt-1 flex justify-between gap-2 border-t pt-1 font-bold" data-testid="entrada-total-entrada"><span>Total da entrada</span><span className="tabular">{brl(p.total_entrada)}</span></div>
  </div>
  );
};

export const QuadroEntrada = ({ q, enxuto }) => (!q ? null : (
  <div className="mb-2" data-testid="quadro-entrada">
    {q.descontos?.map((d, i) => (
      <div key={`d${i}`} className={`flex justify-between gap-2 border-b py-2 text-sm ${d.aplicado === false ? "text-muted-foreground line-through" : ""}`} data-testid={`quadro-desconto-${i}`}>
        <b>{d.rotulo}{d.aplicado === false && <span className="ml-2 inline-block rounded bg-secondary px-1.5 text-[11px] font-semibold no-underline" style={{ textDecoration: "none" }} data-testid={`quadro-desconto-${i}-nao-aplicado`}>não aplicado</span>}</b><span className={`tabular font-semibold ${d.aplicado === false ? "" : "text-emerald-800"}`}>− {brl(d.valor)}</span>
      </div>
    ))}
    {q.itens?.map((it, i) => (
      <div key={i} className="flex justify-between gap-2 border-b py-2 text-sm" data-testid={`quadro-item-${i}`}>
        <span><b>{it.rotulo}</b>{it.detalhe && <span className="tabular block text-xs">{it.detalhe}</span>}{it.nota && <span className="mt-0.5 block text-[11px] italic text-muted-foreground" data-testid={`quadro-item-${i}-nota`}>{it.nota}</span>}</span>
        {it.valor != null && <span className="tabular font-semibold">{brl(it.valor)}</span>}
      </div>
    ))}
    {[["total", "quadro-entrada-total"]].map(([k, tid]) => {
      const ln = q[k];
      const forma = formaParcelada(ln.forma);
      return (
        <div key={k} className="border-b py-2 text-sm last:border-0" data-testid={tid}>
          <div className="flex justify-between gap-2"><b>{ln.rotulo}</b><span className="tabular font-semibold" data-testid={`${tid}-valor`}>{ln.valor == null ? "—" : brl(ln.valor)}</span></div>
          {forma && <p className="tabular text-xs" data-testid={`${tid}-forma`}>{forma}</p>}
          {k === "imobiliaria" && ln.partes?.length > 1 && <p className="tabular text-xs" data-testid={`${tid}-partes`}>{ln.partes.map((x) => `${x.nome} ${brl(x.valor)}`).join(" · ")}</p>}
        </div>
      );
    })}
    <ParcelasEntrada p={q.parcelas} q={q} />
    {q.aviso && <p className="py-2 text-xs font-semibold text-amber-800" data-testid="quadro-entrada-aviso">{q.aviso}</p>}
  </div>
));

// Proposta: sem as palavras de correção/índice e "Price" (só rótulos; valores iguais).
export const semCorrecao = (s) => (typeof s !== "string" ? s : s.replace(/\s*\(\s*(?:Price|IPCA|INCC|IGP-?M|IGP|INPC)\s*\)/gi, "").replace(/\s*\+\s*(?:IPCA|INCC|IGP-?M|IGP|INPC)\b/gi, "").replace(/\s*[-–]?\s*\bPrice\b/g, "").trim());
const limpa = (v, k) => (Array.isArray(v) ? v.map((x) => limpa(x)) : v && typeof v === "object" ? Object.fromEntries(Object.entries(v).filter(([kk]) => kk !== "projecao").map(([kk, x]) => [kk, limpa(x, kk)])) : ["descricao", "nome"].includes(k) ? semCorrecao(v) : v);

const ehPf = (s) => /plano f/i.test(s.descricao || "");
const ehMen = (s) => !ehPf(s) && !/^entrada/i.test(s.descricao || "") && !/anua|interm|semest|chaves|única/i.test(s.descricao || "");
// Exibição: PLANO FÁCIL antes do FINANCIAMENTO (períodos a partir do plano; valores iguais)
export function ordemPlano(p) {
  const pf = p.series.filter(ehPf);
  const n = pf.reduce((a, s) => a + Number(s.qtd || 0), 0);
  if (!n) return { series: p.series };
  const outras = p.series.filter((s) => !ehPf(s));
  const tot = Math.max(Number(p.prazo || p.meses || 0) || n + Math.max(0, ...outras.filter(ehMen).map((s) => Number(s.qtd || 0))), n);
  return { series: [...pf, ...outras], rotPf: `PLANO FÁCIL (1 a ${n} meses) – Parcelas fixas`, rotFin: `FINANCIAMENTO (${n + 1} a ${tot} meses)`, iFin: pf.length };
}

export default function CalcResult({ r: r0, plano, onPlano, compact, enxuto, cliente, novo }) {
  const { can } = useAuth();
  const r = cliente && r0 ? limpa(r0) : r0;
  if (!r) return null;
  const errosBloq = (r.erros || []).filter((e) => !(r.erros_parcelas || []).includes(e));
  if (errosBloq.length) return <div className="h-fit space-y-1 self-start rounded-lg bg-red-50 p-3 text-sm text-red-800" data-testid="calc-erros">{errosBloq.map((e) => <p key={e} className="flex gap-2"><XCircle className="mt-0.5 h-4 w-4 shrink-0" />{e}</p>)}</div>;
  const interno = can("comissao.ver");
  return (
    <div className="min-w-0 space-y-4" data-testid="calc-result">
      {errosBloq.length > 0 && <div className="space-y-1 rounded-lg bg-red-50 p-3 text-sm text-red-800" data-testid="calc-erros">{errosBloq.map((e) => <p key={e} className="flex gap-2"><XCircle className="mt-0.5 h-4 w-4 shrink-0" />{e}</p>)}</div>}
      {r.alertas?.length > 0 && <div className="space-y-1 rounded-lg bg-amber-50 p-3 text-sm text-amber-900" data-testid="calc-alertas">{r.alertas.map((e) => <p key={e} className="flex gap-2"><AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />{e}</p>)}</div>}
      <div className={`grid grid-cols-2 gap-3 ${novo ? "2xl:grid-cols-4" : "md:grid-cols-4"}`}>
        {[["Valor base", r.valor_base, "calc-valor-base"], ["Valor final", r.valor_final, "calc-valor-final"], ["Entrada / ato", r.entrada?.quadro && r.entrada.quadro.total.valor !== r.entrada.total ? r.entrada.quadro.total.valor : r.entrada?.total, "calc-entrada-total"], ["Saldo / financiamento", r.saldo, "calc-saldo"]].map(([k, v, t]) => (
          <div key={k} className="min-w-0 rounded-lg bg-secondary p-3"><p className="text-[10px] uppercase tracking-wide text-muted-foreground">{k}</p><p className="tabular break-words text-base font-bold sm:text-lg" data-testid={t}>{brl(v)}</p></div>
        ))}
      </div>
      <Card className="p-4">
        <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Entrada — composição e parcelas</h4>
        <QuadroEntrada q={r.entrada?.quadro} enxuto={enxuto} />
        {!r.entrada?.quadro && r.entrada?.partes?.map((p) => (
          <div key={p.nome} className="border-b py-2 text-sm last:border-0" data-testid={`entrada-parte-${p.nome}`}>
            <div className="flex justify-between"><b>{p.nome}</b><span className="tabular font-semibold">{brl(p.valor)}</span></div>
            <p className="text-xs italic text-muted-foreground">{p.extenso}</p>
            <p className="tabular text-xs">{(p.parcelas || []).map((x) => `${x.n}ª ${brl(x.valor)} em ${x.vencimento}${x.tipo ? ` (${x.tipo})` : ""}`).join(" · ")}</p>
            {interno && p.divisao && <p className="text-xs text-emerald-800">Divisão: {Object.entries(p.divisao).map(([k, v]) => `${k} ${brl(v)}`).join(" · ")}</p>}
          </div>
        ))}
        {r.coordenacao && <div className="flex justify-between py-2 text-sm" data-testid="calc-coordenacao"><span><b>Coordenação {String(r.coordenacao.pct).replace(".", ",")}%</b> <span className="text-xs text-muted-foreground">(cobrada à parte, não reduz o saldo)</span></span><span className="tabular font-semibold">{brl(r.coordenacao.valor)}</span></div>}
      </Card>
      {!novo && r.planos?.length > 0 && (
        <Card className="p-4 sm:hidden" data-testid="planos-celular">
          <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Plano de pagamento</h4>
          <PlanosChips planos={r.planos} plano={plano} onPlano={onPlano} />
          <PlanoDetalhe p={r.planos.find((x) => x.id === plano) || r.planos[0]} ordem={ordemPlano} />
        </Card>
      )}
      {!novo && <Card className="hidden overflow-x-auto p-0 sm:block">
        <table className="w-full text-sm">
          <thead className="bg-secondary/60 text-left text-xs uppercase text-muted-foreground"><tr><th className="px-3 py-2"></th><th className="px-3 py-2">Plano</th><th className="px-3 py-2">Quadro de parcelas</th><th className="px-3 py-2 text-right">Total</th></tr></thead>
          <tbody>
            {r.planos?.map((p) => (
              <tr key={p.id} className={`cursor-pointer border-t ${plano === p.id ? "bg-emerald-50" : "hover:bg-secondary/40"}`} onClick={() => onPlano?.(p.id)} data-testid={`plano-row-${p.id}`}>
                <td className="px-3 py-2"><input type="radio" readOnly checked={plano === p.id} /></td>
                <td className="px-3 py-2 font-medium" data-testid={`plano-${p.id}-titulo`}>{p.nome}{p.subtitulo && <span className="block text-xs font-semibold text-emerald-700" data-testid={`plano-${p.id}-subtitulo`}>{p.subtitulo}</span>}</td>
                <td className="tabular px-3 py-2">{(() => { const o = ordemPlano(p); return <>{o.rotPf && <span className="block text-[11px] font-bold text-emerald-800" data-testid={`plano-${p.id}-rot-pf`}>{o.rotPf}</span>}{o.series.map((s, i) => <Fragment key={i}>{i > 0 && " + "}{o.rotFin && i === o.iFin && <span className="block text-[11px] font-bold text-emerald-800" data-testid={`plano-${p.id}-rot-fin`}>{o.rotFin}</span>}<span data-testid={`plano-${p.id}-serie-${i}`}>{s.qtd} × {brl(s.valor)}</span> <span className="text-xs text-muted-foreground">({s.descricao}{s.inicio && `, 1ª ${s.inicio}`})</span></Fragment>)}</>; })()}
                  {p.projecao && <p className="text-[11px] text-muted-foreground">Projeção {p.projecao.indice} {p.projecao.taxa_estimada_am != null ? `${String(p.projecao.taxa_estimada_am.toFixed(4)).replace(".", ",")}% a.m.` : `${p.projecao.taxa_estimada_aa}% a.a.`}: última ≈ {brl(p.projecao.ultima_parcela_estimada)} (informativo)</p>}
                </td>
                <td className="tabular px-3 py-2 text-right">{brl(p.total)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>}
      {!compact && !cliente && !novo && <EvolucaoParcela p={r.planos?.find((x) => x.id === plano) || r.planos?.[0]} />}
      {!enxuto && <Composicao interno={interno} c={r.composicoes?.[plano] || (r.planos?.[0] && r.composicoes?.[r.planos[0].id])} />}
    </div>
  );
}
