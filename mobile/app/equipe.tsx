import { useState } from "react";
import { PhoneInput } from "@/src/components/PhoneInput";
import { StyleSheet, Text, View } from "react-native";
import { Copy, KeyRound, Pencil, Plus } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { copy, useLoad } from "@/src/hooks";
import { maskPhone } from "@/src/format";
import { produtoResumo, useProdutos } from "@/src/leads";
import { CadastroCorretor } from "@/src/components/CadastroCorretor";
import { Restricoes } from "@/src/components/escala/Regras";
import { ContaVinculada } from "@/src/components/ContaVinculada";
import { EnviarAcessoBtn } from "@/src/components/WhatsAcesso";
import { DescontoEspecialPessoa } from "@/src/components/DescontoEspecialPessoa";
import { ExcluirUsuario } from "@/src/components/ExcluirUsuario";
import { EquipeAcessos } from "@/src/components/EquipeAcessos";
import { C, F } from "@/src/theme";
import { Btn, Chip, Empty, Input, Loading, P, Screen, Select, Sheet, confirm, s } from "@/src/ui";
import { toast } from "@/src/toast";
import { DiagnosticoEscala } from "@/src/components/DiagnosticoEscala";

const PERFIS = ["Todos", "Loteamento", "Apartamento", "Casa", "Usados", "Chácara", "Fazenda"];

/** Perfil de atendimento (tipos de imóvel) + "Gerar acesso" (só com e-mail e WhatsApp preenchidos). */
function AcessoPerfil({ u, onDone }: { u: any; onDone: (cred?: any) => void }) {
  const [perfil, setPerfil] = useState<string[]>(u.perfil_atendimento || ["Todos"]);
  const [c, setC] = useState({ email: (u.email || "").endsWith("@sem-email.local") ? "" : u.email || "", phone: u.phone || "" });
  const tog = (t: string) => setPerfil((p) => (t === "Todos" ? ["Todos"] : p.includes(t) ? p.filter((x) => x !== t) : [...p.filter((x) => x !== "Todos"), t]));
  return (
    <View style={{ gap: 10 }}>
      <Text style={s.label}>Perfil de atendimento (tipos de imóvel)</Text>
      <View style={[s.row, { flexWrap: "wrap" }]} testID="equipe-perfil-atendimento">
        {PERFIS.map((t) => <Chip key={t} label={t} active={perfil.includes(t)} onPress={() => tog(t)} testID={`perfil-${t}`} />)}
      </View>
      <Btn small label="Salvar perfil" onPress={async () => { try { await api.put(`/equipe/${u.id}/perfil-atendimento`, { perfil }); toast.success("Perfil de atendimento salvo"); onDone(); } catch (e) { toast.error(errMsg(e)); } }} testID="equipe-perfil-salvar" />
      {(u.acesso_pendente || !u.email) && (
        <View style={st.acesso} testID="equipe-acesso-box">
          <Text style={[s.p, s.bold]}>Gerar acesso (exige e-mail e WhatsApp)</Text>
          <Input label="E-mail" value={c.email} onChange={(v) => setC({ ...c, email: v })} keyboardType="email-address" autoCapitalize="none" testID="equipe-acesso-email" />
          <PhoneInput label="WhatsApp" value={c.phone} onChange={(v) => setC({ ...c, phone: v })} testID="equipe-acesso-phone" />
          <Btn small label="Gerar acesso" disabled={!c.email || c.phone.replace(/\D/g, "").length < 10} onPress={async () => { try { onDone(await api.post(`/equipe/${u.id}/gerar-acesso`, { ...c, phone: c.phone.replace(/\D/g, "") })); } catch (e) { toast.error(errMsg(e)); } }} testID="equipe-gerar-acesso" />
        </View>
      )}
    </View>
  );
}

