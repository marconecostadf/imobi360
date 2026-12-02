import { Platform } from "react-native";
import * as WebBrowser from "expo-web-browser";
import * as Sharing from "expo-sharing";
import * as Print from "expo-print";
import * as FileSystem from "expo-file-system/legacy";
import { storage } from "@/src/utils/storage";
import { fetch as expoFetch } from "expo/fetch";
import { uploadForm, toFormDataPart, fileNameFor, LocalFile } from "@/src/utils/upload";

export const BASE = process.env.EXPO_PUBLIC_BACKEND_URL as string;
// Sessão: "Manter conectado" guarda token + refresh token no armazenamento seguro (Keychain/Keystore);
// sem ele, ficam só na memória e a sessão acaba ao fechar o app. A senha nunca é guardada.
const TOKEN_KEY = "cv_token";
const REFRESH_KEY = "cv_refresh";
const PUBLIC = ["/auth/login", "/auth/refresh", "/auth/webauthn/login", "/auth/biometria-nativa/login", "/auth/signup", "/auth/forgot"];
let token: string | null = null;
let refreshToken: string | null = null;
let persistent = false;
let refreshing: Promise<boolean> | null = null;
let onUnauthorized: (() => void) | null = null;
let markReady: () => void = () => {};
const tokenReady = new Promise<void>((r) => { markReady = r; });

export const setUnauthorizedHandler = (fn: () => void) => { onUnauthorized = fn; };
export const getToken = () => token;
export const hasRefresh = () => !!refreshToken;
export async function loadSession() {
  if (!token && !refreshToken) {
    token = await storage.secureGet(TOKEN_KEY, null as any);
    refreshToken = await storage.secureGet(REFRESH_KEY, null as any);
    persistent = !!refreshToken;
  }
  markReady();
  return token || refreshToken;
}
async function persist() {
  if (persistent && token) {
    await storage.secureSet(TOKEN_KEY, token);
    if (refreshToken) await storage.secureSet(REFRESH_KEY, refreshToken);
  } else {
    await storage.secureRemove(TOKEN_KEY);
    await storage.secureRemove(REFRESH_KEY);
  }
}
export async function saveSession(d: { token: string; refresh_token?: string; persistent?: boolean }) {
  token = d.token;
  refreshToken = d.refresh_token || null;
  persistent = !!d.persistent;
  markReady();
  await persist();
}
export async function clearSession() {
  token = null; refreshToken = null; persistent = false;
  markReady();
  await persist();
}
/** Troca o refresh token por um novo par (rotação). Chamadas simultâneas compartilham a mesma troca. */
export function refreshSession(): Promise<boolean> {
  if (!refreshToken) return Promise.resolve(false);
  refreshing = refreshing || (async () => {
    try {
      const r = await fetch(`${BASE}/api/auth/refresh`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ refresh_token: refreshToken }) });
      if (!r.ok) return false;
      const d = await r.json();
      token = d.token; refreshToken = d.refresh_token || refreshToken;
      await persist();
      return true;
    } catch { return false; } finally { setTimeout(() => { refreshing = null; }, 0); }
  })();
  return refreshing;
}
const isPublic = (path: string) => PUBLIC.some((p) => path.includes(p));

/** Motivo do último encerramento de sessão (ex.: conta acessada em outro aparelho), mostrado na tela de login. */
export let sessaoMsg = "";
export const takeSessaoMsg = () => { const m = sessaoMsg; sessaoMsg = ""; return m; };

export class ApiError extends Error { status = 0; detail: any = null; }

