import { Fragment, useState } from "react";
import { AlertTriangle, ChevronDown, XCircle } from "lucide-react";
import { brl } from "@/lib/api";
import { Card } from "@/components/Kit";
import { useAuth } from "@/context/Auth";
import { Composicao, ordemPlano } from "@/components/CalcResult";
import { EvolucaoParcela, parcelaPrincipal, parcelasEntrada, totalEntrada } from "@/components/SimulacaoCelular";

// Tela da simulação salva, enxuta: cada valor aparece uma vez. Resumo (lote, entrada, parcela),
// a entrada (de onde vem e quando paga), o plano escolhido e, recolhidos, os detalhes.

const pctBR = (v) => `${String(+Number(v).toFixed(2)).replace(".", ",")}%`;
const dataBR = (d) => d.toLocaleDateString("pt-BR");
const nomeCurto = (n) => String(n || "").replace(/\s*\([^)]*\)\s*/g, " ").replace(/\s+/g, " ").trim();
const PASSO = { mensal: 1, semestral: 6, anual: 12 };
/** Data da última parcela da série (a partir da 1ª e da periodicidade). */
const ultima = (s) => { const m = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(s.inicio || ""); if (!m) return ""; const d = new Date(+m[3], +m[2] - 1 + (Number(s.qtd) - 1) * (PASSO[s.periodicidade || "mensal"] || 1), 1); const dia = Math.min(+m[1], new Date(d.getFullYear(), d.getMonth() + 1, 0).getDate()); return `${String(dia).padStart(2, "0")}/${String(d.getMonth() + 1).padStart(2, "0")}/${d.getFullYear()}`; };
const Titulo = ({ children }) => <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">{children}</h4>;

/** Bloco recolhido: o título abre e fecha o conteúdo. */
export function Recolhido({ titulo, children, testid, inicial = false }) {
  const [on, setOn] = useState(inicial);
  return (
    <div className="rounded-xl border bg-card" data-testid={testid}>
      <button type="button" onClick={() => setOn(!on)} aria-expanded={on} className="flex min-h-[44px] w-full items-center justify-between px-4 text-left text-sm font-semibold" data-testid={`${testid}-btn`}>
        {titulo}<ChevronDown className={`h-4 w-4 transition-transform ${on ? "rotate-180" : ""}`} />
      </button>
      {on && <div className="border-t p-3">{children}</div>}
    </div>
  );
}

/** De onde vem a entrada: os itens do quadro ou as partes (loteadora / imobiliária), sem repetir o total. */
function itensEntrada(r) {
  const q = r.entrada?.quadro;
  if (q?.itens?.length) return q.itens.map((x) => ({ rot: x.rotulo, det: x.detalhe, v: x.valor }));
  if (q) {
    const lin = [];
    ["loteadora", "imobiliaria"].forEach((k) => {
      const b = q[k];
      if (!b?.valor) return;
      if (b.partes?.length > 1) b.partes.forEach((p) => lin.push({ rot: p.nome, v: p.valor }));
      else { const n = b.partes?.[0]?.nome || b.rotulo.replace(/^Entrada da /, "").replace(/^loteadora \((.+)\)$/, "$1"); lin.push({ rot: n.charAt(0).toUpperCase() + n.slice(1), v: b.valor, div: b.divisao_interna }); }
    });
    return lin;
  }
  return (r.entrada?.partes || []).map((p) => ({ rot: p.nome, v: p.valor, div: p.divisao }));
}

