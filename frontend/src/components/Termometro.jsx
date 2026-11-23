import { useEffect, useState } from "react";
import { toast } from "sonner";
import { FileSpreadsheet, Snowflake, Sun, Flame, CircleDashed } from "lucide-react";
import { api, errMsg, openBlob } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Card, NativeSelect, TextField } from "@/components/Kit";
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

const CAMPOS = [["nome", "NOME *"], ["telefone", "TELEFONE *"], ["data", "DATA DE CADASTRO"], ["anotacao", "ANOTAÇÃO"], ["termometro", "TERMÔMETRO"]];
const SIT = { novo: ["Nova", "text-emerald-700"], existente: ["Já existente", "text-sky-700"], outro: ["Não importada", "text-red-700"], rejeitada: ["Rejeitada", "text-red-700"] };

export function ImportarPlanilha({ onDone }) {
  const { can } = useAuth();
  const [open, setOpen] = useState(false);
  const [ler, setLer] = useState(null);
  const [aba, setAba] = useState("");
  const [mapa, setMapa] = useState({});
  const [corr, setCorr] = useState("");
  const [cors, setCors] = useState([]);
  const [prods, setProds] = useState([]);
  const [prod, setProd] = useState("");
  const [val, setVal] = useState(null);
  const [fim, setFim] = useState(null);
  const [busy, setBusy] = useState(false);
  const equipe = can("leads.importar_equipe");
  useEffect(() => { if (open && equipe) api.get("/importacao/corretores").then((r) => setCors(r.data)).catch(() => {}); }, [open]); // eslint-disable-line
  useEffect(() => { if (open) api.get("/importacao/produtos", { params: corr ? { corretor_id: corr } : {} }).then((r) => { setProds(r.data); setProd(""); }).catch((e) => toast.error(errMsg(e))); }, [open, corr]);
  const a = ler?.abas.find((x) => x.nome === aba);
  const enviar = async (f) => {
    if (!f) return;
    const fd = new FormData(); fd.append("arquivo", f);
    setBusy(true);
    try { const { data } = await api.post("/importacao/ler", fd); setLer(data); setAba(data.abas[0]?.nome || ""); setMapa(data.abas[0]?.sugestao || {}); setVal(null); setFim(null); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const body = () => ({ tmp_id: ler.tmp_id, aba, mapa, produto_id: prod, corretor_id: corr || null });
  const validar = async () => { setBusy(true); try { setVal((await api.post("/importacao/validar", body())).data); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); } };
  const confirmar = async () => { setBusy(true); try { setFim((await api.post("/importacao/confirmar", body())).data); onDone?.(); toast.success("Importação concluída"); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); } };
  const desfazer = async () => {
    if (!window.confirm("Desfazer a importação inteira? Só os leads sem movimentação serão removidos.")) return;
    try { const { data } = await api.post(`/importacoes/${fim.id}/desfazer`); toast.success(`${data.removidos} lead(s) removido(s)${data.mantidos.length ? ` · ${data.mantidos.length} mantido(s) com movimentação` : ""}`); setFim({ ...fim, desfeita: data }); onDone?.(); } catch (e) { toast.error(errMsg(e)); }
  };
  const fechar = () => { setOpen(false); setLer(null); setVal(null); setFim(null); setMapa({}); setCorr(""); };
  const linhas = (fim || val)?.linhas || [];
  return (<>
    <Button variant="outline" className="rounded-full" onClick={() => setOpen(true)} data-testid="crm-importar-btn"><FileSpreadsheet className="mr-1 h-4 w-4" />Importar Planilha</Button>
    {open && <Dialog open onOpenChange={fechar}><DialogContent className="max-h-[92vh] max-w-5xl overflow-y-auto" data-testid="importar-dialog">
      <DialogHeader><DialogTitle>Importar leads por planilha</DialogTitle></DialogHeader>
      {!fim && <>
        <div className="grid gap-3 md:grid-cols-3">
          <div><p className="text-xs font-semibold">1. Arquivo (.xlsx, .xls ou .csv)</p><input type="file" accept=".xlsx,.xls,.csv" onChange={(e) => enviar(e.target.files[0])} data-testid="importar-arquivo" /></div>
          {ler?.abas.length > 1 && <NativeSelect label="Aba" value={aba} onChange={(v) => { setAba(v); setMapa(ler.abas.find((x) => x.nome === v)?.sugestao || {}); setVal(null); }} options={ler.abas.map((x) => ({ value: x.nome, label: `${x.nome} (${x.total})` }))} testid="importar-aba" />}
          {equipe && <NativeSelect label="Corretor de destino" value={corr} onChange={(v) => { setCorr(v); setVal(null); }} placeholder="Eu mesmo" options={cors.map((c) => ({ value: c.id, label: c.name }))} testid="importar-corretor" />}
        </div>
        {a && <>
          <p className="text-xs text-muted-foreground" data-testid="importar-info">Cabeçalho na linha {a.cabecalho_linha} · {a.total} linha(s) de dados</p>
          <div className="overflow-x-auto"><table className="text-xs" data-testid="importar-previa"><thead><tr>{a.colunas.map((c, j) => <th key={j} className="border bg-secondary px-1">{c}</th>)}</tr></thead>
            <tbody>{a.previa.map((r, i) => <tr key={i}>{a.colunas.map((_, j) => <td key={j} className="border px-1">{r[j]}</td>)}</tr>)}</tbody></table></div>
          <p className="text-xs font-semibold">2. Associe as colunas</p>
          <div className="grid gap-2 md:grid-cols-5">{CAMPOS.map(([k, l]) => <NativeSelect key={k} label={l} value={mapa[k] ?? ""} onChange={(v) => { setMapa({ ...mapa, [k]: v === "" ? undefined : Number(v) }); setVal(null); }} placeholder="(não importar)" options={a.colunas.map((c, j) => ({ value: String(j), label: c }))} testid={`importar-map-${k}`} />)}</div>
          <p className="text-xs font-semibold">3. Produto (somente os que o corretor vende)</p>
          <NativeSelect className="w-72" label="PRODUTO *" value={prod} onChange={(v) => { setProd(v); setVal(null); }} placeholder="Escolha…" options={prods.map((p) => ({ value: p.id, label: p.nome }))} testid="importar-produto" />
          <Button onClick={validar} disabled={busy || !prod || mapa.nome == null || mapa.telefone == null} data-testid="importar-validar">4. Validar</Button>
        </>}
      </>}
      {(val || fim) && <>
        <p className="rounded bg-secondary p-2 text-sm font-semibold" data-testid="importar-resumo">{fim ? `Importação concluída: ${fim.resumo.novos} importados, ${fim.resumo.existentes} já existentes, ${fim.resumo.erros} com erro` : val.mensagem}</p>
        <div className="max-h-80 overflow-auto"><table className="w-full text-xs" data-testid="importar-linhas"><thead><tr className="bg-secondary text-left">{["Linha", "Nome", "Telefone", "Data", "Anotação", "Termômetro", "Situação"].map((h) => <th key={h} className="p-1">{h}</th>)}</tr></thead>
          <tbody>{linhas.map((x) => <tr key={x.linha} className="border-t align-top" data-testid={`importar-linha-${x.linha}`}><td className="p-1">{x.linha}</td><td className="p-1">{x.nome}</td><td className="p-1">{x.telefone_e164 || x.telefone}</td>
            <td className="p-1">{x.data.split("-").reverse().join("/")}</td><td className="max-w-xs truncate p-1" title={x.anotacao}>{x.anotacao}</td><td className="p-1">{TERMO[x.termometro]?.rot}</td>
            <td className={`p-1 font-semibold ${SIT[x.status][1]}`}>{SIT[x.status][0]}{x.motivo && x.status !== "existente" ? ` – ${x.motivo}` : ""}{x.avisos?.length ? <span className="block font-normal text-amber-700">{x.avisos.join("; ")}</span> : null}</td></tr>)}</tbody></table></div>
      </>}
      <DialogFooter>
        {val && !fim && <Button onClick={confirmar} disabled={busy || !val.resumo.novos && !val.resumo.existentes} data-testid="importar-confirmar">CONFIRMAR IMPORTAÇÃO</Button>}
        {fim && <Button variant="outline" onClick={() => openBlob(`/importacoes/${fim.id}/relatorio`, `relatorio-importacao.xlsx`)} data-testid="importar-baixar-relatorio">Baixar relatório</Button>}
        {fim && !fim.desfeita && <Button variant="destructive" onClick={desfazer} data-testid="importar-desfazer">DESFAZER IMPORTAÇÃO</Button>}
        {fim?.desfeita && <span className="text-sm" data-testid="importar-desfeita">Desfeita: {fim.desfeita.removidos} removido(s)</span>}
      </DialogFooter>
    </DialogContent></Dialog>}
  </>);
}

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
