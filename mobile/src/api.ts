import { Platform } from "react-native";
import * as WebBrowser from "expo-web-browser";
import * as Sharing from "expo-sharing";
import * as FileSystem from "expo-file-system/legacy";
import { storage } from "@/src/utils/storage";
import { uploadForm, LocalFile } from "@/src/utils/upload";

export const BASE = process.env.EXPO_PUBLIC_BACKEND_URL as string;
const TOKEN_KEY = "cv_token";
let token: string | null = null;
let onUnauthorized: (() => void) | null = null;
let markReady: () => void = () => {};
const tokenReady = new Promise<void>((r) => { markReady = r; });

export const setUnauthorizedHandler = (fn: () => void) => { onUnauthorized = fn; };
export const getToken = () => token;
export async function loadToken() {
  if (!token) token = await storage.secureGet(TOKEN_KEY, null as any);
  markReady();
  return token;
}
export async function saveToken(t: string | null) {
  token = t;
  markReady();
  if (t) await storage.secureSet(TOKEN_KEY, t);
  else await storage.secureRemove(TOKEN_KEY);
}

export class ApiError extends Error { status = 0; detail: any = null; }

async function handle(r: Response, path: string, sentToken: string | null = token) {
  const text = await r.text();
  let data: any = null;
  try { data = text ? JSON.parse(text) : null; } catch { data = text; }
  if (!r.ok) {
    if (r.status === 401 && !path.includes("/auth/login") && sentToken && sentToken === token) onUnauthorized?.();
    const e = new ApiError(typeof data?.detail === "string" ? data.detail : `Erro ${r.status}`);
    e.status = r.status;
    e.detail = data?.detail;
    throw e;
  }
  return data;
}

const qs = (params?: Record<string, any>) => {
  if (!params) return "";
  const s = Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== "")
    .map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(String(v))}`).join("&");
  return s ? `?${s}` : "";
};

async function req(method: string, path: string, body?: any, params?: Record<string, any>) {
  await tokenReady;
  const sent = token;
  const headers: Record<string, string> = { Accept: "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const r = await fetch(`${BASE}/api${path}${qs(params)}`, { method, headers, body: body !== undefined ? JSON.stringify(body) : undefined });
  return handle(r, path, sent);
}

export const api = {
  get: (p: string, params?: Record<string, any>) => req("GET", p, undefined, params),
  post: (p: string, body?: any) => req("POST", p, body),
  put: (p: string, body?: any) => req("PUT", p, body),
  del: (p: string) => req("DELETE", p),
};

export async function upload(path: string, file: LocalFile, fields: Record<string, string> = {}) {
  await tokenReady;
  const r = await uploadForm(`${BASE}/api${path}`, { fields, files: { file }, headers: token ? { Authorization: `Bearer ${token}` } : undefined });
  return handle(r, path);
}

export function errMsg(e: any) {
  const d = e?.detail;
  if (d == null) return e?.message || "Algo deu errado. Tente novamente.";
  if (typeof d === "string") return d;
  if (Array.isArray(d)) return d.map((x) => x?.msg || JSON.stringify(x)).join(" ");
  return d.msg || String(d);
}

export const fileUrl = (id?: string | null) => (id ? `${BASE}/api/files/${id}?auth=${token}` : undefined);
export const authUrl = (path: string) => `${BASE}/api${path}${path.includes("?") ? "&" : "?"}auth=${token}`;

/** Abre um PDF/arquivo autenticado no navegador do aparelho. */
export async function openFile(path: string) {
  const url = authUrl(path);
  if (Platform.OS === "web") { window.open(url, "_blank"); return; }
  await WebBrowser.openBrowserAsync(url);
}

/** Baixa e abre a folha de compartilhamento (WhatsApp, e-mail, salvar). */
export async function shareFile(path: string, filename: string, mimeType = "application/pdf") {
  if (Platform.OS === "web") return openFile(path);
  const dest = `${FileSystem.cacheDirectory}${filename.replace(/[^\w.-]+/g, "_")}`;
  const res = await FileSystem.downloadAsync(authUrl(path), dest);
  if (res.status >= 400) throw new Error("Não foi possível baixar o arquivo");
  await Sharing.shareAsync(res.uri, { mimeType, dialogTitle: filename });
}
