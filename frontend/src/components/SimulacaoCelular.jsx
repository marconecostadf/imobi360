import { Fragment, useMemo, useState } from "react";
import { brl } from "@/lib/api";
import { Card } from "@/components/Kit";

// Tela de simulação no modelo do simulador do Salto Imperial: planos em botões, parcela sempre à vista,
// parcelas por ano. Só muda a forma de mostrar; os valores vêm prontos do cálculo do produto.

const PASSO = { mensal: 1, semestral: 6, anual: 12 };
const parseBR = (s) => { const m = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(s || ""); return m ? new Date(+m[3], +m[2] - 1, +m[1]) : null; };
const mesesEntre = (a, b) => (b.getFullYear() - a.getFullYear()) * 12 + b.getMonth() - a.getMonth();
const ehMensal = (s) => (s.periodicidade || "mensal") === "mensal" && Number(s.qtd) > 1;

/** Parcela principal do plano: a primeira série mensal (ou a primeira série). */
export const parcelaPrincipal = (p) => {
  const s = p?.series?.find(ehMensal) || p?.series?.[0];
  return s ? { qtd: Number(s.qtd), valor: Number(s.valor) } : null;
};

/** Nome curto para o botão: "120x mensais (0,99% a.m.)" → "120x mensais". */
const nomeCurto = (n) => String(n || "").replace(/\s*\([^)]*\)\s*/g, " ").replace(/\s+/g, " ").trim();

/** Correção projetada (informativa): taxa ao mês quando o índice é mensal (ex.: IPCA do Unique), senão ao ano. */
const taxaProj = (proj) => {
  if (!proj) return null;
  const am = proj.taxa_estimada_am != null ? Number(proj.taxa_estimada_am) / 100 : null;
  const aa = proj.taxa_estimada_aa != null ? Number(proj.taxa_estimada_aa) / 100 : null;
  const mensal = proj.periodicidade ? proj.periodicidade === "mensal" : am != null;
  if (mensal && (am || aa)) return { mensal: true, taxa: am ?? (1 + aa) ** (1 / 12) - 1 };
  if (aa || am) return { mensal: false, taxa: aa ?? (1 + am) ** 12 - 1 };
  return null;
};
const ehPlanoFacil = (s) => /plano f/i.test(s?.descricao || "");

/** Calendário do plano: cada parcela com mês (contado da 1ª parcela), valor e tipo. */
export function cronograma(p) {
  const ss = (p?.series || []).map((s) => ({ ...s, d: parseBR(s.inicio) }));
  const datas = ss.map((s) => s.d).filter(Boolean);
  if (!datas.length) return [];
  const ini = new Date(Math.min(...datas));
  const out = [];
  ss.forEach((s) => {
    const passo = PASSO[s.periodicidade || "mensal"] || 1;
    const base = s.d ? mesesEntre(ini, s.d) : 0;
    for (let k = 0; k < Number(s.qtd || 0); k++) out.push({ mes: base + k * passo, valor: Number(s.valor), mensal: ehMensal(s), pf: ehPlanoFacil(s), descricao: s.descricao });
  });
  return out.sort((a, b) => a.mes - b.mes);
}

export function PlanosChips({ planos, plano, onPlano }) {
  if (!planos?.length) return null;
  return (
    <div className="flex flex-wrap gap-2" role="group" aria-label="Plano de pagamento" data-testid="planos-chips">
      {planos.map((p) => {
        const pp = parcelaPrincipal(p);
        const on = plano === p.id;
        return (
          <button key={p.id} type="button" aria-pressed={on} onClick={() => onPlano?.(p.id)} data-testid={`plano-chip-${p.id}`}
            className={`min-h-[44px] rounded-2xl border px-3.5 py-2 text-left transition-colors ${on ? "border-primary bg-primary text-primary-foreground" : "bg-card"}`}>
            <span className="block whitespace-nowrap text-sm font-semibold">{nomeCurto(p.nome)}</span>
            {pp && <span className={`tabular block whitespace-nowrap text-[11px] ${on ? "opacity-90" : "text-muted-foreground"}`}>{pp.qtd > 1 ? `${brl(pp.valor)}/parc.` : brl(pp.valor)}</span>}
          </button>
        );
      })}
    </div>
  );
}

