import { Platform } from "react-native";
import * as Device from "expo-device";
import * as Notifications from "expo-notifications";
import Constants from "expo-constants";
import { api } from "@/src/api";
import { storage } from "@/src/utils/storage";

const KEY = "expo_push_token";

if (Platform.OS !== "web") {
  Notifications.setNotificationHandler({
    handleNotification: async () => ({ shouldShowBanner: true, shouldShowList: true, shouldPlaySound: true, shouldSetBadge: true }),
  });
}

export const pushSupported = () => Platform.OS !== "web" && Device.isDevice;

/** Pede permissão, obtém o Expo push token e registra no backend. Retorna o token. */
export async function registerPush(ask = true): Promise<string> {
  if (Platform.OS === "web") throw new Error("Avisos push funcionam no app instalado no celular.");
  if (!Device.isDevice) throw new Error("Avisos push precisam de um celular físico.");
  if (Platform.OS === "android") {
    await Notifications.setNotificationChannelAsync("default", { name: "Avisos", importance: Notifications.AndroidImportance.HIGH });
  }
  let { status } = await Notifications.getPermissionsAsync();
  if (status !== "granted" && ask) status = (await Notifications.requestPermissionsAsync()).status;
  if (status !== "granted") throw new Error("Permissão de notificação negada");
  const projectId = (Constants.expoConfig as any)?.extra?.eas?.projectId ?? (Constants as any)?.easConfig?.projectId;
  const { data } = await Notifications.getExpoPushTokenAsync(projectId ? { projectId } : undefined);
  await api.post("/push/expo-register", { token: data, platform: Platform.OS });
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
