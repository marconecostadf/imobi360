import { useEffect, useRef, useState } from "react";
import { AppState, Linking, Modal, Platform, StyleSheet, Text, View } from "react-native";
import Constants from "expo-constants";
import * as Application from "expo-application";
import { Download, RefreshCw } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { C, F } from "@/src/theme";
import { toast } from "@/src/toast";
import { Btn, s } from "@/src/ui";
import { Logo } from "@/src/marca";

/** Versão INSTALADA: embutida no build (app.json → expo.version), nunca lida do banco. */
// No APK vale o versionName/versionCode NATIVOS (definidos pelo sistema de build); app.json só como reserva.
export const APP_VERSAO: string = (Platform.OS !== "web" && Application.nativeApplicationVersion) || (Constants.expoConfig as any)?.version || "1.0.0";
export const APP_VERSAO_CODE: string = (Platform.OS !== "web" && Application.nativeBuildVersion) || "";
export const PLATAFORMA = Platform.OS === "web" ? "web" : Platform.OS;
export const PLAT_LABEL: Record<string, string> = { android: "Android", ios: "iOS", web: "Web/PWA" };
export const dataBR = (x?: string) => (x ? new Date(x).toLocaleDateString("pt-BR") : "");
export const INSTRUCAO_APK = "Abra o arquivo baixado e toque em Instalar. Se o Android pedir, permita instalar apps desta fonte.";

/** Atualizar agora: Android abre direto o download do .apk (link do Drive já convertido); web recarrega. Devolve true se abriu o download. */
export async function baixar(v: any): Promise<boolean> {
  if (PLATAFORMA === "web") { window.location.reload(); return false; }
  try { const d = await api.post(`/app/versao/${v.id}/download`); await Linking.openURL(d.link); return true; } catch (e) { toast.error(errMsg(e)); return false; }
}

/** Consulta /app/versao ao abrir, ao voltar do segundo plano e a cada `intervalo_min` (padrão 30). */
export function useVersao(ativo: boolean) {
  const [v, setV] = useState<any>(null);
  const timer = useRef<any>(null);
  useEffect(() => {
    if (!ativo) return undefined;
    const check = () => api.get("/app/versao", { plataforma: PLATAFORMA, versao: APP_VERSAO, versao_code: APP_VERSAO_CODE }).then((r: any) => {
      setV(r);
      clearInterval(timer.current);
      timer.current = setInterval(check, Math.max(5, r?.intervalo_min || 30) * 60000);
    }).catch(() => {});
    check();
    const sub = AppState.addEventListener("change", (st) => { if (st === "active") check(); });
    return () => { sub.remove(); clearInterval(timer.current); };
  }, [ativo]);
  return v;
}

/** Opcional: "Nova versão {n} disponível – publicada em {data}" com Atualizar agora / Lembrar depois (volta na próxima abertura).
 *  Obrigatória ou abaixo da mínima: tela de bloqueio só com o botão de atualizar. */
const evento = (tipo: string, numero: string) => api.post("/app/versao-evento", { tipo, numero, plataforma: PLATAFORMA, versao_instalada: APP_VERSAO }).catch(() => {});

export function AvisoVersao({ v }: { v: any }) {
  const [depois, setDepois] = useState<string | null>(null);
  const [baixou, setBaixou] = useState(false);
  const n = v?.nova;
  const vis = n && (v.bloqueado || depois !== n.numero) ? `${n.numero}|${v.bloqueado}` : "";
  useEffect(() => { if (vis) { const [num, b] = vis.split("|"); evento(b === "true" ? "bloqueio_exibido" : "exibido", num); } }, [vis]);
  if (!n || (depois === n.numero && !v.bloqueado)) return null;
  const go = async () => { evento("atualizar", n.numero); if (await baixar(n)) setBaixou(true); };
  const adiar = () => { evento("adiado", n.numero); setDepois(n.numero); };
  return (
    <Modal visible transparent={!v.bloqueado} animationType="fade" onRequestClose={() => { if (!v.bloqueado) adiar(); }}>
      <View style={[st.wrap, v.bloqueado && st.full]} testID={v.bloqueado ? "versao-bloqueio" : "aviso-versao"}>
        <View style={st.card}>
          <Logo size={40} />
          <Text style={st.t} testID="aviso-versao-titulo">{v.bloqueado ? "Atualize o app para continuar" : `Nova versão ${n.numero} disponível – publicada em ${dataBR(n.publicada_em)}`}</Text>
          <Text style={[s.p, s.muted]} testID="aviso-versao-data">{v.bloqueado ? `Versão ${n.numero} – publicada em ${dataBR(n.publicada_em)} · ` : ""}Você usa a {v.versao || APP_VERSAO}.</Text>
          {!!v.motivo_bloqueio && <Text style={[s.p, { color: C.error }]} testID="versao-bloqueio-motivo">{v.motivo_bloqueio}</Text>}
          {!v.bloqueado && !!v.adiamentos_max && <Text style={[s.p, s.muted]} testID="aviso-versao-adiamentos">"Lembrar depois" usado {v.adiamentos || 0} de {v.adiamentos_max} vezes.</Text>}
          {!!n.notas && <Text style={s.p} testID="aviso-versao-notas">{n.notas}</Text>}
          {baixou && PLATAFORMA !== "web" && <Text style={[s.p, st.instr]} testID="aviso-versao-instrucao">{INSTRUCAO_APK}</Text>}
          <Btn label={baixou ? "Baixar de novo" : "Atualizar agora"} icon={PLATAFORMA === "web" ? <RefreshCw size={18} color="#fff" /> : <Download size={18} color="#fff" />} onPress={go} testID="aviso-versao-atualizar" />
          {!v.bloqueado && <Btn variant="ghost" label="Lembrar depois" onPress={adiar} testID="aviso-versao-depois" />}
        </View>
      </View>
    </Modal>
  );
}

const st = StyleSheet.create({
  wrap: { flex: 1, backgroundColor: "rgba(0,0,0,0.45)", justifyContent: "center", padding: 24 },
  full: { backgroundColor: C.brand },
  card: { backgroundColor: C.surface, borderRadius: 20, padding: 24, gap: 12 },
  t: { fontFamily: F.display, fontSize: 21, color: C.onSurface },
  instr: { backgroundColor: C.accentSoft, color: C.onAccentSoft, borderRadius: 12, padding: 12, overflow: "hidden" },
});
