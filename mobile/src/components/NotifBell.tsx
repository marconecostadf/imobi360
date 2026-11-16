import { useState } from "react";
import { DeviceEventEmitter, Modal, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { AlertTriangle, Bell, X } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { toast } from "@/src/toast";
import { useAuth } from "@/src/auth";
import { fmtDateTime, mapLink } from "@/src/format";
import { C, F } from "@/src/theme";

/** Abre o destino da notificação e marca como lida (sino, tela Notificações e push). */
export function useAbrirNotif() {
  const router = useRouter();
  const { loadNotifs } = useAuth();
  return (n: any) => {
    if (!n.read) api.post(`/notifications/${n.id}/read`).then(loadNotifs).catch(() => {});
    const to = mapLink(n.link);
    if (to) router.push(to as any);
  };
}

function PresencaBtn({ n }: { n: any }) {
  const [ok, setOk] = useState(false);
  const marcar = async () => {
    try { const d = await api.post(`/plantoes/${n.plantao_id}/presenca`); setOk(true); toast.success(`Presença registrada às ${d.presenca.hora} — o gerente foi avisado`); DeviceEventEmitter.emit("presenca-changed"); } catch (e) { toast.error(errMsg(e)); }
  };
  return ok || n.presenca_ok ? <Text style={st.ok}>Presença marcada</Text>
    : <Pressable onPress={marcar} style={st.pres} testID={`notif-presenca-${n.id}`}><Text style={st.presTxt}>Estou no plantão</Text></Pressable>;
}

export function NotifItem({ n, onPress, testID }: { n: any; onPress: () => void; testID: string }) {
  return (
    <Pressable onPress={onPress} testID={testID} style={({ pressed }) => [st.item, !n.read && st.unread, pressed && { opacity: 0.8 }]}>
      <View style={st.ic}>{n.critico ? <AlertTriangle size={16} color={C.accentDeep} /> : <Bell size={16} color={C.brandPrimary} />}</View>
      <View style={{ flex: 1, gap: 2 }}>
        <Text style={st.t} numberOfLines={2}>{n.title}</Text>
        {!!n.message && <Text style={st.m} numberOfLines={4}>{n.message}</Text>}
        {n.acao === "presenca" && !!n.plantao_id && <PresencaBtn n={n} />}
        <Text style={st.d}>{fmtDateTime(n.created_at)}{n.read ? " · lida" : " · não lida"}</Text>
      </View>
    </Pressable>
  );
}

/** Sino com contador + painel das mais recentes ("Marcar todas como lidas" e "Ver todas"). */
export function NotifBell({ btnStyle, badgeStyle, badgeTxtStyle }: { btnStyle: any; badgeStyle: any; badgeTxtStyle: any }) {
  const { unread, notifs, loadNotifs } = useAuth();
  const router = useRouter();
  const abrir = useAbrirNotif();
  const ins = useSafeAreaInsets();
  const [open, setOpen] = useState(false);
  const readAll = async () => { await api.post("/notifications/read-all").catch(() => {}); loadNotifs(); };
  return (
    <>
      <Pressable testID="notif-bell" onPress={() => { setOpen(true); loadNotifs(); }} style={btnStyle} hitSlop={6} accessibilityLabel={`Notificações, ${unread} não lidas`}>
        <Bell size={21} color={C.onSurface} />
        {unread > 0 && <View style={badgeStyle}><Text style={badgeTxtStyle} testID="notif-count">{unread > 99 ? "99+" : unread}</Text></View>}
      </Pressable>
      <Modal visible={open} transparent animationType="fade" onRequestClose={() => setOpen(false)}>
        <Pressable style={st.back} onPress={() => setOpen(false)} />
        <View style={[st.panel, { top: ins.top + 56 }]} testID="notif-panel">
          <View style={st.head}>
            <Text style={st.h}>Notificações{unread ? ` · ${unread} não lidas` : ""}</Text>
            <Pressable onPress={() => setOpen(false)} style={st.x} testID="notif-panel-close"><X size={18} color={C.muted} /></Pressable>
          </View>
          <ScrollView style={{ maxHeight: 420 }} contentContainerStyle={{ gap: 8 }}>
            {!notifs.length ? <Text style={st.m}>Nenhuma notificação.</Text> : notifs.slice(0, 8).map((n) => <NotifItem key={n.id} n={n} testID={`notif-panel-item-${n.id}`} onPress={() => { setOpen(false); abrir(n); }} />)}
          </ScrollView>
          <View style={st.foot}>
            <Pressable onPress={readAll} disabled={!unread} style={st.lnk} testID="notif-panel-read-all"><Text style={[st.lnkTxt, !unread && { color: C.muted }]}>Marcar todas como lidas</Text></Pressable>
            <Pressable onPress={() => { setOpen(false); router.push("/notificacoes"); }} style={st.lnk} testID="notif-panel-ver-todas"><Text style={st.lnkTxt}>Ver todas</Text></Pressable>
          </View>
        </View>
      </Modal>
    </>
  );
}

const st = StyleSheet.create({
  back: { ...StyleSheet.absoluteFill, backgroundColor: "rgba(0,0,0,0.25)" },
  panel: { position: "absolute", left: 12, right: 12, backgroundColor: C.surface, borderRadius: 20, padding: 14, gap: 10, shadowColor: "#000", shadowOpacity: 0.18, shadowRadius: 18, elevation: 8 },
  head: { flexDirection: "row", alignItems: "center", justifyContent: "space-between" },
  h: { fontFamily: F.displaySemi, fontSize: 17, color: C.onSurface },
  x: { width: 44, height: 44, alignItems: "center", justifyContent: "center" },
  item: { flexDirection: "row", gap: 10, backgroundColor: C.surfaceSecondary, borderRadius: 14, borderWidth: 1, borderColor: C.border, padding: 12 },
  unread: { backgroundColor: C.brandTertiary, borderColor: "#A7F3D0" },
  ic: { width: 30, height: 30, borderRadius: 10, backgroundColor: C.surface, alignItems: "center", justifyContent: "center" },
  t: { fontFamily: F.bodyBold, fontSize: 14, color: C.onSurface },
  m: { fontFamily: F.body, fontSize: 13, color: C.onSurfaceSecondary },
  d: { fontFamily: F.body, fontSize: 11, color: C.muted },
  foot: { flexDirection: "row", justifyContent: "space-between", borderTopWidth: 1, borderTopColor: C.divider, paddingTop: 4 },
  lnk: { minHeight: 44, justifyContent: "center", paddingHorizontal: 4 },
  pres: { alignSelf: "flex-start", marginTop: 6, backgroundColor: C.brandPrimary, borderRadius: 999, paddingHorizontal: 14, minHeight: 36, justifyContent: "center" },
  presTxt: { fontFamily: F.bodyBold, fontSize: 13, color: C.onBrandPrimary },
  ok: { marginTop: 6, fontFamily: F.bodyBold, fontSize: 12, color: "#065F46" },
  lnkTxt: { fontFamily: F.bodyBold, fontSize: 13, color: C.brandPrimary },
});
