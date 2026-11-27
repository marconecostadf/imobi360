import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { AlertTriangle, Trash2, CheckCircle2, RotateCcw } from "lucide-react";
import { api, errMsg, fmtDateTime, brl } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { Card, Empty, NativeSelect, TextField } from "@/components/Kit";
import { DateField } from "@/components/Inputs";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";

const COR = { verde: "border-l-emerald-500", amarelo: "border-l-amber-500", vermelho: "border-l-red-600 bg-red-50" };
const MOTIVOS = ["Preço fora da realidade", "Cliente desistiu", "Documentação irregular", "Imóvel fora do perfil", "Outro"];

const avisar = () => window.dispatchEvent(new Event("tickets-mudou"));
export const useTicketsResumo = () => {
  const [r, setR] = useState({ abertos: 0, atrasados: 0 });
  useEffect(() => {
    const f = () => api.get("/avaliacoes/tickets/resumo").then((x) => setR(x.data)).catch(() => {});
    f(); window.addEventListener("tickets-mudou", f); const t = setInterval(f, 120000);
    return () => { window.removeEventListener("tickets-mudou", f); clearInterval(t); };
  }, []);
  return r;
};

// Decisão: DESCARTAR (motivo obrigatório) ou APROVAR COMO CAPTAÇÃO (preço)
export function DecisaoBtns({ aid, onDone }) {
  const { can } = useAuth();
  const [modo, setModo] = useState(null);
  const [f, setF] = useState({ motivo: "", obs: "", preco: "" });
  if (!can("avaliacoes.tickets")) return null;
  const ok = async () => {
    try {
      if (modo === "descartar") await api.post(`/avaliacoes/${aid}/descartar`, { motivo: f.motivo, obs: f.obs });
      else { const { data } = await api.post(`/avaliacoes/${aid}/aprovar-captacao`, { preco: f.preco, obs: f.obs }); toast.success(`Aprovada como captação – imóvel "Aguardando autorização"${data.diferenca ? ` · ${data.diferenca.texto}` : ""}`); }
      if (modo === "descartar") toast.success("Avaliação descartada");
      const m = modo; setModo(null); avisar(); onDone?.(m);
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <>
      <Button variant="outline" className="border-red-300 text-red-700" onClick={() => setModo("descartar")} data-testid={`aval-descartar-${aid}`}><Trash2 className="mr-1 h-4 w-4" />DESCARTAR AVALIAÇÃO</Button>
      <Button className="bg-emerald-700 hover:bg-emerald-800" onClick={() => setModo("captacao")} data-testid={`aval-aprovar-${aid}`}><CheckCircle2 className="mr-1 h-4 w-4" />APROVAR COMO CAPTAÇÃO</Button>
      <Dialog open={!!modo} onOpenChange={(v) => !v && setModo(null)}>
        <DialogContent className="max-w-md" data-testid="aval-decisao-dialog">
          <DialogHeader><DialogTitle>{modo === "descartar" ? "Descartar avaliação" : "Aprovar como captação"}</DialogTitle></DialogHeader>
          {modo === "descartar" ? <NativeSelect label="Motivo (obrigatório)" value={f.motivo} onChange={(v) => setF({ ...f, motivo: v })} options={MOTIVOS.map((m) => ({ value: m, label: m }))} placeholder="Selecione" testid="aval-decisao-motivo" />
            : <TextField label="Preço de avaliação/venda (R$)" value={f.preco} onChange={(v) => setF({ ...f, preco: v })} testid="aval-decisao-preco" />}
          <Textarea placeholder={modo === "descartar" && f.motivo === "Outro" ? "Descreva o motivo (obrigatório)" : "Observação"} value={f.obs} onChange={(e) => setF({ ...f, obs: e.target.value })} data-testid="aval-decisao-obs" />
          {modo === "descartar" && <p className="text-xs text-muted-foreground">Fica em "Descartadas" por 60 dias (pode ser retornada) e depois é apagada definitivamente.</p>}
          <DialogFooter><Button variant="outline" onClick={() => setModo(null)}>Cancelar</Button>
            <Button disabled={modo === "descartar" ? !f.motivo || (f.motivo === "Outro" && !f.obs.trim()) : !f.preco} onClick={ok} data-testid="aval-decisao-confirmar">Confirmar</Button></DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}

function Ticket({ t, onClose }) {
  const [txt, setTxt] = useState("");
  const comentar = async () => { try { await api.post(`/avaliacoes/tickets/${t.id}/comentario`, { texto: txt }); toast.success("Comentário registrado"); setTxt(""); t.historico = [...t.historico, { data: new Date().toISOString(), usuario: "você", descricao: `Comentário: ${txt}` }]; onClose(true, true); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Dialog open onOpenChange={(v) => !v && onClose(false)}>
      <DialogContent className="max-h-[90vh] max-w-2xl overflow-auto" data-testid="ticket-dialog">
        <DialogHeader><DialogTitle>Ticket {t.numero} · {t.status}{t.atrasado ? " · ATRASADO" : ""}</DialogTitle></DialogHeader>
        <div className="grid gap-1 text-sm sm:grid-cols-2">
          <p><b>Cliente:</b> {t.cliente}</p><p><b>Corretor:</b> {t.corretor_nome}</p><p><b>Imóvel:</b> {t.tipo || "-"} · {t.conservacao || "-"}</p><p><b>Áreas:</b> {t.area_construida || "-"} / {t.area_total || "-"} m²</p>
          <p className="sm:col-span-2"><b>Endereço:</b> {t.endereco || "-"}</p><p><b>Preço pretendido:</b> {t.preco_pretendido || "-"}</p><p><b>Aberto em:</b> {fmtDateTime(t.aberto_em)} ({t.dias} dias)</p>
          {t.obs && <p className="sm:col-span-2"><b>Observações:</b> {t.obs}</p>}
        </div>
        <p className="text-sm"><Link className="text-primary underline" to={t.ficha_link} data-testid="ticket-ficha-link">Abrir a ficha</Link> · <button type="button" className="text-primary underline" onClick={() => api.get(t.pdf_link.replace("/api", ""), { responseType: "blob" }).then((r) => window.open(URL.createObjectURL(r.data))).catch((e) => toast.error(errMsg(e)))} data-testid="ticket-pdf">PDF da avaliação</button></p>
        {t.status === "ABERTO" && <div className="flex flex-wrap gap-2"><DecisaoBtns aid={t.avaliacao_id} onDone={() => onClose(true)} /></div>}
        <div className="flex gap-2"><input value={txt} onChange={(e) => setTxt(e.target.value)} placeholder="Comentário" className="h-9 flex-1 rounded-md border px-2 text-sm" data-testid="ticket-comentario" /><Button variant="outline" disabled={!txt.trim()} onClick={comentar} data-testid="ticket-comentar">Comentar</Button></div>
        <div className="max-h-52 overflow-auto rounded-lg bg-secondary p-2 text-xs" data-testid="ticket-historico">{[...t.historico].reverse().map((h, i) => <p key={i}>{fmtDateTime(h.data)} · {h.usuario} · {h.descricao}</p>)}</div>
        {t.resolvido_por && <p className="text-xs">Resolvido por {t.resolvido_por} em {fmtDateTime(t.resolvido_em)} ({t.resolucao})</p>}
      </DialogContent>
    </Dialog>
  );
}

export function Pendencias({ onCount }) {
  const [fl, setFl] = useState({ status: "ABERTO", corretor_id: "", de: "", ate: "" });
  const [ts, setTs] = useState([]);
  const [sel, setSel] = useState(null);
  const load = () => api.get("/avaliacoes/tickets", { params: Object.fromEntries(Object.entries(fl).filter(([, v]) => v)) }).then((r) => { setTs(r.data); if (fl.status === "ABERTO") onCount?.(r.data.length); }).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { load(); }, [fl]); // eslint-disable-line
  useEffect(() => { const id = new URLSearchParams(window.location.search).get("ticket"); const x = id && ts.find((t) => t.id === id); if (x && !sel) setSel(x); }, [ts]); // eslint-disable-line
  const corretores = [...new Map(ts.map((t) => [t.corretor_id, t.corretor_nome])).entries()];
  return (
    <div data-testid="aval-pendencias">
      <Card className="mb-3 flex flex-wrap items-end gap-2">
        <NativeSelect label="Status" value={fl.status} onChange={(v) => setFl({ ...fl, status: v })} options={[{ value: "ABERTO", label: "Abertos" }, { value: "RESOLVIDO", label: "Resolvidos" }]} placeholder="Todos" testid="ticket-f-status" />
        <NativeSelect label="Corretor" value={fl.corretor_id} onChange={(v) => setFl({ ...fl, corretor_id: v })} options={corretores.map(([v, l]) => ({ value: v, label: l }))} placeholder="Todos" testid="ticket-f-corretor" />
        <DateField label="De" value={fl.de} onChange={(v) => setFl({ ...fl, de: v })} testid="ticket-f-de" /><DateField label="Até" value={fl.ate} onChange={(v) => setFl({ ...fl, ate: v })} testid="ticket-f-ate" />
      </Card>
      {!ts.length ? <Empty>Nenhum ticket.</Empty> : <div className="space-y-2">{ts.map((t) => (
        <button key={t.id} onClick={() => setSel(t)} className={`flex w-full flex-wrap items-center gap-2 rounded-lg border border-l-8 p-3 text-left text-sm ${COR[t.cor]}`} data-testid={`ticket-${t.numero}`} data-cor={t.cor}>
          <b>{t.numero}</b> · {t.cliente} · {t.corretor_nome} · aberto {fmtDateTime(t.aberto_em)} · <b>{t.dias} dia(s)</b> · {t.status}
          {t.atrasado && <span className="inline-flex items-center gap-1 rounded bg-red-600 px-2 py-0.5 text-xs font-bold text-white" data-testid={`ticket-atrasado-${t.numero}`}><AlertTriangle className="h-3 w-3" />ATRASADO</span>}
          <span className="ml-auto text-xs font-semibold text-primary">{t.status === "ABERTO" ? "Abrir / resolver" : "Ver"}</span>
        </button>))}</div>}
      {sel && <Ticket t={sel} onClose={(ok, manter) => { if (!manter) setSel(null); else setSel({ ...sel }); if (ok) load(); }} />}
    </div>
  );
}

export function Descartadas() {
  const { can } = useAuth();
  const [l, setL] = useState([]);
  const load = () => api.get("/avaliacoes/descartadas").then((r) => setL(r.data)).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { load(); }, []);
  const ret = async (id) => { if (!window.confirm("Retornar esta avaliação? Ela volta completa para a lista.")) return; try { await api.post(`/avaliacoes/${id}/retornar`); toast.success("Avaliação retornada"); avisar(); load(); } catch (e) { toast.error(errMsg(e)); } };
  return !l.length ? <Empty>Nenhuma avaliação descartada.</Empty> : <div className="space-y-2" data-testid="aval-descartadas">{l.map((a) => (
    <Card key={a.id} className="flex flex-wrap items-center gap-2 p-3 text-sm" data-testid={`descartada-${a.id}`}>
      <b>{a.proprietario?.nome}</b> · {a.corretor_nome} · descartada {fmtDateTime(a.descarte.em)} por {a.descarte.por} · {a.descarte.motivo}
      <span className="rounded bg-amber-100 px-2 py-0.5 text-xs font-bold text-amber-900" data-testid={`descartada-dias-${a.id}`}>será apagada em {a.dias_para_exclusao} dias</span>
      {can("avaliacoes.tickets") && <Button size="sm" variant="outline" className="ml-auto" onClick={() => ret(a.id)} data-testid={`descartada-retornar-${a.id}`}><RotateCcw className="mr-1 h-3 w-3" />RETORNAR AVALIAÇÃO</Button>}
    </Card>))}</div>;
}

export function Aprovadas() {
  const [l, setL] = useState([]);
  useEffect(() => { api.get("/avaliacoes/aprovadas").then((r) => setL(r.data)).catch((e) => toast.error(errMsg(e))); }, []);
  return !l.length ? <Empty>Nenhuma aprovada como captação.</Empty> : <div className="space-y-2" data-testid="aval-aprovadas">{l.map((a) => (
    <Card key={a.id} className="flex flex-wrap items-center gap-2 p-3 text-sm" data-testid={`aprovada-${a.id}`}>
      <b>{a.proprietario?.nome}</b> · {a.corretor_nome} · {brl(a.captacao_aprovada.preco)} · aprovada {fmtDateTime(a.captacao_aprovada.em)} por {a.captacao_aprovada.por}
      {a.imovel_id && <Link to={`/imoveis/${a.imovel_id}`} className="ml-auto text-primary underline" data-testid={`aprovada-imovel-${a.id}`}>Ver imóvel (aguardando autorização)</Link>}
    </Card>))}</div>;
}