/** Detalhe do plano escolhido (no celular, no lugar da tabela larga). */
export function PlanoDetalhe({ p, ordem }) {
  if (!p) return null;
  const o = ordem ? ordem(p) : { series: p.series };
  return (
    <div className="mt-3 rounded-xl bg-secondary p-3 text-sm" data-testid="plano-detalhe">
      <p className="font-semibold">{p.nome}</p>
      {p.subtitulo && <p className="text-xs font-semibold text-emerald-700">{p.subtitulo}</p>}
      <div className="mt-2 space-y-1.5">
        {o.series.map((s, i) => (
          <Fragment key={i}>
            {o.rotPf && i === 0 && <p className="text-[11px] font-bold text-emerald-800">{o.rotPf}</p>}
            {o.rotFin && i === o.iFin && <p className="text-[11px] font-bold text-emerald-800">{o.rotFin}</p>}
            <div className="flex justify-between gap-2" data-testid={`plano-detalhe-serie-${i}`}>
              <span className="min-w-0 text-xs text-muted-foreground">{s.descricao}{s.inicio && ` · 1ª ${s.inicio}`}</span>
              <span className="tabular shrink-0 font-semibold">{s.qtd} × {brl(s.valor)}</span>
            </div>
          </Fragment>
        ))}
      </div>
      <div className="mt-2 flex justify-between border-t pt-2 font-bold"><span>Total</span><span className="tabular">{brl(p.total)}</span></div>
    </div>
  );
}

const Seg = ({ value, options, onChange, tid }) => (
  <div className="flex rounded-xl bg-secondary p-0.5" data-testid={tid}>
    {options.map(([v, l]) => (
      <button key={v} type="button" aria-pressed={value === v} onClick={() => onChange(v)} data-testid={`${tid}-${v}`}
        className={`min-h-[34px] flex-1 whitespace-nowrap rounded-lg px-2.5 text-xs font-semibold ${value === v ? "bg-card shadow-sm" : "text-muted-foreground"}`}>{l}</button>
    ))}
  </div>
);

const pctBR = (x, c = 2) => String(+(x * 100).toFixed(c)).replace(".", ",");

/** Parcelas do plano escolhido: tabela Por ano / Mês a mês (sem gráfico, a pedido do Marcone).
 * Cada ano mostra de que parte do plano são as mensais (Plano Fácil ou financiamento). A projeção segue a
 * periodicidade do índice do produto: mensal (IPCA do Unique) corrige todo mês; anual, uma vez por ano.
 * O Plano Fácil tem parcelas fixas e não entra na projeção. */
