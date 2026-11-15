import { ehCelular } from "@/version";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { startRegistration } from "@simplewebauthn/browser";
import { Fingerprint, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { Card } from "@/components/Kit";
import { useAuth } from "@/context/Auth";
import { api, errMsg, fmtDate } from "@/lib/api";
import { bioInfo, setBioInfo } from "@/lib/session";

const deviceName = () => {
  const ua = navigator.userAgent;
  const os = /iPhone|iPad/.test(ua) ? "iPhone/iPad" : /Android/.test(ua) ? "Android" : /Mac/.test(ua) ? "Mac" : /Windows/.test(ua) ? "Windows" : /Linux|CrOS/.test(ua) ? "Linux" : "Dispositivo";
  const br = /Edg\//.test(ua) ? "Edge" : /Chrome\//.test(ua) ? "Chrome" : /Safari\//.test(ua) ? "Safari" : /Firefox\//.test(ua) ? "Firefox" : "";
  return `${os}${br ? ` · ${br}` : ""}`;
};

export const bioSupported = async () => {
  try { return !!window.PublicKeyCredential && (await window.PublicKeyCredential.isUserVerifyingPlatformAuthenticatorAvailable()); } catch { return false; }
};

export async function cadastrarBio(user) {
  const opts = (await api.post("/auth/webauthn/register/options")).data;
  const credential = await startRegistration({ optionsJSON: opts });
  const { data } = await api.post("/auth/webauthn/register/verify", { credential, device_name: deviceName() });
  setBioInfo({ user_id: user.id, name: user.name, credential_id: data.credential_id });
  return data;
}

export function BiometriaCard() {
  const { user } = useAuth();
  const [devs, setDevs] = useState([]);
  const [ok, setOk] = useState(null);
  const seq = useRef(0);
  const load = () => { const n = ++seq.current; return api.get("/auth/webauthn/devices").then((r) => n === seq.current && setDevs(r.data)); };
  useEffect(() => { load(); bioSupported().then(setOk); }, []);
  const local = bioInfo();
  const here = local?.user_id === user.id && devs.some((d) => d.credential_id === local.credential_id);
  const toggle = async (on) => {
    try {
      if (on) { await cadastrarBio(user); toast.success("Biometria ativada neste dispositivo"); }
      else {
        const d = devs.find((x) => x.credential_id === local?.credential_id);
        if (d) await api.delete(`/auth/webauthn/devices/${d.id}`);
        setBioInfo(null); toast.success("Biometria desativada neste dispositivo");
      }
      load();
    } catch (e) { toast.error(e?.name === "NotAllowedError" ? "Cadastro cancelado." : errMsg(e)); }
  };
  const remove = async (d) => {
    try {
      await api.delete(`/auth/webauthn/devices/${d.id}`);
      if (d.credential_id === local?.credential_id) setBioInfo(null);
      toast.success("Dispositivo removido");
    } catch (e) { toast.error(errMsg(e)); }
    load();
  };
  return (
    <Card className="space-y-3" data-testid="biometria-card">
      <div className="flex items-center justify-between gap-3">
        <div><p className="flex items-center gap-2 font-semibold"><Fingerprint className="h-4 w-4" />Entrar com biometria</p>
          <p className="text-xs text-muted-foreground">{ok === false ? "Este dispositivo/navegador não tem biometria disponível." : "Digital, Face ID ou reconhecimento do aparelho. Sua biometria fica só no aparelho."}</p></div>
        <Switch checked={here} disabled={!ok} onCheckedChange={toggle} data-testid="biometria-toggle" />
      </div>
      {devs.length > 0 && (
        <div className="divide-y rounded-lg border text-sm" data-testid="biometria-devices">
          {devs.map((d) => (
            <div key={d.id} className="flex items-center justify-between px-3 py-2" data-testid={`biometria-device-${d.id}`}>
              <span>{d.device_name}{d.credential_id === local?.credential_id ? " (este)" : ""}<span className="block text-xs text-muted-foreground">cadastrado {fmtDate(d.created_at)}{d.last_used ? ` · último uso ${fmtDate(d.last_used)}` : ""}</span></span>
              <Button size="icon" variant="ghost" onClick={() => remove(d)} data-testid={`biometria-remove-${d.id}`}><Trash2 className="h-4 w-4" /></Button>
            </div>
          ))}
        </div>
      )}
    </Card>
  );
}

// Pergunta após o login com senha, uma vez por dispositivo.
export function OfertaBiometria() {
  const { user } = useAuth();
  const [open, setOpen] = useState(false);
  useEffect(() => {
    if (!user || !ehCelular() || sessionStorage.getItem("cv_offer_bio") !== "1") return;
    sessionStorage.removeItem("cv_offer_bio");
    const b = bioInfo();
    if ((b && b.user_id === user.id) || localStorage.getItem(`cv_bio_no_${user.id}`) || user.must_change_password) return;
    bioSupported().then((ok) => ok && setOpen(true));
  }, [user]);
  const sim = async () => {
    try { await cadastrarBio(user); toast.success("Pronto! Na próxima vez, entre com sua biometria."); setOpen(false); }
    catch (e) { toast.error(e?.name === "NotAllowedError" ? "Cadastro cancelado." : errMsg(e)); }
  };
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogContent data-testid="oferta-bio-dialog">
        <DialogHeader><DialogTitle className="flex items-center gap-2"><Fingerprint className="h-5 w-5" />Entrar com biometria?</DialogTitle></DialogHeader>
        <p className="text-sm text-muted-foreground">Deseja entrar com sua digital ou Face ID nas próximas vezes neste aparelho? Você pode desativar quando quiser em Meu perfil.</p>
        <DialogFooter className="gap-2">
          <Button variant="ghost" onClick={() => { localStorage.setItem(`cv_bio_no_${user.id}`, "1"); setOpen(false); }} data-testid="oferta-bio-nao">Agora não</Button>
          <Button onClick={sim} data-testid="oferta-bio-sim">Ativar biometria</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
