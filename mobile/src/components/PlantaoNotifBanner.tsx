import { useCallback, useEffect, useState } from "react";
import { AppState, Linking, Platform, Text, View } from "react-native";
import { BellOff } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { permissao, pushSupported, registerPush } from "@/src/push";
import { C } from "@/src/theme";
import { Btn, P, Sheet, s } from "@/src/ui";
import { toast } from "@/src/toast";

const PASSOS = Platform.OS === "ios"
  ? "Ajustes → Notificações → Central de Vendas → Permitir Notificações."
  : "Configurações do celular → Apps → Central de Vendas → Notificações → Permitir.";

export function PlantaoNotifBanner() {
  const [st, setSt] = useState<any>(null);
  const [passos, setPassos] = useState(false);
  const load = useCallback(async () => {
    try {
      const r: any = await api.get("/me/plantao-notif");
      const d = r?.data ?? r;
      setSt(d);
      if (d.religado) toast.success("Suas notificações foram religadas para o plantão");
      if (d.em_plantao && pushSupported() && (await permissao()).status === "denied") setPassos(true);
    } catch { /* sem conexão */ }
  }, []);
  useEffect(() => {
    load();
    const sub = AppState.addEventListener("change", (x) => { if (x === "active") load(); });
    return () => sub.remove();
  }, [load]);
  const ativar = async () => {
    try { await registerPush(true); toast.success("Notificações ativadas"); setPassos(false); load(); }
    catch (e: any) { if (e?.settings) setPassos(true); else toast.error(errMsg(e)); }
  };
  return (
    <>
      {st?.bloqueado && (
        <View style={{ backgroundColor: C.error, borderRadius: 12, padding: 12, gap: 8 }} testID="plantao-notif-faixa">
          <View style={s.row}><BellOff size={18} color="#fff" /><Text style={[s.p, s.bold, s.flex, { color: "#fff" }]}>Você NÃO está recebendo leads porque suas notificações estão desligadas. Ative as notificações para voltar a receber.</Text></View>
          <Btn small variant="outline" label="Ativar notificações" onPress={ativar} testID="plantao-notif-ativar" />
        </View>
      )}
      <Sheet visible={passos} onClose={() => setPassos(false)} title="Reative as notificações para o plantão" testID="plantao-notif-passos">
        <P>Você está de plantão e na roleta, mas as notificações estão bloqueadas neste aparelho. Sem elas você não recebe leads.</P>
        <P>{PASSOS}</P>
        <Btn label="Abrir configurações" onPress={() => Linking.openSettings()} testID="plantao-notif-abrir-config" />
        <Btn variant="outline" label="Já liberei – verificar" onPress={ativar} testID="plantao-notif-passos-ativar" />
      </Sheet>
    </>
  );
}
