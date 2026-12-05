import { useEffect, useState } from "react";
import { toast } from "sonner";
import { FileSpreadsheet, PhoneCall } from "lucide-react";
import { api, errMsg, openBlob } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Field, NativeSelect } from "@/components/Kit";
import { useAuth } from "@/context/Auth";

const TERMO_ROT = { nao_avaliado: "Não avaliado", frio: "Frio", morno: "Morno", quente: "Quente" };
const CAMPOS = [["nome", "NOME *"], ["telefone", "TELEFONE *"], ["data", "DATA DE CADASTRO"], ["anotacao", "ANOTAÇÃO"], ["termometro", "TERMÔMETRO"], ["interesse", "INTERESSE"]];
const SIT = { novo: ["Pronta para importar (nova)", "text-emerald-700"], existente: ["Pronta (já existente)", "text-sky-700"], outro: ["Não importada", "text-red-700"],
  rejeitada: ["Com erro", "text-red-700"], ignorada: ["Ignorada", "text-stone-500"] };
const SIT_FIM = { ...SIT, novo: ["Importada", "text-emerald-700"], existente: ["Já existente", "text-sky-700"], rejeitada: ["Rejeitada", "text-red-700"] };

// Bloco "COMPLEMENTO DO TELEFONE": país, DDD padrão e 9 inicial em celulares
export function ComplementoTel({ tel, setTel, testid = "importar-tel" }) {
  const [paises, setPaises] = useState([]);
  useEffect(() => { api.get("/importacao/telefone/opcoes").then((r) => { setPaises(r.data.paises); if (!tel.ddd) setTel({ ...tel, ddd: r.data.ddd_padrao }); }).catch(() => {}); }, []); // eslint-disable-line
  return (
    <div className="rounded-lg border bg-secondary/40 p-3" data-testid={testid}>
      <p className="mb-2 text-xs font-semibold">COMPLEMENTO DO TELEFONE</p>
      <div className="flex flex-wrap items-end gap-3">
        <NativeSelect className="w-60" label="PAÍS (quando vier sem o código)" value={tel.pais} onChange={(v) => setTel({ ...tel, pais: v })} options={paises.map((p) => ({ value: p.codigo, label: `${p.nome} +${p.codigo}` }))} testid={`${testid}-pais`} />
        <label className="text-xs font-semibold">DDD PADRÃO (quando vier sem DDD)
          <input className="mt-1 block h-9 w-20 rounded border px-2 text-sm" maxLength={2} value={tel.ddd} onChange={(e) => setTel({ ...tel, ddd: e.target.value.replace(/\D/g, "") })} data-testid={`${testid}-ddd`} /></label>
        <label className="flex items-center gap-2 text-xs font-semibold"><input type="checkbox" checked={tel.nove} onChange={(e) => setTel({ ...tel, nove: e.target.checked })} data-testid={`${testid}-nove`} />INCLUIR O 9 INICIAL EM CELULARES</label>
      </div>
    </div>
  );
}

function CampoErro({ x, campo, valor, edicoes, setEd, revalidar }) {
  const err = (x.erros || []).find((e) => e.campo === campo);
  const ed = edicoes[x.linha]?.[campo];
  if (!err && ed === undefined) return <>{valor}</>;
  return (
    <div className="space-y-0.5">
      <input className={`h-7 w-full min-w-28 rounded border px-1 text-xs ${err ? "border-red-500 bg-red-50" : "border-emerald-500"}`} value={ed ?? (x.bruto?.[campo] ?? "")}
        onChange={(e) => setEd(x.linha, campo, e.target.value)} onBlur={revalidar} onKeyDown={(e) => e.key === "Enter" && revalidar()} data-testid={`critica-${x.linha}-${campo}`} />
      {err && <span className="block text-[10px] font-semibold text-red-700" data-testid={`critica-${x.linha}-${campo}-erro`}>{err.msg}</span>}
      {!err && campo === "telefone" && x.telefone_exibir && <span className="block text-[10px] font-semibold text-emerald-700">{x.telefone_exibir}</span>}
    </div>
  );
}

