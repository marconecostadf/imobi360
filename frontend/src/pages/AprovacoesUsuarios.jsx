import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api, errMsg, maskCPF, maskPhone, maskCEP } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { PageHead, Card, TextField, NativeSelect, Empty } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { ConviteCorretores } from "@/components/ConviteCorretores";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";

const dBR = (s) => (s ? new Date(s).toLocaleDateString("pt-BR") : "");

function Pedido({ u, sups, reload }) {
  const { meta, user } = useAuth();
  const [role, setRole] = useState(u.role || "CORRETOR");
  const [sup, setSup] = useState(u.superior_id || "");
  const [dlg, setDlg] = useState(null);
  const [motivo, setMotivo] = useState("");
  const act = async (fn, msg) => { try { await fn(); toast.success(msg); setDlg(null); reload(); } catch (e) { toast.error(errMsg(e)); } };
  const roles = user.role === "ADMIN" ? ["CORRETOR", "SDR", "SUPERVISOR", "GERENTE", "DIRETOR", "GERENTE_ADM"] : ["CORRETOR", "SDR", "SUPERVISOR"];
  const e = u.endereco || {};
  const completo = u.cadastro_completo === true && u.cadastro_status !== "devolvido";
  const incompleto = u.faltando?.length > 0;
  const minimos = u.minimos || [];
  const aprovar = () => act(() => api.post(`/users/${u.id}/aprovar`, { role, superior_id: sup || null }), incompleto ? "Usuário aprovado — completará o cadastro no primeiro acesso" : "Usuário aprovado");
  return (
    <Card className="space-y-3" data-testid={`aprov-${u.id}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="font-semibold">{u.name} <span className="text-sm font-normal text-muted-foreground">· {u.email} · enviado {dBR(u.cadastro_enviado_em || u.created_at)}</span></p>
        {incompleto && <span className="rounded-full bg-red-100 px-2 py-0.5 text-xs font-bold text-red-700" data-testid={`aprov-incompleto-${u.id}`}>CADASTRO INCOMPLETO</span>}
        <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${completo ? "bg-amber-100 text-amber-800" : "bg-secondary"}`}>{u.cadastro_status === "devolvido" ? `Devolvido: ${u.devolvido_motivo}` : completo ? "Aguardando aprovação" : "Aguardando aprovação (cadastro incompleto)"}</span>
      </div>
      <div className="grid gap-1 text-sm sm:grid-cols-3">
        <span>CPF: {u.cpf ? maskCPF(u.cpf) : "—"}</span><span>Nascimento: {u.birth_date ? u.birth_date.split("-").reverse().join("/") : "—"}</span><span>WhatsApp: {u.phone || u.whatsapp || u.telefone ? maskPhone(String(u.phone || u.whatsapp || u.telefone)) : "—"}</span>
        <span>CRECI: {u.creci || "—"}</span><span>Pix: {u.pix ? `${u.pix.tipo} ${u.pix.chave}` : "—"}</span><span>Perfil de atendimento: {[].concat(u.perfil_atendimento || []).join(", ") || "—"}</span>
        <span className="sm:col-span-3">Endereço: {[e.logradouro, e.numero, e.bairro, e.cidade, e.uf, e.cep && maskCEP(e.cep)].filter(Boolean).join(", ") || "—"}</span>
        {incompleto && <span className="text-red-600 sm:col-span-3" data-testid={`aprov-faltando-${u.id}`}>Faltando: {u.faltando.join(", ")}</span>}
      </div>
      {minimos.length > 0 && <p className="text-sm font-semibold text-red-700" data-testid={`aprov-minimos-${u.id}`}>Faltam dados mínimos para aprovar: {minimos.join(", ")}</p>}
      {<div className="flex flex-wrap items-end gap-2">
        <NativeSelect label="Perfil" value={role} onChange={setRole} options={roles.map((r) => ({ value: r, label: meta?.role_label?.[r] || r }))} testid={`aprov-role-${u.id}`} />
        <NativeSelect label="Superior imediato" value={sup} onChange={setSup} placeholder="—" options={sups.filter((s) => ({ CORRETOR: ["SUPERVISOR", "GERENTE"], SDR: ["CORRETOR", "SUPERVISOR", "GERENTE"], SUPERVISOR: ["GERENTE"], GERENTE: ["DIRETOR"] }[role] || []).includes(s.role)).map((s) => ({ value: s.id, label: `${s.name} (${meta?.role_label?.[s.role]})` }))} testid={`aprov-sup-${u.id}`} />
        <Button disabled={minimos.length > 0} title={minimos.length ? `Faltam dados mínimos para aprovar: ${minimos.join(", ")}` : undefined} onClick={() => (incompleto ? setDlg("incompleto") : aprovar())} data-testid={`aprov-aprovar-${u.id}`}>Aprovar</Button>
        {minimos.length > 0 && <span className="pb-2 text-xs font-semibold text-red-700" data-testid={`aprov-minimos-motivo-${u.id}`}>Faltam dados mínimos para aprovar: {minimos.join(", ")}</span>}
        <Button variant="outline" onClick={() => setDlg("devolver")} data-testid={`aprov-devolver-${u.id}`}>Devolver para correção</Button>
        <Button variant="outline" className="text-red-600" onClick={() => setDlg("recusar")} data-testid={`aprov-recusar-${u.id}`}>Recusar</Button>
      </div>}
      <Dialog open={!!dlg} onOpenChange={() => setDlg(null)}>
        <DialogContent>{dlg === "incompleto" ? <>
          <DialogHeader><DialogTitle>Aprovar com cadastro incompleto</DialogTitle></DialogHeader>
          <p className="text-sm" data-testid="aprov-incompleto-aviso">Este usuário será obrigado a completar o cadastro no primeiro acesso.</p>
          <p className="text-xs text-red-600">Faltando: {u.faltando.join(", ")}</p>
          <DialogFooter><Button variant="outline" onClick={() => setDlg(null)} data-testid="aprov-incompleto-cancelar">Cancelar</Button><Button onClick={aprovar} data-testid="aprov-incompleto-confirmar">Confirmar aprovação</Button></DialogFooter>
        </> : <><DialogHeader><DialogTitle>{dlg === "devolver" ? "Devolver para correção" : "Recusar cadastro"}</DialogTitle></DialogHeader>
          {dlg === "devolver" ? <TextField label="Motivo" value={motivo} onChange={setMotivo} testid="aprov-motivo" /> : <p className="text-sm">O usuário perde o acesso. Confirmar?</p>}
          <DialogFooter><Button disabled={dlg === "devolver" && !motivo.trim()} onClick={() => act(() => (dlg === "devolver" ? api.post(`/users/${u.id}/devolver`, { motivo }) : api.post(`/users/${u.id}/recusar`)), dlg === "devolver" ? "Devolvido" : "Recusado")} data-testid="aprov-confirmar">Confirmar</Button></DialogFooter></>}
        </DialogContent>
      </Dialog>
    </Card>
  );
}

