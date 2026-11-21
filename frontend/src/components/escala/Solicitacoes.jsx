import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api, fmtDateTime } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { br, SOL_STATUS, SOL_TIPOS } from "@/lib/escala";
import { Card, NativeSelect, TextField, Field } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { DateField } from "@/components/Inputs";
import { Textarea } from "@/components/ui/textarea";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { SolicitarDialog } from "@/components/escala/Dialogs";
import { erroEscala } from "@/components/escala/ErroEscala";

const COR = { pendente: "bg-amber-100 text-amber-900", atendida: "bg-emerald-100 text-emerald-800", parcial: "bg-sky-100 text-sky-800", nao_atendida: "bg-red-100 text-red-800", cancelada: "bg-secondary" };

function Decidir({ s, onClose, onDone }) {
  const [dec, setDec] = useState("atendida");
  const [just, setJust] = useState("");
  const [acao, setAcao] = useState(s.plantao_id ? (s.tipo === "folga" ? "remover" : "mover") : (s.tipo === "extra" ? "incluir" : ""));
  const [alt, setAlt] = useState({ data: s.data || "", local_id: s.local_id || "", periodo_id: s.periodo_id || "", corretor_id: "", escala_id: "" });
  const [locais, setLocais] = useState([]);
  const [escalas, setEscalas] = useState([]);
  const [cors, setCors] = useState([]);
  const [afet, setAfet] = useState(null);
  useEffect(() => { api.get("/plantao-locais").then((r) => setLocais(r.data.filter((x) => x.ativo))); api.get("/escalas").then((r) => setEscalas(r.data)); api.get("/escala/corretores").then((r) => setCors(r.data)); }, []);
  const escAtual = escalas.find((e) => e.id === (alt.escala_id || s.escala_id));
  const locaisEsc = escAtual ? locais.filter((l) => escAtual.local_ids.includes(l.id)) : locais;
  const alteracao = acao ? { acao, plantao_id: s.plantao_id, ...alt, corretor_id: acao === "incluir" ? (alt.corretor_id || s.corretor_id) : alt.corretor_id || null, escala_id: alt.escala_id || null } : null;
  useEffect(() => { setAfet(null); if (alteracao && dec !== "nao_atendida") api.post(`/escala/solicitacoes/${s.id}/previa`, alteracao).then((r) => setAfet(r.data.afetados)).catch(() => {}); }, [acao, alt, dec]); // eslint-disable-line
  const lc = locais.find((x) => x.id === alt.local_id);
  const enviar = async () => {
    try { await api.post(`/escala/solicitacoes/${s.id}/decidir`, { decisao: dec, justificativa: just, alteracoes: dec !== "nao_atendida" && alteracao ? [alteracao] : [] }); toast.success("Decisão registrada e corretor notificado"); onDone(); } catch (e) { erroEscala(e); }
  };
  return (
    <Dialog open onOpenChange={onClose}><DialogContent className="max-w-xl" data-testid="decidir-dialog">
      <DialogHeader><DialogTitle>{s.corretor_nome}: {SOL_TIPOS[s.tipo]}</DialogTitle></DialogHeader>
      <p className="text-sm">{s.plantao_desc}</p><p className="text-sm text-muted-foreground">{s.preferencia} {s.motivo}</p>
      <NativeSelect label="Decisão" value={dec} onChange={setDec} options={[{ value: "atendida", label: "Atendida" }, { value: "parcial", label: "Atendida parcialmente" }, { value: "nao_atendida", label: "Não atendida" }]} placeholder="" testid="decidir-decisao" />
      {dec !== "nao_atendida" && (
        <div className="grid gap-2 rounded-lg border p-3 sm:grid-cols-2">
          <NativeSelect label="Aplicar na escala" value={acao} onChange={setAcao} options={[...(s.plantao_id ? [{ value: "mover", label: "Mover o plantão para…" }, { value: "remover", label: "Retirar o corretor (folga)" }, { value: "atribuir", label: "Substituir por outro corretor" }] : []), { value: "incluir", label: "Incluir plantão" }]} placeholder="(sem alteração automática)" testid="decidir-acao" className="sm:col-span-2" />
          {acao === "incluir" && <NativeSelect label="Escala" value={alt.escala_id} onChange={(v) => setAlt({ ...alt, escala_id: v })} options={escalas.map((e) => ({ value: e.id, label: e.nome }))} testid="decidir-escala" />}
          {["mover", "incluir"].includes(acao) && <>
            <DateField label="Data" value={alt.data} onChange={(v) => setAlt({ ...alt, data: v })} testid="decidir-data" />
            <NativeSelect label="Local" value={alt.local_id} onChange={(v) => setAlt({ ...alt, local_id: v, periodo_id: "" })} options={locaisEsc.map((x) => ({ value: x.id, label: x.nome }))} testid="decidir-local" />
            {lc && <NativeSelect label="Período" value={alt.periodo_id} onChange={(v) => setAlt({ ...alt, periodo_id: v })} options={lc.periodos.map((x) => ({ value: x.id, label: x.nome }))} testid="decidir-periodo" />}</>}
          {acao === "atribuir" && <NativeSelect label="Novo corretor" value={alt.corretor_id} onChange={(v) => setAlt({ ...alt, corretor_id: v })} options={cors.map((c) => ({ value: c.id, label: c.name }))} testid="decidir-corretor" />}
          {afet && <div className="text-xs sm:col-span-2" data-testid="decidir-afetados"><b>Afetados:</b> {afet.length ? afet.map((a) => `${a.nome} (${a.efeito})`).join("; ") : "ninguém além do solicitante"}</div>}
        </div>
      )}
      <Field label={dec === "atendida" ? "Justificativa (opcional)" : "Justificativa (obrigatória)"}><Textarea value={just} onChange={(e) => setJust(e.target.value)} data-testid="decidir-justificativa" /></Field>
      <DialogFooter><Button onClick={enviar} disabled={dec !== "atendida" && !just.trim()} data-testid="decidir-enviar">Registrar decisão</Button></DialogFooter>
    </DialogContent></Dialog>
  );
}

