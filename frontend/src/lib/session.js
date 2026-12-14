// Armazenamento da sessão: "manter conectado" usa localStorage; senão sessionStorage (acaba ao fechar o navegador).
const store = () => (localStorage.getItem("cv_persist") === "1" ? localStorage : sessionStorage);

// Simulador instalável (/simulador): acesso próprio, guardado à parte da sessão do sistema (não se misturam).
export const noSimulador = () => window.location.pathname.startsWith("/simulador");
export const simChave = () => localStorage.getItem("sim_chave");
export const salvarSim = ({ chave, token }) => { if (chave) localStorage.setItem("sim_chave", chave); if (token) localStorage.setItem("sim_token", token); };
export const limparSim = () => { localStorage.removeItem("sim_chave"); localStorage.removeItem("sim_token"); };
export const tokenSistema = () => store().getItem("cv_token") || localStorage.getItem("cv_token");

export const getToken = () => (noSimulador() ? localStorage.getItem("sim_token") : tokenSistema());
export const getRefresh = () => (noSimulador() ? null : store().getItem("cv_refresh"));

export function saveSession({ token, refresh_token, persistent }) {
  clearSession();
  if (persistent) localStorage.setItem("cv_persist", "1");
  const s = persistent ? localStorage : sessionStorage;
  s.setItem("cv_token", token);
  if (refresh_token) s.setItem("cv_refresh", refresh_token);
}

export function updateTokens(token, refresh_token) {
  if (noSimulador()) return localStorage.setItem("sim_token", token);
  const s = store();
  s.setItem("cv_token", token);
  if (refresh_token) s.setItem("cv_refresh", refresh_token);
}

export function clearSession() {
  if (noSimulador()) return localStorage.removeItem("sim_token");
  ["cv_token", "cv_refresh", "cv_persist", "cv_imob", "novidades_ver_depois"].forEach((k) => { localStorage.removeItem(k); sessionStorage.removeItem(k); });
}

// Biometria cadastrada neste dispositivo (não é apagada ao sair).
export const bioInfo = () => { try { return JSON.parse(localStorage.getItem("cv_bio") || "null"); } catch { return null; } };
export const setBioInfo = (v) => (v ? localStorage.setItem("cv_bio", JSON.stringify(v)) : localStorage.removeItem("cv_bio"));
