import { useEffect, useState } from "react";
import { toast } from "sonner";
import { RotateCcw, Trash2 } from "lucide-react";
import { api, errMsg, fmtDateTime } from "@/lib/api";
import { br } from "@/lib/escala";
import { useAuth } from "@/context/Auth";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";

// Exclusão de escala (rascunho / publicada) e Lixeira — espelhado em mobile/src/components/escala/Excluir.tsx
export function podeExcluir(can, user, e) {
  if (!e || user?.role === "CORRETOR") return false;
  if (e.status === "rascunho") return can("escala.excluir_rascunho") && (user.role !== "SUPERVISOR" || e.created_by === user.name);
  return can("escala.excluir_publicada");
}

function Impacto({ m }) {
  return (
    <div className="space-y-1 rounded-lg bg-amber-50 p-3 text-xs text-amber-900" data-testid="excluir-impacto">
      <p><b>Período:</b> {br(m.inicio)} a {br(m.fim)} · <b>Local:</b> {m.locais.join(", ") || "—"}</p>
      <p data-testid="excluir-impacto-futuros"><b>{m.plantoes_futuros}</b> plantão(ões) futuro(s){m.corretores.length ? `: ${m.corretores.map((c) => `${c.nome} (${c.datas.map(br).join(", ")})`).join("; ")}` : ""}</p>
      <p data-testid="excluir-impacto-trocas">Trocas de plantão pendentes: <b>{m.trocas_pendentes}</b> · Alterações pendentes: <b>{m.alteracoes_pendentes}</b></p>
      <p data-testid="excluir-impacto-roleta">{m.turno_andamento.length ? `Turno em andamento hoje (Roleta do Plantão): ${m.turno_andamento.join("; ")} — os dias de hoje são mantidos` : "Nenhum turno em andamento hoje usando esta escala na Roleta do Plantão"}</p>
    </div>
  );
}

export function ExcluirEscala({ id, onClose, onDone }) {
  const { can } = useAuth();
  const [m, setM] = useState(null);
  const [f, setF] = useState({ modo: "inteira", motivo: "", outro: "", palavra: "" });
  const [busy, setBusy] = useState(false);
  useEffect(() => { api.get(`/escalas/${id}/impacto-exclusao`).then((r) => { setM(r.data); setF((x) => ({ ...x, modo: r.data.modo_padrao })); }).catch((e) => { toast.error(errMsg(e)); onClose(); }); }, [id]); // eslint-disable-line
  if (!m) return null;
  const pub = m.status === "publicada";
  const inteiraOk = !m.iniciada || can("escala.excluir_total");
  const motivo = f.motivo === "Outro" ? (f.outro.trim() ? `Outro: ${f.outro.trim()}` : "") : f.motivo;
  const ok = !pub || (motivo && f.palavra.trim().toUpperCase() === "EXCLUIR" && (f.modo === "futuros" || inteiraOk));
  const go = async () => {
    setBusy(true);
    try { const { data } = await api.post(`/escalas/${id}/excluir`, { modo: f.modo, motivo, palavra: f.palavra }); toast.success(pub ? `Exclusão feita — ${data.removidos} plantão(ões) removido(s), ${data.avisados} corretor(es) avisado(s). Item na lixeira.` : "Rascunho excluído — enviado para a lixeira"); onDone?.(data); onClose(); }
    catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-xl" data-testid="excluir-escala-dialog">
        <DialogHeader><DialogTitle>{pub ? `Excluir escala publicada — ${m.nome}` : "Excluir rascunho"}</DialogTitle></DialogHeader>
        {!pub ? <p className="text-sm" data-testid="excluir-rascunho-texto">Excluir o rascunho {m.nome} – {br(m.inicio)} a {br(m.fim)}?</p> : (
          <div className="space-y-3 text-sm">
            <Impacto m={m} />
            <div className="space-y-1">
              <label className={`flex items-start gap-2 ${!m.iniciada ? "opacity-50" : ""}`}><input type="radio" name="modo" disabled={!m.iniciada} checked={f.modo === "futuros"} onChange={() => setF({ ...f, modo: "futuros" })} data-testid="excluir-modo-futuros" /><span><b>EXCLUIR SOMENTE OS DIAS FUTUROS</b> — a partir de {br(m.corte)}; os dias que já passaram ficam no histórico.</span></label>
              <label className={`flex items-start gap-2 ${!inteiraOk ? "opacity-50" : ""}`}><input type="radio" name="modo" disabled={!inteiraOk} checked={f.modo === "inteira"} onChange={() => setF({ ...f, modo: "inteira" })} data-testid="excluir-modo-inteira" /><span><b>EXCLUIR A ESCALA INTEIRA</b>{m.iniciada ? " — escala já iniciada: somente o Administrador" : ""}</span></label>
            </div>
            <select className="h-9 w-full rounded-md border bg-background px-2" value={f.motivo} onChange={(e) => setF({ ...f, motivo: e.target.value })} data-testid="excluir-motivo" aria-label="Motivo"><option value="">Motivo (obrigatório)…</option>{m.motivos.map((x) => <option key={x} value={x}>{x}</option>)}</select>
            {f.motivo === "Outro" && <Input placeholder="Descreva o motivo" value={f.outro} onChange={(e) => setF({ ...f, outro: e.target.value })} data-testid="excluir-motivo-outro" />}
            <Input placeholder="Digite EXCLUIR para confirmar" value={f.palavra} onChange={(e) => setF({ ...f, palavra: e.target.value })} data-testid="excluir-palavra" />
          </div>)}
        <div className="flex justify-end gap-2"><Button variant="ghost" onClick={onClose} data-testid="excluir-cancelar">Cancelar</Button><Button className="bg-red-700 text-white hover:bg-red-800" disabled={!ok || busy} onClick={go} data-testid="excluir-confirmar"><Trash2 className="mr-1 h-4 w-4" />Excluir</Button></div>
      </DialogContent>
    </Dialog>
  );
}

