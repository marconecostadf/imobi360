import { TesteTag } from "@/pages/DadosTeste";
import { WhatsPrefCard } from "@/components/WhatsPref";
import { SessoesLista } from "@/components/RodadaAval";
import { LimparFiltros } from "@/components/LimparFiltros";
import { PhoneField } from "@/components/PhoneField";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Plus, KeyRound, ArrowRightLeft, Copy } from "lucide-react";
import { api, errMsg, maskCPF, maskPhone, validCPF, fmtDate } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { PageHead, Card, TextField, NativeSelect, Field } from "@/components/Kit";
import { PendentesCadastro } from "@/components/PendentesCadastro";
import { ConviteCorretores } from "@/components/ConviteCorretores";
import { DescontoEspecialPessoa } from "@/components/DescontoEspecialPessoa";
import { ExcluirUsuario } from "@/components/ExcluirUsuario";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { DateField } from "@/components/Inputs";
import { PixCard } from "@/components/PixCard";
import { LevarAcessoDialog } from "@/components/ClonarAcesso";
import { EnviarAcessoWhats } from "@/components/WhatsAcesso";
import { ContaVinculada, VinculoAviso } from "@/components/ContaVinculada";

const EMPTY = { name: "", cpf: "", creci: "", phone: "", email: "", birth_date: "", region: "", role: "CORRETOR", superior_id: "", active: true };
const SUPERIOR_ROLE = { CONTROLADOR_CHAVES: ["GERENTE", "GERENTE_ADM", "ADMIN"], SDR: ["CORRETOR", "SUPERVISOR", "GERENTE", "ADMIN"], CORRETOR: ["SUPERVISOR", "GERENTE", "ADMIN"], SUPERVISOR: ["GERENTE", "ADMIN"], GERENTE: ["ADMIN"], ADMIN: [] };
const ROLES_ALL = ["ADMIN", "GERENTE", "SUPERVISOR", "CORRETOR", "SDR"];

