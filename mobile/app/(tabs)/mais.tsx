import { Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import { Activity, BellRing, CalendarClock, CalendarDays, ChevronRight, FileSpreadsheet, Home, Inbox, KeyRound, LogOut, MapPinned, Send, Settings, Shuffle, UserCog, UserRound, Users } from "lucide-react-native";
import { useAuth } from "@/src/auth";
import { api, errMsg } from "@/src/api";
import { registerPush } from "@/src/push";
import { toast } from "@/src/toast";
import { C, F } from "@/src/theme";
import { Screen, s } from "@/src/ui";

const NAV = [
  { to: "/leads", label: "Leads", icon: Inbox, perm: ["leads.gerenciar", "leads.ver"] },
  { to: "/agenda", label: "Agenda", icon: CalendarDays, perm: "agenda.ver" },
  { to: "/roleta", label: "Roleta", icon: Shuffle, perm: "roleta.gerenciar" },
  { to: "/solicitacoes", label: "Solicitações", icon: Send, perm: ["solicitacoes.atender", "orcamento.solicitar"] },
  { to: "/reservas", label: "Reservas", icon: CalendarClock, perm: "reserva.criar" },
  { to: "/imoveis", label: "Imóveis de terceiros", icon: Home, perm: "imoveis.ver" },
  { to: "/pessoas?tipo=cliente", label: "Clientes", icon: Users, perm: "pessoas.ver", id: "clientes" },
  { to: "/pessoas?tipo=proprietario", label: "Proprietários", icon: UserRound, perm: "pessoas.ver", id: "proprietarios" },
  { to: "/loteamentos", label: "Loteamentos", icon: MapPinned, perm: "loteamentos.ver" },
  { to: "/atividades", label: "Atividades", icon: Activity, perm: "notificacoes.ver" },
  { to: "/equipe", label: "Minha equipe", icon: KeyRound, perm: ["usuarios.resetar_senha", "equipe.editar"] },
  { to: "/tabelas", label: "Tabelas de preços", icon: FileSpreadsheet, perm: "tabelas.gerenciar", admin: true },
  { to: "/usuarios", label: "Usuários e aprovações", icon: UserCog, perm: "usuarios.gerenciar", admin: true },
  { to: "/configuracoes", label: "Configurações", icon: Settings, perm: "config.gerenciar", admin: true },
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
  const items = NAV.filter((n: any) => [].concat(n.perm).some(can));
  const ativar = async () => {
    try { await registerPush(true); await api.post("/push/test"); toast.success("Notificações ativadas neste dispositivo"); } catch (e) { toast.error(errMsg(e)); }
  };
  const group = (admin: boolean) => items.filter((n) => !!n.admin === admin);
  const id = (n: any) => n.id || n.to.replace("/", "");
  return (
    <Screen title="Menu" sub={`${user?.name} · ${meta?.role_label?.[user?.role] || user?.role}`} testID="mais-page">
      <View style={st.group}>{group(false).map((n) => <Item key={n.to} label={n.label} Icon={n.icon} onPress={() => router.push(n.to as any)} testID={`nav-${id(n)}`} />)}</View>
      {group(true).length > 0 && <Text style={s.label}>Administração</Text>}
      {group(true).length > 0 && <View style={st.group}>{group(true).map((n) => <Item key={n.to} label={n.label} Icon={n.icon} onPress={() => router.push(n.to as any)} testID={`nav-${id(n)}`} />)}</View>}
      <Text style={s.label}>Conta</Text>
      <View style={st.group}>
        <Item label="Meu perfil" Icon={UserRound} onPress={() => router.push("/perfil")} testID="nav-meu-perfil" />
        <Item label="Ativar avisos no celular" Icon={BellRing} onPress={ativar} testID="push-toggle-btn" />
        <Item label="Sair" Icon={LogOut} onPress={logout} testID="logout-btn" danger />
      </View>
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
