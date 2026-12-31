import { useEffect, useMemo, useState } from "react";
import { toast } from "sonner";
import { Copy, Eye, FolderOpen, History, Send, Trash2, CalendarDays, Link2, Unlink } from "lucide-react";
import { api, errMsg, fmtDateTime } from "@/lib/api";
import { br, nomeDuplicada, range } from "@/lib/escala";
import { useAuth } from "@/context/Auth";
import { Card, TextField } from "@/components/Kit";
import { DateField } from "@/components/Inputs";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { ImprimirBtn } from "@/components/Impressao";
import { Grade } from "@/components/escala/EscalaGeral";
import { ExcluirEscala, Lixeira, podeExcluir } from "@/components/escala/Excluir";
import { erroEscala } from "@/components/escala/ErroEscala";

// Lista "Escalas salvas" (painel lateral da montagem) — espelhada em mobile/src/components/escala/Salvas.tsx
const SIT = { RASCUNHO: "bg-slate-100 text-slate-700", PUBLICADA: "bg-emerald-100 text-emerald-800", "PUBLICADA – ALTERAÇÕES PENDENTES": "bg-amber-100 text-amber-800" };

export async function publicarEscala(id, onOk) {
  const go = async (confirmar) => {
    try { await api.post(`/escalas/${id}/publicar`, null, { params: confirmar ? { confirmar: true } : {} }); toast.success("Escala publicada — corretores avisados"); onOk?.(); }
    catch (e) {
      const d = e.response?.data?.detail;
      if (d?.code === "confirmar_publicacao" && window.confirm(`Alertas:\n• ${d.alertas.join("\n• ")}\n\nPublicar mesmo assim?`)) return go(true);
      if (d?.code === "publicacao_bloqueada") return window.alert(`Publicação bloqueada — resolva antes:\n• ${d.bloqueios.join("\n• ")}`);
      if (d?.code !== "confirmar_publicacao") erroEscala(e);
    }
  };
  return go(false);
}

