import { createContext, useContext, useEffect, useState, useCallback } from "react";
import { setRemetente } from "@/components/WhatsAcesso";
import { startAuthentication } from "@simplewebauthn/browser";
import { api } from "@/lib/api";
import { getToken, getRefresh, saveSession, clearSession, updateTokens } from "@/lib/session";
import axios from "axios";

const Ctx = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [meta, setMeta] = useState(null);

  const refresh = useCallback(async () => {
    if (!getToken() && getRefresh()) {
      try {
        const { data } = await axios.post(`${process.env.REACT_APP_BACKEND_URL}/api/auth/refresh`, { refresh_token: getRefresh() });
        updateTokens(data.token, data.refresh_token);
      } catch { clearSession(); }
    }
    if (!getToken()) return setUser(false);
    try {
      const { data } = await api.get("/auth/me");
      setUser(data);
      setRemetente(data);
      const m = await api.get("/meta");
      setMeta(m.data);
    } catch {
      setUser(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const start = async (data, via) => {
    saveSession(data);
    if (via === "senha") sessionStorage.setItem("cv_offer_bio", "1");
    setUser(data.user);
    setRemetente(data.user);
    const m = await api.get("/meta");
    setMeta(m.data);
    return data.user;
  };
  const login = async (email, password, manter) => start((await api.post("/auth/login", { email, password, manter })).data, "senha");
  const loginBio = async (manter) => {
    const { data: o } = await api.post("/auth/webauthn/login/options");
    const credential = await startAuthentication({ optionsJSON: o.options });
    return start((await api.post("/auth/webauthn/login/verify", { challenge_id: o.challenge_id, credential, manter })).data, "biometria");
  };
  const logout = async () => {
    try { await api.post("/auth/logout"); } catch { /* sessão já encerrada */ }
    clearSession();
    setUser(false);
  };
  const can = (p) => !!user && user.permissions?.includes(p);

  return <Ctx.Provider value={{ user, meta, login, loginBio, logout, refresh, can }}>{children}</Ctx.Provider>;
}

export const useAuth = () => useContext(Ctx);