export function EvolucaoParcela({ p }) {
  const [vis, setVis] = useState("ano");
  const [proj, setProj] = useState("contrato");
  const cor = taxaProj(p?.projecao);
  const cron = useMemo(() => cronograma(p), [p]);
  if (!p || cron.length < 2) return null;
  const ind = p.projecao?.indice || "índice";
  const temPf = cron.some((x) => x.pf);
  const fat = (x) => (proj !== "projecao" || !cor || x.pf ? 1 : cor.mensal ? (1 + cor.taxa) ** x.mes : (1 + cor.taxa) ** Math.floor(x.mes / 12));
  // Linhas do "Por ano": uma por ano e por parte do plano (o ano em que o Plano Fácil acaba e o financiamento começa tem duas).
  const lin = [];
  const outras = {};
  cron.forEach((x) => {
    const ano = Math.floor(x.mes / 12) + 1;
    const v = x.valor * fat(x);
    if (!x.mensal) { outras[ano] = (outras[ano] || 0) + v; return; }
    const parte = x.pf ? "Plano Fácil" : temPf ? "Financiamento" : "";
    let l = lin.find((y) => y.ano === ano && y.parte === parte);
    if (!l) { l = { ano, parte, de: v, ate: v, n: 0 }; lin.push(l); }
    l.ate = v; l.n += 1;
  });
  Object.keys(outras).map(Number).forEach((ano) => { if (!lin.some((l) => l.ano === ano)) lin.push({ ano, parte: "", de: 0, ate: 0, n: 0 }); });
  lin.sort((a, b) => a.ano - b.ano || (a.parte === "Plano Fácil" ? -1 : 1));
  const temOutras = Object.keys(outras).length > 0;
  const valorLin = (l) => (!l.n ? "—" : Math.abs(l.ate - l.de) < 0.005 ? brl(l.de) : `${brl(l.de)} a ${brl(l.ate)}`);
  const aviso = !cor ? null : proj === "projecao"
    ? `Projeção com ${ind} de ${cor.mensal ? `${pctBR(cor.taxa, 4)}% a.m., aplicada todo mês` : `${pctBR(cor.taxa)}% a.a., aplicada uma vez por ano`}${temPf ? " sobre o financiamento; o Plano Fácil tem parcelas fixas" : ""}. Só informativa: o valor contratado é o da opção "Contratado".`
    : `Valores contratados, sem a correção ${cor.mensal ? "mensal " : ""}pelo ${ind}.`;
  const MES_MAX = 36;
  const vistos = new Set();
  return (
    <Card className="p-4" data-testid="evolucao-parcela">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <h4 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Parcelas por ano</h4>
        {cor && <Seg tid="evolucao-proj" value={proj} onChange={setProj} options={[["contrato", "Contratado"], ["projecao", `Com ${ind}`]]} />}
      </div>
      {aviso && <p className="mt-1 text-[11px] text-muted-foreground" data-testid="evolucao-aviso">{aviso}</p>}
      <div className="mb-1 mt-3 flex justify-end">
        <Seg tid="evolucao-vis" value={vis} onChange={setVis} options={[["ano", "Por ano"], ["mes", "Mês a mês"]]} />
      </div>
      <table className="tabular w-full text-sm">
        <thead className="text-left text-[11px] uppercase text-muted-foreground"><tr><th className="py-1">{vis === "ano" ? "Ano" : "Parcela"}</th><th className="py-1 text-right">{vis === "ano" ? "Mensal" : "Valor"}</th>{vis === "ano" && temOutras && <th className="py-1 text-right">Outras</th>}</tr></thead>
        <tbody>
          {vis === "ano" ? lin.map((l, i) => {
            const prim = !vistos.has(l.ano);
            vistos.add(l.ano);
            return (
              <tr key={i} className="border-t" data-testid={`evolucao-ano-${l.ano}${l.parte === "Plano Fácil" ? "-pf" : ""}`}>
                <td className="py-1.5">{l.ano}º ano{l.parte && <span className="block text-[11px] text-muted-foreground" data-testid={`evolucao-ano-${l.ano}-parte`}>{l.parte}{l.n > 0 && l.n < 12 ? ` (${l.n} ${l.n === 1 ? "mês" : "meses"})` : ""}</span>}</td>
                <td className="py-1.5 text-right">{valorLin(l)}</td>
                {temOutras && <td className="py-1.5 text-right">{prim && outras[l.ano] ? brl(outras[l.ano]) : "—"}</td>}
              </tr>
            );
          }) : cron.slice(0, MES_MAX).map((x, i) => (
            <tr key={i} className="border-t"><td className="py-1.5">{i + 1}ª{(!x.mensal || x.pf) && <span className="ml-1 text-[11px] text-muted-foreground">{x.descricao}</span>}</td><td className="py-1.5 text-right">{brl(x.valor * fat(x))}</td></tr>
          ))}
          {vis === "mes" && cron.length > MES_MAX && <tr className="border-t"><td colSpan={2} className="py-1.5 text-xs text-muted-foreground">… até a {cron.length}ª parcela</td></tr>}
        </tbody>
      </table>
    </Card>
  );
}

