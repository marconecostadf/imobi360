import { useEffect, useRef, useState } from "react";
import { Modal, Pressable, ScrollView, Text, View } from "react-native";
import { api, errMsg } from "@/src/api";
import { registrarVencidos } from "@/src/agendaVencida";
import { C } from "@/src/theme";
import { Btn, H, Input, P } from "@/src/ui";
import { toast } from "@/src/toast";

const OPCOES = [["visitou", "Realizado/Compareceu"], ["no_show", "Não compareceu"], ["cancelado", "Cancelado pelo cliente"], ["remarcado", "Remarcado (para o novo)"]];

// Janela obrigatória (montada uma vez no layout): status real dos agendamentos vencidos ainda "Agendado"
export function AgendaVencidaHost() {
  const [d, setD] = useState<any>(null);
  const [vals, setVals] = useState<Record<string, any>>({});
  const [busy, setBusy] = useState(false);
  const res = useRef<((r: any) => void) | null>(null);
  useEffect(() => registrarVencidos((det) => new Promise((ok) => { res.current = ok; setVals({}); setD(det); })), []);
  const fechar = (r: any) => { setD(null); res.current?.(r); res.current = null; };
  const set = (id: string, v: any) => setVals((x) => ({ ...x, [id]: { ...x[id], ...v } }));
  const salvar = async () => {
    setBusy(true);
    try {
      for (const a of d.vencidos) {
        const v = vals[a.id];
        if (v.status === "remarcado" || v.feito) continue;
        await api.post(`/agenda/${a.id}/status`, { status: v.status, observacao: (v.obs || "").trim() || "Status atualizado antes de novo agendamento", realizado_em: v.status === "visitou" ? a.inicio : null });
        v.feito = true;
        set(a.id, { feito: true });
      }
      const rem = d.vencidos.filter((a: any) => vals[a.id].status === "remarcado");
      fechar({ remarcar_de: rem.map((a: any) => a.id), remarcar_obs: Object.fromEntries(rem.map((a: any) => [a.id, vals[a.id].obs || ""])) });
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  if (!d) return null;
  const pronto = d.vencidos.every((a: any) => vals[a.id]?.status);
  return (
    <Modal visible transparent animationType="slide" onRequestClose={() => { if (!busy) fechar(null); }}>
      <View style={{ flex: 1, justifyContent: "flex-end", backgroundColor: "rgba(0,0,0,0.4)" }}>
        <ScrollView style={{ maxHeight: "88%", backgroundColor: C.surface, borderTopLeftRadius: 16, borderTopRightRadius: 16 }} contentContainerStyle={{ padding: 16, gap: 12 }} testID="agenda-vencida-dialog">
          <H>Atualize o agendamento anterior</H>
          <P testID="agenda-vencida-msg">{d.message}</P>
          {d.vencidos.map((a: any) => (
            <View key={a.id} style={{ borderWidth: 1, borderColor: C.border, borderRadius: 12, padding: 10, gap: 8 }} testID={`venc-${a.id}`}>
              <Text style={{ fontWeight: "700", color: C.onSurface }}>{a.resumo}</Text>
              <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 6 }}>{OPCOES.map(([k, l]) => (
                <Pressable key={k} onPress={() => set(a.id, { status: k })} testID={`venc-${a.id}-${k}`}
                  style={{ borderWidth: 1, borderColor: vals[a.id]?.status === k ? C.accent : C.border, backgroundColor: vals[a.id]?.status === k ? C.accent : "transparent", borderRadius: 999, paddingHorizontal: 10, paddingVertical: 6 }}>
                  <Text style={{ fontSize: 12, color: vals[a.id]?.status === k ? "#fff" : C.onSurface }}>{l}</Text>
                </Pressable>))}</View>
              <Input label="Observação (opcional)" value={vals[a.id]?.obs || ""} onChange={(v: string) => set(a.id, { obs: v })} testID={`venc-${a.id}-obs`} />
            </View>))}
          <Btn label={busy ? "Salvando…" : "Salvar e continuar o agendamento"} onPress={salvar} disabled={!pronto || busy} testID="agenda-vencida-salvar" />
          <Btn label="Cancelar" variant="ghost" onPress={() => fechar(null)} disabled={busy} testID="agenda-vencida-cancelar" />
        </ScrollView>
      </View>
    </Modal>);
}
