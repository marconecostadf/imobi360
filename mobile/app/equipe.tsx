import { useState } from "react";
import { StyleSheet, Text, View } from "react-native";
import { Copy, KeyRound, Pencil, Plus } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { copy, useLoad } from "@/src/hooks";
import { maskPhone } from "@/src/format";
import { produtoResumo, useProdutos } from "@/src/leads";
import { CadastroCorretor } from "@/src/components/CadastroCorretor";
import { EnviarAcessoBtn } from "@/src/components/WhatsAcesso";
import { C, F } from "@/src/theme";
import { Btn, Empty, Input, Loading, P, Screen, Select, Sheet, confirm, s } from "@/src/ui";
import { toast } from "@/src/toast";

export default function Equipe() {
  const { user, meta, can } = useAuth();
  const produtos = useProdutos();
  const [users, load] = useLoad(async () => ((await api.get("/users")) || []).filter((u: any) => u.id !== user?.id && u.role !== "ADMIN" && !u.pending && !u.recusado), [user?.id]);
  const [res, setRes] = useState<any>(null);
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
      {can("equipe.editar") && <Btn label="Novo usuário" icon={<Plus size={18} color={C.onBrandPrimary} />} onPress={() => { setNf({ email: "", role: "CORRETOR", superior_id: "" }); setNovo(true); }} testID="equipe-novo-btn" />}
      {!users ? <Loading /> : users.length === 0 ? <Empty>Nenhum usuário na sua equipe.</Empty> : users.map((u: any) => (
        <View key={u.id} style={st.card} testID={`equipe-row-${u.email}`}>
          <View style={[s.row, { flexWrap: "wrap" }]}>
            <Text style={st.n}>{u.name}</Text>
            {(u.cadastro_completo === false || !u.endereco) && <Text style={st.inc} testID={`equipe-incompleto-${u.email}`}>cadastro incompleto</Text>}
          </View>
          <Text style={st.m}>{meta?.role_label?.[u.role]} · {u.email} · {maskPhone(u.phone)}{u.creci ? ` · CRECI ${u.creci}` : ""}</Text>
          <Text style={st.m} testID={`equipe-produto-${u.email}`}>{produtoResumo(u.produto, produtos)}</Text>
          <View style={s.row}>
            {can("equipe.editar") && <Btn small variant="outline" style={s.flex} label="Editar cadastro" icon={<Pencil size={14} color={C.onSurface} />} onPress={() => setEdit(u)} testID={`equipe-edit-${u.email}`} />}
            {can("usuarios.resetar_senha") && <Btn small variant="outline" style={s.flex} label="Resetar senha" icon={<KeyRound size={14} color={C.onSurface} />} onPress={() => reset(u)} disabled={!u.active} testID={`equipe-reset-${u.email}`} />}
          </View>
        </View>
      ))}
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
        {edit && <CadastroCorretor user={edit} onSave={async (d) => { await api.put(`/equipe/${edit.id}/cadastro`, d); toast.success("Cadastro atualizado"); setEdit(null); load(); }} />}
      </Sheet>
      <Sheet visible={!!res} onClose={() => setRes(null)} title={`Senha provisória de ${res?.name || ""}`} testID="equipe-reset-dialog">
        <View style={st.pwBox}>
          <Text style={st.pw} testID="equipe-temp-password" selectable>{res?.temp_password}</Text>
          <Btn small variant="outline" label="Copiar" icon={<Copy size={14} color={C.onSurface} />} onPress={() => copy(res.temp_password, "Copiada")} testID="equipe-copy-btn" />
        </View>
        <EnviarAcessoBtn cred={res} />
        <P muted>No primeiro login com esta senha, a troca é obrigatória.</P>
      </Sheet>
    </Screen>
  );
}

const st = StyleSheet.create({
  card: { gap: 6, backgroundColor: C.surfaceSecondary, borderRadius: 16, borderWidth: 1, borderColor: C.border, padding: 14 },
  inc: { fontFamily: F.bodyBold, fontSize: 10, color: "#92400E", backgroundColor: "#FEF3C7", borderRadius: 999, paddingHorizontal: 8, paddingVertical: 2, overflow: "hidden" },
  n: { fontFamily: F.bodyBold, fontSize: 15, color: C.onSurface },
  m: { fontFamily: F.body, fontSize: 12, color: C.muted },
  pwBox: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", backgroundColor: C.surfaceTertiary, borderRadius: 14, padding: 14, gap: 10 },
  pw: { fontFamily: "monospace", fontSize: 20, fontWeight: "700", color: C.onSurface, flexShrink: 1 },
});
