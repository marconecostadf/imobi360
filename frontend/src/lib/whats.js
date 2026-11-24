// "WHATSAPP QUE USO": todos os botões/links que abrem o WhatsApp passam por aqui (wa.me → app escolhido). Mensagens automáticas do servidor não passam.
import { toast } from "sonner";

let USER = null;
export const setWhatsUser = (u) => { USER = u || null; };
const UA = () => navigator.userAgent || "";
export const ehAndroid = () => /Android/i.test(UA());
export const ehIphone = () => /iPhone|iPad|iPod/i.test(UA()) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
export const ehCelular = () => ehAndroid() || ehIphone() || /Mobile/i.test(UA());
const RE = /^https?:\/\/(wa\.me|api\.whatsapp\.com|(?:www\.)?whatsapp\.com\/send)/i;
export const ehWhats = (url) => typeof url === "string" && RE.test(url);
const PKG = { whatsapp: "com.whatsapp", business: "com.whatsapp.w4b" };

export function partes(url) {
  const u = new URL(url);
  const phone = (u.hostname === "wa.me" ? u.pathname.replace(/\//g, "") : u.searchParams.get("phone") || "").replace(/\D/g, "");
  return { phone, text: u.searchParams.get("text") || "" };
}

const waMe = (p, t) => `https://wa.me/${p}${t ? `?text=${encodeURIComponent(t)}` : ""}`;
export const urlWeb = (p, t) => `https://web.whatsapp.com/send?${p ? `phone=${p}&` : ""}text=${encodeURIComponent(t)}`;
export const urlIntent = (p, t, app) => `intent://send?${p ? `phone=${p}&` : ""}text=${encodeURIComponent(t)}#Intent;scheme=whatsapp;package=${PKG[app]};S.browser_fallback_url=${encodeURIComponent(waMe(p, t))};end`;

// Decide o destino (testável): { modo, url }
export function destino(url, pref = USER?.whatsapp_pref || {}, ambiente = { android: ehAndroid(), iphone: ehIphone(), celular: ehCelular() }) {
  const { phone, text } = partes(url);
  if (!ambiente.celular) {
    return (pref.computador || "web") === "app" ? { modo: "app_pc", url: `whatsapp://send?${phone ? `phone=${phone}&` : ""}text=${encodeURIComponent(text)}`, web: urlWeb(phone, text) } : { modo: "web", url: urlWeb(phone, text) };
  }
  if (ambiente.iphone || !ambiente.android) return { modo: "padrao", url: waMe(phone, text) };
  const c = pref.celular || "perguntar";
  if (c === "whatsapp" || c === "business") return { modo: c, url: urlIntent(phone, text, c) };
  return { modo: "perguntar", phone, text };
}

export function abrirWhats(url) {
  const d = destino(url);
  if (d.modo === "perguntar") {
    const app = window.confirm("Qual WhatsApp você usa para atender clientes?\n\nOK = WhatsApp Business\nCancelar = WhatsApp") ? "business" : "whatsapp";
    window.location.href = urlIntent(d.phone, d.text, app);
    return;
  }
  if (d.modo === "whatsapp" || d.modo === "business") { window.location.href = d.url; return; }
  if (d.modo === "app_pc") {
    let saiu = false;
    const blur = () => { saiu = true; };
    window.addEventListener("blur", blur, { once: true });
    window.location.href = d.url;
    setTimeout(() => {
      window.removeEventListener("blur", blur);
      if (saiu || document.hidden) return;
      if (!ORIG_OPEN(d.web, "_blank")) toast("Aplicativo do WhatsApp não abriu", { action: { label: "Abrir no WhatsApp Web", onClick: () => ORIG_OPEN(d.web, "_blank") } });
    }, 1500);
    return;
  }
  ORIG_OPEN(d.url, "_blank");
}

const ORIG_OPEN = window.open.bind(window);
// Intercepta links/janelas wa.me quando há usuário logado (páginas públicas de clientes seguem o padrão)
export function instalarWhats() {
  if (window.__whatsInstalado) return;
  window.__whatsInstalado = true;
  window.__whatsDestino = destino;
  window.open = (url, ...r) => (USER && ehWhats(url) ? (abrirWhats(url), null) : ORIG_OPEN(url, ...r));
  document.addEventListener("click", (e) => {
    const a = e.target?.closest?.("a[href]");
    if (!a || !USER || !ehWhats(a.href) || e.defaultPrevented) return;
    e.preventDefault();
    abrirWhats(a.href);
  }, true);
}