export default function Solicitacoes() {
  const { can, user } = useAuth();
  const ger = can("escala.gerenciar");
  const [f, setF] = useState({ status: "", corretor_id: "", local_id: "", inicio: "", fim: "" });
  const [items, setItems] = useState([]);
  const [cors, setCors] = useState([]);
  const [locais, setLocais] = useState([]);
  const [dec, setDec] = useState(null);
  const [nova, setNova] = useState(false);
  const load = () => api.get("/escala/solicitacoes", { params: Object.fromEntries(Object.entries(f).filter(([, v]) => v)) }).then((r) => setItems(r.data));
  useEffect(() => { load(); }, [f]); // eslint-disable-line
  useEffect(() => { api.get("/escala/corretores").then((r) => setCors(r.data)); api.get("/plantao-locais").then((r) => setLocais(r.data)); }, []);
  const cancelar = async (s) => { try { await api.post(`/escala/solicitacoes/${s.id}/cancelar`); load(); } catch (e) { erroEscala(e); } };
  return (
    <div className="space-y-4" data-testid="escala-solicitacoes">
      <Card className="flex flex-wrap items-end gap-3 p-4">
        <NativeSelect label="Status" value={f.status} onChange={(v) => setF({ ...f, status: v })} options={Object.entries(SOL_STATUS).map(([value, label]) => ({ value, label }))} placeholder="Todos" testid="sol-f-status" className="w-44" />
        {(ger || can("escala.equipe")) && <NativeSelect label="Corretor" value={f.corretor_id} onChange={(v) => setF({ ...f, corretor_id: v })} options={cors.map((c) => ({ value: c.id, label: c.name }))} placeholder="Todos" testid="sol-f-corretor" className="w-48" />}
        <NativeSelect label="Local" value={f.local_id} onChange={(v) => setF({ ...f, local_id: v })} options={locais.map((l) => ({ value: l.id, label: l.nome }))} placeholder="Todos" testid="sol-f-local" className="w-48" />
        <DateField label="De" value={f.inicio} onChange={(v) => setF({ ...f, inicio: v })} testid="sol-f-inicio" className="w-40" />
        <DateField label="Até" value={f.fim} onChange={(v) => setF({ ...f, fim: v })} testid="sol-f-fim" className="w-40" />
        <Button className="ml-auto" onClick={() => setNova(true)} data-testid="sol-nova">Nova solicitação</Button>
      </Card>
      {items.map((s) => (
        <Card key={s.id} className={`p-4 ${s.status === "pendente" ? "border-amber-300" : ""}`} data-testid={`sol-${s.id}`}>
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div><p className="text-sm font-semibold">{s.corretor_nome} · {SOL_TIPOS[s.tipo]} <span className={`ml-2 rounded-full px-2 py-0.5 text-[11px] ${COR[s.status]}`} data-testid={`sol-status-${s.id}`}>{SOL_STATUS[s.status]}</span></p>
              {s.plantao_desc && <p className="text-xs">{s.plantao_desc}</p>}
              <p className="text-xs text-muted-foreground">{[s.data && `Data: ${br(s.data)}`, s.local_nome, s.preferencia].filter(Boolean).join(" · ")}</p>
              <p className="text-sm">{s.motivo}</p>
              {s.justificativa && <p className="text-xs italic">Resposta de {s.decidido_por}: {s.justificativa}</p>}
              <p className="text-[11px] text-muted-foreground">{fmtDateTime(s.created_at)}</p></div>
            <div className="flex gap-2">
              {ger && s.status === "pendente" && <Button size="sm" onClick={() => setDec(s)} data-testid={`sol-decidir-${s.id}`}>Decidir</Button>}
              {s.corretor_id === user.id && s.status === "pendente" && <Button size="sm" variant="outline" onClick={() => cancelar(s)} data-testid={`sol-cancelar-${s.id}`}>Cancelar</Button>}
            </div>
          </div>
        </Card>
      ))}
      {!items.length && <p className="text-sm text-muted-foreground" data-testid="sol-vazio">Nenhuma solicitação.</p>}
      {dec && <Decidir s={dec} onClose={() => setDec(null)} onDone={() => { setDec(null); load(); }} />}
      {nova && <SolicitarDialog p={null} onClose={() => setNova(false)} onDone={() => { setNova(false); load(); }} />}
    </div>
  );
}
