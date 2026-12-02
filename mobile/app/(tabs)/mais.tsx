import { comMarca } from "@/src/marca";
import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { norm } from "@/src/buscaSistema";
import { useRouter } from "expo-router";
import { APP_VERSAO } from "@/src/versao";
import { ClipboardCheck, Activity, Building2, BadgeCheck, Calculator, Info, CalendarClock, CalendarRange, CalendarDays, ChevronRight, Columns3, FileSignature, FileSpreadsheet, Home, Inbox, KeyRound, LogOut, MapPinned, Send, Settings, Shuffle, UserCog, UserRound, Users, Smartphone, RefreshCw, Search, X } from "lucide-react-native";
import { useAuth } from "@/src/auth";
import { PushItem } from "@/src/components/PushItem";
import { C, F } from "@/src/theme";
import { AtualizarVersaoSheet } from "@/src/components/AtualizarVersao";
import { Screen, s } from "@/src/ui";
import { moverItem, ordenarMenu, useArrasteRN, useOrdemMenu } from "@/src/components/MenuOrdem";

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

const Item = ({ label, Icon, onPress, testID, danger, onLongPress, onPressOut, onLayout, est }: any) => (
  <Pressable onPress={onPress} onLongPress={onLongPress} onPressOut={onPressOut} onLayout={onLayout} delayLongPress={350} testID={testID} style={({ pressed }) => [st.item, pressed && st.pressed, est]}>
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
  const [pm, salvarM] = useOrdemMenu(user?.id);
  const gOrd = ordenarMenu(["principal", "admin"], pm.app_grupos, (x) => x).filter((g) => group(g === "admin").length > 0);
  const gD = useArrasteRN(gOrd.length, (de, para) => salvarM("app_grupos", moverItem(gOrd, de, para)), 120);
  const [arrastando, setArrastando] = useState(false);
  const [filtro, setFiltro] = useState("");
  const termo = norm(filtro).trim();
  const filtrados = termo ? ordenarMenu(items, pm.app, (n: any) => n.to).filter((n: any) => norm(n.label).includes(termo)) : null;
  const personalizado = (pm.app || []).length > 0 || (pm.app_grupos || []).length > 0;
  return (
    <Screen title="Menu" sub={`${user?.name} · ${meta?.role_label?.[user?.role] || user?.role}`} testID="mais-page" scrollEnabled={!arrastando && !gD.arr}>
      <View style={st.busca} testID="menu-busca">
        <Search size={18} color={C.muted} />
        <TextInput value={filtro} onChangeText={setFiltro} placeholder="Buscar função..." placeholderTextColor={C.muted} style={st.buscaInput} autoCorrect={false} autoCapitalize="none" returnKeyType="search" testID="menu-busca-input"
          onSubmitEditing={() => { if (filtrados?.length) { router.push(filtrados[0].to as any); setFiltro(""); } }} />
        {!!filtro && <Pressable onPress={() => setFiltro("")} hitSlop={10} testID="menu-busca-limpar"><X size={18} color={C.muted} /></Pressable>}
      </View>
      {filtrados ? (
        <View style={st.group} testID="menu-busca-resultados">
          {filtrados.map((n: any) => <Item key={n.to} label={n.label} Icon={n.icon} onPress={() => { setFiltro(""); router.push(n.to as any); }} testID={`nav-${id(n)}`} />)}
          {!filtrados.length && <Text style={[s.p, s.muted, { padding: 14 }]} testID="menu-busca-vazio">Nenhuma função encontrada</Text>}
        </View>
      ) : <>
      <Text style={[s.p, s.muted, { fontSize: 12 }]} testID="menu-ordem-dica">Toque e segure um item (ou o nome do grupo) e arraste para mudar a ordem do seu menu.</Text>
      <View {...gD.pan} testID="menu-grupos">
        {gOrd.map((g, gi) => (
          <View key={g} style={[gD.arr?.de === gi && { opacity: 0.6 }, gD.arr && gD.arr.para === gi && gD.arr.de !== gi && { borderTopWidth: 3, borderTopColor: C.accent }]} testID={`menu-grupo-${g}`}>
            <Pressable onLongPress={() => gD.iniciar(gi)} onPressOut={gD.soltouSemArrastar} delayLongPress={350} testID={`menu-grupo-titulo-${g}`}>
              <Text style={s.label}>{g === "admin" ? "Administração" : "Menu principal"} ⇅</Text>
            </Pressable>
            <Grupo itens={ordenarMenu(group(g === "admin"), pm.app, (n: any) => n.to)} onSoltar={(l: string[]) => salvarM("app", ordenarMenu(items, [...l, ...(pm.app || []).filter((k: string) => !l.includes(k))], (n: any) => n.to).map((n: any) => n.to))} ir={(to: string) => router.push(to as any)} id={id} onArraste={setArrastando} />
          </View>
        ))}
      </View>
      </>}
      <Text style={s.label}>Conta</Text>
      <View style={st.group}>
        <Item label="Meu perfil" Icon={UserRound} onPress={() => router.push("/perfil")} testID="nav-meu-perfil" />
        <Item label="Sobre" Icon={Info} onPress={() => router.push("/sobre" as any)} testID="nav-sobre" />
        <Item label="Atualizar versão" Icon={RefreshCw} onPress={() => setAtualizar(true)} testID="nav-atualizar-versao" />
        <PushItem />
        {personalizado && <Item label="Restaurar ordem padrão do menu" Icon={RefreshCw} onPress={() => salvarM("app", null)} testID="menu-ordem-restaurar" />}
        <Item label="Sair" Icon={LogOut} onPress={logout} testID="logout-btn" danger />
      </View>
      {atualizar && <AtualizarVersaoSheet onClose={() => setAtualizar(false)} />}
      <Text style={[s.p, s.muted, { textAlign: "center", fontSize: 12 }]} testID="menu-versao">Imobi360 – {comMarca("LUH Imóveis")} · versão {APP_VERSAO}</Text>
    </Screen>
  );
}

