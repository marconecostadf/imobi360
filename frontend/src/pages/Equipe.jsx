import { useEffect, useState } from "react";
import { ContaVinculada } from "@/components/ContaVinculada";
import { Restricoes } from "@/components/escala/Regras";
import { PhoneField } from "@/components/PhoneField";
import { toast } from "sonner";
import { KeyRound, Copy, Pencil, Plus, Stethoscope } from "lucide-react";
import { DiagnosticoEscala } from "@/components/DiagnosticoEscala";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { PageHead, TextField, NativeSelect } from "@/components/Kit";
import CadastroCorretor, { ProdutoResumo, useProdutos } from "@/components/CadastroCorretor";
import { EnviarAcessoWhats } from "@/components/WhatsAcesso";
import { useAuth } from "@/context/Auth";
import { DescontoEspecialPessoa } from "@/components/DescontoEspecialPessoa";
import { ExcluirUsuario } from "@/components/ExcluirUsuario";
import { AcessosEquipe } from "@/components/AcessosEquipe";
import { PendentesCadastro } from "@/components/PendentesCadastro";
import { api, errMsg, maskPhone } from "@/lib/api";

function NovoUsuario({ open, onClose, users, onCreated }) {
  const { user, meta } = useAuth();
  const [f, setF] = useState({ email: "", role: "CORRETOR", superior_id: "" });
  const roles = (meta?.roles_ativos || []).filter((r) => r !== "ADMIN" && (r !== "GERENTE" || user.role === "ADMIN"));
  const sups = [user, ...users].filter((u) => u.active !== false && ["ADMIN", "GERENTE", "SUPERVISOR"].includes(u.role) && (meta?.roles_ativos || []).includes(u.role));
  return (
    <Dialog open={open} onOpenChange={onClose}>
      <DialogContent className="max-h-[90vh] max-w-2xl overflow-y-auto" data-testid="equipe-novo-dialog">
        <DialogHeader><DialogTitle>Novo usuário da equipe</DialogTitle></DialogHeader>
        <div className="grid gap-3 sm:grid-cols-3">
          <TextField label="E-mail (login)" type="email" value={f.email} onChange={(v) => setF({ ...f, email: v })} testid="equipe-novo-email" />
          <NativeSelect label="Perfil" value={f.role} onChange={(v) => setF({ ...f, role: v })} options={roles.map((r) => ({ value: r, label: meta.role_label[r] }))} testid="equipe-novo-role" />
          <NativeSelect label={f.role === "SDR" ? "Gerente responsável" : "Superior"} value={f.superior_id} onChange={(v) => setF({ ...f, superior_id: v })} placeholder={user.role === "ADMIN" ? "Nenhum" : "Eu"}
            options={sups.filter((u) => u.id !== user.id || user.role !== "ADMIN").map((u) => ({ value: u.id, label: `${u.name} (${meta.role_label[u.role]})` }))} testid="equipe-novo-superior" />
        </div>
        <CadastroCorretor user={{}} sdr={f.role === "SDR"} submitLabel="Cadastrar e gerar acesso" onSave={async (d) => {
          const { data } = await api.post("/equipe/usuarios", { ...d, ...f, superior_id: f.superior_id || null });
          toast.success(data.email_sent ? "Acesso criado e enviado por e-mail" : "Acesso criado"); onCreated(data);
        }} />
      </DialogContent>
    </Dialog>
  );
}

const PERFIS = ["Todos", "Loteamento", "Apartamento", "Casa", "Usados", "Chácara", "Fazenda"];

