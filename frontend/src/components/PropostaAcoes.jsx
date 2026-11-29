import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { Pencil, Trash2, MoreVertical } from "lucide-react";
import { api, errMsg, brl, fmtDateTime } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { Card, TextField } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import CalcResult from "@/components/CalcResult";

const SUP = ["GERENTE", "GERENTE_ADM", "DIRETOR", "ADMIN"];
export const DICA_EXCLUIR = "Não é possível excluir – use Cancelar proposta (Gerente) ou Editar";
const MOTIVOS_ALT = ["mudança de lote", "condição de pagamento", "valor de entrada", "datas", "correção de dados", "outro"];
export const podeAgir = (p, user) => p.corretor_id === user.id || SUP.includes(user.role);
export const editavel = (p, user) => podeAgir(p, user) && p.status !== "cancelada" && (p.status !== "aprovada" || user.role === "ADMIN");
export const excluivel = (p, user) => podeAgir(p, user) && !["aprovada", "cancelada"].includes(p.status) && !p.tem_pago;

const erroBoletos = (e) => e?.response?.status === 409 && e.response.data?.detail?.code === "boletos" ? e.response.data.detail.boletos : null;

function ListaBoletos({ boletos }) {
  return <ul className="my-2 space-y-1 rounded-md border border-amber-300 bg-amber-50 p-2 text-xs" data-testid="prop-boletos-abertos">{boletos.map((b) => <li key={b.id}>Parcela {b.n}{b.qtd ? `/${b.qtd}` : ""} · {brl(b.valor)} · venc. {b.vencimento?.split("-").reverse().join("/")} · {b.status === "vencido" ? "vencido" : "boleto gerado"}</li>)}</ul>;
}

export function MotivoDialog({ open, onClose, titulo, texto, rotulo, onConfirm, testid }) {
  const [motivo, setMotivo] = useState("");
  const [boletos, setBoletos] = useState(null);
  const [ok, setOk] = useState(false);
  useEffect(() => { if (open) { setMotivo(""); setBoletos(null); setOk(false); } }, [open]);
  const go = async () => {
    if (!motivo.trim()) return toast.error("Informe o motivo");
    try { await onConfirm(motivo, ok); onClose(true); } catch (e) { const b = erroBoletos(e); if (b) setBoletos(b); else toast.error(errMsg(e)); }
  };
  return (
    <Dialog open={open} onOpenChange={() => onClose(false)}>
      <DialogContent data-testid={testid}>
        <DialogHeader><DialogTitle>{titulo}</DialogTitle></DialogHeader>
        {texto && <p className="text-sm text-muted-foreground">{texto}</p>}
        <TextField label="Motivo (obrigatório)" value={motivo} onChange={setMotivo} testid={`${testid}-motivo`} />
        {boletos && <><p className="text-sm font-semibold text-amber-900">Há boletos não pagos desta proposta:</p><ListaBoletos boletos={boletos} />
          <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={ok} onChange={(e) => setOk(e.target.checked)} data-testid={`${testid}-confirmar-boletos`} />Confirmo o cancelamento desses boletos no Asaas</label></>}
        <DialogFooter><Button variant="ghost" onClick={() => onClose(false)}>Voltar</Button>
          <Button className="bg-red-600 hover:bg-red-700" disabled={!motivo.trim() || (boletos && !ok)} onClick={go} data-testid={`${testid}-confirmar`}>{rotulo}</Button></DialogFooter>
      </DialogContent>
    </Dialog>);
}

export function AcoesLinha({ p, onDone }) {
  const { user } = useAuth();
  const nav = useNavigate();
  const [excl, setExcl] = useState(false);
  if (!podeAgir(p, user)) return null;
  const ed = editavel(p, user);
  const ex = excluivel(p, user);
  const editar = () => nav(`/propostas/${p.id}?editar=1`);
  return (
    <div className="flex items-center gap-1" onClick={(e) => e.stopPropagation()}>
      <div className="hidden gap-1 md:flex">
        <Button size="sm" variant="ghost" className="h-7 px-2" disabled={!ed} title={ed ? "Editar (alterar proposta)" : "Proposta com contrato assinado – alteração somente pelo Administrador, com motivo"} onClick={editar} data-testid={`prop-row-editar-${p.numero}`}><Pencil className="mr-1 h-3.5 w-3.5" />Editar</Button>
        <span title={ex ? "Excluir" : DICA_EXCLUIR}><Button size="sm" variant="ghost" className="h-7 px-2 text-red-600" disabled={!ex} onClick={() => setExcl(true)} data-testid={`prop-row-excluir-${p.numero}`}><Trash2 className="mr-1 h-3.5 w-3.5" />Excluir</Button></span>
      </div>
      <div className="md:hidden">
        <DropdownMenu><DropdownMenuTrigger asChild><Button size="sm" variant="ghost" className="h-7 w-7 p-0" data-testid={`prop-row-menu-${p.numero}`}><MoreVertical className="h-4 w-4" /></Button></DropdownMenuTrigger>
          <DropdownMenuContent align="end"><DropdownMenuItem disabled={!ed} onClick={editar} data-testid={`prop-menu-editar-${p.numero}`}>Editar</DropdownMenuItem>
            <DropdownMenuItem disabled={!ex} onClick={() => setExcl(true)} data-testid={`prop-menu-excluir-${p.numero}`}>{ex ? "Excluir" : `Excluir – ${DICA_EXCLUIR}`}</DropdownMenuItem></DropdownMenuContent></DropdownMenu>
      </div>
      <MotivoDialog open={excl} onClose={(ok) => { setExcl(false); if (ok) onDone?.(); }} titulo={`Excluir a proposta nº ${p.numero}?`} texto="A proposta some das listas, fica registrada no histórico e o lote reservado volta a ficar disponível." rotulo="Excluir proposta" testid="prop-excluir-dialog"
        onConfirm={async (motivo, confirmar_boletos) => { await api.post(`/propostas/${p.id}/excluir`, { motivo, confirmar_boletos }); toast.success("Proposta excluída — lote disponível"); }} />
    </div>);
}

