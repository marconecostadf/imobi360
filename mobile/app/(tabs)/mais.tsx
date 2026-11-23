import { comMarca } from "@/src/marca";
import { useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import { APP_VERSAO } from "@/src/versao";
import { ClipboardCheck, Activity, Building2, BadgeCheck, Calculator, Info, CalendarClock, CalendarRange, CalendarDays, ChevronRight, Columns3, FileSignature, FileSpreadsheet, Home, Inbox, KeyRound, LogOut, MapPinned, Send, Settings, Shuffle, UserCog, UserRound, Users, Smartphone, RefreshCw } from "lucide-react-native";
import { useAuth } from "@/src/auth";
import { PushItem } from "@/src/components/PushItem";
import { C, F } from "@/src/theme";
import { AtualizarVersaoSheet } from "@/src/components/AtualizarVersao";
import { Screen, s } from "@/src/ui";

const NAV = [
  { to: "/leads", label: "Leads", icon: Inbox, perm: ["leads.gerenciar", "leads.ver"] },
  { to: "/agenda", label: "Agenda", icon: CalendarDays, perm: "agenda.ver" },
  { to: "/escala", label: "Escala de plantões", icon: CalendarRange, perm: "escala.ver" },
  { to: "/roleta", label: "Roleta", icon: Shuffle, perm: ["roleta.gerenciar", "roleta.plantao", "roleta.ordem"] },
  { to: "/solicitacoes", label: "Solicitações", icon: Send, perm: ["solicitacoes.atender", "orcamento.solicitar"] },
  { to: "/reservas", label: "Reservas", icon: CalendarClock, perm: "reserva.criar" },
  { to: "/imoveis", label: "Imóveis de terceiros", icon: Home, perm: "imoveis.ver" },
  { to: "/pessoas", label: "Clientes e Proprietários", icon: Users, perm: "pessoas.ver", id: "pessoas" },
  { to: "/autocadastros", label: "Autocadastros", icon: Send, perm: "pessoas.editar", id: "autocadastros" },
  { to: "/meu-crm", label: "Meu CRM", icon: Columns3, perm: ["leads.gerenciar", "leads.ver"], id: "meu-crm" },
  { to: "/avaliacoes", label: "Avaliações", icon: ClipboardCheck, perm: ["leads.gerenciar", "leads.ver"], id: "avaliacoes" },
  { to: "/chaves", label: "Chaves e Materiais", icon: KeyRound, perm: ["chaves.retirar", "chaves.controle", "materiais.retirar", "materiais.controle"], id: "chaves" },
  { to: "/leads-descarte", label: "Leads para descarte", icon: Columns3, perm: ["leads.gerenciar"], roles: ["GERENTE", "ADMIN"], id: "leads-descarte" },
  { to: "/loteamentos", label: "Produtos", icon: MapPinned, perm: "loteamentos.ver" },
  { to: "/atividades", label: "Atividades", icon: Activity, perm: "notificacoes.ver" },
  { to: "/aprovacoes-usuarios", label: "Aprovações de usuários", icon: BadgeCheck, perm: "usuarios.aprovar" },
  { to: "/minhas-vendas", label: "Minhas Vendas", icon: FileSignature, perm: "vendas.minhas" },
  { to: "/meu-extrato", label: "Meus Boletos e Comissões", icon: Calculator, perm: "vendas.minhas" },
  { to: "/boletos", label: "Boletos a Gerar", icon: FileSpreadsheet, perm: ["boletos.solicitar", "boletos.aprovar"] },
  { to: "/contas-a-pagar", label: "Contas a Pagar – Comissões", icon: Calculator, perm: "comissoes.gerenciar" },
  { to: "/mensagens?publico=equipe", label: "Mensagens para a Equipe", icon: Activity, perm: "mensagens.equipe" },
  { to: "/mensagens?publico=clientes", label: "Mensagens para Clientes", icon: Activity, perm: "mensagens.clientes" },
  { to: "/extracao?base=clientes", label: "Extração de Clientes", icon: FileSpreadsheet, perm: "extracao.usar", hideFor: ["SDR", "CORRETOR"] },
  { to: "/extracao?base=leads", label: "Extração de Leads", icon: FileSpreadsheet, perm: "extracao.usar" },
  { to: "/equipe", label: "Minha equipe", icon: KeyRound, perm: ["usuarios.resetar_senha", "equipe.editar", "usuarios.gerenciar"] },
  { to: "/celulares", label: "Celulares registrados", icon: Smartphone, perm: ["integracoes.gerenciar", "equipe.editar"] },
  { to: "/tabelas", label: "Tabelas de preços", icon: FileSpreadsheet, perm: "tabelas.gerenciar", admin: true },
  { to: "/usuarios", label: "Usuários e aprovações", icon: UserCog, perm: "usuarios.gerenciar", admin: true },
  { to: "/configuracoes", label: "Configurações", icon: Settings, perm: ["config.gerenciar", "config.equipe"], admin: true },
  { to: "/imobiliarias", label: "Imobiliárias", icon: Building2, perm: [], admin: true, dono: true },
];

const Item = ({ label, Icon, onPress, testID, danger }: any) => (
  <Pressable onPress={onPress} testID={testID} style={({ pressed }) => [st.item, pressed && st.pressed]}>
    <View style={[st.ic, danger && { backgroundColor: C.errorSoft }]}><Icon size={19} color={danger ? C.error : C.brandPrimary} /></View>
    <Text style={[st.lbl, danger && { color: C.error }]}>{label}</Text>
    <ChevronRight size={18} color={C.muted} />
  </Pressable>
);

export default function Mais() {
  const { can, logout, user, meta } = useAuth();
  const router = useRouter();
  const items = NAV.filter((n: any) => ([].concat(n.perm).length === 0 || [].concat(n.perm).some(can)) && (!n.dono || (user as any)?.dono_imobi360) && ![].concat(n.hideFor || []).includes(user?.role as never) && (!n.roles || n.roles.includes(user?.role)));
  const group = (admin: boolean) => items.filter((n) => !!n.admin === admin);
  const id = (n: any) => n.id || n.to.replace("/", "");
  const [atualizar, setAtualizar] = useState(false);
  return (
    <Screen title="Menu" sub={`${user?.name} · ${meta?.role_label?.[user?.role] || user?.role}`} testID="mais-page">
      <View style={st.group}>{group(false).map((n) => <Item key={n.to} label={n.label} Icon={n.icon} onPress={() => router.push(n.to as any)} testID={`nav-${id(n)}`} />)}</View>
      {group(true).length > 0 && <Text style={s.label}>Administração</Text>}
      {group(true).length > 0 && <View style={st.group}>{group(true).map((n) => <Item key={n.to} label={n.label} Icon={n.icon} onPress={() => router.push(n.to as any)} testID={`nav-${id(n)}`} />)}</View>}
      <Text style={s.label}>Conta</Text>
      <View style={st.group}>
        <Item label="Meu perfil" Icon={UserRound} onPress={() => router.push("/perfil")} testID="nav-meu-perfil" />
        <Item label="Sobre" Icon={Info} onPress={() => router.push("/sobre" as any)} testID="nav-sobre" />
        <Item label="Atualizar versão" Icon={RefreshCw} onPress={() => setAtualizar(true)} testID="nav-atualizar-versao" />
        <PushItem />
        <Item label="Sair" Icon={LogOut} onPress={logout} testID="logout-btn" danger />
      </View>
      {atualizar && <AtualizarVersaoSheet onClose={() => setAtualizar(false)} />}
      <Text style={[s.p, s.muted, { textAlign: "center", fontSize: 12 }]} testID="menu-versao">Imobi360 – {comMarca("LUH Imóveis")} · versão {APP_VERSAO}</Text>
    </Screen>
  );
}

const st = StyleSheet.create({
  group: { backgroundColor: C.surfaceSecondary, borderRadius: 18, borderWidth: 1, borderColor: C.border, overflow: "hidden" },
  item: { flexDirection: "row", alignItems: "center", gap: 12, minHeight: 56, paddingHorizontal: 14, borderBottomWidth: 1, borderBottomColor: C.divider },
  pressed: { backgroundColor: C.surfaceTertiary },
  ic: { width: 36, height: 36, borderRadius: 10, backgroundColor: C.brandTertiary, alignItems: "center", justifyContent: "center" },
  lbl: { flex: 1, fontFamily: F.bodyMed, fontSize: 15, color: C.onSurface },
});