export default function SimulacaoSalva({ r, plano, titulo }) {
  const { can } = useAuth();
  const [outros, setOutros] = useState(false);
  if (!r) return null;
  const errosBloq = (r.erros || []).filter((e) => !(r.erros_parcelas || []).includes(e));
  if (errosBloq.length) return <div className="space-y-1 rounded-lg bg-red-50 p-3 text-sm text-red-800" data-testid="calc-erros">{errosBloq.map((e) => <p key={e} className="flex gap-2"><XCircle className="mt-0.5 h-4 w-4 shrink-0" />{e}</p>)}</div>;
  const interno = can("comissao.ver");
  const p = r.planos?.find((x) => x.id === plano) || r.planos?.[0];
  const pp = parcelaPrincipal(p);
  const ent = totalEntrada(r);
  const ps = parcelasEntrada(r);
  const parcelada = ps.length > 1;
  const desconto = [...(r.entrada?.quadro?.descontos || []).filter((d) => d.aplicado !== false), ...(r.desconto_corretor > 0 ? [{ rotulo: "Desconto do corretor", valor: r.desconto_corretor }] : [])];
  const descTotal = desconto.reduce((a, d) => a + Number(d.valor || 0), 0) || Number(r.desconto_total || 0);
  const itens = itensEntrada(r);
  const serieExtra = p?.series?.filter((s) => !(pp && Number(s.qtd) === pp.qtd && Number(s.valor) === pp.valor)) || [];
  const o = p ? ordemPlano(p) : null;
  const tiles = [
    ["Valor do lote", r.valor_final, descTotal > 0 ? `${r.valor_calculo ? "Informado" : "Tabela"} ${brl(r.valor_base)} − desconto ${brl(descTotal)}` : null, "calc-valor-final"],
    ["Entrada", ent, ps.length ? (parcelada ? `Ato ${brl(ps[0].v)} + ${ps.length - 1} parcela${ps.length > 2 ? "s" : ""}` : `No ato, ${dataBR(ps[0].d)}`) : null, "calc-entrada-total"],
    ["Parcela", pp?.valor, p ? `${pp?.qtd} parcelas${p.series?.[0]?.inicio ? `, a 1ª em ${p.series.find((s) => Number(s.qtd) === pp?.qtd)?.inicio || p.series[0].inicio}` : ""}${serieExtra.length ? " + outras (ver plano)" : ""}` : null, "calc-parcela"],
  ];
  return (
    <div className="min-w-0 space-y-4" data-testid="simulacao-salva">
      {r.alertas?.length > 0 && <div className="space-y-1 rounded-lg bg-amber-50 p-3 text-sm text-amber-900" data-testid="calc-alertas">{r.alertas.map((e) => <p key={e} className="flex gap-2"><AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />{e}</p>)}</div>}
      <Card className="p-4" data-testid="simulacao-resumo">
        {titulo && <p className="mb-3 font-display text-lg font-semibold" data-testid="simulacao-cenario-nome">{titulo}</p>}
        <div className="grid gap-3 sm:grid-cols-3">
          {tiles.map(([k, v, sub, tid], i) => (
            <div key={k} className={`min-w-0 rounded-xl p-3 ${i === 2 ? "bg-primary text-primary-foreground" : "bg-secondary"}`}>
              <p className={`text-[11px] font-semibold uppercase tracking-wide ${i === 2 ? "opacity-85" : "text-muted-foreground"}`}>{k}</p>
              <p className="tabular break-words font-display text-2xl font-bold" data-testid={tid}>{v == null ? "—" : brl(v)}</p>
              {sub && <p className={`text-xs ${i === 2 ? "opacity-85" : "text-muted-foreground"}`}>{sub}</p>}
            </div>
          ))}
        </div>
        {r.valor_calculo > 0 && <p className="mt-2 text-xs text-muted-foreground" data-testid="simulacao-valor-informado">Calculada pelo valor informado de <b className="tabular text-foreground">{brl(r.valor_calculo)}</b>. Valor do lote: {brl(r.valor_lote)} ({brl(Math.abs(r.diferenca_valor))} {r.diferenca_valor < 0 ? "a menos" : "a mais"}).</p>}
        <p className="mt-2 text-xs text-muted-foreground" data-testid="calc-saldo">Saldo financiado: <b className="tabular text-foreground">{brl(r.saldo)}</b>{r.valor_final ? ` · entrada de ${pctBR((ent / r.valor_final) * 100)}` : ""}</p>
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="p-4" data-testid="simulacao-entrada">
          <Titulo>Entrada</Titulo>
          {desconto.map((d, i) => (
            <div key={`d${i}`} className="flex justify-between gap-2 border-b py-1.5 text-sm" data-testid={`quadro-desconto-${i}`}><span>{d.rotulo.replace(/\s*[–-]\s*R\$.*$/, "")}</span><span className="tabular font-semibold text-emerald-800">− {brl(d.valor)}</span></div>
          ))}
          {itens.map((x, i) => (
            <div key={i} className="border-b py-1.5 text-sm" data-testid={`entrada-item-${i}`}>
              <div className="flex justify-between gap-2"><span>{x.rot}</span><span className="tabular font-semibold">{brl(x.v)}</span></div>
              {x.det && <p className="text-[11px] text-muted-foreground">{x.det}</p>}
              {interno && x.div && <p className="text-[11px] text-emerald-800">Divisão interna: {Object.entries(x.div).map(([k, v]) => `${k} ${brl(v)}`).join(" · ")}</p>}
            </div>
          ))}
          {parcelada && (
            <div className="mt-2" data-testid="entrada-parcelas">
              <p className="mb-1 text-xs font-semibold text-muted-foreground">Quando paga</p>
              {ps.map((x, i) => <div key={i} className="flex justify-between py-0.5 text-sm" data-testid={`entrada-parcela-${i}`}><span>{i === 0 ? "Ato" : `${i}ª parcela`} · {dataBR(x.d)}</span><span className="tabular">{brl(x.v)}</span></div>)}
            </div>
          )}
          <div className="mt-2 flex justify-between border-t pt-2 text-sm font-bold"><span>Total da entrada</span><span className="tabular">{brl(ent)}</span></div>
          {r.coordenacao && <p className="mt-2 text-xs text-muted-foreground" data-testid="calc-coordenacao">Coordenação {pctBR(r.coordenacao.pct)}: <b className="tabular">{brl(r.coordenacao.valor)}</b> (cobrada à parte, não reduz o saldo)</p>}
          {r.entrada?.quadro?.aviso && <p className="mt-2 text-xs font-semibold text-amber-800">{r.entrada.quadro.aviso}</p>}
        </Card>

        {p && (
          <Card className="p-4" data-testid="simulacao-plano">
            <Titulo>Plano de pagamento · {nomeCurto(p.nome)}</Titulo>
            {p.subtitulo && <p className="mb-1 text-xs font-semibold text-emerald-700">{p.subtitulo}</p>}
            {o.series.map((s, i) => (
              <Fragment key={i}>
                {o.rotPf && i === 0 && <p className="text-[11px] font-bold text-emerald-800">{o.rotPf}</p>}
                {o.rotFin && i === o.iFin && <p className="text-[11px] font-bold text-emerald-800">{o.rotFin}</p>}
                <div className="flex justify-between gap-2 border-b py-1.5 text-sm" data-testid={`plano-serie-${i}`}>
                  <span>{s.descricao}{s.inicio && <span className="block text-[11px] text-muted-foreground">{Number(s.qtd) > 1 ? `de ${s.inicio} a ${ultima(s)}` : `em ${s.inicio}`}</span>}</span>
                  <span className="tabular shrink-0 font-semibold">{s.qtd} × {brl(s.valor)}</span>
                </div>
              </Fragment>
            ))}
            <div className="mt-2 flex justify-between text-sm font-bold"><span>Total do plano</span><span className="tabular">{brl(p.total)}</span></div>
            {p.projecao && <p className="mt-1 text-[11px] text-muted-foreground">Com {p.projecao.indice} estimado, a última parcela ficaria perto de {brl(p.projecao.ultima_parcela_estimada)} (só informativo).</p>}
            {r.planos.length > 1 && (
              <>
                <button type="button" onClick={() => setOutros(!outros)} className="mt-3 text-xs font-semibold text-primary underline" data-testid="outros-planos-btn">{outros ? "Esconder os outros planos" : `Ver os outros planos (${r.planos.length - 1})`}</button>
                {outros && (
                  <div className="mt-2 divide-y rounded-lg border text-sm" data-testid="outros-planos">
                    {r.planos.filter((x) => x.id !== p.id).map((x) => { const q = parcelaPrincipal(x); return <div key={x.id} className="flex justify-between gap-2 px-3 py-1.5"><span>{nomeCurto(x.nome)}</span><span className="tabular">{q ? `${q.qtd} × ${brl(q.valor)}` : ""} <span className="text-[11px] text-muted-foreground">· total {brl(x.total)}</span></span></div>; })}
                  </div>
                )}
              </>
            )}
          </Card>
        )}
      </div>

      {p && <Recolhido titulo="Parcelas ano a ano" testid="simulacao-anos"><EvolucaoParcela p={p} /></Recolhido>}
      <Recolhido titulo="Composição dos pagamentos (loteadora e imobiliária)" testid="simulacao-composicao"><Composicao interno={interno} c={r.composicoes?.[p?.id] || (r.planos?.[0] && r.composicoes?.[r.planos[0].id])} /></Recolhido>
    </div>
  );
}
