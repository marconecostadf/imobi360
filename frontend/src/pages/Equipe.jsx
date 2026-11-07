import { useEffect, useState } from "react";
import { toast } from "sonner";
import { KeyRound, Copy, Pencil, Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { PageHead, TextField, NativeSelect } from "@/components/Kit";
import CadastroCorretor, { ProdutoResumo, useProdutos } from "@/components/CadastroCorretor";
import { EnviarAcessoWhats } from "@/components/WhatsAcesso";
import { useAuth } from "@/context/Auth";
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

export default function Equipe() {
  const { user, meta, can } = useAuth();
  const produtos = useProdutos();
  const [users, setUsers] = useState([]);
  const [res, setRes] = useState(null);
  const [edit, setEdit] = useState(null);
  const [novo, setNovo] = useState(false);
  const load = () => api.get("/users").then((r) => setUsers(r.data.filter((u) => u.id !== user.id && u.role !== "ADMIN" && !u.pending && !u.recusado)));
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
      <NovoUsuario open={novo} users={users} onClose={() => setNovo(false)} onCreated={(d) => { setNovo(false); setRes(d); load(); }} />
      <Card className="divide-y p-0">
        {users.map((u) => (
          <div key={u.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3" data-testid={`equipe-row-${u.email}`}>
            <div>
              <p className="font-medium">{u.name} {u.cadastro_completo === false || !u.endereco ? <span className="ml-1 rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-bold text-amber-800">cadastro incompleto</span> : null}</p>
              <p className="text-xs text-muted-foreground">{meta?.role_label?.[u.role]} · {u.email} · {maskPhone(u.phone)}{u.creci ? ` · CRECI ${u.creci}` : ""} · <ProdutoResumo produto={u.produto} produtos={produtos} /></p>
            </div>
            <div className="flex gap-2">
              {can("equipe.editar") && <Button size="sm" variant="outline" onClick={() => setEdit(u)} data-testid={`equipe-edit-${u.email}`}><Pencil className="mr-1 h-4 w-4" />Editar cadastro</Button>}
              {can("usuarios.resetar_senha") && <Button size="sm" variant="outline" onClick={() => reset(u)} disabled={!u.active} data-testid={`equipe-reset-${u.email}`}><KeyRound className="mr-1 h-4 w-4" />Resetar senha</Button>}
            </div>
          </div>
        ))}
        {!users.length && <p className="p-6 text-sm text-muted-foreground">Nenhum usuário na sua equipe.</p>}
      </Card>
      <Dialog open={!!edit} onOpenChange={() => setEdit(null)}>
        <DialogContent className="max-h-[90vh] max-w-2xl overflow-y-auto" data-testid="equipe-edit-dialog">
          <DialogHeader><DialogTitle>Cadastro de {edit?.name}</DialogTitle></DialogHeader>
          {edit && <CadastroCorretor user={edit} onSave={async (d) => { await api.put(`/equipe/${edit.id}/cadastro`, d); toast.success("Cadastro atualizado"); setEdit(null); load(); }} />}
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
