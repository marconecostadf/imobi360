import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Download, Upload, AlertTriangle, CheckCircle2, X, Trash2 } from "lucide-react";
import { api, errMsg, brl, fmtDate, fmtDateTime, openBlob, fileUrl } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { PageHead, Card, NativeSelect, TextField, Empty } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { DateField } from "@/components/Inputs";
import { ImprimirBtn } from "@/components/Impressao";

export const AVISO_TROCA = "Ao trocar o produto, as condições da simulação serão reiniciadas. Deseja continuar?";
export const AVISO_ESPELHO = "Ao trocar o loteamento, as condições da simulação serão reiniciadas e você escolherá o lote no espelho. Deseja continuar?";
export const irAoEspelho = (nav, lid, para, cli, draft) => {
  sessionStorage.setItem(`${para}_draft`, JSON.stringify(draft));
  nav(`/espelho?l=${lid}&para=${para}${cli ? `&cli=${cli}` : ""}`);
};
export const lerRascunho = (para) => { try { return JSON.parse(sessionStorage.getItem(`${para}_draft`) || "null"); } catch { return null; } };
export const useLeaves = () => {
  const [all, setAll] = useState([]);
  useEffect(() => { api.get("/loteamentos").then((r) => setAll(r.data)); }, []);
  const leaves = all.filter((l) => !all.some((s) => s.parent_id === l.id));
  const label = (l) => { const p = all.find((x) => x.id === l.parent_id); return p ? `${p.nome} › ${l.nome}` : l.nome; };
  const options = leaves.map((l) => ({ value: l.id, label: label(l) })).sort((a, b) => a.label.localeCompare(b.label, "pt", { sensitivity: "base", numeric: true }));
  return { all, leaves, options, label };
};

function Preview({ t, onDone, titulo, semAcoes }) {
  const { user } = useAuth();
  const d = t.diff;
  const pub = async () => { try { await api.post(`/tabelas/${t.id}/publicar`); toast.success("Tabela publicada"); onDone(); } catch (e) { toast.error(errMsg(e)); } };
  const desc = async () => { await api.delete(`/tabelas/${t.id}`); onDone(); };
  return (
    <Card className="space-y-5 ring-1 ring-amber-300" data-testid="tabela-preview">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h3 className="font-display text-xl font-semibold">{titulo || `Pré-visualização — versão ${t.versao}`}</h3>
        {t.arquivos?.length > 1 && <p className="w-full text-xs text-muted-foreground">Unificada de {t.arquivos.length} arquivos: {t.arquivos.map((a) => a.nome).join(", ")}</p>}
        {!semAcoes && <div className="flex gap-2">
          <Button variant="outline" onClick={desc} data-testid="tabela-descartar-btn">Descartar</Button>
          <Button onClick={pub} disabled={user.role !== "ADMIN"} data-testid="tabela-publicar-btn">Confirmar e publicar</Button>
        </div>}
      </div>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
        {[["Lotes na tabela", d.resumo.total], ["Mudaram de valor", d.resumo.mudou], ["Entraram (novos)", d.resumo.novos], ["Voltaram", d.resumo.voltou], ["Saíram (removidos do espelho)", d.resumo.saiu]].map(([k, v]) => (
          <div key={k} className="rounded-lg bg-secondary p-3"><p className="text-[11px] uppercase text-muted-foreground">{k}</p><p className="tabular text-2xl font-bold" data-testid={`diff-${k}`}>{v}</p></div>
        ))}
      </div>
      {d.alertas.length > 0 && <div className="space-y-1 rounded-lg bg-red-50 p-3 text-sm text-red-800" data-testid="diff-alertas">{d.alertas.map((a) => <p key={a} className="flex gap-2"><AlertTriangle className="h-4 w-4" />{a}</p>)}</div>}
      {(d.saiu.length > 0 || d.vendidos_ocultos?.length > 0) && (
        <div className="space-y-1 rounded-lg bg-secondary p-3 text-sm" data-testid="diff-saiu">
          {d.saiu.length > 0 && <p><strong>Saem do espelho (não estão na tabela):</strong> {d.saiu.map((k) => k.replace("|", " / ")).join(", ")}</p>}
          {d.vendidos_ocultos?.length > 0 && <p><strong>Vendidos que deixam de aparecer no espelho</strong> (as vendas continuam registradas): {d.vendidos_ocultos.map((k) => k.replace("|", " / ")).join(", ")}</p>}
        </div>
      )}
      {t.leitura?.pendentes?.length > 0 && (
        <div className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900" data-testid="leitura-pendentes">
          <p className="mb-1 font-semibold">Linhas do PDF não importadas ({t.leitura.pendentes.length}) — normalmente linhas ocultas na planilha; confira no arquivo</p>
          {t.leitura.pendentes.map((x, i) => <p key={i} className="tabular">{x.arquivo ? `${x.arquivo} · ` : ""}Pág. {x.pagina} · {x.quadra ? `Quadra ${x.quadra}` : "quadra não identificada"} · lote {x.lote} ({String(x.area).replace(".", ",")} m²): {x.motivo}</p>)}
        </div>
      )}
      {d.divergencias.length > 0 && (
        <div className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900" data-testid="diff-divergencias">
          <p className="mb-2 font-semibold">Divergências entre planos impressos e recalculados ({d.divergencias.length})</p>
          {d.divergencias.slice(0, 30).map((x, i) => <p key={i} className="tabular">{x.lote.replace("|", " / ")} · {x.plano}: tabela {brl(x.tabela)} × calculado {brl(x.calculado)}</p>)}
        </div>
      )}
      {d.mudou.length > 0 && (
        <div className="max-h-64 overflow-auto text-sm">
          <table className="w-full"><thead className="text-left text-xs uppercase text-muted-foreground"><tr><th>Lote</th><th>De</th><th>Para</th><th>Status</th></tr></thead>
            <tbody>{d.mudou.map((m) => <tr key={m.lote} className="border-t"><td className="py-1">{m.lote.replace("|", " / ")}</td><td className="tabular">{brl(m.de)}</td><td className="tabular">{brl(m.para)}</td><td>{m.status}</td></tr>)}</tbody></table>
        </div>
      )}
      <details><summary className="cursor-pointer text-sm font-semibold">Ver lotes extraídos ({t.items.length})</summary>
        <div className="mt-2 max-h-72 overflow-auto text-xs"><table className="w-full"><tbody>{t.items.map((i) => <tr key={i.quadra + i.lote} className="border-t"><td className="py-1">{i.quadra} / {i.lote}</td><td>{i.area} m²</td><td className="tabular">{brl(i.valor_tabela)}</td><td className="tabular">{brl(i.desconto_tabela)}</td><td className="tabular font-semibold">{brl(i.valor_final)}</td></tr>)}</tbody></table></div>
      </details>
    </Card>
  );
}

