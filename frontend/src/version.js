// Versão BASE (só muda em salto de versão). O número real é atribuído a cada build implantado (GET /api/version) e definido no início do app.
export let APP_VERSION = "1.0.29";
export { BUILD_ID } from "@/build_info";
export const definirVersao = (v) => { if (v) APP_VERSION = v; };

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
