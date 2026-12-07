// Folha de visita digital (Mapa da Visita): briefing, abertura, perguntas, apresentação, objeção, fechamento e pós-visita.
import { useState } from "react";
import { toast } from "sonner";
import { ClipboardList, MessageCircle, Check } from "lucide-react";
import { api, errMsg, fmtDateTime, montarDataHora, waNum } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Roteiro, ObjecaoBtn, waLink } from "@/components/CadenciaLead";

const BRIEF = [["objetivo", "Objetivo (morar ou investir)"], ["motivo", "Motivo da compra"], ["criterio", "Critério nº 1 de decisão"], ["faixa", "Faixa de valor ou parcela"],
  ["regiao", "Região"], ["quem_decide", "Quem decide junto"], ["objecao", "Objeção provável"], ["proximo_desejado", "Próximo passo desejado"]];
const DUV = { imovel: "Imóvel", condicao: "Condição", momento: "Momento" };

export function FolhaVisitaBtn({ ag, size = "sm" }) {
  const [open, setOpen] = useState(false);
  const [x, setX] = useState(null);
  const [f, setF] = useState({});
  const [m, setM] = useState(0);
  const [d, setD] = useState("");
  const [t, setT] = useState("");
  if (ag.tipo !== "visita") return null;
  const abrir = async () => {
    setOpen(true); setX(null);
    try {
      const r = (await api.get(`/agenda/${ag.id}/folha`)).data;
      setX(r); setF(r.folha || {}); setM(["visitou", "no_show"].includes(r.visita.status) ? 6 : 0);
      const q = r.folha?.proximo_quando; setD(q ? q.slice(0, 10) : ""); setT(q ? new Date(q).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit", timeZone: "America/Sao_Paulo" }) : "");
    } catch (e) { toast.error(errMsg(e)); setOpen(false); }
  };
  const set = (k, v) => setF((o) => ({ ...o, [k]: v }));
  const setB = (k, v) => setF((o) => ({ ...o, briefing: { ...(o.briefing || {}), [k]: v } }));
  const salvar = async (quiet) => {
    try { await api.put(`/agenda/${ag.id}/folha`, { folha: { ...f, proximo_quando: d ? montarDataHora(d, t || "09:00") : null } }); if (!quiet) toast.success("Folha salva"); return true; } catch (e) { toast.error(errMsg(e)); return false; }
  };
  const ir = async (i) => { await salvar(true); setM(i); };
  const posVisita = async () => {
    if (!(await salvar(true))) return;
    try { const r = (await api.post(`/agenda/${ag.id}/folha/pos-visita`)).data; window.open(waLink(waNum(r.telefone), r.texto), "_blank"); set("pos_enviada_em", new Date().toISOString()); toast.success("Pós-visita aberta no WhatsApp"); } catch (e) { toast.error(errMsg(e)); }
  };
  const mo = x?.momentos?.[m];
  return (
    <>
      <Button size={size} variant="outline" className="h-7 border-primary text-xs" onClick={abrir} data-testid={`ag-${ag.id}-folha`}><ClipboardList className="mr-1 h-3.5 w-3.5" />Folha de visita</Button>
      <Dialog open={open} onOpenChange={(v) => { if (!v) salvar(true); setOpen(v); }}>
        <DialogContent className="max-h-[94vh] max-w-2xl overflow-y-auto" data-testid="folha-visita-dialog">
          <DialogHeader><DialogTitle>Folha de visita{x ? ` · ${x.lead.nome}` : ""}</DialogTitle></DialogHeader>
          {!x ? <p className="text-sm text-muted-foreground">Carregando…</p> : (
            <>
              <p className="-mt-2 text-sm text-muted-foreground">{x.lead.produto} · {fmtDateTime(x.visita.inicio)}</p>
              <div className="grid grid-cols-7 gap-1">
                {x.momentos.map((mm, i) => (
                  <button key={i} type="button" onClick={() => ir(i)} className={`rounded-md px-1 py-1.5 text-[11px] font-semibold leading-tight ${i === m ? "bg-primary text-primary-foreground" : "bg-secondary text-muted-foreground"}`}>{i + 1}. {mm.titulo}</button>
                ))}
              </div>
              <div className="space-y-3">
                <p className="text-xs font-bold uppercase text-primary">{mo.quando} · {mo.titulo}</p>
                <p className="-mt-2 text-sm">{mo.objetivo}</p>
                {mo.script && <Roteiro texto={mo.script} />}
                {m === 0 && (
                  <div className="grid gap-2 sm:grid-cols-2">
                    {BRIEF.map(([k, l]) => <label key={k} className="text-xs font-semibold text-muted-foreground">{l}<Input className="mt-1" value={f.briefing?.[k] || ""} onChange={(e) => setB(k, e.target.value)} data-testid={`folha-b-${k}`} /></label>)}
                  </div>
                )}
                {m === 2 && (
                  <div className="flex flex-wrap gap-2">
                    {x.sinais.map((s) => { const on = (f.sinais || []).includes(s); return (
                      <button key={s} type="button" onClick={() => set("sinais", on ? f.sinais.filter((y) => y !== s) : [...(f.sinais || []), s])} className={`flex min-h-10 items-center gap-2 rounded-lg border px-3 text-sm ${on ? "border-primary bg-primary/10" : ""}`}>
                        <span className={`grid h-5 w-5 place-items-center rounded border ${on ? "border-primary bg-primary text-primary-foreground" : ""}`}>{on && <Check className="h-3.5 w-3.5" />}</span>{s}</button>); })}
                  </div>
                )}
                {m === 4 && (
                  <div className="space-y-2">
                    <label className="block text-xs font-semibold text-muted-foreground">O que mais fez sentido para ele?<Textarea className="mt-1" value={f.fez_sentido || ""} onChange={(e) => set("fez_sentido", e.target.value)} data-testid="folha-fez-sentido" /></label>
                    <label className="block text-xs font-semibold text-muted-foreground">E o que ainda deixa em dúvida?<Textarea className="mt-1" value={f.duvida || ""} onChange={(e) => set("duvida", e.target.value)} /></label>
                    <p className="text-xs font-semibold text-muted-foreground">A dúvida real é</p>
                    <div className="flex gap-2">{Object.entries(DUV).map(([k, l]) => <Button key={k} type="button" size="sm" variant={f.duvida_real === k ? "default" : "outline"} onClick={() => set("duvida_real", k)} data-testid={`folha-duvida-${k}`}>{l}</Button>)}</div>
                    <ObjecaoBtn lid={x.lead.id} tel={waNum(x.lead.telefone)} />
                  </div>
                )}
                {m === 5 && (
                  <div className="space-y-2">
                    <label className="block text-xs font-semibold text-muted-foreground">Próximo passo combinado<Input className="mt-1" value={f.proximo_passo || ""} onChange={(e) => set("proximo_passo", e.target.value)} placeholder="Ex.: vou te mandar a simulação hoje" data-testid="folha-proximo" /></label>
                    <div className="flex gap-2"><Input type="date" className="w-40" value={d} onChange={(e) => setD(e.target.value)} /><Input type="time" className="w-28" value={t} onChange={(e) => setT(e.target.value)} /></div>
                    <label className="block text-xs font-semibold text-muted-foreground">O que eu prometi mandar<Input className="mt-1" value={f.prometi || ""} onChange={(e) => set("prometi", e.target.value)} /></label>
                    {(!f.proximo_passo || !f.duvida_real) && <p className="rounded-lg bg-amber-50 p-2 text-xs text-amber-900">Não termine com "qualquer coisa me chama": registre a dúvida real e o próximo passo com data.</p>}
                  </div>
                )}
                {m === 6 && (
                  <div className="space-y-2">
                    {f.pos_enviada_em ? <p className="rounded-lg bg-primary/10 p-2 text-sm">Pós-visita enviada em {fmtDateTime(f.pos_enviada_em)}.</p> : <p className="text-sm text-muted-foreground">A mensagem sai montada com o que fez sentido, a dúvida real e o próximo passo que você anotou.</p>}
                    <Button className="h-12 w-full bg-[#1fa855] text-base hover:bg-[#168a45]" onClick={posVisita} data-testid="folha-pos-visita"><MessageCircle className="mr-2 h-5 w-5" />Enviar pós-visita no WhatsApp</Button>
                  </div>
                )}
                {mo.portao && <p className="text-xs text-muted-foreground"><b>Só avance quando:</b> {mo.portao}</p>}
              </div>
              <div className="flex justify-between gap-2">
                <Button variant="outline" disabled={m === 0} onClick={() => ir(m - 1)}>Anterior</Button>
                <Button variant="outline" onClick={() => salvar(false)} data-testid="folha-salvar">Salvar</Button>
                <Button disabled={m === 6} onClick={() => ir(m + 1)}>Próximo</Button>
              </div>
            </>
          )}
        </DialogContent>
      </Dialog>
    </>
  );
}
