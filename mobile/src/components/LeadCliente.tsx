import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { Search } from "lucide-react-native";
import { api } from "@/src/api";
import { fmtDate, maskPhone } from "@/src/format";
import { C, F } from "@/src/theme";
import { Btn, Empty, Loading, Sheet, s } from "@/src/ui";

/** "Buscar lead já cadastrado" (GET /leads-conversao): leads já convertidos aparecem desabilitados com "já é cliente". */
export function BuscarLead({ onPick }: { onPick: (id: string) => void }) {
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const [items, setItems] = useState<any[] | null>(null);
  useEffect(() => {
    if (!open) return undefined;
    const t = setTimeout(() => api.get("/leads-conversao", { q }).then(setItems).catch(() => setItems([])), 300);
    return () => clearTimeout(t);
  }, [q, open]);
  return (
    <>
      <Btn variant="outline" label="Buscar lead já cadastrado" icon={<Search size={16} color={C.onSurface} />} onPress={() => setOpen(true)} testID="buscar-lead-btn" />
      <Sheet visible={open} onClose={() => setOpen(false)} title="Buscar lead já cadastrado" testID="buscar-lead-sheet">
        <TextInput style={s.input} placeholder="Nome, telefone ou e-mail" placeholderTextColor={C.muted} value={q} onChangeText={setQ} autoCapitalize="none" testID="buscar-lead-input" />
        {!items ? <Loading /> : !items.length ? <Empty>Nenhum lead encontrado.</Empty> : items.map((l) => (
          <Pressable key={l.id} disabled={l.ja_cliente} onPress={() => { setOpen(false); onPick(l.id); }} style={[st.row, l.ja_cliente && { opacity: 0.5 }]} testID={`buscar-lead-${l.id}`}>
            <View style={s.flex}>
              <Text style={st.nome}>{l.nome}</Text>
              <Text style={st.small}>{[maskPhone(l.telefone || ""), l.email, l.produto?.nome, l.corretor_nome].filter(Boolean).join(" · ")}</Text>
            </View>
            {l.ja_cliente && <Text style={st.tag} testID={`buscar-lead-ja-${l.id}`}>já é cliente</Text>}
          </Pressable>
        ))}
      </Sheet>
    </>
  );
}

/** Histórico do(s) lead(s) de origem na ficha do cliente (GET /people/{id}/lead-historico). */
export function LeadHistorico({ pid }: { pid: string }) {
  const [items, setItems] = useState<any[]>([]);
  useEffect(() => { api.get(`/people/${pid}/lead-historico`).then(setItems).catch(() => {}); }, [pid]);
  if (!items.length) return null;
  return (
    <View style={st.box} testID="lead-historico">
      <Text style={st.h}>Histórico do lead de origem</Text>
      {items.map((l) => (
        <View key={l.id} style={{ gap: 3 }} testID={`lead-historico-${l.id}`}>
          <Text style={st.nome}>{l.nome} · {l.origem || "—"} · {l.corretor_nome || "—"} · {fmtDate(l.created_at)}{l.crm_etapa ? ` · CRM: ${l.crm_etapa}` : ""}</Text>
          {[...(l.historico || []).map((h: any) => `${fmtDate(h.data)} — ${h.descricao || h.texto || h.acao || ""}`),
            ...(l.observacoes || []).map((o: any) => `${fmtDate(o.data)} — Anotação: ${o.texto}`),
            ...(l.agendamentos || []).map((a: any) => `${fmtDate(a.inicio)} — ${a.tipo} (${a.status})${a.descricao ? `: ${a.descricao}` : ""}`),
            ...(l.orcamentos || []).map((o: any) => `Simulação #${o.numero} · ${o.loteamento_nome} · ${o.status}`)].map((t, i) => <Text key={i} style={st.small}>{t}</Text>)}
        </View>
      ))}
    </View>
  );
}

const st = StyleSheet.create({
  row: { flexDirection: "row", alignItems: "center", gap: 8, paddingVertical: 10, borderBottomWidth: 1, borderBottomColor: C.divider, minHeight: 48 },
  nome: { fontFamily: F.bodyBold, fontSize: 14, color: C.onSurface },
  small: { fontFamily: F.body, fontSize: 12, color: C.muted },
  tag: { fontFamily: F.bodyBold, fontSize: 11, color: C.muted, backgroundColor: C.surfaceTertiary, borderRadius: 999, paddingHorizontal: 8, paddingVertical: 3, overflow: "hidden" },
  box: { gap: 8, borderWidth: 1, borderColor: C.border, backgroundColor: C.surfaceSecondary, borderRadius: 16, padding: 14 },
  h: { fontFamily: F.displaySemi, fontSize: 16, color: C.onSurface },
});