function PreviewGrupo({ tabelas, nome, onDone }) {
  const { user } = useAuth();
  const [busy, setBusy] = useState(false);
  const pubTodas = async () => {
    setBusy(true);
    let ok = 0;
    try {
      for (const t of tabelas) { await api.post(`/tabelas/${t.id}/publicar`); ok += 1; }
      toast.success(`${ok} tabelas publicadas`);
    } catch (e) {
      toast.error(`${ok} de ${tabelas.length} publicadas. ${errMsg(e)}`);
    } finally { setBusy(false); onDone(); }
  };
  const descTodas = async () => { for (const t of tabelas) { await api.delete(`/tabelas/${t.id}`).catch(() => {}); } onDone(); };
  const total = tabelas.reduce((s, t) => s + t.diff.resumo.total, 0);
  return (
    <div className="space-y-4" data-testid="tabela-preview-grupo">
      <Card className="flex flex-wrap items-center justify-between gap-3 ring-1 ring-amber-300">
        <div>
          <h3 className="font-display text-xl font-semibold">Pré-visualização unificada — {tabelas.length} {tabelas.length > 1 ? "subdivisões" : "subdivisão"}</h3>
          <p className="text-sm text-muted-foreground">{total} lotes no total. Ao publicar, todas as tabelas abaixo entram em vigor juntas.</p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" onClick={descTodas} disabled={busy} data-testid="tabela-descartar-todas-btn">Descartar tudo</Button>
          <Button onClick={pubTodas} disabled={busy || user.role !== "ADMIN"} data-testid="tabela-publicar-todas-btn">{busy ? "Publicando…" : "Confirmar e publicar tudo"}</Button>
        </div>
      </Card>
      {tabelas.map((t) => <Preview key={t.id} t={t} semAcoes titulo={`${nome(t.loteamento_id)} — versão ${t.versao}`} />)}
    </div>
  );
}

const ACEITOS = ".pdf,application/pdf,.xlsx,.csv,image/jpeg,image/png,image/webp";
const metodoDoArquivo = (f) => {
  const n = (f.name || "").toLowerCase();
  if (/\.(xlsx|csv)$/.test(n)) return "planilha";
  if (/\.(pdf|jpe?g|png|webp)$/.test(n) || f.type === "application/pdf" || (f.type || "").startsWith("image/")) return "ia";
  return "";
};

const STATUS_LABEL = { rascunho: "rascunho", substituida: "substituída" };

