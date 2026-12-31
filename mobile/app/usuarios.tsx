import { WhatsPrefCard } from "@/src/components/WhatsPref";
import { useEffect, useState } from "react";
import { PhoneInput } from "@/src/components/PhoneInput";
import { StyleSheet, Text, View } from "react-native";
import { ArrowRightLeft, KeyRound, Plus, UserPlus } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { useLoad } from "@/src/hooks";
import { fmtDate, maskCPF, maskPhone, validCPF } from "@/src/format";
import { C, F } from "@/src/theme";
import { Btn, Card, DateInput, Input, Loading, P, Screen, Select, Sheet, Toggle, confirm, s, todayISO } from "@/src/ui";
import { LimparFiltros } from "@/src/components/LimparFiltros";
import { DescontoEspecialPessoa } from "@/src/components/DescontoEspecialPessoa";
import { ExcluirUsuario } from "@/src/components/ExcluirUsuario";
import { ConviteCorretores } from "@/src/components/ConviteCorretores";
import { SessoesLista } from "@/src/components/RodadaAval";
import { toast } from "@/src/toast";
import { LevarAcessoSheet } from "@/src/components/ClonarAcesso";
import { EnviarAcessoBtn } from "@/src/components/WhatsAcesso";
import { ContaVinculada, VinculoAviso } from "@/src/components/ContaVinculada";

const EMPTY = { name: "", cpf: "", creci: "", phone: "", email: "", birth_date: "", region: "", role: "CORRETOR", superior_id: "", active: true };
const SUPERIOR_ROLE: Record<string, string[]> = { CONTROLADOR_CHAVES: ["GERENTE", "GERENTE_ADM", "ADMIN"], SDR: ["CORRETOR", "SUPERVISOR", "GERENTE", "ADMIN"], CORRETOR: ["SUPERVISOR", "GERENTE", "ADMIN"], SUPERVISOR: ["GERENTE", "ADMIN"], GERENTE: ["ADMIN"], ADMIN: [] };
const ROLES_ALL = ["ADMIN", "GERENTE", "SUPERVISOR", "CORRETOR", "SDR"];
const SUP_APROV: Record<string, string[]> = { CORRETOR: ["SUPERVISOR", "GERENTE"], SDR: ["CORRETOR", "SUPERVISOR", "GERENTE"], SUPERVISOR: ["GERENTE"], GERENTE: [] };