/** Barra fixa no rodapé do celular: plano e parcela sempre à vista, com o botão de salvar. */
export function BarraParcela({ r, plano, onSalvar, salvarDisabled, calculando, semMenu, rotulo = "Salvar" }) {
  const p = r?.planos?.find((x) => x.id === plano);
  if (!p) return null;
  const pp = parcelaPrincipal(p);
  return (
    <div className={`fixed inset-x-0 bottom-0 z-20 flex items-center gap-3 border-t bg-card/95 px-4 pt-2.5 backdrop-blur ${semMenu ? "" : "lg:left-64"} xl:hidden`} style={{ paddingBottom: "calc(0.625rem + env(safe-area-inset-bottom))" }} data-testid="barra-parcela">
      <div className={`min-w-0 flex-1 ${calculando ? "opacity-60" : ""}`}>
        <p className="truncate text-[11px] text-muted-foreground">{nomeCurto(p.nome)}{r.entrada?.total != null ? ` · entrada ${brl(r.entrada.total)}` : ""}</p>
        <p className="tabular font-display text-xl font-bold" data-testid="barra-parcela-valor">{pp ? brl(pp.valor) : brl(p.total)}</p>
      </div>
      {onSalvar && <button type="button" onClick={onSalvar} disabled={salvarDisabled} className="min-h-[44px] rounded-xl bg-primary px-5 text-sm font-bold text-primary-foreground disabled:opacity-50" data-testid="barra-parcela-salvar">{rotulo}</button>}
    </div>
  );
}

// ---------------- Entrada, plano escolhido, comparar e linha do tempo ----------------
const MES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
const mesAno = (d) => `${MES[d.getMonth()]}/${d.getFullYear()}`;
const addMeses = (d, m) => new Date(d.getFullYear(), d.getMonth() + m, 1);
const fimSerie = (s) => { const d = parseBR(s.inicio); return d ? addMeses(d, (Number(s.qtd || 1) - 1) * (PASSO[s.periodicidade || "mensal"] || 1)) : null; };
const periodo = (a, b) => (!a ? "" : !b || mesAno(a) === mesAno(b) ? mesAno(a) : `${mesAno(a)} a ${mesAno(b)}`);

/** Parcelas da entrada com data: do quadro (ato + lista) ou das partes. */
export function parcelasEntrada(r) {
  const q = r?.entrada?.quadro?.parcelas;
  const it = [];
  if (q?.lista?.length || q?.ato) {
    if (q.ato) it.push({ d: parseBR(q.ato.vencimento), v: Number(q.ato.total) });
    (q.lista || []).forEach((x) => it.push({ d: parseBR(x.vencimento), v: Number(x.total) }));
  } else (r?.entrada?.partes || []).forEach((p) => (p.parcelas || []).forEach((x) => it.push({ d: parseBR(x.vencimento), v: Number(x.valor) })));
  const by = new Map();
  it.filter((x) => x.d).forEach((x) => { const k = x.d.toISOString().slice(0, 10); by.set(k, { d: x.d, v: (by.get(k)?.v || 0) + x.v }); });
  return [...by.values()].sort((a, b) => a.d - b.d);
}

/** Valor total da entrada (o que o cliente paga antes do financiamento). */
export const totalEntrada = (r) => (r?.entrada?.quadro?.total?.valor != null ? Number(r.entrada.quadro.total.valor) : Number(r?.entrada?.total || 0));

const iguais = (xs) => xs.length > 0 && xs.every((x) => Math.abs(x.v - xs[0].v) < 0.01);

export function EntradaDestaque({ r }) {
  if (!r || r.erros?.length) return null;
  const tot = totalEntrada(r);
  const ps = parcelasEntrada(r);
  const resto = ps.slice(1);
  const pct = r.valor_final ? (tot / r.valor_final) * 100 : null;
  return (
    <div className="rounded-2xl border-2 border-primary bg-card p-4" data-testid="entrada-destaque">
      <p className="text-[11px] font-bold uppercase tracking-wide text-primary">Valor total da entrada</p>
      <p className="tabular font-display text-3xl font-bold text-primary" data-testid="entrada-destaque-valor">{brl(tot)}</p>
      <p className="text-xs text-muted-foreground">
        {pct != null && `${String(+pct.toFixed(2)).replace(".", ",")}% do valor de ${brl(r.valor_final)}`}
        {ps.length > 1 && <span className="block" data-testid="entrada-destaque-forma">No ato {brl(ps[0].v)} + {resto.length}× {iguais(resto) ? `de ${brl(resto[0].v)}` : `(total ${brl(resto.reduce((a, x) => a + x.v, 0))})`}</span>}
        {ps.length === 1 && <span className="block">Paga no ato</span>}
      </p>
    </div>
  );
}

