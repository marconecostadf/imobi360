import { useEffect, useState } from "react";
import { Linking, Modal, StyleSheet, Text, View } from "react-native";
import { BellRing } from "lucide-react-native";
import { MSG_FIREBASE, permissao, pushSupported, registerPush, reportarEstado } from "@/src/push";
import { storage } from "@/src/utils/storage";
import { C, F } from "@/src/theme";
import { Btn, s } from "@/src/ui";
import { toast } from "@/src/toast";

const EXPLICADO = "push_explicado";
const LEMBRETE = "push_lembrete_em";
const SEMANA = 7 * 24 * 3600 * 1000;

/** Após o login/abertura: registra o aparelho se já tem permissão; senão explica e oferece "Ativar notificações".
 *  Negado: lembrete semanal com atalho para as configurações do aparelho. */
export function PushPrompt({ user }: { user: any }) {
  const [modo, setModo] = useState<"" | "explicar" | "negado" | "firebase">("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (!user || !pushSupported()) return;
    (async () => {
      const p = await permissao();
      if (p.status === "granted") {
        registerPush(false).catch((e) => { if (e?.message === MSG_FIREBASE) setModo("firebase"); });
        return;
      }
      if (p.status === "denied" && !p.canAskAgain) {
        reportarEstado("denied");
        const ult = Number(await storage.getItem(LEMBRETE, "0" as any)) || 0;
        if (Date.now() - ult > SEMANA) { await storage.setItem(LEMBRETE, String(Date.now())); setModo("negado"); }
        return;
      }
      if (user.pedir_push || !(await storage.getItem(EXPLICADO, null as any))) setModo("explicar");
    })().catch(() => {});
  }, [user?.id]); // eslint-disable-line
  if (!modo) return null;
  const ativar = async () => {
    setBusy(true);
    await storage.setItem(EXPLICADO, "1");
    try { await registerPush(true); toast.success("Notificações ativadas neste aparelho"); setModo(""); }
    catch (e: any) { if (e?.message === MSG_FIREBASE) setModo("firebase"); else if (e?.settings) setModo("negado"); else { toast.error(e?.message || "Não foi possível ativar"); setModo(""); } }
    finally { setBusy(false); }
  };
  const fechar = () => { storage.setItem(EXPLICADO, "1"); setModo(""); };
  const txt = {
    explicar: ["Ative as notificações", "Receba na hora os avisos de leads, visitas, plantões, aprovações e comissões — mesmo com o app fechado."],
    negado: ["Notificações bloqueadas", "Para receber leads, visitas e aprovações na hora, abra as configurações do aparelho › Notificações e permita para a Central de Vendas."],
    firebase: ["Quase lá", MSG_FIREBASE + " Enquanto isso, tudo continua chegando no sino do app."],
  }[modo];
  return (
    <Modal visible transparent animationType="fade" onRequestClose={fechar}>
      <View style={st.wrap} testID={`push-prompt-${modo}`}>
        <View style={st.card}>
          <View style={st.ic}><BellRing size={26} color={C.brandPrimary} /></View>
          <Text style={st.t}>{txt[0]}</Text>
          <Text style={s.p}>{txt[1]}</Text>
          {modo === "explicar" && <Btn label="Ativar notificações" onPress={ativar} loading={busy} testID="push-prompt-ativar" />}
          {modo === "negado" && <Btn label="Abrir configurações" onPress={() => { Linking.openSettings().catch(() => {}); fechar(); }} testID="push-prompt-config" />}
          <Btn variant="ghost" label={modo === "firebase" ? "Entendi" : "Agora não"} onPress={fechar} testID="push-prompt-fechar" />
        </View>
      </View>
    </Modal>
  );
}

const st = StyleSheet.create({
  wrap: { flex: 1, backgroundColor: "rgba(0,0,0,0.45)", justifyContent: "center", padding: 24 },
  card: { backgroundColor: C.surface, borderRadius: 20, padding: 24, gap: 12 },
  ic: { width: 52, height: 52, borderRadius: 16, backgroundColor: C.brandTertiary, alignItems: "center", justifyContent: "center" },
  t: { fontFamily: F.display, fontSize: 22, color: C.onSurface },
});
