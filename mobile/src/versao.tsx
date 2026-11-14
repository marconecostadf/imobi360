import { useEffect, useState } from "react";
import { Linking, Modal, Platform, StyleSheet, Text, View } from "react-native";
import Constants from "expo-constants";
import { Download, RefreshCw } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { C, F } from "@/src/theme";
import { toast } from "@/src/toast";
import { Btn, s } from "@/src/ui";
import { Logo } from "@/src/marca";

/** Versão instalada (app.json → expo.version) e plataforma, como enviados a /api/app/versao. */
export const APP_VERSAO: string = (Constants.expoConfig as any)?.version || "1.0.0";
export const PLATAFORMA = Platform.OS === "web" ? "web" : Platform.OS;
export const PLAT_LABEL: Record<string, string> = { android: "Android", ios: "iOS", web: "Web/PWA" };
export const dataBR = (x?: string) => (x ? new Date(x).toLocaleDateString("pt-BR") : "");

/** Baixar: registra o clique e abre o link de download direto do Drive (web: recarrega o sistema). */
export async function baixar(v: any) {
  if (PLATAFORMA === "web") { window.location.reload(); return; }
  try { const d = await api.post(`/app/versao/${v.id}/download`); Linking.openURL(d.link); } catch (e) { toast.error(errMsg(e)); }
}

/** Consulta a versão a cada abertura/login (registra a versão em uso) — devolve o aviso. */
export function useVersao(ativo: boolean) {
  const [v, setV] = useState<any>(null);
  useEffect(() => {
    if (!ativo) return;
    api.get("/app/versao", { plataforma: PLATAFORMA, versao: APP_VERSAO }).then(setV).catch(() => {});
  }, [ativo]);
  return v;
}

const Botao = ({ n }: { n: any }) => PLATAFORMA === "web"
  ? <Btn label="Atualizar agora" icon={<RefreshCw size={18} color="#fff" />} onPress={() => baixar(n)} testID="aviso-versao-atualizar" />
  : <Btn label="Baixar" icon={<Download size={18} color="#fff" />} onPress={() => baixar(n)} testID="aviso-versao-baixar" />;

/** Aviso de nova versão (opcional: "Lembrar depois") ou bloqueio "Atualize o app para continuar". */
export function AvisoVersao({ v }: { v: any }) {
  const [depois, setDepois] = useState(false);
  const n = v?.nova;
  if (!n || (depois && !v.bloqueado)) return null;
  return (
    <Modal visible transparent={!v.bloqueado} animationType="fade" onRequestClose={() => { if (!v.bloqueado) setDepois(true); }}>
      <View style={[st.wrap, v.bloqueado && st.full]} testID={v.bloqueado ? "versao-bloqueio" : "aviso-versao"}>
        <View style={st.card}>
          <Logo size={40} />
          <Text style={st.t} testID="aviso-versao-titulo">{v.bloqueado ? "Atualize o app para continuar" : `Nova versão ${n.numero} disponível`}</Text>
          <Text style={[s.p, s.muted]} testID="aviso-versao-data">Versão {n.numero} – publicada em {dataBR(n.publicada_em)}{v.versao ? ` · você usa a ${v.versao}` : ""}</Text>
          {!!n.notas && <Text style={s.p} testID="aviso-versao-notas">{n.notas}</Text>}
          <Botao n={n} />
          {!v.bloqueado && <Btn variant="ghost" label="Lembrar depois" onPress={() => setDepois(true)} testID="aviso-versao-depois" />}
        </View>
      </View>
    </Modal>
  );
}

const st = StyleSheet.create({
  wrap: { flex: 1, backgroundColor: "rgba(0,0,0,0.45)", justifyContent: "center", padding: 24 },
  full: { backgroundColor: C.brand },
  card: { backgroundColor: C.surface, borderRadius: 20, padding: 24, gap: 12 },
  t: { fontFamily: F.display, fontSize: 22, color: C.onSurface },
});