/** Etapas da linha do tempo: entrada (ato e parcelas) e cada série do plano, com os meses. */
export function linhaDoTempo(r, p) {
  const t = [];
  const ps = parcelasEntrada(r);
  if (ps.length) t.push({ q: ps.length === 1 ? ps[0].d.toLocaleDateString("pt-BR") : `Ato · ${ps[0].d.toLocaleDateString("pt-BR")}`, o: `${ps.length === 1 ? "Entrada" : "Ato"} de ${brl(ps[0].v)}` });
  const resto = ps.slice(1);
  if (resto.length) t.push({ q: periodo(resto[0].d, resto[resto.length - 1].d), o: `Entrada em ${resto.length}× ${iguais(resto) ? `de ${brl(resto[0].v)}` : `(total ${brl(resto.reduce((a, x) => a + x.v, 0))})`}` });
  [...(p?.series || [])].map((s) => ({ ...s, d: parseBR(s.inicio) })).sort((a, b) => (a.d || 0) - (b.d || 0)).forEach((s, i, arr) => {
    t.push({ q: periodo(s.d, fimSerie(s)), o: `${s.descricao}: ${s.qtd}× ${brl(s.valor)}`, fin: i === arr.length - 1 });
  });
  return t;
}

export function LinhaDoTempo({ r, p, className = "", horizontal = false }) {
  if (!r || !p || r.erros?.length) return null;
  const t = linhaDoTempo(r, p);
  if (!t.length) return null;
  const parcelada = parcelasEntrada(r).length > 1;
  if (horizontal) return (
    <div className={className} data-testid="linha-do-tempo-horizontal">
      <p className="mb-3 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Linha do tempo</p>
      <ol className="flex">
        {t.map((x, i) => (
          <li key={i} className="relative min-w-0 flex-1 pr-4 pt-5" data-testid={`linha-do-tempo-h-${i}`}>
            <span className={`absolute left-0 right-0 top-[5px] h-0.5 bg-border ${i === t.length - 1 ? "hidden" : ""}`} />
            <span className={`absolute left-0 top-0 h-3 w-3 rounded-full border-2 border-primary ${x.fin ? "bg-primary" : "bg-card"}`} />
            <span className="block text-[11px] font-bold uppercase tracking-wide text-muted-foreground">{x.q}</span>
            <span className="tabular text-sm">{x.o}</span>
          </li>
        ))}
      </ol>
      {parcelada && <p className="mt-3 text-[11px] text-muted-foreground">O financiamento começa depois da quitação da entrada.</p>}
    </div>
  );
  return (
    <div className={className} data-testid="linha-do-tempo">
      <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Linha do tempo</p>
      <ol className="ml-1.5">
        {t.map((x, i) => (
          <li key={i} className={`relative border-l-2 pb-3 pl-5 last:border-transparent last:pb-0`} data-testid={`linha-do-tempo-${i}`}>
            <span className={`absolute -left-[7px] top-0.5 h-3 w-3 rounded-full border-2 border-primary ${x.fin ? "bg-primary" : "bg-card"}`} />
            <span className="block text-[11px] font-bold uppercase tracking-wide text-muted-foreground">{x.q}</span>
            <span className="tabular text-sm">{x.o}</span>
          </li>
        ))}
      </ol>
      {parcelada && <p className="mt-2 text-[11px] text-muted-foreground">O financiamento começa depois da quitação da entrada.</p>}
    </div>
  );
}

