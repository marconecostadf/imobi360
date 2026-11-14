import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { FileText, Trash2, Upload, Camera, Sparkles, RefreshCw, Plus, Search } from "lucide-react";
import { api, errMsg, fileUrl, fmtDateTime, maskPhone } from "@/lib/api";
import { Card } from "@/components/Kit";
import { Button } from "@/components/ui/button";

export const ROTULOS = ["Habilitação (CNH)", "Identidade (RG)", "CPF", "Comprovante de endereço", "Certidão de nascimento", "Certidão de casamento", "Certidão de casamento com averbação de divórcio",
  "Certidão de óbito do cônjuge", "Declaração/escritura de união estável", "Comprovante de renda", "Outro"];

function DocLinha({ d, pid, reload, onLer, podeIA }) {
  const [rot, setRot] = useState(d.rotulo || d.sugestao?.rotulo || "");
  const [tit, setTit] = useState(d.titular || d.sugestao?.titular || "titular");
  const [desc, setDesc] = useState(d.descricao || "");
  const pg = useRef(); const sub = useRef();
  const img = (d.content_type || "").startsWith("image/");
  const confirmar = async () => {
    try { await api.put(`/people/${pid}/documentos/${d.id}`, { rotulo: rot, titular: tit, descricao: desc }); toast.success("Tipo confirmado"); reload(); } catch (e) { toast.error(errMsg(e)); }
  };
  const enviar = async (url, f) => { const fd = new FormData(); fd.append("file", f); try { await api.post(url, fd); toast.success("Arquivo enviado"); reload(); } catch (e) { toast.error(errMsg(e)); } };
  const ler = async () => { try { const { data } = await api.post(`/people/${pid}/documentos/${d.id}/ler`); onLer(data); } catch (e) { toast.error(errMsg(e)); } };
  const sem = d.tipo === "Tipo não informado";
  return (
    <div className={`rounded-lg border p-2 text-sm ${sem ? "border-amber-300 bg-amber-50/50" : ""}`} data-testid={`doc-item-${d.id}`}>
      <div className="flex items-center gap-2">
        <a href={fileUrl(d.id)} target="_blank" rel="noreferrer" className="h-12 w-12 shrink-0 overflow-hidden rounded border bg-secondary">{img ? <img src={fileUrl(d.id)} alt="" className="h-full w-full object-cover" /> : <FileText className="m-3 h-6 w-6 text-muted-foreground" />}</a>
        <div className="min-w-0 flex-1"><p className="truncate font-medium">{d.filename || d.tipo}</p>
          <p className={`text-[11px] ${sem ? "font-semibold text-amber-800" : "text-muted-foreground"}`} data-testid={`doc-tipo-${d.id}`}>{sem ? "Tipo não informado — classifique para contar no checklist" : `${d.tipo}`}{d.paginas?.length ? ` · ${d.paginas.length + 1} páginas` : ""}{d.sugestao?.rotulo && sem ? ` · IA sugere: ${d.sugestao.rotulo}` : ""}</p></div>
        <button title="Excluir" onClick={async () => { await api.delete(`/people/${pid}/documentos/${d.id}`); reload(); }} data-testid={`doc-del-${d.id}`}><Trash2 className="h-4 w-4 text-muted-foreground" /></button>
      </div>
      <div className="mt-2 grid grid-cols-2 gap-1.5">
        <select className="h-8 rounded border px-1 text-xs" value={rot} onChange={(e) => setRot(e.target.value)} data-testid={`doc-rotulo-${d.id}`}><option value="">Tipo de documento…</option>{ROTULOS.map((r) => <option key={r}>{r}</option>)}</select>
        <select className="h-8 rounded border px-1 text-xs" value={tit} onChange={(e) => setTit(e.target.value)} data-testid={`doc-titular-${d.id}`}><option value="titular">Titular</option><option value="conjuge">Cônjuge/2º proponente</option></select>
        {rot === "Outro" && <input className="col-span-2 h-8 rounded border px-2 text-xs" placeholder="Descrição" value={desc} onChange={(e) => setDesc(e.target.value)} data-testid={`doc-desc-${d.id}`} />}
      </div>
      <div className="mt-1.5 flex flex-wrap gap-1">
        <Button size="sm" className="h-7 text-xs" disabled={!rot} onClick={confirmar} data-testid={`doc-confirmar-${d.id}`}>Confirmar tipo</Button>
        {podeIA && !sem && <Button size="sm" variant="outline" className="h-7 text-xs" onClick={ler} data-testid={`doc-ler-${d.id}`}><Sparkles className="mr-1 h-3 w-3" />Ler dados (IA)</Button>}
        <Button size="sm" variant="ghost" className="h-7 text-xs" onClick={() => pg.current.click()} data-testid={`doc-pagina-${d.id}`}><Plus className="mr-1 h-3 w-3" />Verso/página</Button>
        <Button size="sm" variant="ghost" className="h-7 text-xs" onClick={() => sub.current.click()} data-testid={`doc-substituir-${d.id}`}><RefreshCw className="mr-1 h-3 w-3" />Substituir</Button>
        <input ref={pg} type="file" accept="image/*,application/pdf" capture="environment" className="hidden" onChange={(e) => { const f = e.target.files[0]; e.target.value = ""; f && enviar(`/people/${pid}/documentos/${d.id}/paginas`, f); }} />
        <input ref={sub} type="file" accept="image/*,application/pdf" className="hidden" onChange={(e) => { const f = e.target.files[0]; e.target.value = ""; f && enviar(`/people/${pid}/documentos/${d.id}/substituir`, f); }} />
      </div>
    </div>
  );
}