function Duplicar({ e, onClose, onOk }) {
  const [nome, setNome] = useState(null); // null = nome sugerido, que acompanha as datas até a pessoa editar
  const [per, setPer] = useState({ inicio: "", fim: "" });
  const [busy, setBusy] = useState(false);
  const texto = nome ?? nomeDuplicada(e, per.inicio, per.fim);
  const invertido = per.inicio && per.fim && per.fim < per.inicio;
  const criar = async (ev) => {
    ev.preventDefault();
    setBusy(true);
    try { const { data } = await api.post(`/escalas/${e.id}/duplicar`, { ...per, nome: texto }); toast.success(`Rascunho criado: ${data.nome}`); onClose(); onOk(data); }
    catch (x) { erroEscala(x); setBusy(false); }
  };
  return (
    <Dialog open onOpenChange={(o) => !o && !busy && onClose()}>
      <DialogContent className="max-w-lg" data-testid="escala-duplicar">
        <DialogHeader><DialogTitle>Duplicar escala</DialogTitle></DialogHeader>
        <form className="space-y-4" onSubmit={criar}>
          <p className="text-sm text-muted-foreground">Cria um rascunho com os mesmos locais, participantes e regras de <b>{e.nome}</b> ({br(e.inicio)} a {br(e.fim)}).</p>
          <TextField label="Nome da escala" value={texto} onChange={setNome} testid="duplicar-nome" />
          <div className="grid gap-3 sm:grid-cols-2">
            <DateField label="Data inicial" value={per.inicio} onChange={(v) => setPer((p) => ({ ...p, inicio: v }))} testid="duplicar-inicio" />
            <DateField label="Data final" value={per.fim} onChange={(v) => setPer((p) => ({ ...p, fim: v }))} min={per.inicio || undefined} testid="duplicar-fim" />
          </div>
          {invertido && <p className="text-xs font-medium text-red-700" data-testid="duplicar-erro-periodo">A data final deve ser igual ou posterior à data inicial.</p>}
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" disabled={busy} onClick={onClose} data-testid="duplicar-cancelar">Cancelar</Button>
            <Button type="submit" disabled={busy || !per.inicio || !per.fim || invertido} data-testid="duplicar-confirmar">{busy ? "Criando…" : "Criar rascunho"}</Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function Historico({ e, onClose }) {
  const [h, setH] = useState(null);
  const [v, setV] = useState(null);
  useEffect(() => { api.get(`/escalas/${e.id}/historico`).then((r) => setH(r.data)).catch((x) => toast.error(errMsg(x))); }, [e.id]);
  const abrirV = async (sid) => setV((await api.get(`/escalas/${e.id}/versao/${sid}`)).data);
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-5xl" data-testid="escala-historico">
        <DialogHeader><DialogTitle>Histórico — {e.nome}</DialogTitle></DialogHeader>
        {v ? <div className="max-h-[70vh] overflow-auto"><Button size="sm" variant="ghost" onClick={() => setV(null)} data-testid="historico-voltar">← Voltar</Button><p className="text-sm font-semibold">Como estava em {fmtDateTime(v.em)} ({v.motivo}, por {v.por})</p><Grade plantoes={v.plantoes} dias={range(e.inicio, e.fim)} /></div> : (
          <div className="grid max-h-[70vh] gap-4 overflow-auto md:grid-cols-[1fr_260px]">
            <div className="space-y-1 text-sm">{h?.eventos.map((x) => <p key={x.id} className="border-b py-1" data-testid={`historico-ev-${x.id}`}><span className="text-xs text-muted-foreground">{fmtDateTime(x.em)} · {x.usuario}</span><br />{x.descricao}</p>)}{h && !h.eventos.length && <p className="text-muted-foreground">Sem eventos.</p>}</div>
            <div className="space-y-1"><p className="text-xs font-bold uppercase text-muted-foreground">Ver como estava</p>{h?.versoes.map((x) => <Button key={x.id} size="sm" variant="outline" className="w-full justify-start" onClick={() => abrirV(x.id)} data-testid={`historico-versao-${x.id}`}>{fmtDateTime(x.em)} — {x.motivo}</Button>)}{h && !h.versoes.length && <p className="text-xs text-muted-foreground">Nenhuma versão publicada ainda.</p>}</div>
          </div>)}
      </DialogContent>
    </Dialog>
  );
}

// Vínculo entre escalas do mesmo produto: as vinculadas participam JUNTAS da roleta (plantões das duas contam).
function Vinculos({ e, onClose, onMudou }) {
  const { can } = useAuth();
  const [d, setD] = useState(null);
  const [sel, setSel] = useState("");
  const pode = can("escala.gerenciar") || can("roleta.gerenciar");
  const load = () => api.get(`/escalas/${e.id}/vinculos`).then((r) => { setD(r.data); setSel(""); }).catch((x) => toast.error(errMsg(x)));
  useEffect(() => { load(); }, [e.id]); // eslint-disable-line react-hooks/exhaustive-deps
  const vincular = async () => { try { await api.post(`/escalas/${e.id}/vinculos`, { outra_id: sel }); toast.success("Escalas vinculadas — participam juntas da roleta"); load(); onMudou?.(); } catch (x) { toast.error(errMsg(x)); } };
  const desfazer = async (o) => { if (!window.confirm(`Desfazer o vínculo com "${o.nome}"? Os plantões dela deixam de entrar na roleta desta escala.`)) return; try { await api.delete(`/escalas/${e.id}/vinculos/${o.id}`); toast.success("Vínculo desfeito"); load(); onMudou?.(); } catch (x) { toast.error(errMsg(x)); } };
  const linha = (o) => `${o.nome} · ${o.locais_nomes.join(" + ") || "—"} · ${br(o.inicio)} a ${br(o.fim)}${o.status === "rascunho" ? " (rascunho)" : ""}`;
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-lg" data-testid="escala-vinculos">
        <DialogHeader><DialogTitle>Vincular escalas — {e.nome}</DialogTitle></DialogHeader>
        {!d ? <p className="text-sm text-muted-foreground">Carregando…</p> : (
          <div className="space-y-3 text-sm">
            <p className="text-xs text-muted-foreground">Escalas vinculadas do mesmo produto{d.produtos.length ? ` (${d.produtos.join(", ")})` : ""} participam juntas da roleta: quem está de plantão em qualquer uma delas entra na roleta ligada à escala e na Roleta do Plantão. Só vale enquanto as duas estiverem publicadas.</p>
            <div className="space-y-1"><p className="text-xs font-bold uppercase text-muted-foreground">Vinculadas</p>
              {d.vinculadas.map((o) => <div key={o.id} className="flex items-center justify-between gap-2 rounded border p-2" data-testid={`vinculo-${o.id}`}><span>{linha(o)}</span>{pode && <Button size="sm" variant="ghost" className="h-7 px-2 text-[11px] text-red-700" onClick={() => desfazer(o)} data-testid={`vinculo-desfazer-${o.id}`}><Unlink className="mr-1 h-3 w-3" />Desfazer</Button>}</div>)}
              {!d.vinculadas.length && <p className="text-xs text-muted-foreground" data-testid="vinculos-vazio">Nenhuma escala vinculada.</p>}
            </div>
            {pode && (d.sem_produto ? <p className="text-xs text-amber-700">Os locais desta escala não estão ligados a um produto — ligue o local ao produto no cadastro de locais para poder vincular.</p> : (
              <div className="space-y-1"><p className="text-xs font-bold uppercase text-muted-foreground">Vincular a outra escala do mesmo produto</p>
                <div className="flex gap-2">
                  <select className="h-9 flex-1 rounded border bg-background px-2 text-xs" value={sel} onChange={(x) => setSel(x.target.value)} data-testid="vinculo-escolher" aria-label="Escala"><option value="">Escolha a escala…</option>{d.candidatas.map((o) => <option key={o.id} value={o.id}>{linha(o)}</option>)}</select>
                  <Button size="sm" disabled={!sel} onClick={vincular} data-testid="vinculo-confirmar"><Link2 className="mr-1 h-3 w-3" />Vincular</Button>
                </div>
                {!d.candidatas.length && <p className="text-xs text-muted-foreground">Não há outra escala deste produto para vincular.</p>}
              </div>))}
          </div>)}
      </DialogContent>
    </Dialog>
  );
}

