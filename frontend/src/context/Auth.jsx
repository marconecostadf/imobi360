import { createContext, useContext, useEffect, useState, useCallback } from "react";
import { api } from "@/lib/api";

const Ctx = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [meta, setMeta] = useState(null);

  const refresh = useCallback(async () => {
    if (!localStorage.getItem("cv_token")) return setUser(false);
    try {
      const { data } = await api.get("/auth/me");
      setUser(data);
      const m = await api.get("/meta");
      setMeta(m.data);
    } catch {
      setUser(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const login = async (email, password) => {
    const { data } = await api.post("/auth/login", { email, password });
    localStorage.setItem("cv_token", data.token);
    setUser(data.user);
    const m = await api.get("/meta");
    setMeta(m.data);
    return data.user;
  };
  const logout = () => {
    localStorage.removeItem("cv_token");
    setUser(false);
  };
  const can = (p) => !!user && user.permissions?.includes(p);

  return <Ctx.Provider value={{ user, meta, login, logout, refresh, can }}>{children}</Ctx.Provider>;
}

export const useAuth = () => useContext(Ctx);
