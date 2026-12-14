import { setWhatsUser } from "@/lib/whats";
import { ehCelular } from "@/version";
import { createContext, useContext, useEffect, useState, useCallback } from "react";
import { setRemetente } from "@/components/WhatsAcesso";
import { startAuthentication } from "@simplewebauthn/browser";
import { api, loadRegional, setImob, resetImob } from "@/lib/api";
import { getToken, getRefresh, saveSession, clearSession, updateTokens, noSimulador, simChave, limparSim } from "@/lib/session";
import axios from "axios";

const Ctx = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [meta, setMeta] = useState(null);

  const refresh = useCallback(async () => {
    if (noSimulador() && !getToken() && simChave()) {
      try {
        const { data } = await axios.post(`${process.env.REACT_APP_BACKEND_URL}/api/simulador/token`, { chave: simChave() });
        updateTokens(data.token);
      } catch (e) { if (e?.response) limparSim(); }
    }
    if (!getToken() && getRefresh()) {
      try {
        const { data } = await axios.post(`${process.env.REACT_APP_BACKEND_URL}/api/auth/refresh`, { refresh_token: getRefresh() });
        updateTokens(data.token, data.refresh_token);
      } catch { clearSession(); }
    }
    if (!getToken()) return setUser(false);
    try {
      const { data } = await api.get("/auth/me");
      try { localStorage.setItem("cv_user_cache", JSON.stringify(data)); } catch { /* sem espaço */ }
      await loadRegional();
      setUser(data);
      setWhatsUser(data);
      setRemetente(data);
      setImob(data.imobiliaria_id || "luh", true);
      const m = await api.get("/meta");
      setMeta(m.data);
    } catch (e) {
      // sem internet (sem resposta do servidor): o app instalado abre com o último usuário conhecido (fichas offline continuam acessíveis)
      const cache = !e?.response && JSON.parse(localStorage.getItem("cv_user_cache") || "null");
      if (cache) { setUser(cache); setWhatsUser(cache); return; }
      setUser(false);
      setWhatsUser(null);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const start = async (data, via) => {
    saveSession(data);
    await loadRegional();
    if (via === "senha" && ehCelular()) sessionStorage.setItem("cv_offer_bio", "1");
    setUser(data.user);
    setWhatsUser(data.user);
    setRemetente(data.user);
    setImob(data.user?.imobiliaria_id || "luh", true);
    const m = await api.get("/meta");
    setMeta(m.data);
    return data.user;
  };
  const login = async (email, password, manter, forcar = false) => start((await api.post("/auth/login", { email, password, manter, forcar })).data, "senha");
  const loginBio = async (manter, forcar = false) => {
    const { data: o } = await api.post("/auth/webauthn/login/options");
    const credential = await startAuthentication({ optionsJSON: o.options });
    return start((await api.post("/auth/webauthn/login/verify", { challenge_id: o.challenge_id, credential, manter, forcar })).data, "biometria");
  };
  const logout = async () => {
    try { await api.post("/auth/logout"); } catch { /* sessão já encerrada */ }
    clearSession();
    resetImob();
    setUser(false);
    setWhatsUser(null);
  };
  const can = (p) => !!user && user.permissions?.includes(p);

  return <Ctx.Provider value={{ user, meta, login, loginBio, logout, refresh, can }}>{children}</Ctx.Provider>;
}

export const useAuth = () => useContext(Ctx);