export function MultiDocs({ pid, docs, reload, onLer, podeIA }) {
  const [busy, setBusy] = useState(false);
  const [drag, setDrag] = useState(false);
  const subir = async (files) => {
    if (!files.length) return;
    const fd = new FormData(); [...files].forEach((f) => fd.append("files", f)); fd.append("sugerir_ia", podeIA ? "true" : "false");
    setBusy(true);
    try { const { data } = await api.post(`/people/${pid}/documentos/lote`, fd); toast.success(`${data.length} arquivo(s) enviado(s) — confirme o tipo de cada um`); reload(); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const semTipo = docs.filter((d) => d.tipo === "Tipo não informado").length;
  return (
    <div className="mt-4 space-y-2" data-testid="multi-docs">
      <div onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)} onDrop={(e) => { e.preventDefault(); setDrag(false); subir(e.dataTransfer.files); }}
        className={`rounded-lg border-2 border-dashed p-3 text-center text-xs ${drag ? "border-primary bg-primary/5" : "border-slate-300"}`} data-testid="multi-docs-drop">
        <p className="mb-2 text-muted-foreground">{busy ? "Enviando…" : "Arraste vários arquivos (PDF, JPG, PNG) ou"}</p>
        <div className="flex justify-center gap-2">
          <label className="inline-flex h-8 cursor-pointer items-center gap-1 rounded-md bg-primary px-3 font-semibold text-white"><Upload className="h-3.5 w-3.5" />Escolher arquivos<input type="file" multiple accept="image/*,application/pdf" className="hidden" disabled={busy} onChange={(e) => { subir(e.target.files); e.target.value = ""; }} data-testid="multi-docs-input" /></label>
          <label className="inline-flex h-8 cursor-pointer items-center gap-1 rounded-md border px-3 font-semibold"><Camera className="h-3.5 w-3.5" />Câmera<input type="file" accept="image/*" capture="environment" className="hidden" disabled={busy} onChange={(e) => { subir(e.target.files); e.target.value = ""; }} data-testid="multi-docs-camera" /></label>
        </div>
      </div>
      {semTipo > 0 && <p className="text-xs font-semibold text-amber-800" data-testid="multi-docs-aviso">{semTipo} arquivo(s) sem tipo — classifique para contar no checklist.</p>}
      {docs.map((d) => <DocLinha key={d.id} d={d} pid={pid} reload={reload} onLer={onLer} podeIA={podeIA} />)}
    </div>
  );
}

export function BuscarLead({ onEscolher }) {
  const [q, setQ] = useState("");
  const [res, setRes] = useState([]);
  useEffect(() => { const t = setTimeout(() => api.get("/leads-conversao", { params: { q } }).then((r) => setRes(r.data)).catch(() => {}), 300); return () => clearTimeout(t); }, [q]);
  return (
    <Card className="border-emerald-200" data-testid="buscar-lead">
      <h3 className="mb-2 font-display font-semibold">Buscar lead já cadastrado</h3>
      <div className="relative"><Search className="absolute left-2 top-2.5 h-4 w-4 text-muted-foreground" /><input className="h-9 w-full rounded-md border pl-8 pr-2 text-sm" placeholder="Nome, telefone ou e-mail" value={q} onChange={(e) => setQ(e.target.value)} data-testid="buscar-lead-input" /></div>
      <div className="mt-2 max-h-56 space-y-1 overflow-auto">{res.map((l) => (
        <button key={l.id} disabled={l.ja_cliente} onClick={() => onEscolher(l.id)} data-testid={`buscar-lead-${l.id}`}
          className={`flex w-full items-center justify-between rounded border px-2 py-1.5 text-left text-sm ${l.ja_cliente ? "cursor-not-allowed opacity-50" : "hover:bg-secondary"}`}>
          <span><b>{l.nome}</b> · {maskPhone(l.telefone)}{l.corretor_nome ? ` · ${l.corretor_nome}` : ""}</span>{l.ja_cliente && <span className="text-[11px] font-semibold">já é cliente</span>}
        </button>))}</div>
    </Card>
  );
}

export function HistoricoLead({ pid }) {
  const [ls, setLs] = useState([]);
  useEffect(() => { api.get(`/people/${pid}/lead-historico`).then((r) => setLs(r.data)).catch(() => {}); }, [pid]);
  if (!ls.length) return null;
  return (
    <Card data-testid="historico-lead">
      <h3 className="mb-3 font-display font-semibold">Histórico do lead de origem</h3>
      {ls.map((l) => (
        <div key={l.id} className="mb-3 text-sm">
          <p className="font-semibold">{l.nome} · {l.origem || "-"} · CRM: {l.crm_etapa || "-"} · {l.corretor_nome || ""}</p>
          <div className="max-h-72 space-y-1 overflow-auto border-l-2 border-emerald-400 pl-3">
            {[...(l.observacoes || []).map((o) => ({ data: o.data, d: `Anotação: ${o.texto}`, u: o.autor })), ...(l.agendamentos || []).map((a) => ({ data: a.inicio, d: `Agenda (${a.tipo}): ${a.status}${a.descricao ? ` — ${a.descricao}` : ""}` })),
              ...(l.historico || []).map((h) => ({ data: h.data, d: h.descricao, u: h.usuario })), ...(l.orcamentos || []).map((o) => ({ data: null, d: `Orçamento #${o.numero} ${o.loteamento_nome} · ${o.status}` }))]
              .sort((a, b) => (b.data || "").localeCompare(a.data || "")).map((x, i) => <p key={i} className="text-xs">{x.data ? fmtDateTime(x.data) : ""} · {x.d}{x.u ? ` · ${x.u}` : ""}</p>)}
          </div>
        </div>
      ))}
    </Card>
  );
}