function AcessoPerfil({ u, onDone }) {
  const [perfil, setPerfil] = useState(Array.isArray(u.perfil_atendimento) ? u.perfil_atendimento : ["Todos"]);
  const [c, setC] = useState({ email: (u.email || "").endsWith("@sem-email.local") ? "" : u.email || "", phone: u.phone || "" });
  const tog = (t) => setPerfil((p) => (t === "Todos" ? ["Todos"] : p.includes(t) ? p.filter((x) => x !== t) : [...p.filter((x) => x !== "Todos"), t]));
  return (
    <div className="space-y-4">
      <div>
        <p className="mb-1 text-xs font-semibold uppercase text-muted-foreground">Perfil de atendimento (tipos de imóvel)</p>
        <div className="flex flex-wrap gap-2" data-testid="equipe-perfil-atendimento">
          {PERFIS.map((t) => <button key={t} type="button" onClick={() => tog(t)} className={`rounded-full border px-3 py-1 text-xs ${perfil.includes(t) ? "border-primary bg-primary/10 font-semibold text-primary" : ""}`} data-testid={`perfil-${t}`}>{t}</button>)}
        </div>
        <Button size="sm" className="mt-2" onClick={async () => { try { await api.put(`/equipe/${u.id}/perfil-atendimento`, { perfil }); toast.success("Perfil de atendimento salvo"); onDone(); } catch (e) { toast.error(errMsg(e)); } }} data-testid="equipe-perfil-salvar">Salvar perfil</Button>
      </div>
      {(u.acesso_pendente || !u.email) && (
        <div className="space-y-2 rounded-lg border border-amber-300 bg-amber-50 p-3">
          <p className="text-sm font-semibold">Gerar acesso (exige e-mail e WhatsApp)</p>
          <div className="grid gap-2 sm:grid-cols-2">
            <TextField label="E-mail" value={c.email} onChange={(v) => setC({ ...c, email: v })} testid="equipe-acesso-email" />
            <PhoneField label="WhatsApp" value={c.phone} onChange={(v) => setC({ ...c, phone: v })} testid="equipe-acesso-phone" />
          </div>
          <Button size="sm" disabled={!c.email || c.phone.replace(/\D/g, "").length < 10} onClick={async () => { try { const { data } = await api.post(`/equipe/${u.id}/gerar-acesso`, c); onDone(data); } catch (e) { toast.error(errMsg(e)); } }} data-testid="equipe-gerar-acesso">Gerar acesso</Button>
        </div>
      )}
    </div>
  );
}

