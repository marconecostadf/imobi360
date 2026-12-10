import { useEffect, useState } from "react";
import { Alert, DeviceEventEmitter, Linking, Platform, StyleSheet, Text, View } from "react-native";
import * as Location from "expo-location";
import NetInfo from "@react-native-community/netinfo";
import { LogOut, MapPinCheck, UsersRound } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { C, F } from "@/src/theme";
import { Btn, Card, s } from "@/src/ui";
import { toast } from "@/src/toast";
import { gpsPreciso, precisaoAproximada } from "@/src/gps";

// Espelha frontend/src/components/PresencaPlantao.jsx.
const SIT: Record<string, [string, string, string]> = {
  chegou: ["Chegou", "#D1FAE5", "#065F46"],
  saiu: ["Saiu do plantão", "#FFEDD5", "#9A3412"],
  atrasado: ["Ainda não marcou (turno começou)", "#FEE2E2", "#991B1B"],
  aguardando: ["Turno ainda não começou", "#F1F5F9", "#334155"],
  nao_marcou: ["Não marcou presença", "#E7E5E4", "#44403C"],
};

// Dados da conexão: no Android o app lê o nome (SSID) e o MAC do roteador (BSSID) — exige a localização liberada.
// No iPhone e no navegador o sistema não entrega SSID/BSSID; o IP público o servidor registra sempre.
async function redeAtual() {
  try {
    const n: any = await NetInfo.fetch();
    const d = n?.details || {};
    return { tipo: n?.type === "wifi" ? "wifi" : n?.type === "cellular" ? "celular" : n?.type === "ethernet" ? "ethernet" : "desconhecido",
             ssid: d.ssid || null, bssid: d.bssid || null, ip_local: d.ipAddress || null, app: Platform.OS };
  } catch { return { tipo: "desconhecido", app: Platform.OS }; }
}