export default function Equipe() {
  const { user, meta, can } = useAuth();
  const [aba, setAba] = useState("equipe");
  const produtos = useProdutos();
  const [users, load] = useLoad(async () => ((await api.get("/users")) || []).filter((u: any) => u.id !== user?.id && u.role !== "ADMIN" && !u.pending && !u.recusado), [user?.id]);
  const [res, setRes] = useState<any>(null);
  const [diag, setDiag] = useState<any>(null);
  const [edit, setEdit] = useState<any>(null);
  const [novo, setNovo] = useState(false);
  const [nf, setNf] = useState({ email: "", role: "CORRETOR", superior_id: "" });
  const reset = async (u: any) => {
    if (!(await confirm("Resetar senha", `Gerar senha provisória para ${u.name}? A senha atual deixará de funcionar.`))) return;
    try { const d = await api.post(`/users/${u.id}/reset-senha`); setRes({ ...d, id: u.id, name: d.name || u.name, email: d.email || u.email, phone: d.phone || u.phone }); } catch (e) { toast.error(errMsg(e)); }
  };
  const roles = (meta?.roles_ativos || []).filter((r: string) => r !== "ADMIN" && (r !== "GERENTE" || user?.role === "ADMIN"));
  const sups = [user, ...(users || [])].filter((u: any) => u && u.active !== false && ["ADMIN", "GERENTE", "SUPERVISOR"].includes(u.role) && (meta?.roles_ativos || []).includes(u.role) && (u.id !== user?.id || user?.role !== "ADMIN"));
  return (
    <Screen back title="Minha equipe" sub="Atualize o cadastro dos corretores (CPF, endereço, CRECI e produto) e gere senhas provisórias." onRefresh={load} testID="equipe-page">
      {can("usuarios.gerenciar") && <View style={s.row}><Chip label="Equipe" active={aba === "equipe"} onPress={() => setAba("equipe")} testID="equipe-aba-equipe" /><Chip label="Acessos e primeiro login" active={aba === "acessos"} onPress={() => setAba("acessos")} testID="equipe-aba-acessos" /></View>}
      {aba === "acessos" ? <EquipeAcessos /> : <>
      {can("equipe.editar") && <Btn label="Novo usuário" icon={<Plus size={18} color={C.onBrandPrimary} />} onPress={() => { setNf({ email: "", role: "CORRETOR", superior_id: "" }); setNovo(true); }} testID="equipe-novo-btn" />}
      {!users ? <Loading /> : users.length === 0 ? <Empty>Nenhum usuário na sua equipe.</Empty> : users.map((u: any) => (
        <View key={u.id} style={st.card} testID={`equipe-row-${u.email || u.id}`}>
          <View style={[s.row, { flexWrap: "wrap" }]}>
            <Text style={st.n}>{u.name}</Text>
            {(u.cadastro_completo === false || !u.endereco) && <Text style={st.inc} testID={`equipe-incompleto-${u.id}`}>Cadastro incompleto</Text>}
            {!!u.incompleto_aprovado && <Text style={st.inc} testID={`equipe-aprov-incompleto-${u.id}`}>Aprovado c/ cadastro incompleto — fora da escala e da roleta</Text>}
            {u.produto?.modo === "focado" && !(u.produto.itens || []).length && <Text style={st.semProd} testID={`equipe-sem-produtos-${u.id}`}>Focado sem produtos — não recebe leads</Text>}
            {u.acesso_pendente && <Text style={st.semAcesso} testID={`equipe-sem-acesso-${u.id}`}>sem acesso</Text>}
          </View>
          <Text style={st.m}>{meta?.role_label?.[u.role]} · {u.acesso_pendente ? "sem e-mail" : u.email} · {maskPhone(u.phone)}{u.creci ? ` · CRECI ${u.creci}` : ""}</Text>
          <Text style={st.m} testID={`equipe-produto-${u.id}`}>{produtoResumo(u.produto, produtos)} · Perfil: {(u.perfil_atendimento || ["Todos"]).join(", ")}</Text>
          <View style={s.row}>
            {can("equipe.editar") && <Btn small variant="outline" style={s.flex} label={u.cadastro_completo === false || !u.endereco ? "Completar cadastro" : "Editar cadastro"} icon={<Pencil size={14} color={C.onSurface} />} onPress={() => setEdit(u)} testID={`equipe-edit-${u.email || u.id}`} />}
            {can("usuarios.resetar_senha") && !u.acesso_pendente && <Btn small variant="outline" style={s.flex} label="Resetar senha" icon={<KeyRound size={14} color={C.onSurface} />} onPress={() => reset(u)} disabled={!u.active} testID={`equipe-reset-${u.email || u.id}`} />}
          </View>
          {can("usuarios.gerenciar") && <Btn small variant="ghost" label="Diagnosticar (escala)" onPress={() => setDiag(u)} testID={`equipe-diag-${u.id}`} style={{ alignSelf: "flex-start" }} />}
          <ExcluirUsuario u={u} onDone={load} />
        </View>
      ))}
      {diag && <DiagnosticoEscala u={diag} onClose={() => setDiag(null)} />}
      <Sheet visible={novo} onClose={() => setNovo(false)} title="Novo usuário da equipe" testID="equipe-novo-dialog">
        <Input label="E-mail (login)" value={nf.email} onChange={(v) => setNf({ ...nf, email: v })} keyboardType="email-address" autoCapitalize="none" testID="equipe-novo-email" />
        <Select label="Perfil" value={nf.role} onChange={(v) => setNf({ ...nf, role: v })} allowEmpty={false} options={roles.map((r: string) => ({ value: r, label: meta?.role_label?.[r] || r }))} testID="equipe-novo-role" />
        <Select label={nf.role === "SDR" ? "Gerente responsável" : "Superior"} value={nf.superior_id} onChange={(v) => setNf({ ...nf, superior_id: v })} placeholder={user?.role === "ADMIN" ? "Nenhum" : "Eu"}
          options={sups.map((u: any) => ({ value: u.id, label: `${u.name} (${meta?.role_label?.[u.role] || u.role})` }))} testID="equipe-novo-superior" />
        <CadastroCorretor user={{}} sdr={nf.role === "SDR"} submitLabel="Cadastrar e gerar acesso" onSave={async (d) => {
          const r = await api.post("/equipe/usuarios", { ...d, ...nf, email: nf.email.trim(), superior_id: nf.superior_id || null });
          toast.success(r.email_sent ? "Acesso criado e enviado por e-mail" : "Acesso criado"); setNovo(false); setRes(r); load();
        }} />
      </Sheet>
      <Sheet visible={!!edit} onClose={() => setEdit(null)} title={`Cadastro de ${edit?.name || ""}`} testID="equipe-edit-dialog">
        {edit && <DescontoEspecialPessoa key={edit.id} u={edit} onDone={load} />}
        {edit && <AcessoPerfil u={edit} onDone={(cred) => { setEdit(null); load(); if (cred?.temp_password) { setRes({ ...cred, name: cred.name || edit.name }); toast.success("Acesso gerado"); } }} />}
        {edit && <CadastroCorretor user={edit} comPix onSave={async (d) => { await api.put(`/equipe/${edit.id}/cadastro`, d); toast.success("Cadastro salvo com sucesso"); setEdit(null); load(); }} />}
        {edit && <ContaVinculada key={edit.id} uid={edit.id} onAbrir={(id: string) => { const o = (users || []).find((x: any) => x.id === id); if (o) setEdit(o); else toast.info("Conta vinculada fora da sua equipe (abra em Usuários)"); }} />}
        {edit && (can("escala.gerenciar") || can("escala.indisponibilidades")) && <Restricoes corretorId={edit.id} />}
      </Sheet>
      <Sheet visible={!!res} onClose={() => setRes(null)} title={`Senha provisória de ${res?.name || ""}`} testID="equipe-reset-dialog">
        <View style={st.pwBox}>
          <Text style={st.pw} testID="equipe-temp-password" selectable>{res?.temp_password}</Text>
          <Btn small variant="outline" label="Copiar" icon={<Copy size={14} color={C.onSurface} />} onPress={() => copy(res.temp_password, "Copiada")} testID="equipe-copy-btn" />
        </View>
        <EnviarAcessoBtn cred={res} />
        <P muted>No primeiro login com esta senha, a troca é obrigatória.</P>
      </Sheet>
      </>}
    </Screen>
  );
}

