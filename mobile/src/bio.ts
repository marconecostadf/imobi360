import { Platform } from "react-native";
import * as LocalAuthentication from "expo-local-authentication";
import * as Device from "expo-device";
import { api } from "@/src/api";
import { storage } from "@/src/utils/storage";

// Biometria deste aparelho: o segredo do dispositivo fica no armazenamento seguro e só é usado
// depois que o Face ID / digital confirma. Sair NÃO apaga estes dados.
const BIO_KEY = "cv_bio";
export type BioInfo = { user_id: string; name: string; credential_id: string; secret: string };

export async function bioSupported() {
  if (Platform.OS === "web") return false;
  try { return (await LocalAuthentication.hasHardwareAsync()) && (await LocalAuthentication.isEnrolledAsync()); } catch { return false; }
}

export async function bioInfo(): Promise<BioInfo | null> {
  const raw = await storage.secureGet(BIO_KEY, null as any);
  try { return raw ? JSON.parse(String(raw)) : null; } catch { return null; }
}
export async function setBioInfo(v: BioInfo | null) {
  if (v) await storage.secureSet(BIO_KEY, JSON.stringify(v));
  else await storage.secureRemove(BIO_KEY);
}

export const deviceName = () => {
  const os = Platform.OS === "ios" ? "iPhone/iPad" : Platform.OS === "android" ? "Android" : "Navegador";
  return `${Device.modelName || os} · App`;
};

/** Pede a biometria nativa. Retorna "ok", "cancel" ou "fail". */
export async function confirmBio(promptMessage: string): Promise<"ok" | "cancel" | "fail"> {
  const r = await LocalAuthentication.authenticateAsync({ promptMessage, cancelLabel: "Usar senha", disableDeviceFallback: true, fallbackLabel: "" });
  if (r.success) return "ok";
  return ["user_cancel", "system_cancel", "app_cancel"].includes((r as any).error) ? "cancel" : "fail";
}

export async function cadastrarBio(user: any) {
  const ok = await confirmBio("Confirme para ativar a biometria");
  if (ok !== "ok") throw new Error(ok === "cancel" ? "Cadastro cancelado." : "Biometria não confirmada.");
  const d = await api.post("/auth/biometria-nativa/register", { device_name: deviceName() });
  await setBioInfo({ user_id: user.id, name: user.name, credential_id: d.credential_id, secret: d.secret });
  return d;
}
