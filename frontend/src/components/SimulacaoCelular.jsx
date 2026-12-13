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

/** Taxa anual do índice projetado (informativa), ou 0. */
const taxaProjAA = (proj) => (!proj ? 0 : proj.taxa_estimada_aa != null ? Number(proj.taxa_estimada_aa) / 100 : proj.taxa_estimada_am != null ? (1 + Number(proj.taxa_estimada_am) / 100) ** 12 - 1 : 0);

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
    for (let k = 0; k < Number(s.qtd || 0); k++) out.push({ mes: base + k * passo, valor: Number(s.valor), mensal: ehMensal(s), descricao: s.descricao });
  });
  return out.sort((a, b) => a.mes - b.mes);
}

export function PlanosChips({ planos, plano, onPlano }) {
  if (!planos?.length) return null;
  return (
    <div className="-mx-4 flex gap-2 overflow-x-auto px-4 pb-1 [scrollbar-width:none]" role="group" aria-label="Plano de pagamento" data-testid="planos-chips">
      {planos.map((p) => {
        const pp = parcelaPrincipal(p);
        const on = plano === p.id;
        return (
          <button key={p.id} type="button" aria-pressed={on} onClick={() => onPlano?.(p.id)} data-testid={`plano-chip-${p.id}`}
            className={`min-h-[44px] shrink-0 rounded-2xl border px-3.5 py-2 text-left transition-colors ${on ? "border-primary bg-primary text-primary-foreground" : "bg-card"}`}>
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

/** Parcelas do plano escolhido: tabela Por ano / Mês a mês (sem gráfico, a pedido do Marcone). */
export function EvolucaoParcela({ p }) {
  const [vis, setVis] = useState("ano");
  const [proj, setProj] = useState("contrato");
  const aa = taxaProjAA(p?.projecao);
  const cron = useMemo(() => cronograma(p), [p]);
  if (!p || cron.length < 2) return null;
  const fat = (mes) => (proj === "projecao" && aa ? (1 + aa) ** Math.floor(mes / 12) : 1);
  const anos = [];
  cron.forEach((x) => {
    const a = Math.floor(x.mes / 12);
    anos[a] = anos[a] || { mensal: 0, outras: 0, total: 0 };
    const v = x.valor * fat(x.mes);
    if (x.mensal) anos[a].mensal = Math.max(anos[a].mensal, v); else anos[a].outras += v;
    anos[a].total += v;
  });
  const lin = anos.map((v, i) => ({ ano: i + 1, ...(v || { mensal: 0, outras: 0, total: 0 }) }));
  const temOutras = lin.some((l) => l.outras > 0);
  const MES_MAX = 36;
  return (
    <Card className="p-4" data-testid="evolucao-parcela">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <h4 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Parcelas por ano</h4>
        {aa > 0 && <Seg tid="evolucao-proj" value={proj} onChange={setProj} options={[["contrato", "Contratado"], ["projecao", `Com ${p.projecao.indice || "índice"}`]]} />}
      </div>
      {aa > 0 && <p className="mt-1 text-[11px] text-muted-foreground" data-testid="evolucao-aviso">{proj === "projecao" ? `Projeção com ${p.projecao.indice || "índice"} de ${String(+(aa * 100).toFixed(2)).replace(".", ",")}% a.a., aplicada uma vez por ano. Só informativa: o valor contratado é o da opção "Contratado".` : `Valores contratados, sem a correção pelo ${p.projecao.indice || "índice"}.`}</p>}
      <div className="mb-1 mt-3 flex justify-end">
        <Seg tid="evolucao-vis" value={vis} onChange={setVis} options={[["ano", "Por ano"], ["mes", "Mês a mês"]]} />
      </div>
      <table className="tabular w-full text-sm">
        <thead className="text-left text-[11px] uppercase text-muted-foreground"><tr><th className="py-1">{vis === "ano" ? "Ano" : "Parcela"}</th><th className="py-1 text-right">{vis === "ano" ? "Mensal" : "Valor"}</th>{vis === "ano" && temOutras && <th className="py-1 text-right">Outras</th>}</tr></thead>
        <tbody>
          {vis === "ano" ? lin.map((l) => (
            <tr key={l.ano} className="border-t" data-testid={`evolucao-ano-${l.ano}`}><td className="py-1.5">{l.ano}º ano</td><td className="py-1.5 text-right">{l.mensal ? brl(l.mensal) : "—"}</td>{temOutras && <td className="py-1.5 text-right">{l.outras ? brl(l.outras) : "—"}</td>}</tr>
          )) : cron.slice(0, MES_MAX).map((x, i) => (
            <tr key={i} className="border-t"><td className="py-1.5">{i + 1}ª{!x.mensal && <span className="ml-1 text-[11px] text-muted-foreground">{x.descricao}</span>}</td><td className="py-1.5 text-right">{brl(x.valor * fat(x.mes))}</td></tr>
          ))}
          {vis === "mes" && cron.length > MES_MAX && <tr className="border-t"><td colSpan={2} className="py-1.5 text-xs text-muted-foreground">… até a {cron.length}ª parcela</td></tr>}
        </tbody>
      </table>
    </Card>
  );
}

/** Barra fixa no rodapé do celular: plano e parcela sempre à vista, com o botão de salvar. */
export function BarraParcela({ r, plano, onSalvar, salvarDisabled, calculando }) {
  const p = r?.planos?.find((x) => x.id === plano);
  if (!p) return null;
  const pp = parcelaPrincipal(p);
  return (
    <div className="fixed inset-x-0 bottom-0 z-20 flex items-center gap-3 border-t bg-card/95 px-4 pt-2.5 backdrop-blur sm:hidden" style={{ paddingBottom: "calc(0.625rem + env(safe-area-inset-bottom))" }} data-testid="barra-parcela">
      <div className={`min-w-0 flex-1 ${calculando ? "opacity-60" : ""}`}>
        <p className="truncate text-[11px] text-muted-foreground">{nomeCurto(p.nome)}{r.entrada?.total != null ? ` · entrada ${brl(r.entrada.total)}` : ""}</p>
        <p className="tabular font-display text-xl font-bold" data-testid="barra-parcela-valor">{pp ? brl(pp.valor) : brl(p.total)}</p>
      </div>
      {onSalvar && <button type="button" onClick={onSalvar} disabled={salvarDisabled} className="min-h-[44px] rounded-xl bg-primary px-5 text-sm font-bold text-primary-foreground disabled:opacity-50" data-testid="barra-parcela-salvar">Salvar</button>}
    </div>
  );
}