export function MeuPlantaoHoje() {
  const [rows, setRows] = useState<any[]>([]);
  const load = () => api.get("/plantao/meu-hoje").then(setRows).catch(() => {});
  useEffect(() => { load(); const sub = DeviceEventEmitter.addListener("presenca-changed", load); return () => sub.remove(); }, []); // eslint-disable-line
  const [busy, setBusy] = useState("");
  const [falha, setFalha] = useState<Record<string, string>>({});
  const [conf, setConf] = useState<Record<string, any>>({});  // divergência: abrir o Google Maps e conferir
  const enviar = async (id: string, body: any) => {
    try {
      const d = await api.post(`/plantoes/${id}/presenca`, { ...body, rede: await redeAtual() });
      toast.success(d.voltou ? "Você voltou ao plantão e entrou de novo na roleta" : d.pendente ? "Presença enviada para aprovação do gerente" : "Presença confirmada no plantão");
      setConf((c) => ({ ...c, [id]: null })); setFalha((f) => ({ ...f, [id]: "" })); load(); DeviceEventEmitter.emit("presenca-changed");
    } catch (e: any) {
      if (e?.detail?.code === "conferir_mapa") setConf((c) => ({ ...c, [id]: { ...e.detail, aberto: false } })); else toast.error(errMsg(e));
      if (!body?.falhou) setFalha((f) => ({ ...f, [id]: errMsg(e) }));
      load();
    } finally { setBusy(""); }
  };
  // Espelha o site: a localização é pega em segundo plano no toque; se falhar, a presença vai mesmo assim com o motivo
  // (o servidor confirma sem barrar e avisa os gerentes enquanto PRESENCA_NAO_BARRA estiver ligada).
  const marcar = async (id: string, extra: any = {}) => {
    setBusy(id);
    const semGps = (motivo: string) => enviar(id, { falhou: true, motivo, ...extra });
    try {
      const perm = await Location.requestForegroundPermissionsAsync();
      if (perm.status !== "granted") return semGps("Localização bloqueada no aparelho.");
      if (!(await Location.hasServicesEnabledAsync().catch(() => true))) return semGps("Localização (GPS) desligada no celular.");
      if (await precisaoAproximada(perm)) return semGps("App só com a localização APROXIMADA liberada (sem \"Usar localização precisa\").");
      const g = await gpsPreciso();  // espera o GPS travar (até 20 s) em vez de usar a 1ª posição do Wi-Fi/antena ou do cache
      await enviar(id, { ...g, ...extra });
    } catch { await semGps("Não foi possível obter a localização (GPS sem sinal ou desligado)."); }
  };
  // "Sair do plantão": sai da roleta (não recebe mais leads do plantão) até tocar em "Voltar ao plantão"
  const sairJa = async (id: string) => {
    setBusy(id);
    try { await api.post(`/plantoes/${id}/sair`, { motivo: "" }); toast.success("Você saiu do plantão e da roleta"); load(); DeviceEventEmitter.emit("presenca-changed"); }
    catch (e: any) { toast.error(errMsg(e)); } finally { setBusy(""); }
  };
  const sair = (p: any) => {
    const msg = `Sair do plantão em ${p.local_nome}? Você sai da roleta e não recebe mais leads do plantão.`;
    if (Platform.OS === "web") { if ((globalThis as any).confirm?.(msg)) sairJa(p.id); return; }
    Alert.alert("Sair do plantão", msg, [{ text: "Cancelar", style: "cancel" }, { text: "Sair", style: "destructive", onPress: () => sairJa(p.id) }]);
  };
  const abrirMapa = (id: string) => { Linking.openURL(conf[id].mapa_ponto); setConf((c) => ({ ...c, [id]: { ...c[id], aberto: true } })); };
  const hm = new Date().toLocaleTimeString("pt-BR", { timeZone: "America/Sao_Paulo", hour: "2-digit", minute: "2-digit" });
  const vis = rows.filter((p) => p.pode_marcar || p.presenca_pendente || (p.presenca && p.fim > hm));
  if (!vis.length) return null;
  return (
    <Card testID="meu-plantao-hoje">
      <View style={s.row}><MapPinCheck size={18} color={C.brandPrimary} /><Text style={st.h}>{vis.every((p) => p.presenca) ? "Seu plantão hoje" : "Confirme sua presença no plantão"}</Text></View>
      {vis.map((p) => (
        <View key={p.id} style={st.lin} testID={`meu-plantao-${p.id}`}>
          <Text style={st.t}><Text style={st.h}>{p.local_nome}</Text> · {p.inicio}–{p.fim}</Text>
          {p.presenca && p.saida ? <View style={{ gap: 6 }}>
                <Text style={[st.pill, { backgroundColor: "#FFEDD5", color: "#9A3412" }]} testID={`meu-plantao-saiu-${p.id}`}>Você saiu do plantão às {p.saida.hora} · fora da roleta</Text>
                <Btn small variant="outline" label="Voltar ao plantão" disabled={busy === p.id} onPress={() => { setBusy(p.id); enviar(p.id, {}); }} testID={`voltar-ao-plantao-${p.id}`} />
              </View>
            : p.presenca ? <View style={{ gap: 6 }}>
                <Text style={[st.pill, { backgroundColor: "#D1FAE5", color: "#065F46" }]} testID={`meu-plantao-presenca-${p.id}`}>No plantão até {p.fim} · desde {p.presenca.hora}</Text>
                <Btn small variant="outline" label="Sair do plantão" disabled={busy === p.id} icon={<LogOut size={14} color="#B91C1C" />} onPress={() => sair(p)} testID={`sair-do-plantao-${p.id}`} />
              </View>
            : p.presenca_pendente ? <Text style={[st.pill, { backgroundColor: "#FEF3C7", color: "#78350F" }]} testID={`meu-plantao-pendente-${p.id}`}>Presença aguardando aprovação do gerente</Text>
            : p.pode_marcar ? <View style={{ gap: 6 }}>
                <Btn label={busy === p.id ? "Pegando o sinal do GPS…" : "Estou no plantão"} disabled={busy === p.id} icon={<MapPinCheck size={16} color={C.onBrandPrimary} />} onPress={() => marcar(p.id)} testID={`estou-no-plantao-${p.id}`} />
                {conf[p.id] && <View style={st.conf} testID={`presenca-conferir-${p.id}`}>
                  <Text style={[st.t, { color: "#78350F" }]}>{conf[p.id].motivo === "rede_divergente" ? "Internet diferente da de sempre do plantão" : "Sua localização não bateu com o plantão"}: abra o Google Maps e confira se o ponto azul (você) está no plantão.</Text>
                  <Btn small label="Abrir o Google Maps com a localização" onPress={() => abrirMapa(p.id)} testID={`presenca-abrir-maps-${p.id}`} />
                  <Btn small variant="outline" disabled={!conf[p.id].aberto || busy === p.id} label={conf[p.id].aberto ? (conf[p.id].motivo === "rede_divergente" ? "Conferi: estou no plantão, confirmar" : "Conferi: tentar de novo") : "Abra o mapa primeiro"} onPress={() => marcar(p.id, { mapa_conferido: true })} testID={`presenca-conferi-${p.id}`} />
                </View>}
                {!!falha[p.id] && <Btn small variant="outline" label="Estou no local: pedir aprovação do gerente" onPress={() => enviar(p.id, { falhou: true, motivo: falha[p.id] || "GPS sem sinal" })} testID={`presenca-falhou-${p.id}`} />}
                {!!falha[p.id] && <Text style={[st.sub, { color: "#B91C1C" }]} testID={`presenca-falha-msg-${p.id}`}>{falha[p.id]}</Text>}
              </View>
              : <Text style={st.sub}>O botão "Estou no plantão" aparece perto do início</Text>}
        </View>
      ))}
    </Card>
  );
}