async function handle(r: Response, path: string, sentToken: string | null = token) {
  const text = await r.text();
  let data: any = null;
  try { data = text ? JSON.parse(text) : null; } catch { data = text; }
  if (!r.ok) {
    if (r.status === 401 && !isPublic(path) && sentToken && sentToken === token) { if (/outro aparelho/.test(data?.detail || "")) sessaoMsg = data.detail; await clearSession(); onUnauthorized?.(); }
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

async function req(method: string, path: string, body?: any, params?: Record<string, any>, retry = true): Promise<any> {
  await tokenReady;
  if (!token && refreshToken && !isPublic(path)) await refreshSession();
  const sent = token;
  const headers: Record<string, string> = { Accept: "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const r = await fetch(`${BASE}/api${path}${qs(params)}`, { method, headers, body: body !== undefined ? JSON.stringify(body) : undefined });
  if (r.status === 401 && retry && !isPublic(path) && refreshToken && (await refreshSession())) return req(method, path, body, params, false);
  return handle(r, path, sent);
}

export const api = {
  get: (p: string, params?: Record<string, any>) => req("GET", p, undefined, params),
  post: (p: string, body?: any) => req("POST", p, body),
  put: (p: string, body?: any) => req("PUT", p, body),
  del: (p: string) => req("DELETE", p),
};

export async function upload(path: string, file: LocalFile, fields: Record<string, string> = {}, retry = true): Promise<any> {
  await tokenReady;
  const r = await uploadForm(`${BASE}/api${path}`, { fields, files: { file }, headers: token ? { Authorization: `Bearer ${token}` } : undefined });
  if (r.status === 401 && retry && refreshToken && (await refreshSession())) return upload(path, file, fields, false);
  return handle(r, path);
}

/** Multipart com vários arquivos no mesmo campo (ex.: files[]) + campos de texto. */
export async function uploadMany(path: string, fields: Record<string, string>, files: LocalFile[], field = "files", retry = true): Promise<any> {
  await tokenReady;
  const form = new FormData();
  for (const [k, v] of Object.entries(fields)) form.append(k, v);
  for (const f of files) form.append(field, await toFormDataPart(f), fileNameFor(f));
  const init = { method: "POST", body: form, headers: token ? { Authorization: `Bearer ${token}` } : undefined };
  const url = `${BASE}/api${path}`;
  const r = Platform.OS === "web" ? await fetch(url, init) : await expoFetch(url, init as any);
  if (r.status === 401 && retry && refreshToken && (await refreshSession())) return uploadMany(path, fields, files, field, false);
  return handle(r as any, path);
}

export function errMsg(e: any) {
  const d = e?.detail;
  if (d == null) return e?.message || "Algo deu errado. Tente novamente.";
  if (typeof d === "string") return d;
  if (Array.isArray(d)) return d.map((x) => x?.msg || JSON.stringify(x)).join(" ");
  return d.msg || d.message || String(d);
}

export const fileUrl = (id?: string | null) => (id ? `${BASE}/api/files/${id}?auth=${token}` : undefined);
export const authUrl = (path: string) => `${BASE}/api${path}${path.includes("?") ? "&" : "?"}auth=${token}`;

/** POST que devolve um PDF sem salvar nada (ex.: "Imprimir" da nova simulação): no navegador abre em nova aba; no celular abre a folha do sistema (imprimir, WhatsApp, salvar). */
export const postPdf = (path: string, body: any, filename: string) => postDownload(path, body, filename, "application/pdf");

/** POST que devolve um arquivo (PDF, Excel, CSV): no navegador abre/baixa; no celular salva no cache e abre a folha de compartilhamento. */
export async function postDownload(path: string, body: any, filename: string, mimeType: string) {
  const doFetch: any = Platform.OS === "web" ? fetch : expoFetch;
  const r = await doFetch(`${BASE}/api${path}`, { method: "POST", headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` }, body: JSON.stringify(body) });
  if (!r.ok) {
    let msg = "Não foi possível gerar o arquivo";
    try { const j = await r.json(); if (typeof j?.detail === "string") msg = j.detail; } catch { /* corpo não é JSON */ }
    throw new Error(msg);
  }
  const pdf = mimeType === "application/pdf";
  const cd = r.headers?.get?.("content-disposition") || "";
  const u8 = /filename\*=UTF-8''([^;]+)/.exec(cd)?.[1];
  filename = (u8 && decodeURIComponent(u8)) || (/filename="?([^";]+)/.exec(cd) || [])[1] || filename;
  if (Platform.OS === "web") {
    const url = URL.createObjectURL(await r.blob());
    if (pdf) { window.open(url, "_blank"); return; }
    const a = document.createElement("a"); a.href = url; a.download = filename; a.click(); return;
  }
  const bytes = new Uint8Array(await r.arrayBuffer());
  let bin = "";
  for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode(...Array.from(bytes.subarray(i, i + 0x8000)));
  const dest = `${FileSystem.cacheDirectory}${filename.replace(/[^\w.-]+/g, "_")}`;
  await FileSystem.writeAsStringAsync(dest, btoa(bin), { encoding: FileSystem.EncodingType.Base64 });
  await Sharing.shareAsync(dest, { mimeType, dialogTitle: filename, ...(pdf ? { UTI: "com.adobe.pdf" } : {}) });
}

/** IMPRIMIR: gera o PDF e abre a impressão NATIVA (Android Print Framework/Mopria, AirPrint). No navegador abre o PDF (impressão do sistema). */
export async function printPdf(path: string, body: any, filename: string) {
  const doFetch: any = Platform.OS === "web" ? fetch : expoFetch;
  const r = await doFetch(`${BASE}/api${path}`, body ? { method: "POST", headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` }, body: JSON.stringify(body) } : { headers: { Authorization: `Bearer ${token}` } });
  if (!r.ok) {
    let msg = "Não foi possível gerar o PDF";
    try { const j = await r.json(); if (typeof j?.detail === "string") msg = j.detail; } catch { /* corpo não é JSON */ }
    throw new Error(msg);
  }
  if (Platform.OS === "web") {
    const url = URL.createObjectURL(await r.blob());
    const w = window.open(url, "_blank");
    if (w && !/Android|iPhone|iPad/i.test(navigator.userAgent)) w.addEventListener?.("load", () => w.print());
    return;
  }
  const bytes = new Uint8Array(await r.arrayBuffer());
  let bin = "";
  for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode(...Array.from(bytes.subarray(i, i + 0x8000)));
  const dest = `${FileSystem.cacheDirectory}${filename.replace(/[^\w.-]+/g, "_")}`;
  await FileSystem.writeAsStringAsync(dest, btoa(bin), { encoding: FileSystem.EncodingType.Base64 });
  try {
    await Print.printAsync({ uri: dest });
  } catch (e: any) {
    if (/cancel/i.test(String(e?.message || e))) return;
    throw new Error("Nenhuma impressora encontrada");
  }
}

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