function Grupo({ itens, onSoltar, ir, id, onArraste }: any) {
  const d = useArrasteRN(itens.length, (de, para) => onSoltar(moverItem(itens, de, para).map((n: any) => n.to)));
  useEffect(() => { onArraste(!!d.arr); }, [!!d.arr]); // eslint-disable-line
  return (
    <View style={st.group} {...d.pan}>
      {itens.map((n: any, i: number) => <Item key={n.to} label={n.label} Icon={n.icon} onPress={() => ir(n.to)} onLongPress={() => d.iniciar(i)} onPressOut={d.soltouSemArrastar} onLayout={i === 0 ? d.medir : undefined} testID={`nav-${id(n)}`}
        est={[d.arr?.de === i && { backgroundColor: C.brandTertiary, opacity: 0.7 }, d.arr && d.arr.para === i && d.arr.de !== i && (d.arr.para > d.arr.de ? { borderBottomWidth: 3, borderBottomColor: C.accent } : { borderTopWidth: 3, borderTopColor: C.accent })]} />)}
    </View>
  );
}

const st = StyleSheet.create({
  group: { backgroundColor: C.surfaceSecondary, borderRadius: 18, borderWidth: 1, borderColor: C.border, overflow: "hidden" },
  item: { flexDirection: "row", alignItems: "center", gap: 12, minHeight: 56, paddingHorizontal: 14, borderBottomWidth: 1, borderBottomColor: C.divider },
  busca: { flexDirection: "row", alignItems: "center", gap: 8, minHeight: 46, paddingHorizontal: 14, borderRadius: 14, borderWidth: 1, borderColor: C.border, backgroundColor: C.surfaceSecondary },
  buscaInput: { flex: 1, fontFamily: F.body, fontSize: 15, color: C.onSurface, paddingVertical: 8 },
  pressed: { backgroundColor: C.surfaceTertiary },
  ic: { width: 36, height: 36, borderRadius: 10, backgroundColor: C.brandTertiary, alignItems: "center", justifyContent: "center" },
  lbl: { flex: 1, fontFamily: F.bodyMed, fontSize: 15, color: C.onSurface },
});
