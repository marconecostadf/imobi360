import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Download, Upload, AlertTriangle, CheckCircle2 } from "lucide-react";
import { api, errMsg, brl, fmtDate, fmtDateTime, openBlob, fileUrl } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { PageHead, Card, NativeSelect, TextField, Empty } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { DateField } from "@/components/Inputs";
import { ImprimirBtn } from "@/components/Impressao";

export const AVISO_TROCA = "Ao trocar o produto, as condições do orçamento serão reiniciadas. Deseja continuar?";
export const AVISO_ESPELHO = "Ao trocar o loteamento, as condições do orçamento serão reiniciadas e você escolherá o lote no espelho. Deseja continuar?";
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

function Preview({ t, onDone }) {
  const { user } = useAuth();
  const d = t.diff;
  const pub = async () => { try { await api.post(`/tabelas/${t.id}/publicar`); toast.success("Tabela publicada"); onDone(); } catch (e) { toast.error(errMsg(e)); } };
  const desc = async () => { await api.delete(`/tabelas/${t.id}`); onDone(); };
  return (
    <Card className="space-y-5 ring-1 ring-amber-300" data-testid="tabela-preview">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h3 className="font-display text-xl font-semibold">Pré-visualização — versão {t.versao}</h3>
        <div className="flex gap-2">
          <Button variant="outline" onClick={desc} data-testid="tabela-descartar-btn">Descartar</Button>
          <Button onClick={pub} disabled={user.role !== "ADMIN"} data-testid="tabela-publicar-btn">Confirmar e publicar</Button>
        </div>
      </div>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
        {[["Lotes na tabela", d.resumo.total], ["Mudaram de valor", d.resumo.mudou], ["Entraram (novos)", d.resumo.novos], ["Voltaram", d.resumo.voltou], ["Saíram → indisponível", d.resumo.saiu]].map(([k, v]) => (
          <div key={k} className="rounded-lg bg-secondary p-3"><p className="text-[11px] uppercase text-muted-foreground">{k}</p><p className="tabular text-2xl font-bold" data-testid={`diff-${k}`}>{v}</p></div>
        ))}
      </div>
      {d.alertas.length > 0 && <div className="space-y-1 rounded-lg bg-red-50 p-3 text-sm text-red-800" data-testid="diff-alertas">{d.alertas.map((a) => <p key={a} className="flex gap-2"><AlertTriangle className="h-4 w-4" />{a}</p>)}</div>}
      {t.leitura?.pendentes?.length > 0 && (
        <div className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900" data-testid="leitura-pendentes">
          <p className="mb-1 font-semibold">Linhas do PDF não importadas ({t.leitura.pendentes.length}) — normalmente linhas ocultas na planilha; confira no arquivo</p>
          {t.leitura.pendentes.map((x, i) => <p key={i} className="tabular">Pág. {x.pagina} · {x.quadra ? `Quadra ${x.quadra}` : "quadra não identificada"} · lote {x.lote} ({String(x.area).replace(".", ",")} m²): {x.motivo}</p>)}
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

const ACEITOS = ".pdf,application/pdf,.xlsx,.csv,image/jpeg,image/png,image/webp";
const metodoDoArquivo = (f) => {
  const n = (f.name || "").toLowerCase();
  if (/\.(xlsx|csv)$/.test(n)) return "planilha";
  if (/\.(pdf|jpe?g|png|webp)$/.test(n) || f.type === "application/pdf" || (f.type || "").startsWith("image/")) return "ia";
  return "";
};

export default function Tabelas() {
  const { options, label, leaves } = useLeaves();
  const [lid, setLid] = useState("");
  const [vig, setVig] = useState(new Date().toISOString().slice(0, 10));
  const [busy, setBusy] = useState(false);
  const [lendo, setLendo] = useState("");
  const [draft, setDraft] = useState(null);
  const [hist, setHist] = useState([]);
  const loadHist = () => api.get("/tabelas", { params: { loteamento_id: lid || undefined } }).then((r) => setHist(r.data));
  useEffect(() => { loadHist(); }, [lid]); // eslint-disable-line
  const send = async (f) => {
    if (!lid) return toast.error("Selecione o loteamento/subdivisão");
    const metodo = metodoDoArquivo(f);
    if (!metodo) return toast.error("Envie a tabela em PDF, imagem (JPG/PNG/WEBP) ou planilha (XLSX/CSV)");
    setLendo(metodo);
    const fd = new FormData(); fd.append("loteamento_id", lid); fd.append("metodo", metodo); fd.append("vigencia", vig); fd.append("file", f);
    setBusy(true);
    try { const { data } = await api.post("/tabelas/importar", fd); setDraft(data); loadHist(); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const openDraft = async (id) => setDraft((await api.get(`/tabelas/${id}`)).data);
  const nome = (id) => { const l = leaves.find((x) => x.id === id); return l ? label(l) : "-"; };
  return (
    <div data-testid="tabelas-page">
      <PageHead title="Tabelas de preços" sub="Envie a tabela da loteadora em PDF (ou imagem) ou a planilha modelo (XLSX/CSV); o sistema reconhece o tipo do arquivo. Nada é publicado sem sua confirmação.">
        <Button variant="outline" className="rounded-full" onClick={() => openBlob("/tabelas/modelo", "modelo_tabela_precos.xlsx")} data-testid="tabela-modelo-btn"><Download className="mr-1 h-4 w-4" /> Planilha modelo</Button>
      </PageHead>
      <Card className="mb-6 grid items-end gap-4 md:grid-cols-3">
        <NativeSelect label="Loteamento / subdivisão" value={lid} onChange={setLid} options={options} testid="tabela-loteamento-select" />
        <DateField label="Início da vigência" value={vig} onChange={setVig} testid="tabela-vigencia-input" />
        <label className={`inline-flex h-9 cursor-pointer items-center justify-center gap-2 rounded-md bg-primary px-4 text-sm font-semibold text-white ${busy ? "opacity-60" : ""}`}>
          <Upload className="h-4 w-4" /> {busy ? (lendo === "ia" ? "Lendo o PDF…" : "Importando…") : "Enviar PDF ou planilha"}
          <input type="file" className="hidden" disabled={busy} accept={ACEITOS} data-testid="tabela-upload-input" onChange={(e) => { e.target.files[0] && send(e.target.files[0]); e.target.value = ""; }} />
        </label>
      </Card>
      {draft && draft.status === "rascunho" && <div className="mb-6"><Preview t={draft} onDone={() => { setDraft(null); loadHist(); }} /></div>}
      <Card className="p-0">
        <h3 className="px-5 pt-5 font-display text-lg font-semibold">Histórico de versões</h3>
        {hist.length === 0 ? <div className="p-5"><Empty>Nenhuma tabela importada.</Empty></div> : (
          <table className="mt-3 w-full text-sm">
            <thead className="bg-secondary/60 text-left text-xs uppercase text-muted-foreground"><tr>{["Loteamento", "Versão", "Status", "Vigência", "Método", "Importada por", "Arquivo", ""].map((h) => <th key={h} className="px-4 py-2">{h}</th>)}</tr></thead>
            <tbody>
              {hist.map((t) => (
                <tr key={t.id} className="border-t" data-testid={`tabela-row-${t.versao}`}>
                  <td className="px-4 py-2">{nome(t.loteamento_id)}</td>
                  <td className="px-4 py-2 tabular">v{t.versao}</td>
                  <td className="px-4 py-2">{t.status === "publicada" ? <span className="inline-flex items-center gap-1 text-emerald-700"><CheckCircle2 className="h-4 w-4" /> vigente</span> : t.status}</td>
                  <td className="px-4 py-2 tabular">{fmtDate(t.vigencia_inicio)}{t.vigencia_fim ? ` → ${fmtDate(t.vigencia_fim)}` : ""}</td>
                  <td className="px-4 py-2">{t.metodo === "ia" ? "PDF/imagem" : "Planilha"}</td>
                  <td className="px-4 py-2">{t.created_by_name} · {fmtDateTime(t.created_at)}</td>
                  <td className="px-4 py-2"><a className="text-primary hover:underline" href={fileUrl(t.arquivo_id)} target="_blank" rel="noreferrer">{t.arquivo_nome}</a></td>
                  <td className="px-4 py-2">{t.status === "rascunho" && <Button size="sm" variant="outline" onClick={() => openDraft(t.id)}>Revisar</Button>}{t.status === "publicada" && <ImprimirBtn size="sm" path={`/imprimir/tabela?loteamento_id=${t.loteamento_id}`} testid={`tabela-imprimir-${t.id}`} nomePdf="Tabela.pdf" />}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </div>
  );
}
