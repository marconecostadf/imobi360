import { createContext, useCallback, useContext, useEffect, useState, ReactNode } from "react";
import { api, loadToken, saveToken, setUnauthorizedHandler } from "@/src/api";
import { registerPush, unregisterPush, pushSupported } from "@/src/push";

type Ctx = {
  user: any; meta: any; unread: number; notifs: any[];
  login: (e: string, p: string) => Promise<any>; logout: () => Promise<void>;
  refresh: () => Promise<void>; loadNotifs: () => Promise<void>; can: (p: string) => boolean;
};
const AuthCtx = createContext<Ctx>(null as any);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<any>(null);
  const [meta, setMeta] = useState<any>(null);
  const [notifs, setNotifs] = useState<any[]>([]);
  const [unread, setUnread] = useState(0);

  const refresh = useCallback(async () => {
    const t = await loadToken();
    if (!t) return setUser(false);
    try {
      const me = await api.get("/auth/me");
      setUser(me);
      setMeta(await api.get("/meta"));
    } catch {
      setUser(false);
    }
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(() => { saveToken(null); setUser(false); });
    refresh();
  }, [refresh]);

  const loadNotifs = useCallback(async () => {
    try { const d = await api.get("/notifications"); setNotifs(d.items || []); setUnread(d.unread || 0); } catch {}
  }, []);

  const logged = !!user && !user.must_change_password;
  const canNotif = logged && user.permissions?.includes("notificacoes.ver");
  useEffect(() => {
    if (!canNotif) return;
    loadNotifs();
    const h = setInterval(loadNotifs, 30000);
    return () => clearInterval(h);
  }, [canNotif, loadNotifs]);

  useEffect(() => {
    if (logged && pushSupported()) registerPush(false).catch(() => {});
  }, [logged]);

  const login = async (email: string, password: string) => {
    const d = await api.post("/auth/login", { email: email.trim(), password });
    await saveToken(d.token);
    setUser(d.user);
    setMeta(await api.get("/meta"));
    return d.user;
  };
  const logout = async () => {
    await unregisterPush().catch(() => {});
    await saveToken(null);
    setUser(false);
    setNotifs([]);
    setUnread(0);
  };
  const can = (p: string) => !!user && !!user.permissions?.includes(p);

  return <AuthCtx.Provider value={{ user, meta, login, logout, refresh, can, notifs, unread, loadNotifs }}>{children}</AuthCtx.Provider>;
}

export const useAuth = () => useContext(AuthCtx);