export default function Equipe() {
  const { user, meta, can } = useAuth();
  const produtos = useProdutos();
  const [users, setUsers] = useState([]);
  const [res, setRes] = useState(null);
  const [edit, setEdit] = useState(null);
  const [novo, setNovo] = useState(false);
  const [ap, setAp] = useState(null);
  const [todos, setTodos] = useState([]);
  const [diag, setDiag] = useState(null);
  const load = () => api.get("/users").then((r) => { setTodos(r.data); setUsers(r.data.filter((u) => u.id !== user.id && u.role !== "ADMIN" && !u.pending && !u.recusado)); });
  useEffect(() => { load(); }, [user.id]); // eslint-disable-line
  const reset = async (u) => {
    if (!window.confirm(`Gerar senha provisória para ${u.name}? A senha atual deixará de funcionar.`)) return;
    try { const { data } = await api.post(`/users/${u.id}/reset-senha`); setRes({ ...data, id: u.id, name: data.name || u.name, email: data.email || u.email, phone: data.phone || u.phone }); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <div data-testid="equipe-page">
      <PageHead title="Minha equipe" sub="Cadastre corretores e SDRs, atualize os cadastros e envie acessos por WhatsApp.">
        {can("equipe.editar") && <Button className="rounded-full" onClick={() => setNovo(true)} data-testid="equipe-novo-btn"><Plus className="mr-1 h-4 w-4" />Novo usuário</Button>}
      </PageHead>
      {can("usuarios.gerenciar") && <AcessosEquipe />}
      {can("usuarios.aprovar") && <PendentesCadastro users={todos} meta={meta} onDone={load} />}
      <NovoUsuario open={novo} users={users} onClose={() => setNovo(false)} onCreated={(d) => { setNovo(false); setRes(d); load(); }} />
      <Card className="divide-y p-0">
        {users.map((u) => (
          <div key={u.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3" data-testid={`equipe-row-${u.email}`}>
            <div>
              <p className="font-medium">{u.name} {u.cadastro_completo === false || !u.endereco ? <span className="ml-1 rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-bold text-amber-800" data-testid={`equipe-incompleto-${u.id}`}>Cadastro incompleto</span> : null}
                {u.produto?.modo === "focado" && !(u.produto.itens || []).length ? <span className="ml-1 rounded-full bg-red-100 px-2 py-0.5 text-[10px] font-bold text-red-800" data-testid={`equipe-sem-produtos-${u.id}`}>Focado sem produtos — não recebe leads</span> : null}
                {u.incompleto_aprovado ? <span className="ml-1 rounded-full bg-red-100 px-2 py-0.5 text-[10px] font-bold text-red-800" data-testid={`equipe-aprov-incompleto-${u.id}`}>Aprovado c/ cadastro incompleto — fora da escala e da roleta</span> : null}
                {u.acesso_pendente ? <span className="ml-1 rounded-full bg-slate-200 px-2 py-0.5 text-[10px] font-bold">sem acesso</span> : null}</p>
              <p className="text-xs text-muted-foreground">{meta?.role_label?.[u.role]} · {u.acesso_pendente ? "sem e-mail" : u.email} · {maskPhone(u.phone)}{u.creci ? ` · CRECI ${u.creci}` : ""} · <ProdutoResumo produto={u.produto} produtos={produtos} /> · Perfil: {(Array.isArray(u.perfil_atendimento) ? u.perfil_atendimento : ["Todos"]).join(", ")}</p>
            </div>
            <div className="flex flex-wrap gap-2">
              {can("equipe.editar") && <Button size="sm" variant="outline" onClick={() => setEdit(u)} data-testid={`equipe-edit-${u.email || u.id}`}><Pencil className="mr-1 h-4 w-4" />{u.cadastro_completo === false || !u.endereco ? "Completar cadastro" : "Editar cadastro"}</Button>}
              {can("equipe.editar") && <Button size="sm" variant="outline" onClick={() => setAp(u)} data-testid={`equipe-perfil-${u.id}`}>Perfil/acesso</Button>}
              {can("usuarios.resetar_senha") && <Button size="sm" variant="outline" onClick={() => reset(u)} disabled={!u.active} data-testid={`equipe-reset-${u.email}`}><KeyRound className="mr-1 h-4 w-4" />Resetar senha</Button>}
              {can("usuarios.gerenciar") && <Button size="sm" variant="outline" onClick={() => setDiag(u)} data-testid={`equipe-diag-${u.id}`}><Stethoscope className="mr-1 h-4 w-4" />Diagnosticar</Button>}
              <ExcluirUsuario u={u} onDone={load} />
            </div>
          </div>
        ))}
        {!users.length && <p className="p-6 text-sm text-muted-foreground">Nenhum usuário na sua equipe.</p>}
      </Card>
      {diag && <DiagnosticoEscala u={diag} onClose={() => setDiag(null)} />}
      <Dialog open={!!ap} onOpenChange={() => setAp(null)}>
        <DialogContent className="max-w-xl" data-testid="equipe-perfil-dialog">
          <DialogHeader><DialogTitle>Perfil de atendimento e acesso — {ap?.name}</DialogTitle></DialogHeader>
          {ap && <DescontoEspecialPessoa key={ap.id} u={ap} onDone={load} />}
          {ap && <AcessoPerfil u={ap} onDone={(d) => { setAp(null); load(); if (d?.temp_password) setRes(d); }} />}
        </DialogContent>
      </Dialog>
      <Dialog open={!!edit} onOpenChange={() => setEdit(null)}>
        <DialogContent className="max-h-[90vh] max-w-2xl overflow-y-auto" data-testid="equipe-edit-dialog">
          <DialogHeader><DialogTitle>Cadastro de {edit?.name}</DialogTitle></DialogHeader>
          {edit && <CadastroCorretor user={edit} comPix onSave={async (d) => { await api.put(`/equipe/${edit.id}/cadastro`, d); toast.success("Cadastro salvo com sucesso"); setEdit(null); load(); }} />}
          {edit && <div className="mt-4"><ContaVinculada key={edit.id} uid={edit.id} onAbrir={(id) => { const o = users.find((x) => x.id === id); if (o) setEdit(o); else toast.info("Conta vinculada fora da sua equipe (abra em Usuários)"); }} /></div>}
          {edit && (can("escala.gerenciar") || can("escala.indisponibilidades")) && <div className="mt-4" data-testid="equipe-indisp"><Restricoes corretorId={edit.id} /></div>}
        </DialogContent>
      </Dialog>
      <Dialog open={!!res} onOpenChange={() => setRes(null)}>
        <DialogContent data-testid="equipe-reset-dialog">
          <DialogHeader><DialogTitle>Senha provisória de {res?.name}</DialogTitle></DialogHeader>
          <div className="flex items-center justify-between rounded-lg bg-secondary p-4">
            <p className="font-mono text-xl font-bold" data-testid="equipe-temp-password">{res?.temp_password}</p>
            <Button size="sm" variant="ghost" onClick={() => { navigator.clipboard.writeText(res.temp_password); toast.success("Copiada"); }} data-testid="equipe-copy-btn"><Copy className="h-4 w-4" /></Button>
          </div>
          <EnviarAcessoWhats cred={res} />
          <p className="text-xs text-muted-foreground">No primeiro login com esta senha, a troca é obrigatória. A senha provisória expira se não for usada no prazo configurado.</p>
        </DialogContent>
      </Dialog>
    </div>
  );
}
