import React from "react";
import axios from "axios";
import { getToken, getRefresh, updateTokens, clearSession, noSimulador, simChave, limparSim } from "@/lib/session";

export const BASE = process.env.REACT_APP_BACKEND_URL;
const _coll = new Intl.Collator("pt-BR", { numeric: true, sensitivity: "base" });
export const natCmp = (a, b) => _coll.compare(String(a ?? ""), String(b ?? ""));
export const api = axios.create({ baseURL: `${BASE}/api` });

// Marca da imobiliária nas páginas públicas: vem do link (?imob=), do usuário logado ou da resposta do servidor
let imob = new URLSearchParams(window.location.search).get("imob") || localStorage.getItem("cv_imob") || "";
export const getImob = () => imob;
export const resetImob = () => { localStorage.removeItem("cv_imob"); imob = ""; window.dispatchEvent(new Event("cv-imob")); };
export const setImob = (tid, persistir = false) => {
  if (persistir && tid) localStorage.setItem("cv_imob", tid);  // só o usuário logado fica guardado; páginas públicas valem só nesta visita
  if (!tid || tid === imob) return;
  imob = tid;
  window.dispatchEvent(new Event("cv-imob"));
};
const MARCA = ["/public/identidade", "/public/contato", "/public/logo", "/public/icone"];
api.interceptors.request.use((cfg) => {
  const t = getToken();
  if (t) cfg.headers.Authorization = `Bearer ${t}`;
  if (localStorage.getItem("modo_teste") === "1") cfg.headers["X-Modo-Teste"] = "1";
  else if (localStorage.getItem("ver_teste") === "1") cfg.headers["X-Ver-Teste"] = "1";
  if (imob && MARCA.some((p) => cfg.url?.startsWith(p))) cfg.params = { ...cfg.params, imob };
  return cfg;
});

let refreshing = null;
const PUBLIC = ["/auth/login", "/auth/refresh", "/auth/webauthn/login", "/auth/signup", "/auth/forgot"];
api.interceptors.response.use(
  (r) => { const h = r.headers?.["x-imobiliaria"]; if (h) setImob(h); return r; },
  async (e) => {
    const cfg = e.config || {};
    if (e.response?.status === 401 && noSimulador() && !cfg.url?.includes("/simulador/")) {
      // simulador instalado: renova o acesso com a chave do aparelho; chave revogada (corretor inativado) volta para o login do simulador
      if (simChave() && !cfg._retry) {
        cfg._retry = true;
        try {
          const { data } = await axios.post(`${BASE}/api/simulador/token`, { chave: simChave() });
          updateTokens(data.token);
          cfg.headers.Authorization = `Bearer ${data.token}`;
          return api(cfg);
        } catch (er) { if (er?.response?.status !== 401) return Promise.reject(e); }
      }
      limparSim();
      window.dispatchEvent(new CustomEvent("sim-sair", { detail: e.response?.data?.detail }));
      return Promise.reject(e);
    }
    if (e.response?.status === 401 && !PUBLIC.some((p) => cfg.url?.includes(p))) {
      if (/outro aparelho/.test(e.response?.data?.detail || "")) sessionStorage.setItem("cv_sessao_msg", e.response.data.detail);
      const rt = getRefresh();
      if (rt && !cfg._retry) {
        cfg._retry = true;
        try {
          refreshing = refreshing || axios.post(`${BASE}/api/auth/refresh`, { refresh_token: rt }).finally(() => { setTimeout(() => { refreshing = null; }, 0); });
          const { data } = await refreshing;
          updateTokens(data.token, data.refresh_token);
          cfg.headers.Authorization = `Bearer ${data.token}`;
          return api(cfg);
        } catch (er) { if (/outro aparelho/.test(er?.response?.data?.detail || "")) sessionStorage.setItem("cv_sessao_msg", er.response.data.detail); }
      }
      clearSession();
      if (!window.location.pathname.startsWith("/login")) window.location.href = "/login";
    }
    return Promise.reject(e);
  }
);

export function errMsg(e) {
  const d = e?.response?.data?.detail;
  if (e instanceof RangeError) return "Informe uma data e hora válidas";
  if (d == null) return e?.message || "Algo deu errado. Tente novamente.";
  if (typeof d === "string") return d;
  if (Array.isArray(d)) return d.map((x) => x?.msg || JSON.stringify(x)).join(" ");
  if (d.falhas?.length) return `${d.message} Falharam: ${d.falhas.join(" · ")} (detalhes em Testes de regressão)`;
  return d.message || d.msg || String(d);
}

export const fileUrl = (id) => (id ? `${BASE}/api/files/${id}?auth=${getToken()}` : null);
export const fileDownloadUrl = (id) => (id ? `${BASE}/api/files/${id}?auth=${getToken()}&download=true` : null);
export const publicFileUrl = (id) => (id ? `${BASE}/api/public/files/${id}` : null);