function UserSheet({ open, initial, users, meta, onClose, onSaved, mudou }: any) {
  const { user: me, can } = useAuth();
  const [f, setF] = useState<any>(EMPTY);
  const [busy, setBusy] = useState(false);
  const encerrar = async () => {
    if (!(await confirm("Encerrar acessos", `Remover todas as biometrias e encerrar todas as sessões de ${f.name}? (ex.: celular perdido)`))) return;
    try { const d = await api.post(`/users/${f.id}/encerrar-acessos`); toast.success(`Sessões encerradas · ${d.biometrias_removidas} biometria(s) removida(s)`); } catch (e) { toast.error(errMsg(e)); }
  };
  const autorizar = async (v: boolean) => {
    try { await api.put(`/users/${f.id}/autorizar-simulacao`, { ligado: v }); setF((p: any) => ({ ...p, permissoes_extras: [...(p.permissoes_extras || []).filter((x: any) => x !== "orcamento.autorizar"), ...(v ? ["orcamento.autorizar"] : [])] })); toast.success(v ? "Liberado: salva simulação com crítica sem pedir" : "Volta a pedir autorização ao gerente"); mudou?.(); } catch (e) { toast.error(errMsg(e)); }
  };
  useEffect(() => setF(initial ? { ...EMPTY, ...initial, cpf: maskCPF(initial.cpf), phone: maskPhone(initial.phone), superior_id: initial.superior_id || "" } : EMPTY), [initial, open]);
  const sv = (k: string) => (v: any) => setF((p: any) => ({ ...p, [k]: v }));
  const abrir = (id: string) => { const u = users.find((x: any) => x.id === id); if (u) setF({ ...EMPTY, ...u, cpf: maskCPF(u.cpf), phone: maskPhone(u.phone), superior_id: u.superior_id || "" }); };
  const sups = users.filter((u: any) => (SUPERIOR_ROLE[f.role] || []).includes(u.role) && (meta?.roles_ativos || ROLES_ALL).includes(u.role) && u.id !== f.id && u.active);
  const save = async () => {
    if (!validCPF(f.cpf)) return toast.error("CPF inválido");
    setBusy(true);
    try {
      const body = { ...f, email: f.email.trim(), superior_id: f.superior_id || null };
      const d: any = f.id ? await api.put(`/users/${f.id}`, body) : await api.post("/users", body);
      if (d?.aviso_vinculo) toast.info(d.aviso_vinculo);
      if (f.id) toast.success("Usuário atualizado"); else onSaved({ ...d, name: f.name, email: f.email, phone: f.phone });
      onClose(true);
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <Sheet visible={open} onClose={() => onClose(false)} title={f.id ? "Editar usuário" : "Novo usuário"} testID="user-dialog">
      <Input label="Nome completo" value={f.name} onChange={sv("name")} testID="user-name-input" />
      <Input label="Nome de guerra (opcional)" value={f.nome_guerra || ""} onChange={sv("nome_guerra")} testID="user-nome-guerra-input" />
      <Input label="CPF" value={f.cpf} onChange={sv("cpf")} mask={maskCPF} keyboardType="number-pad" testID="user-cpf-input" />
      <Input label="CRECI" value={f.creci} onChange={sv("creci")} testID="user-creci-input" />
      <PhoneInput label="Telefone / WhatsApp" value={f.phone} onChange={sv("phone")} testID="user-phone-input" />
      <Input label="E-mail (login)" value={f.email} onChange={sv("email")} keyboardType="email-address" autoCapitalize="none" testID="user-email-input" />
      <DateInput label="Data de nascimento" value={f.birth_date} onChange={sv("birth_date")} max={todayISO()} testID="user-birth-input" />
      <Select label="Região de atuação" value={f.region} onChange={sv("region")} options={meta?.regions || []} testID="user-region-select" />
      <Select label="Perfil" value={f.role} onChange={(v) => setF((p: any) => ({ ...p, role: v, superior_id: "" }))} allowEmpty={false} options={(meta?.roles_ativos || meta?.roles || []).map((r: string) => ({ value: r, label: meta?.role_label?.[r] || r }))} testID="user-role-select" />
      <Select label="Superior imediato" value={f.superior_id} onChange={sv("superior_id")} options={sups.map((u: any) => ({ value: u.id, label: `${u.name} (${meta?.role_label?.[u.role] || u.role})` }))} placeholder="Nenhum" testID="user-superior-select" />
      <Toggle label={f.active ? "Ativo" : "Inativo"} value={f.active} onChange={sv("active")} testID="user-active-switch" />
      {!!f.id && can("config.gerenciar") && !["ADMIN", "GERENTE_ADM"].includes(f.role) && <Toggle label="Autoriza simulação fora das regras: salva sem pedir ao gerente e decide os pedidos da equipe (só esta pessoa)" value={!!f.permissoes_extras?.includes("orcamento.autorizar")} onChange={autorizar} testID="user-autorizar-simulacao" />}
      {!!f.id && <DescontoEspecialPessoa key={`de-${f.id}`} u={f} onDone={(v: boolean) => { setF((p: any) => ({ ...p, permissoes_extras: [...(p.permissoes_extras || []).filter((x: any) => x !== "desconto.especial"), ...(v ? ["desconto.especial"] : [])] })); mudou?.(); }} />}
      <VinculoAviso f={f} />
      {!!f.id && <ContaVinculada key={f.id} uid={f.id} onAbrir={abrir} />}
      {!!f.id && <SessoesLista uid={f.id} />}
      {!!f.id && can("usuarios.whatsapp_pref") && <WhatsPrefCard key={f.id} alvo={f} />}
      <Btn label={busy ? "Salvando…" : "Salvar"} onPress={save} loading={busy} testID="user-save-btn" />
      {f.id && f.id !== me?.id && <Btn variant="outline" label="Remover biometrias e encerrar sessões" onPress={encerrar} testID="user-encerrar-btn" style={{ borderColor: C.error }} />}
    </Sheet>
  );
}

function Pendentes({ users, meta, onDone }: any) {
  const pend = users.filter((u: any) => u.pending && !u.recusado && (u.cadastro_completo !== false || u.self_signup));
  const [sel, setSel] = useState<any>(null);
  const [f, setF] = useState({ role: "CORRETOR", superior_id: "" });
  if (!pend.length) return null;
  const sups = users.filter((u: any) => u.active && (SUP_APROV[f.role] || []).includes(u.role));
  const aprovar = async () => { try { await api.post(`/users/${sel.id}/aprovar`, { role: f.role, superior_id: f.superior_id || null }); toast.success("Acesso aprovado"); setSel(null); onDone(); } catch (e) { toast.error(errMsg(e)); } };
  const recusar = async (u: any) => { if (!(await confirm("Recusar pedido", `Recusar o pedido de ${u.name}?`))) return; try { await api.post(`/users/${u.id}/recusar`); toast.success("Pedido recusado"); onDone(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card style={{ borderColor: C.accent, backgroundColor: C.warningSoft }} testID="pendentes-card">
      <View style={s.row}><UserPlus size={18} color={C.warning} /><Text style={[s.p, s.bold, s.flex]}>Pedidos de conta aguardando aprovação ({pend.length})</Text></View>
      {pend.map((u: any) => (
        <View key={u.id} style={st.pend} testID={`pendente-row-${u.email}`}>
          <Text style={st.n}>{u.name}</Text>
          {u.faltando?.length > 0 && <Text style={{ color: C.error, fontWeight: "700", fontSize: 11 }} testID={`pendente-incompleto-${u.email}`}>CADASTRO INCOMPLETO · Faltando: {u.faltando.join(", ")}</Text>}
          {u.minimos?.length > 0 && <Text style={{ color: C.error, fontSize: 12 }} testID={`pendente-minimos-${u.email}`}>Faltam dados mínimos para aprovar: {u.minimos.join(", ")}</Text>}
          <Text style={st.m}>{u.email} · CPF {maskCPF(u.cpf)} · {maskPhone(u.phone)} · nasc. {fmtDate(u.birth_date)}{u.creci ? ` · CRECI ${u.creci}` : ""} · pedido em {fmtDate(u.created_at)}</Text>
          {u.endereco && <Text style={st.m}>{u.endereco.logradouro}, {u.endereco.numero} {u.endereco.complemento} · {u.endereco.bairro} · {u.endereco.cidade}/{u.endereco.uf} · Produto: {u.produto?.modo === "focado" ? `focado (${u.produto.itens.length})` : "todos"}</Text>}
          <View style={s.row}>
            <Btn small label="Aprovar" disabled={u.minimos?.length > 0} onPress={() => { setSel(u); setF({ role: "CORRETOR", superior_id: "" }); }} testID={`pendente-aprovar-${u.email}`} />
            <Btn small variant="ghost" label="Recusar" onPress={() => recusar(u)} testID={`pendente-recusar-${u.email}`} />
          </View>
        </View>
      ))}
      <Sheet visible={!!sel} onClose={() => setSel(null)} title={`Aprovar ${sel?.name || ""}`} testID="aprovar-dialog">
        <Select label="Perfil" value={f.role} onChange={(v) => setF({ role: v, superior_id: "" })} allowEmpty={false} options={Object.keys(SUP_APROV).map((r) => ({ value: r, label: meta?.role_label?.[r] || r }))} testID="aprovar-role-select" />
        {f.role !== "GERENTE" && <Select label="Superior" value={f.superior_id} onChange={(v) => setF({ ...f, superior_id: v })} options={sups.map((u: any) => ({ value: u.id, label: `${u.name} (${meta?.role_label?.[u.role]})` }))} testID="aprovar-superior-select" />}
        {sel?.faltando?.length > 0 && <Text style={[s.p, { color: C.warning }]} testID="aprovar-incompleto-aviso">Este usuário será obrigado a completar o cadastro no primeiro acesso. Faltando: {sel.faltando.join(", ")}</Text>}
        {f.role !== "GERENTE" && !f.superior_id && <Text style={{ color: C.error, fontSize: 12 }} testID="aprovar-motivo">{sups.length ? "Escolha o superior para aprovar." : "Não há superior ativo para este perfil: escolha outro perfil."}</Text>}
        <Btn label={sel?.faltando?.length > 0 ? "Confirmar aprovação" : "Aprovar acesso"} onPress={aprovar} disabled={f.role !== "GERENTE" && !f.superior_id} testID="aprovar-confirm-btn" />
        <Btn variant="outline" label="Cancelar" onPress={() => setSel(null)} testID="aprovar-cancelar-btn" />
      </Sheet>
    </Card>
  );
}

export default function Usuarios() {
  const { meta } = useAuth();
  const [users, load] = useLoad(() => api.get("/users"), []);
  const [dlg, setDlg] = useState<any>({ open: false, initial: null });
  const [cred, setCred] = useState<any>(null);
  const [transfer, setTransfer] = useState<any>(null);
  const [q, setQ] = useState("");
  const [levar, setLevar] = useState<any>(null);
  if (!users) return <Screen back title="Usuários"><Loading /></Screen>;
  const name = (id: string) => users.find((u: any) => u.id === id)?.name || "-";
  const reset = async (u: any) => { if (!(await confirm("Reenviar acesso", `Gerar senha provisória para ${u.name}? A senha atual deixará de funcionar.`))) return; try { setCred({ ...(await api.post(`/users/${u.id}/reset-access`)), id: u.id, name: u.name, phone: u.phone, email: u.email }); } catch (e) { toast.error(errMsg(e)); } };
  const doTransfer = async () => { try { const d = await api.post(`/users/${transfer.from.id}/transfer`, { to_user_id: transfer.to }); toast.success(`${d.transferidos} cadastro(s) transferido(s)`); setTransfer(null); } catch (e) { toast.error(errMsg(e)); } };
  const list = users.filter((u: any) => !u.pending && (!q || u.name.toLowerCase().includes(q.toLowerCase()) || u.email.includes(q.toLowerCase())));
  return (
    <Screen back title="Usuários e corretores" sub="Hierarquia: SDR → Corretor → Supervisor → Gerente → Diretor → Gerente Administrativo." onRefresh={load} testID="usuarios-page">
      {levar && <LevarAcessoSheet key={levar.id} origem={levar} users={users} url={`/users/${levar.id}/clonar-acesso`} onClose={() => setLevar(null)} onDone={load} />}
      <ConviteCorretores />
      {!users.some((u: any) => u.pending && !u.recusado) && <P muted testID="aprovacoes-vazio">Nenhuma aprovação pendente.</P>}
      <Pendentes users={users} meta={meta} onDone={load} />
      <Input value={q} onChange={setQ} placeholder="Buscar…" testID="users-search" />
      <LimparFiltros testID="users-limpar-filtros" ativo={!!q} onPress={() => setQ("")} />
      <Btn label="Novo usuário" icon={<Plus size={18} color={C.onBrandPrimary} />} onPress={() => setDlg({ open: true, initial: null })} testID="user-new-btn" />
      {list.map((u: any) => (
        <View key={u.id} style={st.card} testID={`user-row-${u.email}`}>
          <View style={s.row}><Text style={[st.n, s.flex]}>{u.name}</Text><Text style={st.role}>{meta?.role_label?.[u.role]}{u.perfil_acesso_id || u.permissoes_proprias ? " · acesso personalizado" : ""}</Text></View>
          <Text style={st.m}>{u.email} · {maskPhone(u.phone)}</Text>
          <Text style={st.m}>Superior: {name(u.superior_id)} · CRECI {u.creci || "-"} · nasc. {fmtDate(u.birth_date)} · <Text style={{ color: u.active ? C.success : C.muted }}>{u.active ? "Ativo" : "Inativo"}</Text></Text>
          <View style={s.row}>
            <Btn small variant="outline" label="Editar" onPress={() => setDlg({ open: true, initial: u })} testID={`user-edit-${u.email}`} />
            <Btn small variant="ghost" label="Acesso" icon={<KeyRound size={14} color={C.brandPrimary} />} onPress={() => reset(u)} testID={`user-reset-${u.email}`} />
            <Btn small variant="ghost" label="Transferir" icon={<ArrowRightLeft size={14} color={C.brandPrimary} />} onPress={() => setTransfer({ from: u, to: "" })} testID={`user-transfer-${u.email}`} />
            {!["ADMIN", "GERENTE_ADM"].includes(u.role) && <Btn small variant="ghost" label="Clonar →" onPress={() => setLevar({ id: u.id, nome: u.name })} testID={`user-clonar-${u.email}`} />}
          </View>
          <ExcluirUsuario u={u} onDone={load} />
        </View>
      ))}
      <UserSheet mudou={load} open={dlg.open} initial={dlg.initial} users={users} meta={meta} onSaved={(d: any) => setCred(d)} onClose={(ok: boolean) => { setDlg({ open: false, initial: null }); if (ok) load(); }} />
      <Sheet visible={!!cred} onClose={() => setCred(null)} title="Acesso criado" testID="cred-dialog">
        <P>{cred?.email_sent ? "Enviamos ao usuário um e-mail com o link para definir a senha." : "Não foi possível enviar o e-mail agora; entregue a senha provisória ao usuário."}</P>
        <View style={st.pwBox}><Text style={st.k}>Senha provisória (troca obrigatória no 1º acesso)</Text><Text style={st.pw} selectable testID="cred-temp-password">{cred?.temp_password}</Text></View>
        {cred && <EnviarAcessoBtn cred={cred} />}
      </Sheet>
      <Sheet visible={!!transfer} onClose={() => setTransfer(null)} title={`Transferir clientes/leads de ${transfer?.from?.name || ""}`} testID="transfer-dialog">
        <Select label="Para" value={transfer?.to} onChange={(v) => setTransfer((t: any) => ({ ...t, to: v }))} options={users.filter((u: any) => u.active && u.id !== transfer?.from?.id).map((u: any) => ({ value: u.id, label: u.name }))} testID="transfer-to-select" />
        <Btn label="Transferir" onPress={doTransfer} disabled={!transfer?.to} testID="transfer-confirm-btn" />
      </Sheet>
    </Screen>
  );
}

const st = StyleSheet.create({
  card: { backgroundColor: C.surfaceSecondary, borderRadius: 16, borderWidth: 1, borderColor: C.border, padding: 14, gap: 4 },
  pend: { backgroundColor: "#FFFFFF", borderRadius: 12, padding: 10, gap: 4 },
  n: { fontFamily: F.bodyBold, fontSize: 15, color: C.onSurface },
  m: { fontFamily: F.body, fontSize: 12, color: C.muted },
  role: { fontFamily: F.bodyBold, fontSize: 11, color: C.onBrandTertiary, backgroundColor: C.brandTertiary, borderRadius: 999, paddingHorizontal: 8, paddingVertical: 3, overflow: "hidden" },
  pwBox: { backgroundColor: C.surfaceTertiary, borderRadius: 14, padding: 14, gap: 4 },
  k: { fontFamily: F.bodyBold, fontSize: 10, textTransform: "uppercase", color: C.muted },
  pw: { fontFamily: "monospace", fontSize: 20, fontWeight: "700", color: C.onSurface },
});
