import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { Image } from "expo-image";
import { Check } from "lucide-react-native";
import { api, errMsg, fileUrl, upload } from "@/src/api";
import { useAuth } from "@/src/auth";
import { pickFile } from "@/src/pick";
import { C } from "@/src/theme";
import { Btn, Card, Chip, Chips, H, Input, Loading, P, Screen, Select, Toggle, s } from "@/src/ui";
import { toast } from "@/src/toast";
import { Estrutura, LeadsCfg, Mensagens } from "@/src/components/ConfigExtra";

function useSetting(key: string): [any, (v: any) => void, (b?: any) => Promise<void>, () => void] {
  const [v, setV] = useState<any>(null);
  const load = () => { api.get(`/settings/${key}`).then(setV).catch((e) => toast.error(errMsg(e))); };
  useEffect(load, []); // eslint-disable-line
  const save = async (body?: any) => { try { await api.put(`/settings/${key}`, body || v); toast.success("Configuração salva"); load(); } catch (e) { toast.error(errMsg(e)); } };
  return [v, setV, save, load];
}

function Empresa() {
  const [c, setC, save, load] = useSetting("company");
  if (!c) return <Loading />;
  const logo = async () => { try { const f = await pickFile({ pdf: false }); if (!f) return; await upload("/settings/company/logo", f); load(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card>
      {[["razao_social", "Razão social"], ["nome_fantasia", "Nome fantasia"], ["cnpj", "CNPJ"], ["creci", "CRECI jurídico"], ["email", "E-mail"], ["telefone", "Telefone"], ["endereco", "Endereço"], ["foro", "Foro"]].map(([k, l]) => (
        <Input key={k} label={l} value={c[k]} onChange={(val) => setC({ ...c, [k]: val })} testID={`company-${k}-input`} />
      ))}
      <View style={s.row}>
        {c.logo_id && <Image source={{ uri: fileUrl(c.logo_id) }} style={st.logo} contentFit="contain" />}
        <Btn small variant="ghost" label="Enviar logotipo" onPress={logo} testID="company-logo-btn" />
      </View>
      <Btn label="Salvar" onPress={() => save()} testID="company-save-btn" />
    </Card>
  );
}

function Permissoes() {
  const { meta } = useAuth();
  const [p, setP, save] = useSetting("permissions");
  const [role, setRole] = useState("GERENTE");
  if (!p || !meta) return <Loading />;
  const cur: string[] = p.roles[role] || [];
  const toggle = (perm: string) => {
    if (role === "ADMIN") return;
    const set = new Set(cur);
    if (set.has(perm)) set.delete(perm); else set.add(perm);
    setP({ roles: { ...p.roles, [role]: [...set] } });
  };
  return (
    <Card testID="perm-matrix">
      <Select label="Perfil" value={role} onChange={setRole} allowEmpty={false} options={meta.roles.map((r: string) => ({ value: r, label: meta.role_label[r] }))} testID="perm-role-select" />
      {role === "ADMIN" && <P muted>O administrador tem todas as permissões.</P>}
      {Object.entries(meta.permissions).map(([k, label]: any) => {
        const on = cur.includes(k);
        return (
          <Pressable key={k} onPress={() => toggle(k)} style={st.perm} testID={`perm-${role}-${k}`}>
            <View style={[st.box, on && st.boxOn]}>{on && <Check size={14} color="#FFFFFF" />}</View>
            <View style={s.flex}><Text style={s.p}>{label}</Text><Text style={st.key}>{k}</Text></View>
          </Pressable>
        );
      })}
      <Btn label="Salvar permissões" onPress={() => save()} testID="perm-save-btn" />
    </Card>
  );
}

function Geral() {
  const [g, setG, save] = useSetting("general");
  const [r, setR, saveR] = useSetting("regions");
  if (!g || !r) return <Loading />;
  return (
    <>
      <Card>
        <H>Reservas e aprovações</H>
        <Input label="Limite geral de reservas simultâneas por corretor" keyboardType="number-pad" value={String(g.limite_reservas_geral ?? "")} onChange={(v) => setG({ ...g, limite_reservas_geral: Number(v) })} testID="general-limite-input" />
        <Toggle label="Imóveis de terceiros exigem aprovação do gerente" value={!!g.imovel_requer_aprovacao} onChange={(v) => setG({ ...g, imovel_requer_aprovacao: v })} testID="general-imovel-aprov" />
        <Btn label="Salvar" onPress={() => save()} testID="general-save-btn" />
      </Card>
      <Card>
        <H>Regiões de atuação</H>
        <Input multiline value={r.items.join("\n")} onChange={(v) => setR({ ...r, items: v.split("\n") })} testID="regions-textarea" />
        <P muted>Uma região por linha.</P>
        <Btn label="Salvar regiões" onPress={() => saveR({ items: r.items.map((x: string) => x.trim()).filter(Boolean) })} testID="regions-save-btn" />
      </Card>
      <SessaoCfg />
    </>
  );
}

function SessaoCfg() {
  const [d, setD] = useState<string | null>(null);
  useEffect(() => { api.get("/settings/sessao").then((r) => setD(String(r.dias))).catch(() => {}); }, []);
  if (d == null) return null;
  const save = async () => { try { await api.put("/settings/sessao", { dias: Number(d) }); toast.success("Prazo salvo"); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card testID="sessao-card">
      <H>Sessão e acesso</H>
      <Input label="Prazo máximo do 'Manter conectado' (dias)" keyboardType="number-pad" value={d} onChange={setD} testID="sessao-dias-input" />
      <P muted>Depois desse prazo o usuário precisa entrar de novo com senha ou biometria. Sem “manter conectado”, a sessão acaba ao fechar o app.</P>
      <Btn label="Salvar" onPress={save} testID="sessao-save-btn" />
    </Card>
  );
}

function IA() {
  const [a, setA, save] = useSetting("ai");
  if (!a) return <Loading />;
  return (
    <Card>
      <P>As funções de IA (leitura de documentos, boletos e tabelas) usam o Claude (Anthropic). <Text style={s.bold}>{a.usando_chave_universal ? "Usando a chave universal Emergent." : "Usando a chave própria da Anthropic."}</Text></P>
      <Input label="Chave da API Anthropic (opcional)" value={a.anthropic_key} onChange={(v) => setA({ ...a, anthropic_key: v })} placeholder="sk-ant-…" autoCapitalize="none" testID="ai-key-input" />
      <Input label="Modelo" value={a.model} onChange={(v) => setA({ ...a, model: v })} autoCapitalize="none" testID="ai-model-input" />
      <Btn label="Salvar" onPress={() => save()} testID="ai-save-btn" />
      {!a.usando_chave_universal && <Btn variant="outline" label="Voltar à chave universal" onPress={() => save({ ...a, anthropic_key: "" })} testID="ai-reset-btn" />}
    </Card>
  );
}

export default function Configuracoes() {
  const [tab, setTab] = useState("empresa");
  const tabs = [["empresa", "Imobiliária"], ["perm", "Permissões"], ["geral", "Geral"], ["ia", "IA"], ["estrutura", "Estrutura da equipe"], ["mensagens", "Mensagens WhatsApp"], ["leads", "Leads e timer"]];
  return (
    <Screen back title="Configurações" sub="Dados da imobiliária, permissões por perfil, parâmetros gerais e IA." testID="config-page">
      <Chips>{tabs.map(([k, l]) => <Chip key={k} label={l} active={tab === k} onPress={() => setTab(k)} testID={`tab-${k === "perm" ? "permissoes" : k === "leads" ? "leads-cfg" : k}`} />)}</Chips>
      {tab === "empresa" && <Empresa />}
      {tab === "perm" && <Permissoes />}
      {tab === "geral" && <Geral />}
      {tab === "ia" && <IA />}
      {tab === "estrutura" && <Estrutura />}
      {tab === "mensagens" && <Mensagens />}
      {tab === "leads" && <LeadsCfg />}
    </Screen>
  );
}

const st = StyleSheet.create({
  logo: { width: 80, height: 48, borderRadius: 6, borderWidth: 1, borderColor: C.border, backgroundColor: "#FFFFFF" },
  perm: { flexDirection: "row", alignItems: "center", gap: 12, minHeight: 52, borderBottomWidth: 1, borderBottomColor: C.divider },
  box: { width: 24, height: 24, borderRadius: 6, borderWidth: 1.5, borderColor: C.borderStrong, alignItems: "center", justifyContent: "center" },
  boxOn: { backgroundColor: C.brandPrimary, borderColor: C.brandPrimary },
  key: { fontFamily: "monospace", fontSize: 10, color: C.muted },
});

