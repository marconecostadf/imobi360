import { useCallback, useEffect, useState } from "react";
import { Platform, Pressable, StyleSheet, Text, View } from "react-native";
import { Fingerprint, Trash2 } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { bioInfo, bioSupported, cadastrarBio, setBioInfo, BioInfo } from "@/src/bio";
import { fmtDate } from "@/src/format";
import { storage } from "@/src/utils/storage";
import { C, F } from "@/src/theme";
import { Btn, Card, P, Sheet, Toggle, s } from "@/src/ui";
import { toast } from "@/src/toast";

/** Meu perfil: liga/desliga a biometria deste aparelho e lista os dispositivos cadastrados. */
export function BiometriaCard() {
  const { user } = useAuth();
  const [devs, setDevs] = useState<any[]>([]);
  const [ok, setOk] = useState<boolean | null>(null);
  const [local, setLocal] = useState<BioInfo | null>(null);
  const [busy, setBusy] = useState(false);
  const load = useCallback(async () => {
    setLocal(await bioInfo());
    try { setDevs(await api.get("/auth/webauthn/devices")); } catch {}
  }, []);
  useEffect(() => { load(); bioSupported().then(setOk); }, [load]);
  const here = !!local && local.user_id === user?.id && devs.some((d) => d.credential_id === local.credential_id);
  const toggle = async (on: boolean) => {
    setBusy(true);
    try {
      if (on) { await cadastrarBio(user); toast.success("Biometria ativada neste aparelho"); }
      else {
        const d = devs.find((x) => x.credential_id === local?.credential_id);
        if (d) await api.del(`/auth/webauthn/devices/${d.id}`);
        await setBioInfo(null); toast.success("Biometria desativada neste aparelho");
      }
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); load(); }
  };
  const remove = async (d: any) => {
    try {
      await api.del(`/auth/webauthn/devices/${d.id}`);
      if (d.credential_id === local?.credential_id) await setBioInfo(null);
      toast.success("Dispositivo removido");
    } catch (e) { toast.error(errMsg(e)); }
    load();
  };
  return (
    <Card testID="biometria-card">
      <View style={s.row}><Fingerprint size={20} color={C.brandPrimary} /><Text style={st.title}>Entrar com biometria</Text></View>
      <P muted>{ok === false ? (Platform.OS === "web" ? "Disponível no app instalado no celular." : "Este aparelho não tem digital ou Face ID cadastrados.") : "Digital ou Face ID do aparelho. Sua biometria fica só no aparelho."}</P>
      <Toggle label={here ? "Ligado neste aparelho" : "Desligado neste aparelho"} value={here} disabled={!ok || busy} onChange={toggle} testID="biometria-toggle" />
      {devs.length > 0 && (
        <View style={st.list} testID="biometria-devices">
          <Text style={s.label}>Dispositivos cadastrados</Text>
          {devs.map((d) => (
            <View key={d.id} style={st.dev} testID={`biometria-device-${d.id}`}>
              <View style={s.flex}>
                <Text style={st.devName}>{d.device_name}{d.credential_id === local?.credential_id ? " (este)" : ""}</Text>
                <Text style={st.devSub}>cadastrado {fmtDate(d.created_at)}{d.last_used ? ` · último uso ${fmtDate(d.last_used)}` : ""}</Text>
              </View>
              <Pressable onPress={() => remove(d)} style={s.iconBtn} testID={`biometria-remove-${d.id}`} accessibilityLabel="Remover dispositivo"><Trash2 size={18} color={C.error} /></Pressable>
            </View>
          ))}
        </View>
      )}
    </Card>
  );
}

/** Pergunta após o login com senha, uma vez por aparelho/usuário. */
export function OfertaBiometria() {
  const { user, offerBio, clearOfferBio } = useAuth();
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (!user || !offerBio || user.must_change_password || user.pending) return;
    clearOfferBio();
    (async () => {
      const b = await bioInfo();
      const no = await storage.getItem(`cv_bio_no_${user.id}`, false);
      if ((b && b.user_id === user.id) || no) return;
      if (await bioSupported()) setOpen(true);
    })();
  }, [user, offerBio]); // eslint-disable-line
  const sim = async () => {
    setBusy(true);
    try { await cadastrarBio(user); toast.success("Pronto! Na próxima vez, entre com sua biometria."); setOpen(false); }
    catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const nao = async () => { await storage.setItem(`cv_bio_no_${user.id}`, true); setOpen(false); };
  return (
    <Sheet visible={open} onClose={() => setOpen(false)} title="Entrar com biometria?" testID="oferta-bio-dialog">
      <P>Deseja entrar com sua digital ou Face ID nas próximas vezes neste aparelho? Você pode desativar quando quiser em Meu perfil.</P>
      <Btn label="Ativar biometria" onPress={sim} loading={busy} icon={<Fingerprint size={18} color={C.onBrandPrimary} />} testID="oferta-bio-sim" />
      <Btn variant="ghost" label="Agora não" onPress={nao} testID="oferta-bio-nao" />
    </Sheet>
  );
}

const st = StyleSheet.create({
  title: { fontFamily: F.displaySemi, fontSize: 17, color: C.onSurface },
  list: { borderTopWidth: 1, borderTopColor: C.divider, paddingTop: 10 },
  dev: { flexDirection: "row", alignItems: "center", gap: 8, paddingVertical: 6, borderBottomWidth: 1, borderBottomColor: C.divider },
  devName: { fontFamily: F.bodyBold, fontSize: 14, color: C.onSurface },
  devSub: { fontFamily: F.body, fontSize: 12, color: C.muted },
});