const st = StyleSheet.create({
  card: { gap: 6, backgroundColor: C.surfaceSecondary, borderRadius: 16, borderWidth: 1, borderColor: C.border, padding: 14 },
  inc: { fontFamily: F.bodyBold, fontSize: 10, color: "#92400E", backgroundColor: "#FEF3C7", borderRadius: 999, paddingHorizontal: 8, paddingVertical: 2, overflow: "hidden" },
  semProd: { fontFamily: F.bodyBold, fontSize: 10, color: "#991B1B", backgroundColor: "#FEE2E2", borderRadius: 999, paddingHorizontal: 8, paddingVertical: 2, overflow: "hidden" },
  semAcesso: { fontFamily: F.bodyBold, fontSize: 10, color: C.onSurface, backgroundColor: "#E2E8F0", borderRadius: 999, paddingHorizontal: 8, paddingVertical: 2, overflow: "hidden" },
  acesso: { gap: 8, borderWidth: 1, borderColor: "#FCD34D", backgroundColor: "#FFFBEB", borderRadius: 12, padding: 12 },
  n: { fontFamily: F.bodyBold, fontSize: 15, color: C.onSurface },
  m: { fontFamily: F.body, fontSize: 12, color: C.muted },
  pwBox: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", backgroundColor: C.surfaceTertiary, borderRadius: 14, padding: 14, gap: 10 },
  pw: { fontFamily: "monospace", fontSize: 20, fontWeight: "700", color: C.onSurface, flexShrink: 1 },
});
