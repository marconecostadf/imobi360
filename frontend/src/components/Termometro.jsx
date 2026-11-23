import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Snowflake, Sun, Flame, CircleDashed } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, TextField } from "@/components/Kit";
import { useAuth } from "@/context/Auth";

export const TERMO = {
  nao_avaliado: { rot: "Não avaliado", cls: "bg-stone-100 text-stone-600 border-stone-300", Icon: CircleDashed },
  frio: { rot: "Frio", cls: "bg-sky-100 text-sky-800 border-sky-300", Icon: Snowflake },
  morno: { rot: "Morno", cls: "bg-amber-100 text-amber-800 border-amber-300", Icon: Sun },
  quente: { rot: "Quente", cls: "bg-red-100 text-red-700 border-red-300", Icon: Flame },
};
export const termoDe = (ld) => ld?.termometro?.valor || "nao_avaliado";
export const termoVencido = (ld, dias = 3) => !ld?.encerrado && new Date(ld?.termometro?.em || ld?.created_at || 0) < new Date(Date.now() - dias * 864e5);

// Selo do termômetro no card/lista/lead: toque para trocar (sem mudar a cor do card).
export function TermoSelo({ ld, onChange, testid, dias = 3 }) {
  const [abrir, setAbrir] = useState(false);
  const [obs, setObs] = useState("");
  const v = termoDe(ld);
  const T = TERMO[v];
  const set = async (nv) => {
    try { await api.put(`/leads/${ld.id}/termometro`, { valor: nv, obs }); toast.success(`Termômetro: ${TERMO[nv].rot}`); setAbrir(false); setObs(""); onChange?.(nv); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <span className="relative inline-flex flex-wrap items-center gap-1" onClick={(e) => e.stopPropagation()}>
      <button type="button" onClick={() => setAbrir(!abrir)} className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-semibold ${T.cls}`} data-testid={testid}><T.Icon className="h-3 w-3" />{T.rot}</button>
      {termoVencido(ld, dias) && <span className="rounded bg-stone-800 px-1 text-[9px] font-bold text-white" data-testid={`${testid}-atualizar`}>Atualizar termômetro</span>}
      {abrir && <div className="absolute left-0 top-6 z-30 w-52 space-y-1 rounded-lg border bg-card p-2 shadow-lg" data-testid={`${testid}-menu`}>
        {["frio", "morno", "quente", "nao_avaliado"].map((k) => { const X = TERMO[k]; return <button key={k} type="button" onClick={() => set(k)} className={`flex w-full items-center gap-1 rounded border px-2 py-1 text-xs ${X.cls} ${k === v ? "ring-2 ring-primary" : ""}`} data-testid={`${testid}-op-${k}`}><X.Icon className="h-3 w-3" />{X.rot}</button>; })}
        <input className="h-7 w-full rounded border px-1 text-xs" placeholder="Observação (opcional)" value={obs} onChange={(e) => setObs(e.target.value)} data-testid={`${testid}-obs`} />
      </div>}
    </span>
  );
}

export function TermoFiltro({ valor, onChange, testid = "crm-filtro-termo" }) {
  return (
    <div className="flex flex-wrap items-center gap-1 text-xs" data-testid={testid}>
      <span className="font-semibold">Termômetro:</span>
      {["", ...Object.keys(TERMO)].map((k) => <button key={k || "todos"} onClick={() => onChange(k)} data-testid={`${testid}-${k || "todos"}`}
        className={`rounded-full border px-2 py-0.5 ${valor === k ? "bg-primary text-white" : k ? TERMO[k].cls : "bg-card"}`}>{k ? TERMO[k].rot : "Todos"}</button>)}
    </div>
  );
}

export { ImportarPlanilha } from "@/components/ImportarPlanilha";

export function ImportacaoCfg() {
  const { can } = useAuth();
  const [c, setC] = useState(null);
  useEffect(() => { api.get("/importacao/config").then((r) => setC(r.data)); }, []);
  if (!c) return null;
  return (
    <Card className="space-y-3 p-4" data-testid="importacao-cfg"><p className="font-semibold">Importação de planilha e termômetro</p>
      <div className="grid gap-3 md:grid-cols-3">
        <TextField label="Máximo de linhas por importação" type="number" value={c.max_linhas} onChange={(v) => setC({ ...c, max_linhas: v })} testid="imp-cfg-max" />
        <TextField label="Follow-ups de importados por dia útil" type="number" value={c.fu_por_dia} onChange={(v) => setC({ ...c, fu_por_dia: v })} testid="imp-cfg-fu" />
        <TextField label="Lembrete do termômetro após (dias)" type="number" value={c.termometro_dias} onChange={(v) => setC({ ...c, termometro_dias: v })} testid="imp-cfg-termo" />
        <TextField label="DDD padrão da imobiliária (telefones sem DDD)" value={c.ddd_padrao || ""} onChange={(v) => setC({ ...c, ddd_padrao: v })} testid="imp-cfg-ddd" />
      </div>
      {can("importacao.config") && <Button onClick={() => api.put("/importacao/config", c).then(() => toast.success("Parâmetros salvos")).catch((e) => toast.error(errMsg(e)))} data-testid="imp-cfg-salvar">Salvar</Button>}
    </Card>
  );
}

export function TermoRelatorio() {
  const [d, setD] = useState(null);
  useEffect(() => { api.get("/termometro/relatorio").then((r) => setD(r.data)).catch(() => {}); }, []);
  if (!d) return null;
  const ks = Object.keys(TERMO);
  const Tab = ({ t, obj, testid }) => <table className="w-full text-xs" data-testid={testid}><thead><tr className="text-left"><th className="p-1">{t}</th>{ks.map((k) => <th key={k} className="p-1">{TERMO[k].rot}</th>)}</tr></thead>
    <tbody>{Object.entries(obj).map(([n, v]) => <tr key={n} className="border-t"><td className="p-1">{n}</td>{ks.map((k) => <td key={k} className="p-1 tabular">{v[k]}</td>)}</tr>)}</tbody></table>;
  return (
    <Card className="space-y-3 p-4" data-testid="termo-relatorio"><p className="font-semibold">Termômetro dos leads ativos</p>
      <div className="flex flex-wrap gap-2">{ks.map((k) => { const T = TERMO[k]; return <span key={k} className={`flex items-center gap-1 rounded-full border px-3 py-1 text-sm font-semibold ${T.cls}`} data-testid={`termo-total-${k}`}><T.Icon className="h-4 w-4" />{T.rot}: {d.total[k]}</span>; })}</div>
      <div className="grid gap-4 md:grid-cols-2"><Tab t="Corretor" obj={d.por_corretor} testid="termo-por-corretor" /><Tab t="Produto" obj={d.por_produto} testid="termo-por-produto" /></div>
      <p className="text-xs font-semibold">Evolução de {d.de.split("-").reverse().join("/")} a {d.ate.split("-").reverse().join("/")}</p>
      <div className="flex flex-wrap gap-2 text-xs" data-testid="termo-evolucao">{Object.entries(d.evolucao).map(([k, n]) => <span key={k} className="rounded border px-2 py-0.5">{k}: <b>{n}</b></span>)}{!Object.keys(d.evolucao).length && <span className="text-muted-foreground">Sem mudanças no período.</span>}</div>
    </Card>
  );
}
