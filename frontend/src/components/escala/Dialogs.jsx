import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import { descPl, SOL_TIPOS } from "@/lib/escala";
import { NativeSelect, Field, TextField } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { DateField } from "@/components/Inputs";
import { Textarea } from "@/components/ui/textarea";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { erroEscala } from "@/components/escala/ErroEscala";

export function TrocaDialog({ p, tipo, onClose, onDone }) {
  const [eleg, setEleg] = useState(null);
  const [colega, setColega] = useState("");
  const [contra, setContra] = useState("");
  useEffect(() => { if (p && tipo !== "oferta") api.get(`/plantoes/${p.id}/elegiveis`).then((r) => setEleg(r.data)); }, [p, tipo]);
  if (!p) return null;
  const c = (eleg || []).find((x) => x.id === colega);
  const enviar = async () => {
    try { await api.post(`/plantoes/${p.id}/troca`, { tipo, colega_id: colega || null, plantao_colega_id: contra || null }); toast.success("Pedido enviado"); onDone(); } catch (e) { erroEscala(e); }
  };
  return (
    <Dialog open onOpenChange={onClose}>
      <DialogContent data-testid="troca-dialog">
        <DialogHeader><DialogTitle>{{ troca: "Trocar plantão", cessao: "Ceder plantão", oferta: "Oferecer a todos" }[tipo]}</DialogTitle></DialogHeader>
        <p className="text-sm text-muted-foreground">{descPl(p)}</p>
        {tipo === "oferta" ? <p className="text-sm">Todos os colegas elegíveis para este local e período serão avisados; o primeiro que aceitar fica com o plantão.</p> : (
          <div className="space-y-3">
            {eleg && !eleg.length && <p className="text-sm text-amber-700">Nenhum colega elegível para este local/período.</p>}
            <NativeSelect label="Colega elegível" value={colega} onChange={(v) => { setColega(v); setContra(""); }} options={(eleg || []).map((x) => ({ value: x.id, label: x.name }))} testid="troca-colega" />
            {tipo === "troca" && c && <NativeSelect label="Plantão do colega que você recebe" value={contra} onChange={setContra} options={c.plantoes.map((x) => ({ value: x.id, label: x.descricao }))} testid="troca-contra" placeholder={c.plantoes.length ? "Selecione…" : "O colega não tem plantões futuros"} />}
          </div>
        )}
        <DialogFooter><Button onClick={enviar} disabled={tipo !== "oferta" && (!colega || (tipo === "troca" && !contra))} data-testid="troca-enviar">Enviar</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export function AusenciaDialog({ p, onClose, onDone }) {
  const [motivo, setMotivo] = useState("");
  const enviar = async () => {
    try { const r = await api.post(`/plantoes/${p.id}/ausencia`, { motivo }); toast.success(r.data.antecipado ? "Ausência registrada" : "Ausência registrada (aviso em cima da hora)"); onDone(); } catch (e) { erroEscala(e); }
  };
  return (
    <Dialog open onOpenChange={onClose}>
      <DialogContent data-testid="ausencia-dialog">
        <DialogHeader><DialogTitle>Não poderei comparecer</DialogTitle></DialogHeader>
        <p className="text-sm text-muted-foreground">{descPl(p)}</p>
        <Field label="Motivo"><Textarea value={motivo} onChange={(e) => setMotivo(e.target.value)} data-testid="ausencia-motivo" /></Field>
        <p className="text-xs text-muted-foreground">O plantão fica vago e o seu supervisor/gerente é avisado.</p>
        <DialogFooter><Button variant="destructive" onClick={enviar} disabled={!motivo.trim()} data-testid="ausencia-enviar">Confirmar ausência</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

export function SolicitarDialog({ p, onClose, onDone }) {
  const [f, setF] = useState({ tipo: p ? "mudar_dia" : "folga", data: p?.data || "", local_id: "", periodo_id: "", preferencia: "", motivo: "" });
  const [locais, setLocais] = useState([]);
  useEffect(() => { api.get("/plantao-locais").then((r) => setLocais(r.data.filter((x) => x.ativo))); }, []);
  const s = (k) => (v) => setF((x) => ({ ...x, [k]: v }));
  const lc = locais.find((x) => x.id === f.local_id);
  const tipos = Object.entries(SOL_TIPOS).filter(([k]) => p || !["mudar_dia", "mudar_local"].includes(k));
  const enviar = async () => {
    try { await api.post("/escala/solicitacoes", { ...f, plantao_id: p?.id || null, local_id: f.local_id || null, periodo_id: f.periodo_id || null, data: f.data || null }); toast.success("Solicitação enviada"); onDone(); } catch (e) { erroEscala(e); }
  };
  return (
    <Dialog open onOpenChange={onClose}>
      <DialogContent data-testid="solicitar-dialog">
        <DialogHeader><DialogTitle>Solicitar alteração na escala</DialogTitle></DialogHeader>
        {p && <p className="text-sm text-muted-foreground">{descPl(p)}</p>}
        <div className="grid gap-3 sm:grid-cols-2">
          <NativeSelect label="Tipo" value={f.tipo} onChange={s("tipo")} options={tipos.map(([value, label]) => ({ value, label }))} testid="sol-tipo" className="sm:col-span-2" />
          <DateField label="Data desejada / da folga" value={f.data} onChange={s("data")} testid="sol-data" />
          <NativeSelect label="Local (opcional)" value={f.local_id} onChange={(v) => setF((x) => ({ ...x, local_id: v, periodo_id: "" }))} options={locais.map((x) => ({ value: x.id, label: x.nome }))} testid="sol-local" />
          {lc && <NativeSelect label="Período" value={f.periodo_id} onChange={s("periodo_id")} options={lc.periodos.map((x) => ({ value: x.id, label: `${x.nome} ${x.inicio}–${x.fim}` }))} testid="sol-periodo" />}
          <TextField label="Preferência" value={f.preferencia} onChange={s("preferencia")} testid="sol-preferencia" className="sm:col-span-2" placeholder="Ex.: prefiro quinta à tarde" />
          <Field label="Motivo / observação" className="sm:col-span-2"><Textarea value={f.motivo} onChange={(e) => s("motivo")(e.target.value)} data-testid="sol-motivo" /></Field>
        </div>
        <DialogFooter><Button onClick={enviar} disabled={!f.motivo.trim()} data-testid="sol-enviar">Enviar solicitação</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
