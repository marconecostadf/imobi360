import { useEffect } from "react";
import { Pressable, StyleSheet, Text } from "react-native";
import { useRouter } from "expo-router";
import { api } from "@/src/api";
import { useAuth } from "@/src/auth";
import { fmtDateTime, mapLink } from "@/src/format";
import { C, F } from "@/src/theme";
import { Btn, Empty, Screen } from "@/src/ui";

export default function Notificacoes() {
  const { notifs, loadNotifs } = useAuth();
  const router = useRouter();
  useEffect(() => { loadNotifs(); }, [loadNotifs]);
  const readAll = async () => { await api.post("/notifications/read-all").catch(() => {}); loadNotifs(); };
  return (
    <Screen back title="Notificações" onRefresh={loadNotifs} testID="notificacoes-page">
      <Btn small variant="outline" label="Marcar todas como lidas" onPress={readAll} testID="notif-read-all" />
      {notifs.length === 0 ? <Empty>Nenhuma notificação.</Empty> : notifs.map((n) => (
        <Pressable key={n.id} onPress={() => { const to = mapLink(n.link); if (to) router.push(to as any); }} testID={`notif-item-${n.id}`} style={({ pressed }) => [st.item, !n.read && st.unread, pressed && { opacity: 0.8 }]}>
          <Text style={st.t}>{n.title}</Text>
          <Text style={st.m}>{n.message}</Text>
          <Text style={st.d}>{fmtDateTime(n.created_at)}</Text>
        </Pressable>
      ))}
    </Screen>
  );
}

const st = StyleSheet.create({
  item: { backgroundColor: C.surfaceSecondary, borderRadius: 16, borderWidth: 1, borderColor: C.border, padding: 14, gap: 3 },
  unread: { backgroundColor: C.brandTertiary, borderColor: "#A7F3D0" },
  t: { fontFamily: F.bodyBold, fontSize: 14, color: C.onSurface },
  m: { fontFamily: F.body, fontSize: 13, color: C.onSurfaceSecondary },
  d: { fontFamily: F.body, fontSize: 11, color: C.muted },
});
