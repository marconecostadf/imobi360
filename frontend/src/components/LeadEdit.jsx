import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Lock, Pencil } from "lucide-react";
import { api, errMsg, maskPhone } from "@/lib/api";
import { LEAD_STATUS } from "@/lib/leads";
import { NativeSelect, TextField, Field } from "@/components/Kit";
import { PhoneField } from "@/components/PhoneField";
import { useOrigens } from "@/components/OrigensCfg";
import { useAuth } from "@/context/Auth";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";

function PedidoTel({ lid, onClose }) {
  const [t, setT] = useState("");
  const [m, setM] = useState("");
  const enviar = async () => { try { await api.post(`/leads/${lid}/solicitar-telefone`, { telefone: t, motivo: m }); toast.success("Pedido enviado ao gerente"); onClose(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <div className="space-y-2 rounded-lg border p-3" data-testid="lead-pedido-tel">
      <PhoneField label="Novo telefone" value={t} onChange={setT} testid="lead-pedido-tel-numero" />
      <Field label="Motivo"><Textarea value={m} onChange={(e) => setM(e.target.value)} data-testid="lead-pedido-tel-motivo" /></Field>
      <Button size="sm" onClick={enviar} data-testid="lead-pedido-tel-enviar">Enviar pedido ao gerente</Button>
    </div>
  );
}

export function EditarLeadBtn({ lid, onDone }) {
  const [d, setD] = useState(null);
  const [f, setF] = useState({});
  const [prods, setProds] = useState([]);
  const [pedir, setPedir] = useState(false);
  const { user } = useAuth();
  const podeOrigem = ["GERENTE", "DIRETOR", "ADMIN"].includes(user?.role);
  const origens = useOrigens(d?.lead?.origem);
  const abrir = () => api.get(`/leads/${lid}/edicao`).then((r) => { setD(r.data); const l = r.data.lead; setF({ ...l, telefone: maskPhone(l.telefone), produto_id: l.produto?.id || "" }); setPedir(false); })
    .catch((e) => toast.error(errMsg(e)));
  useEffect(() => { if (d && !d.so_nome && !prods.length) api.get("/produtos").then((r) => setProds(r.data)).catch(() => {}); }, [d]); // eslint-disable-line
  const s = (k) => (v) => setF({ ...f, [k]: v });
  const salvar = async (confirmar = false) => {
    const body = d.so_nome ? { nome: f.nome } : { nome: f.nome, email: f.email || "", produto_id: f.produto_id, tipo_imovel: f.tipo_imovel || "", ...(podeOrigem ? { origem: f.origem || "", motivo_origem: f.motivo_origem || "" } : {}), confirmar_duplicado: confirmar,
      ...(d.telefone_bloqueado ? {} : { telefone: f.telefone }), ...(d.pode_status ? { status: f.status } : {}) };
    try {
      const { data } = await api.put(`/leads/${lid}/editar`, body);
      toast.success(data.alterados.length ? "Lead atualizado" : "Nada foi alterado"); setD(null); onDone?.();
    } catch (e) {
      if (e.response?.status === 409 && !confirmar && d.pode_status && window.confirm(`${errMsg(e)}`)) return salvar(true);
      toast.error(errMsg(e));
    }
  };
  return (
    <>
      <Button size="sm" variant="outline" onClick={abrir} data-testid="lead-editar-btn"><Pencil className="mr-1 h-4 w-4" />Editar</Button>
      <Dialog open={!!d} onOpenChange={(o) => !o && setD(null)}>
        {d && <DialogContent className="max-h-[90vh] max-w-lg overflow-y-auto" data-testid="lead-editar-dialog">
          <DialogHeader><DialogTitle>{d.so_nome ? "Editar nome do lead" : "Editar lead"}</DialogTitle></DialogHeader>
          <div className="space-y-3">
            <TextField label="Nome" value={f.nome || ""} onChange={(v) => s("nome")(v.toUpperCase())} testid="lead-editar-nome" />
            {d.so_nome ? <p className="text-xs text-muted-foreground" data-testid="lead-editar-so-nome">Você pode corrigir o nome somente hoje, no dia em que recebeu o lead.</p> : <>
              {d.telefone_bloqueado ? (
                <div className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900" data-testid="lead-editar-tel-bloqueado">
                  <p className="font-semibold"><Lock className="mr-1 inline h-4 w-4" />{maskPhone(d.lead.telefone)}</p>
                  <p className="text-xs">{d.motivo_trava}</p>
                  {d.pedido_telefone?.status === "pendente" ? <p className="mt-1 text-xs font-semibold" data-testid="lead-pedido-tel-pendente">Pedido pendente com o gerente.</p>
                    : !pedir && <Button size="sm" variant="outline" className="mt-2" onClick={() => setPedir(true)} data-testid="lead-solicitar-tel-btn">Solicitar alteração do telefone</Button>}
                </div>
              ) : <PhoneField label="Telefone / WhatsApp" value={f.telefone || ""} onChange={s("telefone")} testid="lead-editar-telefone" />}
              {pedir && <PedidoTel lid={lid} onClose={() => { setPedir(false); abrir(); }} />}
              <TextField label="E-mail" value={f.email || ""} onChange={s("email")} testid="lead-editar-email" />
              <NativeSelect label="Produto de interesse" value={f.produto_id || ""} onChange={s("produto_id")} options={prods.map((p) => ({ value: p.id, label: p.nome }))} testid="lead-editar-produto" />
              <TextField label="Tipo de imóvel" value={f.tipo_imovel || ""} onChange={(v) => s("tipo_imovel")(v.toUpperCase())} testid="lead-editar-tipo" />
              {podeOrigem ? <>
                <NativeSelect label="Origem" value={f.origem || ""} onChange={s("origem")} options={origens} testid="lead-editar-origem" />
                {f.origem !== d.lead.origem && <TextField label="Motivo da alteração da origem (opcional)" value={f.motivo_origem || ""} onChange={s("motivo_origem")} testid="lead-editar-origem-motivo" />}
              </> : <Field label="Origem"><p className="flex h-9 items-center gap-1 text-sm" data-testid="lead-editar-origem-bloqueada"><Lock className="h-4 w-4" />{d.lead.origem || "—"} <span className="text-[11px] text-muted-foreground">(só Gerente, Diretor e Administrador alteram)</span></p></Field>}
              {d.pode_status && <NativeSelect label="Status" value={f.status || ""} onChange={s("status")} options={Object.entries(LEAD_STATUS).map(([value, x]) => ({ value, label: x.label || x }))} testid="lead-editar-status" />}
            </>}
          </div>
          <DialogFooter><Button onClick={() => salvar()} data-testid="lead-editar-salvar">Salvar alterações</Button></DialogFooter>
        </DialogContent>}
      </Dialog>
    </>
  );
}

export function PedidoTelGerente({ ld, onDone }) {
  const p = ld.pedido_telefone;
  if (p?.status !== "pendente") return null;
  const go = async (aprovar) => {
    const motivo = aprovar ? "" : window.prompt("Motivo da recusa") || "";
    try { await api.post(`/leads/${ld.id}/pedido-telefone/decidir`, { aprovar, motivo }); toast.success(aprovar ? "Telefone alterado" : "Pedido recusado"); onDone?.(); }
    catch (e) { if (e.response?.status === 409 && window.confirm(`${errMsg(e)} Aprovar mesmo assim?`)) { await api.post(`/leads/${ld.id}/pedido-telefone/decidir`, { aprovar: true, motivo: "Aprovado ciente da duplicidade" }); onDone?.(); } else toast.error(errMsg(e)); }
  };
  return (
    <div className="mt-2 rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm" data-testid="lead-pedido-tel-gerente">
      <p><b>{p.por_nome}</b> pediu para trocar o telefone para <b>{maskPhone(p.telefone)}</b>. Motivo: {p.motivo}</p>
      <div className="mt-2 flex gap-2"><Button size="sm" onClick={() => go(true)} data-testid="lead-pedido-tel-aprovar">Aprovar</Button><Button size="sm" variant="outline" onClick={() => go(false)} data-testid="lead-pedido-tel-recusar">Recusar</Button></div>
    </div>
  );
}