const Quadro = ({ t, p }) => (
  <div className="min-w-0 rounded-xl border p-3 text-sm" data-testid="plano-quadro">
    <p className="mb-1 text-xs font-bold">{t}</p>
    {(p.series || []).map((s, i) => (
      <div key={i} className="mb-1"><span className="block text-[11px] text-muted-foreground">{s.descricao}</span><b className="tabular font-display text-base">{s.qtd}× {brl(s.valor)}</b></div>
    ))}
    <p className="tabular mt-1 text-xs text-muted-foreground">Total {brl(p.total)}</p>
  </div>
);

/** Plano escolhido: planos em botões, o detalhe do escolhido, linha do tempo (fora do notebook) e o comparar escondido num botão. */
export function PlanoEscolhido({ r, plano, onPlano, ordem }) {
  const [cmpOn, setCmpOn] = useState(false);
  const [cmp, setCmp] = useState(null);
  if (!r?.planos?.length) return null;
  const p = r.planos.find((x) => x.id === plano) || r.planos[0];
  const outros = r.planos.filter((x) => x.id !== p.id);
  const c = outros.find((x) => x.id === cmp) || outros[outros.length - 1];
  return (
    <Card className="space-y-3 p-4" data-testid="plano-escolhido">
      <h4 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Plano de pagamento</h4>
      <PlanosChips planos={r.planos} plano={p.id} onPlano={onPlano} />
      <PlanoDetalhe p={p} ordem={ordem} />
      <LinhaDoTempo r={r} p={p} className="xl:hidden" />
      {outros.length > 0 && (
        <>
          {cmpOn && (
            <div className="space-y-2" data-testid="comparar">
              <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Plano para comparar</p>
              <div className="flex flex-wrap gap-2">
                {outros.map((x) => <button key={x.id} type="button" aria-pressed={c?.id === x.id} onClick={() => setCmp(x.id)} data-testid={`comparar-chip-${x.id}`} className={`rounded-full border px-3 py-1.5 text-xs font-semibold ${c?.id === x.id ? "border-primary bg-primary text-primary-foreground" : "bg-card"}`}>{nomeCurto(x.nome)}</button>)}
              </div>
              {c && <div className="grid grid-cols-2 gap-2"><Quadro t={`Escolhido: ${nomeCurto(p.nome)}`} p={p} /><Quadro t={`Comparado: ${nomeCurto(c.nome)}`} p={c} /></div>}
            </div>
          )}
          <button type="button" onClick={() => setCmpOn(!cmpOn)} className="min-h-[40px] w-full rounded-xl border text-sm font-semibold" data-testid="comparar-btn">{cmpOn ? "Fechar comparação" : "Comparar com outro plano"}</button>
        </>
      )}
    </Card>
  );
}

/** Coluna lateral do notebook: parcela em destaque, salvar e a linha do tempo, fixa enquanto a tela rola. */
export function ResumoLateral({ r, plano, onSalvar, salvarDisabled, calculando, extra }) {
  const p = r?.planos?.find((x) => x.id === plano) || r?.planos?.[0];
  const pp = parcelaPrincipal(p);
  return (
    <div className="sticky top-4 hidden space-y-3 xl:block" data-testid="resumo-lateral">
      <div className={`rounded-2xl bg-primary p-4 text-primary-foreground ${calculando ? "opacity-70" : ""}`}>
        <p className="text-xs opacity-85">{p ? `${nomeCurto(p.nome)} · entrada ${brl(totalEntrada(r))}` : "Escolha o lote e as condições"}</p>
        <p className="tabular font-display text-3xl font-bold" data-testid="resumo-lateral-parcela">{pp ? brl(pp.valor) : "—"}</p>
        {onSalvar && <button type="button" onClick={onSalvar} disabled={salvarDisabled} className="mt-2 min-h-[42px] w-full rounded-xl bg-card text-sm font-bold text-foreground disabled:opacity-50" data-testid="resumo-lateral-salvar">Salvar simulação</button>}
      </div>
      {extra}
      {p && !r.erros?.length && <Card className="p-4"><LinhaDoTempo r={r} p={p} /></Card>}
    </div>
  );
}
