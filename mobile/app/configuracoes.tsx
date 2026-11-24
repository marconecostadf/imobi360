import { EscalaRoletaCfg } from "@/src/components/LigarEscala";
import { ImportacaoCfg } from "@/src/components/Termometro";
import { AvalCfg, FileirasCfg } from "@/src/components/RodadaAval";
import { useLocalSearchParams } from "expo-router";
import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { Check } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { C } from "@/src/theme";
import { Btn, Card, Chip, Chips, H, Input, Loading, P, Screen, Select, Toggle, s } from "@/src/ui";
import { toast } from "@/src/toast";
import { Estrutura, LeadsCfg, Mensagens } from "@/src/components/ConfigExtra";
import { LogoEmpresa } from "@/src/components/LogoEmpresa";
import { PhoneInput } from "@/src/components/PhoneInput";
import { ClonarPerfilSheet } from "@/src/components/ClonarAcesso";
import { AniversariosCfg, OrigensCfg } from "@/src/components/EquipeCfg";
import { AjudaImpressao } from "@/src/components/Impressao";
import { ModelosDoc } from "@/src/components/ModelosDoc";
import { FollowupPadraoCfg } from "@/src/components/RodadaCrm";
import { FuCanaisCfg } from "@/src/components/FuCanal";
import { LogErrosEscala } from "@/src/components/escala/ErroEscala";
import { DivisaoCfg, EnderecoFields, RegionalCfg, SessaoUnicaCfg, enderecoTexto } from "@/src/components/Rodada11b";

function useSetting(key: string): [any, (v: any) => void, (b?: any) => Promise<void>, () => void] {
  const [v, setV] = useState<any>(null);
  const load = () => { api.get(`/settings/${key}`).then(setV).catch((e) => toast.error(errMsg(e))); };
  useEffect(load, []); // eslint-disable-line
  const save = async (body?: any) => { try { await api.put(`/settings/${key}`, body || v); toast.success("Configuração salva"); load(); } catch (e) { toast.error(errMsg(e)); } };
  return [v, setV, save, load];
}

function Empresa() {
  const { user } = useAuth();
  const [c, setC, save0, load] = useSetting("company");
  if (!c) return <Loading />;
  const save = () => save0({ ...c, endereco: c.endereco_obj ? enderecoTexto(c.endereco_obj) : c.endereco });
  return (
    <Card>
      {[["razao_social", "Razão social"], ["nome_fantasia", "Nome fantasia"], ["cnpj", "CNPJ"], ["creci", "CRECI jurídico"], ["email", "E-mail"], ["site", "Site"], ["foro", "Foro"]].map(([k, l]) => (
        <Input key={k} label={l} value={c[k]} onChange={(val) => setC({ ...c, [k]: val })} testID={`company-${k}-input`} />
      ))}
      <PhoneInput label="Telefone" value={c.telefone} onChange={(v) => setC({ ...c, telefone: v })} testID="company-telefone-input" />
      <PhoneInput label="WhatsApp" value={c.whatsapp} onChange={(v) => setC({ ...c, whatsapp: v })} testID="company-whatsapp-input" />
      <H>Endereço completo</H>
      <EnderecoFields v={c.endereco_obj || { pais: "Brasil" }} set={(e) => setC({ ...c, endereco_obj: e })} testID="company-end" />
      {!!c.endereco && <P muted testID="company-endereco-atual">Em uso: {c.endereco}</P>}
      {user?.role === "ADMIN" && <LogoEmpresa logoId={c.logo_id} onChange={load} />}
      <Btn label="Salvar" onPress={() => save()} testID="company-save-btn" />
    </Card>
  );
}