// Tabela da prévia/crítica: campos inválidos editáveis na própria linha, ignorar linha, filtro de erros
export function TabelaCritica({ linhas, edicoes, setEdicoes, ignoradas, setIgnoradas, revalidar, fim, editavel = true }) {
  const [soErros, setSoErros] = useState(false);
  const setEd = (l, c, v) => setEdicoes({ ...edicoes, [l]: { ...(edicoes[l] || {}), [c]: v } });
  const sit = fim ? SIT_FIM : SIT;
  const vis = linhas.filter((x) => !soErros || x.status === "rejeitada" || x.status === "outro");
  const p = (x, c, v) => (editavel ? <CampoErro x={x} campo={c} valor={v} edicoes={edicoes} setEd={setEd} revalidar={revalidar} /> : v);
  return (<>
    <label className="flex items-center gap-2 text-xs"><input type="checkbox" checked={soErros} onChange={(e) => setSoErros(e.target.checked)} data-testid="critica-so-erros" />Mostrar só as linhas com erro</label>
    <div className="max-h-96 overflow-auto"><table className="w-full text-xs" data-testid="importar-linhas"><thead><tr className="bg-secondary text-left">
      {["Linha", "Nome", "Telefone original", "Telefone corrigido", "Data", "Anotação", "Termômetro", "Situação", ...(editavel ? [""] : [])].map((h, i) => <th key={i} className="p-1">{h}</th>)}</tr></thead>
      <tbody>{vis.map((x) => <tr key={x.linha} className={`border-t align-top ${x.status === "rejeitada" ? "bg-red-50/60" : ""}`} data-testid={`importar-linha-${x.linha}`}>
        <td className="p-1">{x.linha}</td><td className="p-1">{p(x, "nome", x.nome)}</td>
        <td className="p-1" data-testid={`importar-linha-${x.linha}-tel-orig`}>{x.telefone_original ?? x.telefone}</td>
        <td className="p-1" data-testid={`importar-linha-${x.linha}-tel`}>{(x.erros || []).some((e) => e.campo === "telefone") || edicoes[x.linha]?.telefone !== undefined ? p(x, "telefone", x.telefone_exibir) : x.telefone_exibir || x.telefone_e164 || x.telefone}
          {x.ajustes?.length > 0 && x.telefone_exibir && <span className="mt-0.5 block rounded bg-emerald-50 px-1 text-[10px] text-emerald-800" title="Ajuste automático: não é erro, o lead entra com o telefone já corrigido" data-testid={`importar-linha-${x.linha}-ajustes`}>✓ Ajustado: {x.ajustes.join(", ")}</span>}</td>
        <td className="p-1">{p(x, "data", x.data.split("-").reverse().join("/"))}</td>
        <td className="max-w-xs truncate p-1" title={x.anotacao}>{x.anotacao}</td>
        <td className="p-1">{p(x, "termometro", TERMO_ROT[x.termometro])}</td>
        <td className={`p-1 font-semibold ${sit[x.status]?.[1]}`} data-testid={`importar-linha-${x.linha}-sit`}>{sit[x.status]?.[0]}{x.motivo && !["existente", "rejeitada", "ignorada"].includes(x.status) ? ` – ${x.motivo}` : ""}
          {x.status === "rejeitada" && x.motivo && !(x.erros || []).length && <span className="block font-normal">{x.motivo}</span>}</td>
        {editavel && <td className="p-1"><label className="flex items-center gap-1 whitespace-nowrap"><input type="checkbox" checked={ignoradas.includes(x.linha)}
          onChange={(e) => { const n = e.target.checked ? [...ignoradas, x.linha] : ignoradas.filter((l) => l !== x.linha); setIgnoradas(n); revalidar(n); }} data-testid={`critica-${x.linha}-ignorar`} />Ignorar esta linha</label></td>}
      </tr>)}</tbody></table></div>
  </>);
}

