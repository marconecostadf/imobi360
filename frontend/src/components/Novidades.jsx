import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Sparkles, Plus, Trash2 } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";

const CHAVE = "novidades_ver_depois";

export function NovidadesJanela() {
  const [n, setN] = useState(null);
  useEffect(() => {
    api.get("/novidades/pendente").then((r) => {
      if (r.data?.versao_id && sessionStorage.getItem(CHAVE) !== r.data.versao_id) setN(r.data);
    }).catch(() => {});
  }, []);
  if (!n) return null;
  const fechar = async (acao) => {
    if (acao === "ver_depois") sessionStorage.setItem(CHAVE, n.versao_id);
    setN(null);
    try { await api.post(`/novidades/${n.versao_id}/lido`, { acao }); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Dialog open onOpenChange={(o) => !o && fechar("ver_depois")}>
      <DialogContent className="max-h-[85vh] overflow-y-auto sm:max-w-lg" data-testid="novidades-janela">
        <DialogHeader><DialogTitle className="flex items-center gap-2"><Sparkles className="h-5 w-5 text-primary" />O QUE MUDOU NESTA VERSÃO <span data-testid="novidades-numero">{n.numero}</span></DialogTitle></DialogHeader>
        <ul className="space-y-3">
          {n.itens.map((x) => (
            <li key={x.id} className="rounded-lg border p-3" data-testid={`novidade-${x.id}`}>
              <p className="font-semibold">{x.titulo}</p>
              <p className="text-sm text-muted-foreground">{x.texto}</p>
            </li>
          ))}
        </ul>
        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={() => fechar("ver_depois")} data-testid="novidades-ver-depois">Ver depois</Button>
          <Button onClick={() => fechar("entendi")} data-testid="novidades-entendi">Entendi</Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}

export function NovidadesHistorico() {
  const [h, setH] = useState(null);
  useEffect(() => { api.get("/novidades/historico").then((r) => setH(r.data)).catch(() => setH([])); }, []);
  if (!h) return null;
  return (
    <div className="mt-4 rounded-xl border bg-card p-5" data-testid="sobre-novidades-historico">
      <p className="mb-3 font-display text-base font-semibold">Histórico de versões e novidades</p>
      {!h.length && <p className="text-sm text-muted-foreground">Nenhuma versão publicada.</p>}
      {h.map((v) => (
        <div key={v.numero} className="mb-4 border-l-2 border-primary pl-3" data-testid={`historico-versao-${v.numero}`}>
          <p className="font-semibold">Versão {v.numero} <span className="text-xs font-normal text-muted-foreground">{v.publicada_em ? new Date(v.publicada_em).toLocaleDateString("pt-BR") : ""}</span></p>
          {v.itens.map((x) => (
            <p key={x.id} className="text-sm"><b>{x.titulo}:</b> {x.texto}{x.perfis_label && <span className="ml-1 text-xs text-muted-foreground">({x.perfis_label.join(", ")})</span>}</p>
          ))}
          {!v.itens.length && <p className="whitespace-pre-line text-sm text-muted-foreground">{v.notas || "Sem novidades para o seu perfil."}</p>}
        </div>
      ))}
    </div>
  );
}

export function NovidadesEditor({ url, inicial, onSaved, testid }) {
  const [itens, setItens] = useState(inicial || []);
  const [perfis, setPerfis] = useState([]);
  useEffect(() => { api.get("/novidades/perfis").then((r) => setPerfis(r.data)).catch(() => {}); }, []);
  const set = (i, k, v) => setItens(itens.map((x, j) => (j === i ? { ...x, [k]: v } : x)));
  const tog = (i, p) => set(i, "perfis", itens[i].perfis.includes(p) ? itens[i].perfis.filter((x) => x !== p) : [...itens[i].perfis, p]);
  const salvar = async () => { try { await api.put(url, { itens: itens.map(({ titulo, texto, perfis: p }) => ({ titulo, texto, perfis: p })) }); toast.success("Novidades salvas"); onSaved?.(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <div className="space-y-3 rounded-lg border p-3" data-testid={testid}>
      {itens.map((x, i) => (
        <div key={x.id || i} className="space-y-2 rounded-lg bg-secondary/40 p-2">
          <div className="flex gap-2"><Input value={x.titulo} onChange={(e) => set(i, "titulo", e.target.value)} placeholder="Título" data-testid={`${testid}-titulo-${i}`} />
            <Button size="icon" variant="ghost" onClick={() => setItens(itens.filter((_, j) => j !== i))} data-testid={`${testid}-remover-${i}`}><Trash2 className="h-4 w-4" /></Button></div>
          <Textarea value={x.texto} onChange={(e) => set(i, "texto", e.target.value)} placeholder="O que mudou e como usar" data-testid={`${testid}-texto-${i}`} />
          <div className="flex flex-wrap gap-1">{perfis.map((p) => (
            <button key={p.value} type="button" onClick={() => tog(i, p.value)} className={`rounded-full px-2 py-0.5 text-xs ${x.perfis.includes(p.value) ? "bg-primary text-primary-foreground" : "border"}`} data-testid={`${testid}-perfil-${i}-${p.value}`}>{p.label}</button>
          ))}</div>
        </div>
      ))}
      <div className="flex gap-2">
        <Button size="sm" variant="outline" onClick={() => setItens([...itens, { titulo: "", texto: "", perfis: [] }])} data-testid={`${testid}-adicionar`}><Plus className="mr-1 h-4 w-4" />Adicionar novidade</Button>
        <Button size="sm" onClick={salvar} data-testid={`${testid}-salvar`}>Salvar novidades</Button>
      </div>
    </div>
  );
}

export function NovidadesProxima() {
  const [p, setP] = useState(null);
  const [aberto, setAberto] = useState(false);
  const load = () => api.get("/novidades/proxima").then((r) => setP(r.data)).catch(() => {});
  useEffect(() => { load(); }, []);
  if (!p) return null;
  return (
    <div className="mb-4 rounded-xl border bg-card p-4" data-testid="novidades-proxima">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm"><b>Novidades da próxima versão</b> ({(p.itens || []).length}) · {p.usada_em ? "já anexadas a uma versão publicada" : "entram automaticamente na próxima versão publicada"}</p>
        <Button size="sm" variant="outline" onClick={() => setAberto(!aberto)} data-testid="novidades-proxima-editar">{aberto ? "Fechar" : "Ver / editar"}</Button>
      </div>
      {aberto && <div className="mt-3"><NovidadesEditor url="/novidades/proxima" inicial={p.itens} onSaved={load} testid="nov-proxima" /></div>}
    </div>
  );
}