function Permissoes() {
  const { meta } = useAuth();
  const [p, setP, save] = useSetting("permissions");
  const [role, setRole] = useState("GERENTE");
  const [clone, setClone] = useState(false);
  if (!p || !meta) return <Loading />;
  const cur: string[] = p.roles[role] || [];
  const toggle = (perm: string) => {
    if (role === "ADMIN") return;
    const set = new Set(cur);
    if (set.has(perm)) set.delete(perm); else set.add(perm);
    setP({ ...p, roles: { ...p.roles, [role]: [...set] } });
  };
  return (
    <Card testID="perm-matrix">
      <Select label="Perfil" value={role} onChange={setRole} allowEmpty={false} options={meta.roles.map((r: string) => ({ value: r, label: meta.role_label[r] }))} testID="perm-role-select" />
      {role === "ADMIN" && <P muted>O administrador tem todas as permissões.</P>}
      {!["ADMIN", "GERENTE_ADM"].includes(role) && <Btn small variant="outline" label={`Clonar ${meta.role_label[role]} → perfil novo`} onPress={() => setClone(true)} testID={`perfil-clonar-${role}`} />}
      {clone && <ClonarPerfilSheet origem={role} nome={meta.role_label[role]} onClose={() => setClone(false)} />}
      {(p.perfis || []).length > 0 && <P muted>Perfis personalizados: {(p.perfis || []).map((x: any) => x.nome).join(", ")} (edite e leve para usuários pela versão web).</P>}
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
        <Toggle label="Exigir aprovação do gerente para publicar imóvel de terceiros" value={!!g.imovel_requer_aprovacao} onChange={(v) => setG({ ...g, imovel_requer_aprovacao: v })} testID="general-imovel-aprov" />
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

function AlertasPlantaoCfg() {
  const [c, setC] = useState<any>(null);
  useEffect(() => { api.get("/config/alertas-plantao").then((r) => setC({ lembrete_min: String(r.lembrete_min), espera_min: String(r.espera_min) })).catch(() => {}); }, []);
  if (!c) return null;
  const save = async () => { try { await api.put("/config/alertas-plantao", { lembrete_min: Number(c.lembrete_min), espera_min: Number(c.espera_min) }); toast.success("Tempos dos alertas salvos"); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <Card testID="alertas-plantao-config">
      <H>Alertas do plantão e dos leads aguardando</H>
      <Input label="Lembrar o corretor antes do plantão (min)" keyboardType="number-pad" value={c.lembrete_min} onChange={(v) => setC({ ...c, lembrete_min: v })} testID="cfg-lembrete-min" />
      <Input label="Alarme de lead aguardando: avisar a cada (min)" keyboardType="number-pad" value={c.espera_min} onChange={(v) => setC({ ...c, espera_min: v })} testID="cfg-espera-min" />
      <P muted>Enquanto o lead não for distribuído, o gerente/administrador recebe o alarme de novo a cada intervalo. Entre 5 e 240 minutos.</P>
      <Btn label="Salvar" onPress={save} testID="cfg-alertas-save" />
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
  const { can } = useAuth();
  const total = can("config.gerenciar");
  const sp = useLocalSearchParams<{ aba?: string }>();
  const [tab, setTab] = useState(sp.aba || (total ? "empresa" : "origens"));
  const tabs0 = (total ? [["empresa", "Imobiliária"], ["perm", "Permissões"], ["geral", "Geral"], ["ia", "IA"], ["estrutura", "Estrutura da equipe"], ["mensagens", "Mensagens WhatsApp"], ["leads", "Leads e timer"], ["comissao", "Divisão da comissão"], ["regional", "Regional"], ["sessoes", "Sessões"], ["erros_escala", "Log de erros – Escalas"]] : []).concat([["origens", "Origens do Lead"], ["aniversarios", "Aniversários da equipe"], ["impressao", "Impressão"]]);
  const tabs1 = can("modelos_doc.editar") ? [...tabs0, ["modelos", "Modelos de documentos"]] : tabs0;
  const tabs2 = can("followup.config") || can("followup.equipe") || can("followup.canais_config") ? [...tabs1, ["followup", "Follow-up padrão"]] : tabs1;
  const tabs3 = can("avaliacoes.config") ? [...tabs2, ["avaliacoes", "Avaliações"]] : tabs2;
  const tabs4 = can("crm.fileiras") ? [...tabs3, ["fileiras", "Fileiras do Kanban"]] : tabs3;
  const tabs5 = can("importacao.config") ? [...tabs4, ["importacao", "Importação e termômetro"]] : tabs4;
  const tabs = can("roleta.escala_config") ? [...tabs5, ["roleta_escala", "Roleta ligada à escala"]] : tabs5;
  return (
    <Screen back title="Configurações" sub="Dados da imobiliária, permissões por perfil, parâmetros gerais e IA." testID="config-page">
      <Chips>{tabs.map(([k, l]) => <Chip key={k} label={l} active={tab === k} onPress={() => setTab(k)} testID={`tab-${k === "perm" ? "permissoes" : k === "leads" ? "leads-cfg" : k}`} />)}</Chips>
      {tab === "empresa" && <Empresa />}
      {tab === "perm" && <Permissoes />}
      {tab === "geral" && <Geral />}
      {tab === "ia" && <IA />}
      {tab === "estrutura" && <Estrutura />}
      {tab === "mensagens" && <Mensagens />}
      {tab === "leads" && <><LeadsCfg /><AlertasPlantaoCfg /></>}
      {tab === "comissao" && <DivisaoCfg />}
      {tab === "regional" && <RegionalCfg />}
      {tab === "sessoes" && <SessaoUnicaCfg />}
      {tab === "impressao" && <Card><AjudaImpressao /></Card>}
      {tab === "modelos" && <ModelosDoc />}
      {tab === "origens" && <OrigensCfg />}
      {tab === "aniversarios" && <AniversariosCfg />}
      {tab === "erros_escala" && <LogErrosEscala />}
      {tab === "followup" && <>{(can("followup.config") || can("followup.equipe")) && <FollowupPadraoCfg />}<FuCanaisCfg /></>}
      {tab === "avaliacoes" && <AvalCfg />}
      {tab === "fileiras" && <FileirasCfg />}
      {tab === "importacao" && <ImportacaoCfg />}
      {tab === "roleta_escala" && <EscalaRoletaCfg />}
    </Screen>
  );
}

const st = StyleSheet.create({
  perm: { flexDirection: "row", alignItems: "center", gap: 12, minHeight: 52, borderBottomWidth: 1, borderBottomColor: C.divider },
  box: { width: 24, height: 24, borderRadius: 6, borderWidth: 1.5, borderColor: C.borderStrong, alignItems: "center", justifyContent: "center" },
  boxOn: { backgroundColor: C.brandPrimary, borderColor: C.brandPrimary },
  key: { fontFamily: "monospace", fontSize: 10, color: C.muted },
});