function Prazo() {
  const [d, setD] = useState("");
  useEffect(() => { api.get("/settings/cadastro-incompleto").then((r) => setD(String(r.data.dias))).catch(() => {}); }, []);
  const salvar = async () => { try { await api.put("/settings/cadastro-incompleto", { dias: Number(d) }); toast.success("Prazo salvo"); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card className="mb-4 flex flex-wrap items-end gap-2" data-testid="aprov-prazo">
      <TextField label="Avisar se o cadastro incompleto não for concluído em (dias)" type="number" value={d} onChange={setD} testid="aprov-prazo-dias" className="w-80" />
      <Button variant="outline" onClick={salvar} data-testid="aprov-prazo-salvar">Salvar</Button>
    </Card>
  );
}

export default function AprovacoesUsuarios() {
  const [d, setD] = useState(null);
  const [sups, setSups] = useState([]);
  const load = () => api.get("/usuarios/aprovacoes").then((r) => setD(r.data));
  useEffect(() => { load(); api.get("/users/options").then((r) => setSups(r.data.filter((u) => u.active !== false && ["GERENTE", "SUPERVISOR", "DIRETOR", "CORRETOR"].includes(u.role)))).catch(() => {}); }, []);
  if (!d) return null;
  return (
    <div data-testid="aprovacoes-page">
      <PageHead title="Aprovações de usuários" sub="Primeiro acesso: o usuário troca a senha, completa os dados e aguarda aqui a sua aprovação." />
      <ConviteCorretores />
      <Prazo />
      <div className="space-y-3">{!d.pendentes.length ? <Empty>Nenhum cadastro pendente.</Empty> : d.pendentes.map((u) => <Pedido key={u.id} u={u} sups={sups} reload={load} />)}</div>
      <h3 className="mb-2 mt-8 font-display font-semibold">Histórico</h3>
      <Card className="p-0"><table className="w-full text-sm" data-testid="aprov-historico"><tbody>{d.historico.map((h) => (
        <tr key={h.id} className="border-t"><td className="px-3 py-2">{new Date(h.created_at).toLocaleString("pt-BR")}</td><td className="px-3">{{ "usuario.autocadastro_aprovado": h.details?.incompleto ? "Aprovado c/ cadastro incompleto" : "Aprovado", "usuario.cadastro_concluido": "Cadastro concluído", "usuario.devolvido": "Devolvido", "usuario.autocadastro_recusado": "Recusado" }[h.action]}</td>
          <td className="px-3">{h.details?.nome || h.entity_id}</td><td className="px-3">por {h.actor_name}</td><td className="px-3 text-muted-foreground">{h.details?.motivo || h.details?.role || ""}</td></tr>
      ))}</tbody></table></Card>
    </div>
  );
}