export function Lixeira({ onClose, onRestaurada }) {
  const { can } = useAuth();
  const [items, setItems] = useState(null);
  const [dias, setDias] = useState("");
  const load = () => api.get("/escalas-lixeira").then((r) => setItems(r.data)).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { load(); api.get("/escala/config").then((r) => setDias(String(r.data.lixeira_dias ?? 30))); }, []);
  const restaurar = async (t) => { try { const { data } = await api.post(`/escalas-lixeira/${t.id}/restaurar`); toast.success(`Restaurada como rascunho: ${data.nome}`); load(); onRestaurada?.(data); } catch (e) { toast.error(errMsg(e)); } };
  const definitivo = async (t) => { if (!window.confirm(`Excluir DEFINITIVAMENTE "${t.nome}"? Não poderá ser restaurada.`)) return; try { await api.delete(`/escalas-lixeira/${t.id}`); toast.success("Excluída definitivamente"); load(); } catch (e) { toast.error(errMsg(e)); } };
  const salvarDias = async () => { try { await api.put("/escala/config", { lixeira_dias: Math.max(1, Number(dias) || 30) }); toast.success("Prazo da lixeira salvo"); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-3xl" data-testid="escala-lixeira">
        <DialogHeader><DialogTitle>Lixeira de escalas</DialogTitle></DialogHeader>
        {can("escala.excluir_total") && <div className="flex items-center gap-2 text-sm"><span>Excluir definitivamente após</span><Input className="w-20" type="number" min={1} value={dias} onChange={(e) => setDias(e.target.value)} data-testid="lixeira-dias" /><span>dias</span><Button size="sm" variant="outline" onClick={salvarDias} data-testid="lixeira-dias-salvar">Salvar</Button></div>}
        <div className="max-h-[60vh] space-y-2 overflow-auto">
          {items?.map((t) => (
            <div key={t.id} className="rounded-lg border p-2 text-xs" data-testid={`lixeira-item-${t.id}`}>
              <p className="text-sm font-semibold">{t.nome}</p>
              <p>{t.locais.join(", ")} · {br(t.inicio)} a {br(t.fim)} · {t.modo === "futuros" ? "dias futuros" : "escala inteira"} · {t.n_plantoes} plantão(ões)</p>
              <p className="text-muted-foreground">Situação antes: {t.situacao_antes === "publicada" ? "Publicada" : "Rascunho"} · excluída por {t.por} em {fmtDateTime(t.em)}{t.motivo ? ` · motivo: ${t.motivo}` : ""} · expira {fmtDateTime(t.expira_em)}</p>
              <div className="mt-1 flex gap-1">
                {can("escala.restaurar") && <Button size="sm" variant="outline" className="h-7 px-2 text-[11px]" onClick={() => restaurar(t)} data-testid={`lixeira-restaurar-${t.id}`}><RotateCcw className="mr-1 h-3 w-3" />Restaurar</Button>}
                {can("escala.excluir_total") && <Button size="sm" variant="ghost" className="h-7 px-2 text-[11px] text-red-700" onClick={() => definitivo(t)} data-testid={`lixeira-definitivo-${t.id}`}><Trash2 className="mr-1 h-3 w-3" />Excluir definitivamente</Button>}
              </div>
            </div>))}
          {items && !items.length && <p className="text-sm text-muted-foreground" data-testid="lixeira-vazia">Lixeira vazia.</p>}
        </div>
      </DialogContent>
    </Dialog>
  );
}