export function AlterarProposta({ p, onClose, onDone }) {
  const { user } = useAuth();
  const [ok, setOk] = useState(false);
  const [cob, setCob] = useState(null);
  const [f, setF] = useState({ entrada_tipo: p.params?.entrada_tipo || "pct", entrada_valor: p.params?.entrada_valor ?? "", desconto_valor: p.params?.desconto_valor ?? "", dia_vencimento: p.params?.dia_vencimento ?? "" });
  const [plano, setPlano] = useState(p.plano_id);
  const [obs, setObs] = useState(p.observacoes || "");
  const [motTipo, setMotTipo] = useState("");
  const [mot, setMot] = useState("");
  const [prev, setPrev] = useState(null);
  const [cancelar, setCancelar] = useState([]);
  useEffect(() => {
    api.post(`/propostas/${p.id}/edicao/iniciar`).then((r) => { setOk(true); setCob(r.data.cobrancas); }).catch((e) => { toast.error(errMsg(e)); onClose(); });
    return () => { api.post(`/propostas/${p.id}/edicao/liberar`).catch(() => {}); };
  }, []); // eslint-disable-line
  const motivo = [motTipo, mot.trim()].filter(Boolean).join(": ");
  const body = (previa) => ({ motivo: motivo || (previa ? "prévia" : ""), motivo_tipo: motTipo, params: f, plano_id: plano, observacoes: obs, cancelar_boletos: cancelar, previa });
  useEffect(() => { if (!ok) return; const t = setTimeout(() => api.post(`/propostas/${p.id}/alterar`, body(true)).then((r) => setPrev(r.data)).catch((e) => setPrev({ erro: errMsg(e) })), 400); return () => clearTimeout(t); }, [ok, f, plano, obs]); // eslint-disable-line
  const salvar = async () => {
    if (!motTipo || (motTipo === "outro" && !mot.trim())) return toast.error("Informe o motivo da alteração");
    try { const r = await api.post(`/propostas/${p.id}/alterar`, body(false)); toast.success(`Versão v${r.data.versao} salva${r.data.status === "aguardando_aprovacao" && p.status !== "aguardando_aprovacao" ? " — voltou para aprovação" : ""}`); onDone(); }
    catch (e) { toast.error(errMsg(e)); }
  };
  const s = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const cls = "h-9 w-full rounded-md border bg-card px-2 text-sm";
  if (!ok) return null;
  return (
    <Dialog open onOpenChange={onClose}>
      <DialogContent className="max-h-[92vh] max-w-4xl overflow-y-auto" data-testid="prop-alterar">
        <DialogHeader><DialogTitle>Alterar proposta nº {p.numero} (v{p.versao || 1} → v{(p.versao || 1) + 1})</DialogTitle></DialogHeader>
        {["emitida", "assinada", "aprovada"].includes(p.status) && <p className="rounded-md bg-amber-50 p-2 text-sm text-amber-900" data-testid="prop-alterar-aviso-volta">Ao salvar, a proposta perde a aprovação atual e volta para "Aguardando aprovação".</p>}
        {p.status === "aprovada" && user.role === "ADMIN" && <p className="text-xs font-semibold text-red-700">Proposta aprovada pela loteadora: alteração pelo Administrador, com motivo.</p>}
        <div className="grid gap-3 sm:grid-cols-4">
          <label className="text-xs font-semibold">Entrada<select className={cls} value={f.entrada_tipo} onChange={s("entrada_tipo")} data-testid="alt-entrada-tipo"><option value="pct">%</option><option value="valor">R$</option></select></label>
          <label className="text-xs font-semibold">Valor da entrada<input className={cls} value={f.entrada_valor} onChange={s("entrada_valor")} placeholder="padrão da tabela" data-testid="alt-entrada-valor" /></label>
          <label className="text-xs font-semibold">Desconto (R$)<input className={cls} value={f.desconto_valor} onChange={s("desconto_valor")} data-testid="alt-desconto" /></label>
          <label className="text-xs font-semibold">Dia de vencimento<input className={cls} value={f.dia_vencimento} onChange={s("dia_vencimento")} data-testid="alt-dia-vencimento" /></label>
          {(p.resultado?.planos || []).length > 0 && <label className="text-xs font-semibold sm:col-span-2">Plano<select className={cls} value={plano || ""} onChange={(e) => setPlano(e.target.value)} data-testid="alt-plano">{p.resultado.planos.map((pl) => <option key={pl.id} value={pl.id}>{pl.nome || pl.id}</option>)}</select></label>}
          <label className="text-xs font-semibold sm:col-span-2">Observações<input className={cls} value={obs} onChange={(e) => setObs(e.target.value)} data-testid="alt-obs" /></label>
        </div>
        <div className="flex flex-wrap items-end gap-2">
          <label className="text-xs font-semibold">Motivo da alteração *<select className={cls} value={motTipo} onChange={(e) => setMotTipo(e.target.value)} data-testid="alt-motivo-tipo"><option value="">Selecione…</option>{MOTIVOS_ALT.map((m) => <option key={m} value={m}>{m}</option>)}</select></label>
          <div className="min-w-[240px] flex-1"><TextField label={motTipo === "outro" ? "Descreva o motivo *" : "Detalhe (opcional)"} value={mot} onChange={setMot} testid="alt-motivo-texto" /></div>
        </div>
        {cob?.pagas?.length > 0 && <p className="rounded-md bg-emerald-50 p-2 text-xs text-emerald-900" data-testid="alt-pagas">Cobranças JÁ PAGAS não podem ser alteradas: {brl(cob.valor_pago)} pago será mantido e abatido na nova versão.</p>}
        {cob?.abertos?.length > 0 && <div data-testid="alt-abertos"><p className="text-xs font-semibold text-amber-900">Boletos NÃO PAGOS afetados pela alteração. Marque só os que quer cancelar e gerar novamente após a nova aprovação:</p>
          {cob.abertos.map((b) => <label key={b.id} className="flex items-center gap-2 text-xs"><input type="checkbox" checked={cancelar.includes(b.id)} onChange={(e) => setCancelar(e.target.checked ? [...cancelar, b.id] : cancelar.filter((x) => x !== b.id))} data-testid={`alt-cancelar-boleto-${b.id}`} />Parcela {b.n} · {brl(b.valor)} · venc. {b.vencimento?.split("-").reverse().join("/")}</label>)}</div>}
        {prev?.erro && <p className="text-sm text-red-600" data-testid="alt-erro">{prev.erro}</p>}
        {prev?.diff && <Card className="p-3" data-testid="alt-diff"><p className="mb-1 text-sm font-semibold">Antes × depois</p>{!prev.diff.length && <p className="text-xs text-muted-foreground">Nenhum campo alterado ainda.</p>}
          <table className="w-full text-xs"><tbody>{prev.diff.map((d) => <tr key={d.campo} className="border-t"><td className="py-1 font-semibold">{d.campo}</td><td className="text-muted-foreground line-through">{d.antes}</td><td className="font-bold text-emerald-700">{d.depois}</td></tr>)}</tbody></table></Card>}
        {prev?.resultado && <CalcResult r={prev.resultado} plano={prev.plano_id} cliente />}
        <DialogFooter><Button variant="ghost" onClick={onClose} data-testid="alt-cancelar">Cancelar</Button><Button onClick={salvar} disabled={!prev?.diff?.length} data-testid="alt-salvar">Salvar alteração</Button></DialogFooter>
      </DialogContent>
    </Dialog>);
}