export default function Tabelas() {
  const { user } = useAuth();
  const podeExcluir = user?.role === "GERENTE_ADM";
  const { all, options: folhas, label, leaves } = useLeaves();
  const pais = all.filter((l) => all.some((s) => s.parent_id === l.id));
  const options = [...folhas, ...pais.map((p) => ({ value: p.id, label: `${p.nome} (todas as etapas)` }))].sort((a, b) => a.label.localeCompare(b.label, "pt", { sensitivity: "base", numeric: true }));
  const [lid, setLid] = useState("");
  const [vig, setVig] = useState(new Date().toISOString().slice(0, 10));
  const [busy, setBusy] = useState(false);
  const [lendo, setLendo] = useState("");
  const [arquivos, setArquivos] = useState([]);
  const [drafts, setDrafts] = useState(null);
  const [hist, setHist] = useState([]);
  const loadHist = () => api.get("/tabelas", { params: { loteamento_id: lid || undefined } }).then((r) => setHist(r.data));
  useEffect(() => { loadHist(); }, [lid]); // eslint-disable-line
  const addArquivos = (lista) => {
    const novos = [...lista].filter((f) => {
      if (metodoDoArquivo(f)) return true;
      toast.error(`${f.name}: envie PDF, imagem (JPG/PNG/WEBP) ou planilha (XLSX/CSV)`);
      return false;
    });
    setArquivos((cur) => [...cur, ...novos.filter((f) => !cur.some((c) => c.name === f.name && c.size === f.size))]);
  };
  const send = async () => {
    if (!lid) return toast.error("Selecione o loteamento/subdivisão");
    if (!arquivos.length) return toast.error("Adicione ao menos um arquivo");
    setLendo(arquivos.some((f) => metodoDoArquivo(f) === "ia") ? "ia" : "planilha");
    const fd = new FormData(); fd.append("loteamento_id", lid); fd.append("vigencia", vig);
    arquivos.forEach((f) => fd.append("files", f));
    setBusy(true);
    try { const { data } = await api.post("/tabelas/importar-varios", fd); setDrafts(data.tabelas); setArquivos([]); loadHist(); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const openDraft = async (id) => {
    const t = (await api.get(`/tabelas/${id}`)).data;
    if (!t.grupo) return setDrafts([t]);
    const irmas = (await api.get("/tabelas", { params: { grupo: t.grupo } })).data.filter((x) => x.status === "rascunho");
    setDrafts(await Promise.all(irmas.map((x) => (x.id === t.id ? t : api.get(`/tabelas/${x.id}`).then((r) => r.data)))));
  };
  const nome = (id) => { const l = leaves.find((x) => x.id === id); return l ? label(l) : "-"; };
  const fechar = () => { setDrafts(null); loadHist(); };
  const excluir = async (t) => {
    const arqs = (t.arquivos || [{ nome: t.arquivo_nome }]).map((a) => a.nome).filter(Boolean).join(", ");
    if (!window.confirm(`Excluir a importação v${t.versao} de ${nome(t.loteamento_id)}${arqs ? ` (${arqs})` : ""}?\n\nA versão sai do histórico e os arquivos enviados são apagados. Não dá para desfazer.`)) return;
    try {
      await api.delete(`/tabelas/${t.id}/importacao`);
      toast.success("Importação excluída");
      if (drafts?.some((d) => d.id === t.id)) setDrafts(null);
      loadHist();
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <div data-testid="tabelas-page">
      <PageHead title="Tabelas de preços" sub="Envie as tabelas da loteadora em PDF (ou imagem) ou a planilha modelo (XLSX/CSV). Pode enviar vários arquivos do mesmo produto, como uma tabela por etapa: o sistema unifica tudo e você publica de uma vez. Nada é publicado sem sua confirmação.">
        <Button variant="outline" className="rounded-full" onClick={() => openBlob("/tabelas/modelo", "modelo_tabela_precos.xlsx")} data-testid="tabela-modelo-btn"><Download className="mr-1 h-4 w-4" /> Planilha modelo</Button>
      </PageHead>
      <Card className="mb-6 space-y-4">
        <div className="grid items-end gap-4 md:grid-cols-3">
          <NativeSelect label="Produto / subdivisão" value={lid} onChange={setLid} options={options} testid="tabela-loteamento-select" />
          <DateField label="Início da vigência" value={vig} onChange={setVig} testid="tabela-vigencia-input" />
          <label className={`inline-flex h-9 cursor-pointer items-center justify-center gap-2 rounded-md border border-primary px-4 text-sm font-semibold text-primary ${busy ? "opacity-60" : ""}`}>
            <Upload className="h-4 w-4" /> Adicionar arquivos
            <input type="file" multiple className="hidden" disabled={busy} accept={ACEITOS} data-testid="tabela-upload-input" onChange={(e) => { addArquivos(e.target.files); e.target.value = ""; }} />
          </label>
        </div>
        {pais.some((p) => p.id === lid) && <p className="text-xs text-muted-foreground">Cada arquivo vai para a sua etapa pela etapa impressa na tabela ou escrita no nome do arquivo (ex.: "Etapa 2"). A tabela com parcela anual é somada à tabela da mesma etapa.</p>}
        {arquivos.length > 0 && (
          <div className="flex flex-wrap items-center gap-2" data-testid="tabela-arquivos">
            {arquivos.map((f, i) => (
              <span key={f.name + f.size} className="inline-flex items-center gap-1 rounded-full bg-secondary px-3 py-1 text-xs">
                {f.name}
                <button type="button" aria-label={`Remover ${f.name}`} className="text-muted-foreground hover:text-red-700" disabled={busy} onClick={() => setArquivos((cur) => cur.filter((_, j) => j !== i))}><X className="h-3 w-3" /></button>
              </span>
            ))}
            <Button className="ml-auto" onClick={send} disabled={busy} data-testid="tabela-enviar-btn">{busy ? (lendo === "ia" ? "Lendo as tabelas…" : "Importando…") : arquivos.length > 1 ? `Ler e unificar ${arquivos.length} arquivos` : "Ler tabela"}</Button>
          </div>
        )}
      </Card>
      {drafts?.length === 1 && drafts[0].status === "rascunho" && <div className="mb-6"><Preview t={drafts[0]} titulo={drafts[0].grupo ? `${nome(drafts[0].loteamento_id)} — versão ${drafts[0].versao}` : undefined} onDone={fechar} /></div>}
      {drafts?.length > 1 && <div className="mb-6"><PreviewGrupo tabelas={drafts} nome={nome} onDone={fechar} /></div>}
      <Card className="p-0">
        <h3 className="px-5 pt-5 font-display text-lg font-semibold">Histórico de versões</h3>
        {podeExcluir && <p className="px-5 pt-1 text-xs text-muted-foreground">Gerente Administrativo: use a lixeira para excluir importações que não vão ser usadas (rascunhos e versões substituídas). A tabela vigente não pode ser excluída.</p>}
        {hist.length === 0 ? <div className="p-5"><Empty>Nenhuma tabela importada.</Empty></div> : (
          <table className="mt-3 w-full text-sm">
            <thead className="bg-secondary/60 text-left text-xs uppercase text-muted-foreground"><tr>{["Loteamento", "Versão", "Status", "Vigência", "Método", "Importada por", "Arquivo", ""].map((h) => <th key={h} className="px-4 py-2">{h}</th>)}</tr></thead>
            <tbody>
              {hist.map((t) => (
                <tr key={t.id} className="border-t" data-testid={`tabela-row-${t.versao}`}>
                  <td className="px-4 py-2">{nome(t.loteamento_id)}</td>
                  <td className="px-4 py-2 tabular">v{t.versao}</td>
                  <td className="px-4 py-2">{t.status === "publicada" ? <span className="inline-flex items-center gap-1 text-emerald-700"><CheckCircle2 className="h-4 w-4" /> vigente</span> : (STATUS_LABEL[t.status] || t.status)}</td>
                  <td className="px-4 py-2 tabular">{fmtDate(t.vigencia_inicio)}{t.vigencia_fim ? ` → ${fmtDate(t.vigencia_fim)}` : ""}</td>
                  <td className="px-4 py-2">{t.metodo === "ia" ? "PDF/imagem" : "Planilha"}</td>
                  <td className="px-4 py-2">{t.created_by_name} · {fmtDateTime(t.created_at)}</td>
                  <td className="px-4 py-2">{(t.arquivos || [{ id: t.arquivo_id, nome: t.arquivo_nome }]).map((a) => <a key={a.id} className="block text-primary hover:underline" href={fileUrl(a.id)} target="_blank" rel="noreferrer">{a.nome}</a>)}</td>
                  <td className="px-4 py-2">{t.status === "rascunho" && <Button size="sm" variant="outline" onClick={() => openDraft(t.id)}>Revisar</Button>}{t.status === "publicada" && <ImprimirBtn size="sm" path={`/imprimir/tabela?loteamento_id=${t.loteamento_id}`} testid={`tabela-imprimir-${t.id}`} nomePdf="Tabela.pdf" />}
                    {podeExcluir && t.status !== "publicada" && <Button size="sm" variant="ghost" className="ml-1 text-red-700 hover:bg-red-50 hover:text-red-800" onClick={() => excluir(t)} title="Excluir importação" aria-label={`Excluir importação v${t.versao}`} data-testid={`tabela-excluir-${t.id}`}><Trash2 className="h-4 w-4" /></Button>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </div>
  );
}
