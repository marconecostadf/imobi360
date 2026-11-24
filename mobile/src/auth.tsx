import { setWhatsUser } from "@/src/whats";
import { createContext, useCallback, useContext, useEffect, useState, ReactNode } from "react";
import { setRemetente } from "@/src/components/WhatsAcesso";
import { setImobMarca } from "@/src/marca";
import { api, clearSession, loadSession, saveSession, setUnauthorizedHandler } from "@/src/api";
import { setRegional } from "@/src/format";
import { unregisterPush } from "@/src/push";
import { bioInfo, confirmBio, setBioInfo } from "@/src/bio";

type Ctx = {
  user: any; meta: any; unread: number; notifs: any[];
  login: (e: string, p: string, manter: boolean, forcar?: boolean) => Promise<any>; loginBio: (forcar?: boolean) => Promise<any>; logout: () => Promise<void>;
  refresh: () => Promise<void>; loadNotifs: () => Promise<void>; can: (p: string) => boolean;
  offerBio: boolean; clearOfferBio: () => void;
};
const AuthCtx = createContext<Ctx>(null as any);

export class BioError extends Error { kind: "cancel" | "fail" | "unknown" | "server" = "fail"; }

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<any>(null);
  const [meta, setMeta] = useState<any>(null);
  const [notifs, setNotifs] = useState<any[]>([]);
  const [unread, setUnread] = useState(0);
  const [offerBio, setOfferBio] = useState(false);

  const refresh = useCallback(async () => {
    const t = await loadSession();
    if (!t) return setUser(false);
    try {
      const me = await api.get("/auth/me");
      setMeta(await api.get("/meta"));
      setUser(me);
      setWhatsUser(me);
      setRemetente(me);
      setImobMarca(me.imobiliaria_id || "luh");
    } catch {
      setUser(false);
    }
  }, []);

  useEffect(() => {
    api.get("/config/regional").then(setRegional).catch(() => {});
    setUnauthorizedHandler(() => setUser(false));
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

  // Registro do aparelho para push: feito pelo PushPrompt (app/_layout.tsx) a cada login/abertura.

  const start = async (d: any, via: "senha" | "biometria") => {
    await saveSession(d);
    setOfferBio(via === "senha");
    setMeta(await api.get("/meta"));
    setUser(d.user);
    setRemetente(d.user);
    setImobMarca(d.user?.imobiliaria_id || "luh");
    return d.user;
  };
  const login = async (email: string, password: string, manter: boolean, forcar = false) =>
    start(await api.post("/auth/login", { email: email.trim(), password, manter, forcar }), "senha");
  const loginBio = async (forcar = false) => {
    const b = await bioInfo();
    if (!b) { const e = new BioError("Biometria não cadastrada neste aparelho."); e.kind = "unknown"; throw e; }
    const r = await confirmBio("Entrar na Imobi360");
    if (r !== "ok") { const e = new BioError(r === "cancel" ? "Biometria cancelada. Tente de novo." : "Biometria não confirmada. Tente de novo."); e.kind = r; throw e; }
    try {
      const d = await api.post("/auth/biometria-nativa/login", { credential_id: b.credential_id, secret: b.secret, manter: true, forcar });
      await setBioInfo({ ...b, secret: d.secret });
      return await start(d, "biometria");
    } catch (err: any) {
      if (err?.status === 409) throw err;
      if (err?.status === 401) await setBioInfo(null);
      const e = new BioError(err?.message || "Não foi possível entrar."); e.kind = "server"; throw e;
    }
  };
  // Sair encerra a sessão direto; a biometria cadastrada continua no aparelho.
  const logout = async () => {
    await unregisterPush().catch(() => {});
    try { await api.post("/auth/logout"); } catch { /* sessão já encerrada */ }
    await clearSession();
    setUser(false);
    setOfferBio(false);
    setNotifs([]);
    setUnread(0);
  };
  const can = (p: string) => !!user && !!user.permissions?.includes(p);

  return (
    <AuthCtx.Provider value={{ user, meta, login, loginBio, logout, refresh, can, notifs, unread, loadNotifs, offerBio, clearOfferBio: () => setOfferBio(false) }}>
      {children}
    </AuthCtx.Provider>
  );
}

export const useAuth = () => useContext(AuthCtx);
