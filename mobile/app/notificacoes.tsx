import { useCallback, useEffect, useState } from "react";
import { Linking, Platform, TextInput, View } from "react-native";
import { MessageCircle, Phone, Search } from "lucide-react-native";
import { api } from "@/src/api";
import { useAuth } from "@/src/auth";
import { C } from "@/src/theme";
import { Btn, Chip, Chips, DateInput, Empty, Loading, Screen, s } from "@/src/ui";
import { avisarContato } from "@/src/contatoLead";
import { openUrl } from "@/src/components/WhatsAcesso";
import { NotifItem, useAbrirNotif } from "@/src/components/NotifBell";

const ligar = (tel: string) => (Platform.OS === "web" ? window.open(`tel:+${tel}`) : Linking.openURL(`tel:+${tel}`).catch(() => {}));
const LIDAS: [string, string][] = [["", "Todas"], ["nao", "Não lidas"], ["sim", "Lidas"]];
const LIMIT = 20;

/** Histórico completo: filtros por tipo, período e lidas, busca e paginação (GET /notifications). */
export default function Notificacoes() {
  const { loadNotifs, unread } = useAuth();
  const abrir = useAbrirNotif();
  const [f, setF] = useState({ tipo: "", de: "", ate: "", lidas: "", q: "" });
  const [q, setQ] = useState("");
  const [d, setD] = useState<any>(null);
  const [page, setPage] = useState(1);
  const load = useCallback(async (pg = 1) => {
    const r = await api.get("/notifications", { ...f, page: pg, limit: LIMIT }).catch(() => null);
    if (!r) return;
    setD((x: any) => (pg > 1 && x ? { ...r, items: [...x.items, ...r.items] } : r));
    setPage(pg);
  }, [f]);
  useEffect(() => { load(1); }, [load]);
  useEffect(() => { const t = setTimeout(() => setF((x) => ({ ...x, q })), 350); return () => clearTimeout(t); }, [q]);
  const readAll = async () => { await api.post("/notifications/read-all").catch(() => {}); loadNotifs(); load(1); };
  const tipos = Object.entries(d?.tipos || {}) as [string, string][];
  return (
    <Screen back title="Notificações" sub={d ? `${d.total} no filtro · ${unread} não lida(s)` : undefined} onRefresh={() => load(1)} testID="notificacoes-page">
      <Btn small variant="outline" label="Marcar todas como lidas" onPress={readAll} disabled={!unread} testID="notif-read-all" />
      <View style={s.search}><Search size={16} color={C.muted} /><TextInput placeholder="Buscar no título ou texto" placeholderTextColor={C.muted} value={q} onChangeText={setQ} style={s.searchInput} testID="notif-busca" /></View>
      <Chips>{[["", "Todos os tipos"], ...tipos].map(([k, l]) => <Chip key={k || "todos"} label={l} active={f.tipo === k} onPress={() => setF({ ...f, tipo: k })} testID={`notif-tipo-${k || "todos"}`} />)}</Chips>
      <Chips>{LIDAS.map(([k, l]) => <Chip key={k || "todas"} label={l} active={f.lidas === k} onPress={() => setF({ ...f, lidas: k })} testID={`notif-lidas-${k || "todas"}`} />)}</Chips>
      <View style={s.grid2}>
        <DateInput style={s.half} label="De" value={f.de} onChange={(v) => setF({ ...f, de: v })} testID="notif-de" />
        <DateInput style={s.half} label="Até" value={f.ate} onChange={(v) => setF({ ...f, ate: v })} testID="notif-ate" />
      </View>
      {!d ? <Loading /> : !d.items.length ? <Empty testID="notif-vazio">Nenhuma notificação neste filtro.</Empty> : d.items.map((n: any) => (
        <View key={n.id} style={{ gap: 6 }}>
          <NotifItem n={n} testID={`notif-item-${n.id}`} onPress={() => { abrir(n); setD((x: any) => ({ ...x, items: x.items.map((y: any) => (y.id === n.id ? { ...y, read: true } : y)) })); }} />
          {!!n.telefone && (
            <View style={s.row}>
              <Btn small variant="outline" label="Ligar" icon={<Phone size={14} color={C.onSurface} />} onPress={() => { avisarContato(n.lead_id, "ligacao"); ligar(n.telefone); }} testID={`notif-ligar-${n.id}`} />
              <Btn small variant="whatsapp" label="WhatsApp" icon={<MessageCircle size={14} color="#FFFFFF" />} onPress={() => { avisarContato(n.lead_id, "whatsapp"); openUrl(`https://wa.me/${n.telefone}`); }} testID={`notif-whats-${n.id}`} />
            </View>
          )}
        </View>
      ))}
      {!!d && d.items.length < d.total && <Btn variant="ghost" label="Carregar mais" onPress={() => load(page + 1)} testID="notif-mais" />}
    </Screen>
  );
}

