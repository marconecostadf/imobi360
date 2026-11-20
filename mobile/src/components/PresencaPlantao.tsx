import { useEffect, useState } from "react";
import { DeviceEventEmitter, StyleSheet, Text, View } from "react-native";
import { MapPinCheck, UsersRound } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { C, F } from "@/src/theme";
import { Btn, Card, Input, Sheet, s } from "@/src/ui";
import { useAuth } from "@/src/auth";
import { toast } from "@/src/toast";

// Espelha frontend/src/components/PresencaPlantao.jsx.
const SIT: Record<string, [string, string, string]> = {
  chegou: ["Chegou", "#D1FAE5", "#065F46"],
  atrasado: ["Aguardando confirmação (turno começou)", "#FEE2E2", "#991B1B"],
  aguardando: ["Aguardando confirmação", "#F1F5F9", "#334155"],
  nao_marcou: ["Não marcou presença", "#E7E5E4", "#44403C"],
};

export function MeuPlantaoHoje() {
  const [rows, setRows] = useState<any[]>([]);
  const load = () => api.get("/plantao/meu-hoje").then(setRows).catch(() => {});
  useEffect(() => { load(); const sub = DeviceEventEmitter.addListener("presenca-changed", load); return () => sub.remove(); }, []); // eslint-disable-line
  const marcar = async (id: string) => { try { await api.post(`/plantoes/${id}/presenca`); toast.success("Presença registrada — o gerente foi avisado"); load(); DeviceEventEmitter.emit("presenca-changed"); } catch (e) { toast.error(errMsg(e)); } };
  const vis = rows.filter((p) => p.pode_marcar);
  if (!vis.length) return null;
  return (
    <Card testID="meu-plantao-hoje">
      <View style={s.row}><MapPinCheck size={18} color={C.brandPrimary} /><Text style={st.h}>Confirme sua presença no plantão</Text></View>
      {vis.map((p) => (
        <View key={p.id} style={st.lin} testID={`meu-plantao-${p.id}`}>
          <Text style={st.t}><Text style={st.h}>{p.local_nome}</Text> · {p.inicio}–{p.fim}</Text>
          {p.presenca ? <Text style={[st.pill, { backgroundColor: "#D1FAE5", color: "#065F46" }]} testID={`meu-plantao-presenca-${p.id}`}>Presença marcada às {p.presenca.hora}</Text>
            : p.pode_marcar ? <Btn label="Estou no plantão" icon={<MapPinCheck size={16} color={C.onBrandPrimary} />} onPress={() => marcar(p.id)} testID={`estou-no-plantao-${p.id}`} />
              : <Text style={st.sub}>O botão "Estou no plantão" aparece perto do início</Text>}
        </View>
      ))}
    </Card>
  );
}

export function PresencaHoje() {
  const [d, setD] = useState<any>(null);
  const [conf, setConf] = useState<any>(null);
  const [motivo, setMotivo] = useState("");
  const { can } = useAuth() as any;
  const l = () => api.get("/plantao/presenca-hoje").then(setD).catch(() => {});
  useEffect(() => { l(); const t = setInterval(l, 60000); return () => clearInterval(t); }, []); // eslint-disable-line
  const confirmar = async () => { try { await api.post(`/plantoes/${conf.id}/presenca-gestor`, { motivo }); toast.success("Presença confirmada pelo gestor"); setConf(null); setMotivo(""); l(); } catch (e) { toast.error(errMsg(e)); } };
  if (!d?.plantoes?.length) return null;
  return (
    <Card testID="presenca-hoje">
      <View style={s.row}><UsersRound size={18} color={C.brandPrimary} /><Text style={st.h}>Presença no plantão hoje</Text></View>
      <View style={[s.row, { flexWrap: "wrap" }]}>
        {Object.entries(d.contagem).filter(([, n]) => n).map(([k, n]) => <Text key={k} style={[st.pill, { backgroundColor: SIT[k][1], color: SIT[k][2] }]} testID={`presenca-contagem-${k}`}>{SIT[k][0]}: {String(n)}</Text>)}
      </View>
      {d.plantoes.map((p: any) => (
        <View key={p.id} style={st.lin} testID={`presenca-${p.id}`}>
          <Text style={st.t}><Text style={st.h}>{p.corretor_nome}</Text> · {p.local_nome} · {p.inicio}–{p.fim}</Text>
          <Text style={[st.pill, { backgroundColor: SIT[p.situacao][1], color: SIT[p.situacao][2] }]} testID={`presenca-status-${p.id}`}>
            {p.situacao === "chegou" ? `Presença confirmada às ${p.presenca.hora}${p.presenca.atraso_min ? ` (${p.presenca.atraso_min} min de atraso)` : ""}${p.presenca.por ? ` · por ${p.presenca.por}` : ""}` : p.situacao === "nao_marcou" ? "Não confirmou" : SIT[p.situacao][0]}
          </Text>
          {can?.("escala.presenca_confirmar") && !p.presenca && p.situacao !== "nao_marcou" && <Btn small variant="outline" label="Confirmar pelo corretor" onPress={() => setConf(p)} testID={`presenca-confirmar-gestor-${p.id}`} />}
        </View>
      ))}
      {conf && <Sheet visible onClose={() => setConf(null)} title={`Confirmar presença de ${conf.corretor_nome}`} testID="presenca-gestor-sheet">
        <Input label="Motivo" value={motivo} onChange={setMotivo} testID="presenca-gestor-motivo" />
        <Btn label="Confirmar presença" disabled={!motivo.trim()} onPress={confirmar} testID="presenca-gestor-confirmar" />
      </Sheet>}
    </Card>
  );
}

const st = StyleSheet.create({
  h: { fontFamily: F.bodyBold, fontSize: 14, color: C.onSurface },
  t: { fontFamily: F.body, fontSize: 14, color: C.onSurface },
  sub: { fontFamily: F.body, fontSize: 12, color: C.muted },
  lin: { gap: 6, borderTopWidth: 1, borderTopColor: C.divider, paddingVertical: 8 },
  pill: { alignSelf: "flex-start", fontFamily: F.bodyBold, fontSize: 12, borderRadius: 999, paddingHorizontal: 10, paddingVertical: 3, overflow: "hidden" },
});