export function PresencaHoje() {
  const [d, setD] = useState<any>(null);
  useEffect(() => { const l = () => api.get("/plantao/presenca-hoje").then(setD).catch(() => {}); l(); const t = setInterval(l, 60000); return () => clearInterval(t); }, []);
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
            {p.situacao === "chegou" ? `Chegou às ${p.presenca.hora}${p.presenca.atraso_min ? ` (${p.presenca.atraso_min} min de atraso)` : ""}` : p.situacao === "saiu" ? `Chegou às ${p.presenca.hora} · saiu às ${p.saida.hora}${p.saida.motivo ? ` (${p.saida.motivo})` : ""}` : SIT[p.situacao][0]}
          </Text>
          {!!(p.presenca || p.presenca_pendente || p.presenca_tentativa)?.rede && (() => { const r = (p.presenca || p.presenca_pendente || p.presenca_tentativa).rede; const c = r.confere?.status;
            return <Text style={[st.sub, c === "divergente" && { color: "#B91C1C" }, c === "ok" && { color: "#047857" }]} testID={`presenca-rede-${p.id}`}>
              {[c === "ok" ? "Internet de sempre do plantão" : c === "divergente" ? "Internet diferente da de sempre" : c === "dados_moveis" ? "Dados móveis" : "", `${r.ssid ? `Wi-Fi ${r.ssid}` : ""}${r.bssid ? ` (${r.bssid})` : ""}`.trim(), `IP ${r.ip_publico || "?"}`].filter(Boolean).join(" · ")}</Text>; })()}
        </View>
      ))}
    </Card>
  );
}

const st = StyleSheet.create({
  h: { fontFamily: F.bodyBold, fontSize: 14, color: C.onSurface },
  t: { fontFamily: F.body, fontSize: 14, color: C.onSurface },
  sub: { fontFamily: F.body, fontSize: 12, color: C.muted },
  lin: { gap: 6, borderTopWidth: 1, borderTopColor: C.divider, paddingVertical: 8 },
  conf: { gap: 6, borderWidth: 2, borderColor: "#FBBF24", backgroundColor: "#FFFBEB", borderRadius: 10, padding: 8 },
  pill: { alignSelf: "flex-start", fontFamily: F.bodyBold, fontSize: 12, borderRadius: 999, paddingHorizontal: 10, paddingVertical: 3, overflow: "hidden" },
});
