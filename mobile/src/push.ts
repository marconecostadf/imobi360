import { Platform } from "react-native";
import * as Device from "expo-device";
import * as Notifications from "expo-notifications";
import Constants, { ExecutionEnvironment } from "expo-constants";
import { api } from "@/src/api";
import { storage } from "@/src/utils/storage";

const KEY = "expo_push_token";

if (Platform.OS !== "web") {
  Notifications.setNotificationHandler({
    handleNotification: async () => ({ shouldShowBanner: true, shouldShowList: true, shouldPlaySound: true, shouldSetBadge: true }),
  });
}

export const pushSupported = () => Platform.OS !== "web" && Device.isDevice;
export const isExpoGo = () => Constants.executionEnvironment === ExecutionEnvironment.StoreClient;

/** ID do projeto EAS: app config (build) → manifest EAS → variável EXPO_PUBLIC_EAS_PROJECT_ID (Expo Go / preview). */
export const pushProjectId = (): string | undefined =>
  (Constants.expoConfig as any)?.extra?.eas?.projectId || (Constants as any)?.easConfig?.projectId || process.env.EXPO_PUBLIC_EAS_PROJECT_ID || undefined;

/** Erro com mensagem pronta para o usuário (pt-BR). `settings` indica que vale oferecer abrir os Ajustes. */
export class PushError extends Error {
  settings: boolean;
  constructor(msg: string, settings = false) { super(msg); this.settings = settings; }
}

const timeout = <T,>(p: Promise<T>, ms: number, msg: string) =>
  Promise.race([p, new Promise<T>((_, rej) => setTimeout(() => rej(new PushError(msg)), ms))]);

/** Pede permissão, obtém o Expo push token e registra no backend. Cada etapa falha com mensagem clara. */
export async function registerPush(ask = true, onStep?: (s: string) => void): Promise<string> {
  if (Platform.OS === "web") throw new PushError("Avisos no celular funcionam só no app do celular, não no navegador.");
  if (!Device.isDevice) throw new PushError("Avisos push precisam de um celular de verdade (não funcionam no simulador).");
  if (Platform.OS === "android" && isExpoGo())
    throw new PushError("No Android, o app Expo Go não recebe avisos push. É preciso instalar a versão própria do app (build de desenvolvimento ou da loja).");
  if (Platform.OS === "android") {
    await Notifications.setNotificationChannelAsync("default", { name: "Avisos", importance: Notifications.AndroidImportance.HIGH });
  }
  onStep?.("Pedindo permissão…");
  let perm = await Notifications.getPermissionsAsync();
  if (perm.status !== "granted" && ask && perm.canAskAgain !== false) perm = await timeout(Notifications.requestPermissionsAsync(), 60000, "O pedido de permissão não respondeu. Tente de novo.");
  if (perm.status !== "granted")
    throw new PushError(`Permissão de notificações negada. Ative em Ajustes › ${isExpoGo() ? "Expo Go" : "Central de Vendas"} › Notificações e toque de novo em “Ativar avisos”.`, true);
  const projectId = pushProjectId();
  if (!projectId)
    throw new PushError("Permissão concedida, mas os avisos push ainda não estão configurados neste app: falta o ID do projeto Expo (EAS). Peça ao administrador do sistema para configurar.");
  onStep?.("Gerando o código do aparelho…");
  let data: string;
  try {
    data = (await timeout(Notifications.getExpoPushTokenAsync({ projectId }), 25000, "O servidor de avisos da Expo não respondeu. Verifique a internet e tente de novo.")).data;
  } catch (e: any) {
    if (e instanceof PushError) throw e;
    const m = String(e?.message || e);
    if (/projectId|EXPERIENCE_ID|experience/i.test(m)) throw new PushError("O ID do projeto Expo (EAS) configurado não foi aceito. Confira o ID com o administrador.");
    if (/network|offline|internet|timed out/i.test(m)) throw new PushError("Sem conexão com o servidor de avisos da Expo. Verifique a internet e tente de novo.");
    throw new PushError(`Não foi possível gerar o código de avisos deste aparelho (${m}).`);
  }
  onStep?.("Registrando o aparelho…");
  try {
    await timeout(api.post("/push/expo-register", { token: data, platform: Platform.OS }), 20000, "O servidor não respondeu ao registrar o aparelho. Tente de novo.");
  } catch (e: any) {
    if (e instanceof PushError) throw e;
    throw new PushError(`O aparelho não foi registrado no servidor: ${e?.detail || e?.message || "erro desconhecido"}.`);
  }
  await storage.setItem(KEY, data);
  return data;
}

export async function unregisterPush() {
  const t = await storage.getItem(KEY, null as any);
  if (t) {
    await api.post("/push/expo-unregister", { token: t }).catch(() => {});
    await storage.removeItem(KEY);
  }
}

export async function hasPushToken() {
  return !!(await storage.getItem(KEY, null as any));
}