export function Versoes({ p }) {
  if (!p.alteracoes?.length && !p.versoes?.length) return null;
  return (
    <Card className="mt-6" data-testid="prop-versoes">
      <h3 className="mb-2 font-display font-semibold">Versões (atual: v{p.versao || 1})</h3>
      {(p.alteracoes || []).slice().reverse().map((a) => <div key={a.versao} className="mb-3 border-t pt-2 text-xs" data-testid={`prop-versao-${a.versao}`}>
        <p className="font-semibold">v{a.versao} · {fmtDateTime(a.data)} · {a.usuario} · motivo: {a.motivo}{a.status_antes !== a.status_depois ? " · voltou para aprovação" : ""}</p>
        <table className="mt-1 w-full"><tbody>{a.diff.map((d) => <tr key={d.campo}><td className="w-48">{d.campo}</td><td className="text-muted-foreground line-through">{d.antes}</td><td className="font-bold text-emerald-700">{d.depois}</td></tr>)}</tbody></table></div>)}
      {(p.versoes || []).some((v) => v.documentos?.length) && <div className="border-t pt-2 text-xs"><p className="font-semibold">Documentos substituídos</p>{p.versoes.flatMap((v) => v.documentos || []).map((d, i) => <p key={i} className="text-muted-foreground" data-testid={`prop-doc-substituido-${i}`}>{d.nome} — <b className="text-red-700">{d.substituido}</b></p>)}</div>}
    </Card>);
}