export function EscalasSalvas({ lista, locais, atual, onAbrir, onReload, onVerGeral }) {
  const { can, user } = useAuth();
  const [exc, setExc] = useState(null);
  const [lix, setLix] = useState(false);
  const [f, setF] = useState({ local: "", sit: "", ano: "" });
  const [hist, setHist] = useState(null);
  const [vis, setVis] = useState(null);
  const [vinc, setVinc] = useState(null);
  const [dup, setDup] = useState(null);
  const nomeDe = useMemo(() => Object.fromEntries(lista.map((x) => [x.id, x.nome])), [lista]);
  const filtrada = useMemo(() => lista.filter((e) => (!f.local || e.local_ids.includes(f.local)) && (!f.sit || e.situacao.startsWith(f.sit)) && (!f.ano || e.inicio <= `${f.ano}-12-31` && e.fim >= `${f.ano}-01-01`)), [lista, f]);
  const grupos = {};
  filtrada.forEach((e) => { const k = e.locais_nomes.join(" + ") || "—"; (grupos[k] ||= []).push(e); });
  const visualizar = async (e) => setVis((await api.get(`/escalas/${e.id}`)).data);
  const anos = [...new Set(lista.flatMap((e) => [e.inicio.slice(0, 4), e.fim.slice(0, 4)]))].sort().reverse();
  return (
    <Card className="space-y-3 p-3" data-testid="escalas-salvas">
      <div className="flex items-center justify-between"><h3 className="font-display text-lg font-semibold">Escalas salvas</h3>{(can("escala.restaurar") || can("escala.excluir_total")) && <Button size="sm" variant="ghost" className="h-7 px-2 text-[11px]" onClick={() => setLix(true)} data-testid="salvas-lixeira"><Trash2 className="mr-1 h-3 w-3" />Lixeira de escalas</Button>}</div>
      <div className="grid grid-cols-3 gap-1">
        <select className="h-8 rounded border bg-background px-1 text-xs" value={f.local} onChange={(x) => setF({ ...f, local: x.target.value })} data-testid="salvas-f-local" aria-label="Local"><option value="">Todos os locais</option>{locais.map((l) => <option key={l.id} value={l.id}>{l.nome}</option>)}</select>
        <select className="h-8 rounded border bg-background px-1 text-xs" value={f.sit} onChange={(x) => setF({ ...f, sit: x.target.value })} data-testid="salvas-f-situacao" aria-label="Situação"><option value="">Todas</option><option value="RASCUNHO">Rascunho</option><option value="PUBLICADA">Publicada</option><option value="PUBLICADA –">Alterações pendentes</option></select>
        <select className="h-8 rounded border bg-background px-1 text-xs" value={f.ano} onChange={(x) => setF({ ...f, ano: x.target.value })} data-testid="salvas-f-periodo" aria-label="Período"><option value="">Todo período</option>{anos.map((a) => <option key={a} value={a}>{a}</option>)}</select>
      </div>
      {Object.entries(grupos).map(([g, es]) => (
        <div key={g} className="space-y-2"><p className="text-xs font-bold uppercase text-muted-foreground">{g}</p>
          {es.map((e) => (
            <div key={e.id} className={`space-y-1 rounded-lg border p-2 text-xs ${atual === e.id || atual === e.copia_id ? "border-primary ring-1 ring-primary" : ""}`} data-testid={`salva-${e.id}`}>
              <p className="text-sm font-semibold">{e.nome}</p>
              <p><span className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${SIT[e.situacao]}`} data-testid={`salva-sit-${e.id}`}>{e.situacao}</span> {br(e.inicio)} a {br(e.fim)}</p>
              <p className="text-muted-foreground">Montada por {e.created_by || "—"} · alterada {fmtDateTime(e.updated_at)}{e.updated_by ? ` por ${e.updated_by}` : ""}</p>
              {(e.vinculadas || []).some((v) => nomeDe[v]) && <p className="font-medium text-sky-700" data-testid={`salva-vinculadas-${e.id}`}><Link2 className="mr-1 inline h-3 w-3" />Vinculada a {(e.vinculadas || []).filter((v) => nomeDe[v]).map((v) => nomeDe[v]).join(", ")} — participam juntas da roleta</p>}
              <p><span className={e.vagas_abertas ? "font-semibold text-red-700" : "text-emerald-700"}>{e.vagas_abertas} vaga(s) em aberto</span> · {e.alertas} alerta(s)</p>
              <div className="flex flex-wrap gap-1">
                <Button size="sm" className="h-7 px-2 text-[11px]" onClick={() => onAbrir(e)} data-testid={`salva-abrir-${e.id}`}><FolderOpen className="mr-1 h-3 w-3" />Abrir / editar</Button>
                <Button size="sm" variant="outline" className="h-7 px-2 text-[11px]" onClick={() => setDup(e)} data-testid={`salva-duplicar-${e.id}`}><Copy className="mr-1 h-3 w-3" />Duplicar</Button>
                {e.status === "rascunho" && can("escala.gerenciar") && <Button size="sm" variant="outline" className="h-7 px-2 text-[11px]" onClick={() => publicarEscala(e.id, () => onReload())} data-testid={`salva-publicar-${e.id}`}><Send className="mr-1 h-3 w-3" />Publicar</Button>}
                {podeExcluir(can, user, e) && <Button size="sm" variant="ghost" className="h-7 px-2 text-[11px] text-red-700" onClick={() => setExc(e.id)} data-testid={`salva-excluir-${e.id}`}><Trash2 className="mr-1 h-3 w-3" />EXCLUIR ESCALA</Button>}
                {e.status === "publicada" && <Button size="sm" variant="ghost" className="h-7 px-2 text-[11px]" onClick={() => onVerGeral(e)} data-testid={`salva-geral-${e.id}`}><CalendarDays className="mr-1 h-3 w-3" />Ver na Escala Geral</Button>}
                <Button size="sm" variant="ghost" className="h-7 px-2 text-[11px]" onClick={() => visualizar(e)} data-testid={`salva-visualizar-${e.id}`}><Eye className="mr-1 h-3 w-3" />Visualizar</Button>
                <ImprimirBtn size="sm" variant="ghost" path={`/escala/geral.pdf?inicio=${e.inicio}&fim=${e.fim}&escala_id=${e.id}`} testid={`salva-imprimir-${e.id}`} nomePdf={`${e.nome}.pdf`} />
                <Button size="sm" variant="ghost" className="h-7 px-2 text-[11px]" onClick={() => setVinc(e)} data-testid={`salva-vincular-${e.id}`}><Link2 className="mr-1 h-3 w-3" />Vincular escalas</Button>
                <Button size="sm" variant="ghost" className="h-7 px-2 text-[11px]" onClick={() => setHist(e)} data-testid={`salva-historico-${e.id}`}><History className="mr-1 h-3 w-3" />Histórico</Button>
              </div>
            </div>))}
        </div>))}
      {!filtrada.length && <p className="text-sm text-muted-foreground" data-testid="salvas-vazia">Nenhuma escala salva.</p>}
      {exc && <ExcluirEscala id={exc} onClose={() => setExc(null)} onDone={() => onReload(exc)} />}
      {lix && <Lixeira onClose={() => setLix(false)} onRestaurada={() => onReload()} />}
      {hist && <Historico e={hist} onClose={() => setHist(null)} />}
      {dup && <Duplicar e={dup} onClose={() => setDup(null)} onOk={(n) => { onReload(); onAbrir(n); }} />}
      {vinc && <Vinculos e={vinc} onClose={() => setVinc(null)} onMudou={() => onReload()} />}
      {vis && <Dialog open onOpenChange={(o) => !o && setVis(null)}><DialogContent className="max-w-6xl" data-testid="salva-visualizacao"><DialogHeader><DialogTitle>{vis.nome}</DialogTitle></DialogHeader><div className="max-h-[70vh] overflow-auto"><Grade plantoes={vis.plantoes} exclusoes={vis.exclusoes} dias={range(vis.inicio, vis.fim)} /></div></DialogContent></Dialog>}
    </Card>
  );
}
