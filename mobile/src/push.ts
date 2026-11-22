import { comMarca } from "@/src/marca";
import { Platform } from "react-native";
import * as Device from "expo-device";
import * as Notifications from "expo-notifications";
import Constants, { ExecutionEnvironment } from "expo-constants";
import { api } from "@/src/api";
import { storage } from "@/src/utils/storage";

// Push no app Android/iOS: token NATIVO do aparelho (FCM/APNs) → POST /api/register-push (push gerenciado pela Emergent).
const KEY = "push_device_token";
const NOME = "push_device_nome";
// Erro interno (Android sem Firebase): não é mostrado ao usuário; fica registrado para o administrador em "Celulares registrados".
export const ERRO_FIREBASE = "firebase_nao_inicializado";

export const pushSupported = () => Platform.OS !== "web" && Device.isDevice;
export const isExpoGo = () => Constants.executionEnvironment === ExecutionEnvironment.StoreClient;
const plataforma = () => (Platform.OS === "ios" ? "ios" : "android");

/** Erro com mensagem pronta para o usuário (pt-BR). `settings` indica que vale oferecer abrir os Ajustes. */
export class PushError extends Error {
  settings: boolean;
  constructor(msg: string, settings = false) { super(msg); this.settings = settings; }
}

const timeout = <T,>(p: Promise<T>, ms: number, msg: string) =>
  Promise.race([p, new Promise<T>((_, rej) => setTimeout(() => rej(new PushError(msg)), ms))]);

/** Informa ao servidor o estado da permissão/erro deste aparelho (alimenta o painel do gerente master). */
export const reportarEstado = (permissao: string, erro = "") => api.post("/push/estado", { permissao, plataforma: plataforma(), erro: erro.slice(0, 300) }).catch(() => {});

export async function permissao(): Promise<{ status: string; canAskAgain: boolean }> {
  if (!pushSupported()) return { status: "indisponivel", canAskAgain: false };
  const p = await Notifications.getPermissionsAsync();
  return { status: p.status, canAskAgain: p.canAskAgain !== false };
}

/** Pede permissão (se `ask`), obtém o token nativo e registra o aparelho no backend. Cada etapa falha com mensagem clara. */
export async function registerPush(ask = true, onStep?: (s: string) => void): Promise<string> {
  if (Platform.OS === "web") throw new PushError("Notificações no celular funcionam só no app instalado, não no navegador.");
  if (!Device.isDevice) throw new PushError("Notificações precisam de um celular de verdade (não funcionam no simulador).");
  if (Platform.OS === "android" && isExpoGo()) throw new PushError(comMarca("No Android, o Expo Go não recebe notificações. Instale o app da LUH Imóveis."));
  onStep?.("Pedindo permissão…");
  let perm = await Notifications.getPermissionsAsync();
  if (perm.status !== "granted" && ask && perm.canAskAgain !== false) perm = await timeout(Notifications.requestPermissionsAsync(), 60000, "O pedido de permissão não respondeu. Tente de novo.");
  if (perm.status !== "granted") {
    reportarEstado("denied");
    throw new PushError("Notificações bloqueadas neste aparelho. Ative em Configurações › Apps › Imobi360 › Notificações.", true);
  }
  onStep?.("Gerando o código do aparelho…");
  let token: string;
  try {
    token = String((await timeout(Notifications.getDevicePushTokenAsync(), 25000, "O serviço de notificações não respondeu. Verifique a internet e tente de novo.")).data);
  } catch (e: any) {
    const m = String(e?.message || e);
    reportarEstado("erro", m);
    if (/FirebaseApp is not initialized/i.test(m)) throw new PushError(ERRO_FIREBASE);
    if (e instanceof PushError) throw e;
    throw new PushError(`Não foi possível gerar o código de notificações deste aparelho (${m}).`);
  }
  onStep?.("Registrando o aparelho…");
  const nome = `${Device.manufacturer || ""} ${Device.modelName || "Celular"}`.trim() + ` (${token.slice(-6)})`;
  try {
    await timeout(api.post("/register-push", { platform: plataforma(), device_token: token, nome }), 20000, "O servidor não respondeu ao registrar o aparelho. Tente de novo.");
  } catch (e: any) {
    if (e instanceof PushError) throw e;
    throw new PushError(`O aparelho não foi registrado no servidor: ${e?.detail || e?.message || "erro desconhecido"}.`);
  }
  await storage.setItem(KEY, token);
  await storage.setItem(NOME, nome);
  return token;
}

/** Ao sair: remove este aparelho da lista do usuário (identificado pelo nome registrado). */
export async function unregisterPush() {
  const nome = await storage.getItem(NOME, null as any);
  if (nome) {
    const d = await api.get("/me/dispositivos").catch(() => null);
    const meu = (d?.aparelhos || []).find((a: any) => a.tipo === "app" && a.nome === nome);
    if (meu) await api.del(`/me/dispositivos/${meu.id}`).catch(() => {});
  }
  await storage.removeItem(KEY);
  await storage.removeItem(NOME);
}

export const nomeDesteAparelho = () => storage.getItem(NOME, null as any) as Promise<string | null>;
export async function hasPushToken() { return !!(await storage.getItem(KEY, null as any)); }
