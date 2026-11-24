// FONTE ÚNICA da versão: web/PWA, public/version.json e mobile/app.json saem deste número (scripts_version.js sincroniza no build).
export const APP_VERSION = "1.0.26";

const standalone = () => window.matchMedia?.("(display-mode: standalone)").matches || window.navigator.standalone === true;
export const isIOS = () => /iphone|ipad|ipod/i.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
/** Celular/tablet (app instalado ou navegador do celular). Computador = desktop/notebook: sem cobrança de versão e sem biometria. */
export const ehCelular = () => /android|iphone|ipad|ipod|mobile/i.test(navigator.userAgent) || isIOS();
export const plataforma = () => (standalone() ? (isIOS() ? "ios_pwa" : "pwa") : "web");
export const nomeAparelho = () => {
  const ua = navigator.userAgent;
  const so = /android/i.test(ua) ? "Android" : isIOS() ? "iPhone/iPad" : /windows/i.test(ua) ? "Windows" : /mac os/i.test(ua) ? "Mac" : /linux/i.test(ua) ? "Linux" : "Aparelho";
  const nav = /edg\//i.test(ua) ? "Edge" : /chrome|crios/i.test(ua) ? "Chrome" : /firefox|fxios/i.test(ua) ? "Firefox" : /safari/i.test(ua) ? "Safari" : "Navegador";
  return `${nav} · ${so}${standalone() ? " (app instalado)" : ""}`;
};