function UserDialog({ open, onClose, initial, users, meta, onSaved, mudou }) {
  const { user: me, can } = useAuth();
  const [f, setF] = useState(EMPTY);
  const [busy, setBusy] = useState(false);
  useEffect(() => setF(initial ? { ...EMPTY, ...initial, cpf: maskCPF(initial.cpf), phone: maskPhone(initial.phone), superior_id: initial.superior_id || "" } : EMPTY), [initial, open]);
  const s = (k) => (v) => setF((p) => ({ ...p, [k]: v }));
  const abrir = (id) => { const u = users.find((x) => x.id === id); if (u) setF({ ...EMPTY, ...u, cpf: maskCPF(u.cpf), phone: maskPhone(u.phone), superior_id: u.superior_id || "" }); };
  const sups = users.filter((u) => (SUPERIOR_ROLE[f.role] || []).includes(u.role) && (meta?.roles_ativos || ROLES_ALL).includes(u.role) && u.id !== f.id && u.active);
  const autorizar = async (v) => {
    try { await api.put(`/users/${f.id}/autorizar-simulacao`, { ligado: v }); setF((p) => ({ ...p, permissoes_extras: [...(p.permissoes_extras || []).filter((x) => x !== "orcamento.autorizar"), ...(v ? ["orcamento.autorizar"] : [])] })); toast.success(v ? "Liberado: salva simulação com crítica sem pedir" : "Volta a pedir autorização ao gerente"); mudou(); } catch (e) { toast.error(errMsg(e)); }
  };
  const save = async () => {
    if (!validCPF(f.cpf)) return toast.error("CPF inválido");
    setBusy(true);
    try {
      const body = { ...f, superior_id: f.superior_id || null };
      if (f.id) {
        const { data } = await api.put(`/users/${f.id}`, body);
        toast.success("Usuário atualizado");
        if (data.aviso_vinculo) toast.warning(data.aviso_vinculo, { duration: 9000 });
      } else {
        const { data } = await api.post("/users", body);
        if (data.aviso_vinculo) toast.warning(data.aviso_vinculo, { duration: 9000 });
        onSaved({ ...data, name: f.name, email: f.email, phone: f.phone });
      }
      onClose(true);
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <Dialog open={open} onOpenChange={() => onClose(false)}>
      <DialogContent className="max-w-2xl" data-testid="user-dialog">
        <DialogHeader><DialogTitle>{f.id ? "Editar usuário" : "Novo usuário"}</DialogTitle></DialogHeader>
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField className="sm:col-span-2" label="Nome completo" value={f.name} onChange={s("name")} testid="user-name-input" />
          <TextField label="CPF" value={f.cpf} onChange={(v) => s("cpf")(maskCPF(v))} testid="user-cpf-input" />
          <TextField label="CRECI" value={f.creci} onChange={s("creci")} testid="user-creci-input" />
          <PhoneField label="Telefone / WhatsApp" value={f.phone} onChange={s("phone")} testid="user-phone-input" />
          <TextField label="E-mail (login)" type="email" value={f.email} onChange={s("email")} testid="user-email-input" />
          <DateField label="Data de nascimento" value={f.birth_date} onChange={s("birth_date")} max={new Date().toISOString().slice(0, 10)} testid="user-birth-input" />
          <TextField label="Nome de guerra (nas simulações)" value={f.nome_guerra ?? ""} onChange={s("nome_guerra")} testid="user-nome-guerra" />
          <NativeSelect label="Gênero (cargo nas mensagens)" value={f.genero || ""} onChange={s("genero")} placeholder="Não informar" options={[{ value: "F", label: "Feminino (Corretora…)" }, { value: "M", label: "Masculino (Corretor…)" }, { value: "N", label: "Prefiro não informar" }]} testid="user-genero-select" />
          <NativeSelect label="Região de atuação" value={f.region} onChange={s("region")} options={meta?.regions || []} testid="user-region-select" />
          <NativeSelect label="Perfil" value={f.role} onChange={(v) => setF((p) => ({ ...p, role: v, superior_id: "" }))} options={(meta?.roles_ativos || meta?.roles || []).map((r) => ({ value: r, label: meta.role_label[r] }))} testid="user-role-select" />
          <NativeSelect label="Superior imediato" value={f.superior_id} onChange={s("superior_id")} options={sups.map((u) => ({ value: u.id, label: `${u.name} (${meta?.role_label?.[u.role]})` }))} testid="user-superior-select" placeholder="Nenhum" />
          <Field label="Status"><div className="flex h-9 items-center gap-2"><Switch checked={f.active} onCheckedChange={s("active")} data-testid="user-active-switch" /><span className="text-sm">{f.active ? "Ativo" : "Inativo"}</span></div></Field>
          {f.id && can("config.gerenciar") && !["ADMIN", "GERENTE_ADM"].includes(f.role) && <Field label="Simulação fora das regras" className="sm:col-span-2"><div className="flex min-h-9 items-center gap-2"><Switch checked={!!f.permissoes_extras?.includes("orcamento.autorizar")} onCheckedChange={autorizar} data-testid="user-autorizar-simulacao" /><span className="text-sm">Autoriza: salva sem pedir ao gerente e decide os pedidos da equipe. Vale só para esta pessoa; por perfil, fica em Configurações, Permissões.</span></div></Field>}
          {f.id && <DescontoEspecialPessoa key={`de-${f.id}`} u={f} className="sm:col-span-2" onDone={(v) => { setF((p) => ({ ...p, permissoes_extras: [...(p.permissoes_extras || []).filter((x) => x !== "desconto.especial"), ...(v ? ["desconto.especial"] : [])] })); mudou(); }} />}
          <VinculoAviso f={f} />
          {f.id && <ContaVinculada key={f.id} uid={f.id} onAbrir={abrir} />}
        </div>
        {f.id && <SessoesLista uid={f.id} />}
        {/* no computador os botões ficam sempre à vista, e só o formulário rola */}
        <DialogFooter className="gap-2 sm:sticky sm:-bottom-6 sm:z-10 sm:-mx-6 sm:-mb-6 sm:border-t sm:bg-background sm:px-6 sm:py-4">
          {f.id && f.id !== me?.id && <Button variant="outline" className="text-red-700" data-testid="user-encerrar-btn" onClick={async () => {
            if (!window.confirm("Remover todas as biometrias e encerrar todas as sessões deste usuário?")) return;
            try { const { data } = await api.post(`/users/${f.id}/encerrar-acessos`); toast.success(`Sessões encerradas · ${data.biometrias_removidas} biometria(s) removida(s)`); } catch (e) { toast.error(errMsg(e)); }
          }}>Remover biometrias e encerrar sessões</Button>}
          <Button onClick={save} disabled={busy} data-testid="user-save-btn">{busy ? "Salvando…" : "Salvar"}</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function PixDialog({ u, onClose, onSaved }) {
  return (
    <Dialog open={!!u} onOpenChange={onClose}>
      <DialogContent className="max-w-2xl" data-testid="user-pix-dialog"><DialogHeader><DialogTitle>Chave Pix — {u?.name}</DialogTitle></DialogHeader>{u && <PixCard alvo={u} onSaved={onSaved} />}</DialogContent>
    </Dialog>
  );
}

export default function Usuarios() {
  const { meta, user: me, can } = useAuth();
  const [pixU, setPixU] = useState(null);
  const [waU, setWaU] = useState(null);
  const [users, setUsers] = useState([]);
  const [dlg, setDlg] = useState({ open: false, initial: null });
  const [cred, setCred] = useState(null);
  const [transfer, setTransfer] = useState(null);
  const [q, setQ] = useState("");
  const load = () => api.get("/users").then((r) => setUsers(r.data));
  useEffect(() => { load(); }, []);
  const name = (id) => users.find((u) => u.id === id)?.name || "-";
  const reset = async (u) => {
    if (!window.confirm(`Reenviar acesso para ${u.name}? Será gerada uma senha provisória e a senha atual deixará de funcionar.`)) return;
    try { const { data } = await api.post(`/users/${u.id}/reset-access`); setCred({ ...data, id: u.id, name: u.name, phone: u.phone, email: u.email }); } catch (e) { toast.error(errMsg(e)); }
  };
  const doTransfer = async () => {
    try { const { data } = await api.post(`/users/${transfer.from.id}/transfer`, { to_user_id: transfer.to }); toast.success(`${data.transferidos} cadastro(s) transferido(s)`); setTransfer(null); } catch (e) { toast.error(errMsg(e)); }
  };
  const [levar, setLevar] = useState(null);
  const list = users.filter((u) => !u.pending && (!q || u.name.toLowerCase().includes(q.toLowerCase()) || u.email.includes(q.toLowerCase())));
  return (
    <div data-testid="usuarios-page">
      <PageHead title="Usuários e corretores" sub="Hierarquia: SDR → Corretor → Supervisor → Gerente → Diretor → Gerente Administrativo.">
        <input placeholder="Buscar…" value={q} onChange={(e) => setQ(e.target.value)} className="h-9 rounded-full border px-4 text-sm" data-testid="users-search" />
        <LimparFiltros testid="users-limpar-filtros" ativo={!!q} onClick={() => setQ("")} />
        <Button className="rounded-full" onClick={() => setDlg({ open: true, initial: null })} data-testid="user-new-btn"><Plus className="mr-1 h-4 w-4" /> Novo usuário</Button>
      </PageHead>
      <ConviteCorretores />
      {!users.some((u) => u.pending && !u.recusado) && <Card className="mb-4 text-sm text-muted-foreground" data-testid="aprovacoes-vazio">Nenhuma aprovação pendente.</Card>}
      <PendentesCadastro users={users} meta={meta} onDone={load} />
      <LevarAcessoDialog key={levar?.id || "x"} origem={levar} users={users} url={levar ? `/users/${levar.id}/clonar-acesso` : ""} onClose={() => setLevar(null)} onDone={load} />
      <Card className="overflow-x-auto p-0">
        <table className="w-full text-sm">
          <thead className="bg-secondary/60 text-left text-xs uppercase tracking-wide text-muted-foreground">
            <tr>{["Nome", "Perfil", "Superior", "CRECI", "Telefone", "Nascimento", "Status", ""].map((h) => <th key={h} className="px-4 py-3">{h}</th>)}</tr>
          </thead>
          <tbody>
            {list.map((u) => (
              <tr key={u.id} className="border-t hover:bg-secondary/30" data-testid={`user-row-${u.email}`}>
                <td className="px-4 py-3"><p className="font-medium">{u.name}<TesteTag r={u} /></p><p className="text-xs text-muted-foreground">{u.email}</p></td>
                <td className="px-4 py-3"><span className="rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-semibold text-emerald-800">{meta?.role_label?.[u.role]}</span>{(u.perfil_acesso_id || u.permissoes_proprias) && <span className="ml-1 inline-block whitespace-nowrap rounded-full bg-sky-100 px-2 py-0.5 text-[10px] font-semibold text-sky-800" title={u.acesso_clonado_de ? `Clonado de ${u.acesso_clonado_de.nome}` : "Perfil personalizado"} data-testid={`user-acesso-personalizado-${u.email}`}>acesso personalizado</span>}</td>
                <td className="px-4 py-3">{name(u.superior_id)}</td>
                <td className="px-4 py-3 tabular">{u.creci || "-"}</td>
                <td className="px-4 py-3 tabular">{maskPhone(u.phone)}</td>
                <td className="px-4 py-3 tabular">{fmtDate(u.birth_date)}</td>
                <td className="px-4 py-3">{u.active ? <span className="text-emerald-700">Ativo</span> : <span className="text-slate-500">Inativo</span>}</td>
                <td className="whitespace-nowrap px-4 py-3 text-right">
                  <Button size="sm" variant="ghost" onClick={() => setDlg({ open: true, initial: u })} data-testid={`user-edit-${u.email}`}>Editar</Button>
                  {me.role === "ADMIN" && <Button size="sm" variant="ghost" onClick={() => setPixU(u)} data-testid={`user-pix-${u.email}`}>Pix</Button>}
                  {can("usuarios.whatsapp_pref") && <Button size="sm" variant="ghost" onClick={() => setWaU(u)} data-testid={`user-whats-${u.email}`}>WhatsApp</Button>}
                  <Button size="sm" variant="ghost" title="Reenviar acesso" disabled={u.id === me?.id} onClick={() => reset(u)} data-testid={`user-reset-${u.email}`}><KeyRound className="h-4 w-4" /></Button>
                  <Button size="sm" variant="ghost" title="Transferir clientes/leads" onClick={() => setTransfer({ from: u, to: "" })} data-testid={`user-transfer-${u.email}`}><ArrowRightLeft className="h-4 w-4" /></Button>
                  {can("config.gerenciar") && !["ADMIN", "GERENTE_ADM"].includes(u.role) && <Button size="sm" variant="ghost" title="Clonar acesso deste usuário PARA outro" onClick={() => setLevar({ id: u.id, nome: u.name })} data-testid={`user-clonar-${u.email}`}><Copy className="h-4 w-4" /></Button>}
                  <ExcluirUsuario u={u} onDone={load} icone />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
      <UserDialog open={dlg.open} initial={dlg.initial} users={users} meta={meta} mudou={load} onSaved={(d) => setCred(d)} onClose={(ok) => { setDlg({ open: false, initial: null }); ok && load(); }} />
      <Dialog open={!!cred} onOpenChange={() => setCred(null)}>
        <DialogContent data-testid="cred-dialog">
          <DialogHeader><DialogTitle>Acesso criado</DialogTitle></DialogHeader>
          <p className="text-sm">{cred?.email_sent ? "Enviamos ao usuário um e-mail com o link para definir a senha." : "Não foi possível enviar o e-mail agora; entregue a senha provisória ao usuário."}</p>
          <div className="rounded-lg bg-secondary p-4">
            <p className="text-xs uppercase text-muted-foreground">Senha provisória (troca obrigatória no 1º acesso)</p>
            <p className="font-mono text-xl font-bold" data-testid="cred-temp-password">{cred?.temp_password}</p>
          </div>
          <EnviarAcessoWhats cred={cred} />
        </DialogContent>
      </Dialog>
      <Dialog open={!!transfer} onOpenChange={() => setTransfer(null)}>
        <DialogContent>
          <DialogHeader><DialogTitle>Transferir clientes/leads de {transfer?.from.name}</DialogTitle></DialogHeader>
          <NativeSelect label="Para" value={transfer?.to} onChange={(v) => setTransfer((t) => ({ ...t, to: v }))} options={users.filter((u) => u.active && u.id !== transfer?.from.id).map((u) => ({ value: u.id, label: u.name }))} testid="transfer-to-select" />
          <DialogFooter><Button onClick={doTransfer} disabled={!transfer?.to} data-testid="transfer-confirm-btn">Transferir</Button></DialogFooter>
        </DialogContent>
      </Dialog>
      <Dialog open={!!waU} onOpenChange={() => setWaU(null)}><DialogContent className="max-w-2xl" data-testid="user-whats-dialog"><DialogHeader><DialogTitle>WhatsApp que usa — {waU?.name}</DialogTitle></DialogHeader>{waU && <WhatsPrefCard alvo={waU} />}</DialogContent></Dialog>
      <PixDialog u={pixU} onClose={() => setPixU(null)} onSaved={(pix) => { setPixU((x) => ({ ...x, pix })); load(); }} />
    </div>
  );
}