export const brl = (v) =>
  v == null || isNaN(v) ? "-" : Number(v).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
export const num = (v, d = 2) => (v == null || v === "" ? "-" : Number(v).toLocaleString("pt-BR", { maximumFractionDigits: d }));
export const fmtDate = (s) => {
  if (!s) return "-";
  if (/^\d{2}\/\d{2}\/\d{4}/.test(s)) return s.slice(0, 10);
  const d = new Date(s.length === 10 ? s + "T12:00:00" : s);
  return isNaN(d) ? s : d.toLocaleDateString("pt-BR");
};
export const DATA_INVALIDA = "Data inválida – corrigir";
export const dataOk = (s) => !!s && !isNaN(new Date(s).getTime());
export const fmtDateTime = (s) => (!s ? "-" : dataOk(s) ? new Date(s).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short", timeZone: "America/Sao_Paulo" }) : DATA_INVALIDA);
export const fmtAgenda = (s) => (dataOk(s) ? fmtDateTime(s) : DATA_INVALIDA);
export const diaAgenda = (s) => (dataOk(s) ? new Date(s).toLocaleDateString("pt-BR", { timeZone: "America/Sao_Paulo" }) : DATA_INVALIDA);
// ISO (UTC) → "aaaa-mm-ddThh:mm" no horário local; vazio se inválido
export const isoParaLocal = (s) => (dataOk(s) ? new Date(s).toLocaleString("sv", { timeZone: "America/Sao_Paulo" }).slice(0, 16).replace(" ", "T") : "");
// data "aaaa-mm-dd" + hora "hh:mm" (Brasília) → ISO; erro com mensagem clara
export const montarDataHora = (d, t) => {
  const dt = new Date(`${d}T12:00:00Z`);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(d || "") || isNaN(dt.getTime()) || dt.toISOString().slice(0, 10) !== d) throw new Error("Informe uma data válida");
  if (!/^([01]\d|2[0-3]):[0-5]\d$/.test(t || "")) throw new Error("Informe a hora no formato hh:mm");
  return new Date(`${d}T${t}:00-03:00`).toISOString();
};
// valor de <input type="datetime-local"> → ISO; erro claro
export const localParaIso = (v) => montarDataHora((v || "").slice(0, 10), (v || "").slice(11, 16));

// Telefones estrangeiros ficam como "+CC número"; "+55" vira o número nacional (como sempre foi gravado).
export const digits = (s) => {
  const t = String(s || ""), d = t.replace(/\D/g, "");
  return /^\s*\+/.test(t) ? (d.startsWith("55") ? d.slice(2) : `+${d}`) : d;
};
export const PAISES = [["55", "Brasil"], ["1", "EUA/Canadá"], ["351", "Portugal"], ["54", "Argentina"], ["595", "Paraguai"], ["598", "Uruguai"], ["56", "Chile"], ["57", "Colômbia"], ["51", "Peru"], ["591", "Bolívia"], ["34", "Espanha"], ["39", "Itália"], ["44", "Reino Unido"], ["49", "Alemanha"], ["33", "França"], ["353", "Irlanda"], ["41", "Suíça"], ["81", "Japão"]];
export const splitPhone = (v) => {
  const d = digits(v);
  if (!d.startsWith("+")) return ["55", d];
  const n = d.slice(1), cc = PAISES.map((p) => p[0]).sort((a, b) => b.length - a.length).find((c) => n.startsWith(c)) || n.slice(0, 2);
  return [cc, n.slice(cc.length)];
};
export const toE164 = (v) => { const [cc, n] = splitPhone(v); const d = digits(n).replace(/\D/g, ""); return d ? `+${cc}${d}` : ""; };
export const telOk = (v) => { const [cc, n] = splitPhone(v); const d = digits(n).replace(/\D/g, ""); return !d || (cc === "55" ? [10, 11].includes(d.length) : d.length >= 6); };
export const waNum = (p) => { const d = digits(p); return d.startsWith("+") ? d.slice(1) : `55${d.replace(/^55(?=\d{10,11}$)/, "")}`; };
export const maskCPF = (v) => digits(v).slice(0, 11).replace(/(\d{3})(\d)/, "$1.$2").replace(/(\d{3})(\d)/, "$1.$2").replace(/(\d{3})(\d{1,2})$/, "$1-$2");
export const maskCNPJ = (v) =>
  digits(v).slice(0, 14).replace(/^(\d{2})(\d)/, "$1.$2").replace(/^(\d{2})\.(\d{3})(\d)/, "$1.$2.$3").replace(/\.(\d{3})(\d)/, ".$1/$2").replace(/(\d{4})(\d)/, "$1-$2");