const contador = (r) => `${r.prontas} prontas, ${r.com_erro} com erro, ${r.ignoradas} ignoradas`;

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
  const [tel, setTel] = useState({ pais: "55", ddd: "", nove: true });
  const [ed, setEd] = useState({});
  const [ign, setIgn] = useState([]);
  const [val, setVal] = useState(null);
  const [fim, setFim] = useState(null);
  const [rej, setRej] = useState(null);
  const [busy, setBusy] = useState(false);
  const equipe = can("leads.importar_equipe");
  useEffect(() => { if (open && equipe) api.get("/importacao/corretores").then((r) => setCors(r.data)).catch(() => {}); }, [open]); // eslint-disable-line
  useEffect(() => { if (open) api.get("/importacao/produtos", { params: corr ? { corretor_id: corr } : {} }).then((r) => { setProds(r.data); setProd(""); }).catch((e) => toast.error(errMsg(e))); }, [open, corr]);
  const a = ler?.abas.find((x) => x.nome === aba);
  const limpar = () => { setVal(null); setEd({}); setIgn([]); };
  const enviar = async (f) => {
    if (!f) return;
    const fd = new FormData(); fd.append("arquivo", f);
    setBusy(true);
    try { const { data } = await api.post("/importacao/ler", fd); setLer(data); setAba(data.abas[0]?.nome || ""); setMapa(data.abas[0]?.sugestao || {}); limpar(); setFim(null); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const body = (ignoradas = ign) => ({ tmp_id: ler.tmp_id, aba, mapa, produto_id: prod, corretor_id: corr || null, ...tel, edicoes: ed, ignoradas });
  const validar = async (ignoradas) => { setBusy(true); try { setVal((await api.post("/importacao/validar", body(Array.isArray(ignoradas) ? ignoradas : ign))).data); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); } };
  const confirmar = async () => {
    if (val.resumo.com_erro > 0 && !window.confirm(val.resumo.com_erro === 1 ? "1 linha ainda com erro não será importada. Deseja continuar?" : `${val.resumo.com_erro} linhas ainda com erro não serão importadas. Deseja continuar?`)) return;
    setBusy(true);
    try { setFim((await api.post("/importacao/confirmar", body())).data); setEd({}); setIgn([]); onDone?.(); toast.success("Importação concluída"); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const rejPrevia = async (ignoradas) => { try { setRej((await api.post(`/importacoes/${fim.id}/rejeitadas`, { edicoes: ed, ignoradas: Array.isArray(ignoradas) ? ignoradas : ign })).data); } catch (e) { toast.error(errMsg(e)); } };
  const rejImportar = async () => {
    try { const d = (await api.post(`/importacoes/${fim.id}/rejeitadas`, { edicoes: ed, ignoradas: ign, confirmar: true })).data; setFim(d); setRej(null); setEd({}); setIgn([]); onDone?.(); toast.success(`${d.reimportadas.novos} lead(s) importado(s) das rejeitadas`); } catch (e) { toast.error(errMsg(e)); }
  };
  const desfazer = async () => {
    if (!window.confirm("Desfazer a importação inteira? Só os leads sem movimentação serão removidos.")) return;
    try { const { data } = await api.post(`/importacoes/${fim.id}/desfazer`); toast.success(`${data.removidos} lead(s) removido(s)${data.mantidos.length ? ` · ${data.mantidos.length} mantido(s) com movimentação` : ""}`); setFim({ ...fim, desfeita: data }); onDone?.(); } catch (e) { toast.error(errMsg(e)); }
  };
  const fechar = () => { setOpen(false); setLer(null); limpar(); setFim(null); setRej(null); setMapa({}); setCorr(""); };
  const r = fim?.resumo;
  return (<>
    <Button variant="outline" className="rounded-full" onClick={() => setOpen(true)} data-testid="crm-importar-btn"><FileSpreadsheet className="mr-1 h-4 w-4" />Importar Planilha</Button>
    {open && <Dialog open onOpenChange={fechar}><DialogContent className="max-h-[92vh] w-[calc(100%-1rem)] max-w-6xl overflow-y-auto [&>*]:min-w-0" data-testid="importar-dialog">
      <DialogHeader><DialogTitle>Importar leads por planilha</DialogTitle></DialogHeader>
      {!fim && <>
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div className="grid min-w-0 flex-1 basis-full grid-cols-1 items-end gap-3 md:basis-0 md:grid-cols-3 [&>*]:min-w-0">
            <Field label="1. Arquivo (.xlsx, .xls ou .csv)" className="min-w-0">
              <input type="file" accept=".xlsx,.xls,.csv" onChange={(e) => enviar(e.target.files[0])} data-testid="importar-arquivo"
                className="block h-9 w-full min-w-0 cursor-pointer truncate rounded-md border border-input bg-transparent pr-2 text-xs file:mr-2 file:h-full file:cursor-pointer file:border-0 file:border-r file:border-input file:bg-secondary file:px-3 file:text-xs file:font-semibold" /></Field>
            {ler?.abas.length > 1 && <NativeSelect label="Aba" value={aba} onChange={(v) => { setAba(v); setMapa(ler.abas.find((x) => x.nome === v)?.sugestao || {}); limpar(); }} options={ler.abas.map((x) => ({ value: x.nome, label: `${x.nome} (${x.total})` }))} testid="importar-aba" className="min-w-0" />}
            {equipe && <NativeSelect label="Corretor de destino" value={corr} onChange={(v) => { setCorr(v); limpar(); }} placeholder="Eu mesmo" options={cors.map((c) => ({ value: c.id, label: c.name }))} testid="importar-corretor" className="min-w-0" />}
          </div>
          <CorrigirAnteriores />
        </div>
        {a && <>
          <p className="text-xs text-muted-foreground" data-testid="importar-info">Cabeçalho na linha {a.cabecalho_linha} · {a.total} linha(s) de dados</p>
          <div className="overflow-x-auto"><table className="text-xs" data-testid="importar-previa"><thead><tr>{a.colunas.map((c, j) => <th key={j} className="border bg-secondary px-1">{c}</th>)}</tr></thead>
            <tbody>{a.previa.map((row, i) => <tr key={i}>{a.colunas.map((_, j) => <td key={j} className="border px-1">{row[j]}</td>)}</tr>)}</tbody></table></div>
          <p className="text-xs font-semibold">2. Associe as colunas</p>
          <div className="grid gap-2 md:grid-cols-5">{CAMPOS.map(([k, l]) => <NativeSelect key={k} label={l} value={mapa[k] ?? ""} onChange={(v) => { setMapa({ ...mapa, [k]: v === "" ? undefined : Number(v) }); limpar(); }} placeholder="(não importar)" options={a.colunas.map((c, j) => ({ value: String(j), label: c }))} testid={`importar-map-${k}`} />)}</div>
          <ComplementoTel tel={tel} setTel={(t) => { setTel(t); setVal(null); }} />
          <p className="text-xs font-semibold">3. Produto (somente os que o corretor vende)</p>
          <NativeSelect className="w-72" label="PRODUTO *" value={prod} onChange={(v) => { setProd(v); limpar(); }} placeholder="Escolha…" options={prods.map((p) => ({ value: p.id, label: p.nome }))} testid="importar-produto" />
          <Button onClick={validar} disabled={busy || !prod || mapa.nome == null || mapa.telefone == null} data-testid="importar-validar">4. Validar</Button>
        </>}
      </>}
      {val && !fim && <>
        <p className="rounded bg-secondary p-2 text-sm font-semibold" data-testid="importar-resumo">{val.mensagem}</p>
        <p className="text-sm font-semibold" data-testid="importar-contador">{contador(val.resumo)}</p>
        <TabelaCritica linhas={val.linhas} edicoes={ed} setEdicoes={setEd} ignoradas={ign} setIgnoradas={setIgn} revalidar={validar} />
      </>}
      {fim && <>
        <div className="rounded bg-secondary p-2 text-sm" data-testid="importar-resumo">
          <p className="font-semibold">Importação concluída: {r.novos} importados, {r.existentes} já existentes, {r.erros} com erro</p>
          <p data-testid="importar-relatorio-contagem">Telefones corrigidos automaticamente: <b>{r.tel_corrigidos ?? 0}</b> · Campos editados na crítica: <b>{r.editados ?? 0}</b> · Linhas ignoradas: <b>{r.ignoradas ?? 0}</b> · Rejeitadas: <b>{r.rejeitadas ?? 0}</b></p>
          {fim.edicoes_log?.length > 0 && <details className="mt-1 text-xs" data-testid="importar-historico-edicoes"><summary>Histórico das correções ({fim.edicoes_log.length})</summary>
            {fim.edicoes_log.map((e, i) => <p key={i}>Linha {e.linha} · {e.campo}: “{e.original || "—"}” → “{e.corrigido}” · {e.por}</p>)}</details>}
        </div>
        {rej ? <>
          <p className="text-sm font-semibold" data-testid="rejeitadas-contador">Rejeitadas: {contador(rej.resumo)}</p>
          <TabelaCritica linhas={rej.linhas} edicoes={ed} setEdicoes={setEd} ignoradas={ign} setIgnoradas={setIgn} revalidar={rejPrevia} />
        </> : <TabelaCritica linhas={fim.linhas} edicoes={{}} setEdicoes={() => {}} ignoradas={[]} setIgnoradas={() => {}} revalidar={() => {}} fim editavel={false} />}
      </>}
      <DialogFooter>
        {val && !fim && <Button onClick={confirmar} disabled={busy || !val.resumo.novos && !val.resumo.existentes} data-testid="importar-confirmar">CONFIRMAR IMPORTAÇÃO</Button>}
        {fim && !fim.desfeita && (r.rejeitadas ?? 0) > 0 && !rej && <Button variant="outline" onClick={rejPrevia} data-testid="importar-corrigir-rejeitadas">Corrigir e importar as rejeitadas</Button>}
        {rej && <Button onClick={rejImportar} disabled={!rej.resumo.novos && !rej.resumo.existentes} data-testid="rejeitadas-importar">Importar as corrigidas</Button>}
        {fim && <Button variant="outline" onClick={() => openBlob(`/importacoes/${fim.id}/relatorio`, `relatorio-importacao.xlsx`)} data-testid="importar-baixar-relatorio">Baixar relatório</Button>}
        {fim && !fim.desfeita && <Button variant="destructive" onClick={desfazer} data-testid="importar-desfazer">DESFAZER IMPORTAÇÃO</Button>}
        {fim?.desfeita && <span className="text-sm" data-testid="importar-desfeita">Desfeita: {fim.desfeita.removidos} removido(s)</span>}
      </DialogFooter>
    </DialogContent></Dialog>}
  </>);
}

const ST_ANT = { corrigir: ["Será corrigido", "text-emerald-700"], invalido: ["Continua inválido", "text-red-700"], conflito: ["Igual a outro lead – não altera", "text-amber-700"], ignorado: ["Ignorado", "text-stone-500"] };

// "Corrigir telefones de importações anteriores": prévia original × corrigido, edição dos inválidos e confirmação
export function CorrigirAnteriores() {
  const { can } = useAuth();
  const [open, setOpen] = useState(false);
  const [tel, setTel] = useState({ pais: "55", ddd: "", nove: true });
  const [corr, setCorr] = useState("");
  const [cors, setCors] = useState([]);
  const [prev, setPrev] = useState(null);
  const [ed, setEd] = useState({});
  const [ign, setIgn] = useState([]);
  const [fim, setFim] = useState(null);
  const gestor = can("leads.corrigir_tel_equipe");
  useEffect(() => { if (open && gestor) api.get("/importacao/corretores").then((r) => setCors(r.data)).catch(() => {}); }, [open]); // eslint-disable-line
  const body = (ignorar = ign) => ({ corretor_id: corr || null, ...tel, edicoes: ed, ignorar });
  const previa = async (ignorar) => { try { setFim(null); setPrev((await api.post("/importacao/telefones-anteriores/previa", body(Array.isArray(ignorar) ? ignorar : ign))).data); } catch (e) { toast.error(errMsg(e)); } };
  const aplicar = async () => {
    if (!window.confirm(`Corrigir ${prev.contagem.corrigir} telefone(s)? A correção fica registrada no histórico de cada lead.`)) return;
    try { const d = (await api.post("/importacao/telefones-anteriores/aplicar", body())).data; setFim(d); setPrev(null); toast.success(`${d.corrigidos} telefone(s) corrigido(s)`); } catch (e) { toast.error(errMsg(e)); }
  };
  const fechar = () => { setOpen(false); setPrev(null); setFim(null); setEd({}); setIgn([]); };
  return (<>
    <Button variant="outline" size="sm" onClick={() => setOpen(true)} data-testid="corrigir-anteriores-btn"><PhoneCall className="mr-1 h-4 w-4" />Corrigir telefones de importações anteriores</Button>
    {open && <Dialog open onOpenChange={fechar}><DialogContent className="max-h-[90vh] w-[calc(100%-1rem)] max-w-4xl overflow-y-auto [&>*]:min-w-0" data-testid="corrigir-anteriores-dialog">
      <DialogHeader><DialogTitle>Corrigir telefones de importações anteriores</DialogTitle></DialogHeader>
      {gestor && <NativeSelect className="w-72" label="Corretor" value={corr} onChange={(v) => { setCorr(v); setPrev(null); }} placeholder="Meus leads" options={cors.map((c) => ({ value: c.id, label: c.name }))} testid="corrigir-anteriores-corretor" />}
      <ComplementoTel tel={tel} setTel={(t) => { setTel(t); setPrev(null); }} testid="corrigir-anteriores-tel" />
      <Button onClick={previa} className="w-fit" data-testid="corrigir-anteriores-previa">Ver prévia (original × corrigido)</Button>
      {prev && <>
        <p className="text-sm font-semibold" data-testid="corrigir-anteriores-contagem">{prev.contagem.corrigir} a corrigir · {prev.contagem.ok} já corretos · {prev.contagem.invalido} inválidos · {prev.contagem.conflito} iguais a outro lead · {prev.contagem.ignorado} ignorados</p>
        <div className="max-h-80 overflow-auto"><table className="w-full text-xs" data-testid="corrigir-anteriores-linhas"><thead><tr className="bg-secondary text-left">{["Lead", "Original", "Corrigido", "Situação", ""].map((h, i) => <th key={i} className="p-1">{h}</th>)}</tr></thead>
          <tbody>{prev.linhas.map((x) => <tr key={x.lead_id} className="border-t align-top" data-testid={`corrigir-anteriores-${x.lead_id}`}>
            <td className="p-1">{x.nome}</td><td className="p-1">{x.original}</td>
            <td className="p-1">{x.status === "invalido" || ed[x.lead_id] !== undefined ? <div><input className={`h-7 w-40 rounded border px-1 ${x.status === "invalido" ? "border-red-500 bg-red-50" : ""}`} value={ed[x.lead_id] ?? x.original}
              onChange={(e) => setEd({ ...ed, [x.lead_id]: e.target.value })} onBlur={() => previa()} onKeyDown={(e) => e.key === "Enter" && previa()} data-testid={`corrigir-anteriores-${x.lead_id}-input`} />
              {x.erro ? <span className="block text-[10px] font-semibold text-red-700">{x.erro}</span> : <span className="block text-[10px] font-semibold text-emerald-700">{x.exibir}</span>}</div> : x.exibir}
              {x.ajustes?.length > 0 && x.exibir && <span className="block text-[10px] text-amber-800">{x.ajustes.join(", ")}</span>}</td>
            <td className={`p-1 font-semibold ${ST_ANT[x.status]?.[1]}`}>{ST_ANT[x.status]?.[0]}{x.conflito && <span className="block font-normal">{x.conflito.nome} ({x.conflito.corretor || "sem corretor"})</span>}</td>
            <td className="p-1"><label className="flex items-center gap-1 whitespace-nowrap"><input type="checkbox" checked={ign.includes(x.lead_id)} onChange={(e) => { const n = e.target.checked ? [...ign, x.lead_id] : ign.filter((i) => i !== x.lead_id); setIgn(n); previa(n); }} data-testid={`corrigir-anteriores-${x.lead_id}-ignorar`} />Ignorar</label></td>
          </tr>)}</tbody></table></div>
      </>}
      {fim && <div className="rounded bg-secondary p-2 text-sm" data-testid="corrigir-anteriores-resultado">
        <p className="font-semibold">{fim.corrigidos} telefone(s) corrigido(s) e registrado(s) no histórico do lead.</p>
        {fim.conflitos.length > 0 && <><p className="mt-1 font-semibold text-amber-700">Não alterados – telefone igual ao de outro lead (para análise):</p>
          {fim.conflitos.map((x) => <p key={x.lead_id} className="text-xs" data-testid={`corrigir-anteriores-conflito-${x.lead_id}`}>{x.nome}: {x.original} → {x.exibir} = {x.conflito.nome} ({x.conflito.corretor || "sem corretor"})</p>)}</>}
        {fim.invalidos.length > 0 && <p className="mt-1 text-xs text-red-700">{fim.invalidos.length} continuam inválidos (não alterados).</p>}
      </div>}
      <DialogFooter>{prev && <Button onClick={aplicar} disabled={!prev.contagem.corrigir} data-testid="corrigir-anteriores-aplicar">Confirmar correção</Button>}</DialogFooter>
    </DialogContent></Dialog>}
  </>);
}