export const maskDoc = (v) => (digits(v).length > 11 ? maskCNPJ(v) : maskCPF(v));
// Configuração central (Configurações → Regional): lista de países, máscaras e país padrão.
export const REGIONAL = { pais_padrao: "55", masks: {} };
export const applyMask = (mask, d) => {
  if (!mask) return d.replace(/(\d{3})(?=\d)/g, "$1 ");
  let out = "", j = 0;
  for (const ch of mask) { if (j >= d.length) break; if (ch === "0") out += d[j++]; else out += ch; }
  return out + d.slice(j);
};
export const maskLocal = (cc, n) => { const d = digits(n).replace(/^\+/, ""); const m = REGIONAL.masks[cc]; const cel = m && (m.cel.match(/0/g) || []).length; return applyMask(m ? (d.length >= cel ? m.cel : m.fixo) : "", d); };
export async function loadRegional() {
  try {
    const { data } = await api.get("/config/regional");
    PAISES.splice(0, PAISES.length, ...data.paises.map((p) => [p.ddi, p.nome]));
    REGIONAL.pais_padrao = data.pais_padrao;
    REGIONAL.masks = Object.fromEntries(data.paises.map((p) => [p.ddi, { cel: p.mascara_cel, fixo: p.mascara_fixo }]));
  } catch { /* mantém a lista padrão */ }
}
export const fmtTelIntl = (v) => { if (!v) return ""; const [cc, n] = splitPhone(v); return `+${cc} ${cc === "55" ? maskBR(n) : maskLocal(cc, n)}`; };
export const maskPhone = (v) => {
  const [cc, n] = splitPhone(v);
  if (cc !== "55") return n ? `+${cc} ${maskLocal(cc, n)}` : `+${cc} `;
  return maskBR(n);
};
const maskBR = (v) => {
  const d = digits(v).slice(0, 11);
  if (d.length <= 10) return d.replace(/(\d{2})(\d)/, "($1) $2").replace(/(\d{4})(\d)/, "$1-$2");
  return d.replace(/(\d{2})(\d)/, "($1) $2").replace(/(\d{5})(\d)/, "$1-$2");
};
export const maskCEP = (v) => digits(v).slice(0, 8).replace(/(\d{5})(\d)/, "$1-$2");

export function validCPF(cpf) {
  const c = digits(cpf);
  if (c.length !== 11 || /^(\d)\1+$/.test(c)) return false;
  for (const i of [9, 10]) {
    let s = 0;
    for (let n = 0; n < i; n++) s += Number(c[n]) * (i + 1 - n);
    if (((s * 10) % 11) % 10 !== Number(c[i])) return false;
  }
  return true;
}

export async function viaCep(cep) {
  const d = digits(cep);
  if (d.length !== 8) return null;
  const j = await fetch(`https://viacep.com.br/ws/${d}/json/`).then((r) => r.json()).catch(() => ({ erro: true }));
  if (!j.erro) return j;
  const b = await fetch(`https://brasilapi.com.br/api/cep/v2/${d}`).then((r) => (r.ok ? r.json() : null)).catch(() => null);
  return b ? { logradouro: b.street || "", bairro: b.neighborhood || "", localidade: b.city, uf: b.state } : null;
}

export const hoursLeft = (iso) => (iso ? Math.round((new Date(iso) - new Date()) / 36e5) : null);
export const tempoRestante = (iso) => {
  if (!iso) return "";
  const m = Math.max(0, Math.ceil((new Date(iso) - new Date()) / 6e4));
  if (m >= 2880) { const h = Math.floor((m % 1440) / 60); return `${Math.floor(m / 1440)} dias${h ? ` ${h}h` : ""}`; }
  return m < 60 ? `${m} min` : `${Math.floor(m / 60)}h${m % 60 ? String(m % 60).padStart(2, "0") : ""}`;
};
export const useTick = (ms = 30000) => {
  const [, setT] = React.useState(0);
  React.useEffect(() => { const i = setInterval(() => setT((x) => x + 1), ms); return () => clearInterval(i); }, [ms]);
};

export const nomeArquivo = (r, padrao) => { const h = r.headers?.["content-disposition"] || ""; const u = /filename\*=UTF-8''([^;]+)/.exec(h)?.[1]; return (u && decodeURIComponent(u)) || (/filename="?([^";]+)/.exec(h) || [])[1] || padrao; };
export async function openBlob(path, filename) {
  const r = await api.get(path, { responseType: "blob" });
  if (filename === true) filename = nomeArquivo(r, "arquivo.pdf");
  const url = URL.createObjectURL(r.data);
  if (filename) {
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.click();
  } else window.open(url, "_blank");
}
