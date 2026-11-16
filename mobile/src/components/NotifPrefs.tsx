import { useEffect, useState } from "react";
import { Linking, Pressable, StyleSheet, Text, View } from "react-native";
import { Lock, Smartphone, Trash2 } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { fmtDateTime } from "@/src/format";
import { nomeDesteAparelho, permissao, pushSupported, registerPush } from "@/src/push";
import { C, F } from "@/src/theme";
import { Banner, Btn, Card, H, P, TimeInput, Toggle, confirm, s } from "@/src/ui";
import { toast } from "@/src/toast";

const ST: Record<string, string> = { granted: "Ativadas neste aparelho", denied: "Bloqueadas neste aparelho", undetermined: "Ainda não ativadas", indisponivel: "Disponível só no app instalado no celular" };

/** Meu perfil › Notificações: estado deste aparelho, ativar/testar, aparelhos inscritos, push por tipo e horário de silêncio. */
export function NotifPrefs() {
  const { user } = useAuth() as any;
  const [perm, setPerm] = useState<any>(null);
  const [aqui, setAqui] = useState<string | null>(null);
  const [dev, setDev] = useState<any>(null);
  const [pr, setPr] = useState<any>(null);
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState("");
  const loadDev = () => api.get("/me/dispositivos").then(setDev).catch(() => {});
  useEffect(() => { permissao().then(setPerm); nomeDesteAparelho().then(setAqui); loadDev(); api.get("/me/notif-prefs").then(setPr).catch(() => {}); }, []);
  const ativar = async () => {
    setBusy("ativar"); setMsg("");
    try { await registerPush(true, setMsg); setMsg(""); toast.success("Notificações ativadas neste aparelho"); }
    catch (e: any) { setMsg(e?.message || "Não foi possível ativar"); }
    finally { setBusy(""); permissao().then(setPerm); nomeDesteAparelho().then(setAqui); loadDev(); }
  };
  const testar = async () => {
    setBusy("teste");
    try { const r = await api.post("/push/test", {}); toast.success(`Teste enviado para ${r.aparelhos} aparelho(s)`); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(""); }
  };
  const remover = async (a: any) => {
    if (!(await confirm("Remover aparelho", `Parar de enviar notificações para "${a.nome}"?`))) return;
    await api.del(`/me/dispositivos/${a.id}`).then(() => toast.success("Aparelho removido")).catch((e) => toast.error(errMsg(e)));
    loadDev();
  };
  const salvar = async (n: any) => { setPr(n); await api.put("/me/notif-prefs", { push_off: n.push_off, silencio: n.silencio }).then(() => toast.success("Preferências salvas")).catch((e) => toast.error(errMsg(e))); };
  const tipos = Object.entries(pr?.tipos || {}) as [string, string][];
  const sil = pr?.silencio || {};
  return (
    <Card testID="perfil-notificacoes">
      <H>Notificações</H>
      <View style={s.row}><Smartphone size={18} color={C.brandPrimary} /><Text style={st.b} testID="push-status-aparelho">{perm ? ST[perm.status] || perm.status : "…"}{perm?.status === "granted" && !aqui ? " · aparelho ainda não registrado" : ""}</Text></View>
      {!!msg && <Banner testID="push-msg">{msg}</Banner>}
      {pushSupported() && perm?.status !== "granted" && <Btn label="Ativar notificações" onPress={ativar} loading={busy === "ativar"} testID="push-ativar" />}
      {perm?.status === "denied" && <Btn variant="outline" label="Abrir configurações do aparelho" onPress={() => Linking.openSettings().catch(() => {})} testID="push-abrir-config" />}
      {pushSupported() && perm?.status === "granted" && !aqui && <Btn variant="outline" label="Registrar este aparelho" onPress={ativar} loading={busy === "ativar"} testID="push-registrar" />}
      <Btn variant="outline" label="Testar notificação neste aparelho" onPress={testar} loading={busy === "teste"} disabled={!dev?.aparelhos?.length} testID="push-testar" />
      <Text style={st.sec}>APARELHOS INSCRITOS</Text>
      {!dev?.aparelhos?.length ? <P muted>Nenhum aparelho inscrito.</P> : dev.aparelhos.map((a: any) => (
        <View key={a.id} style={st.dev} testID={`push-dev-${a.id}`}>
          <View style={{ flex: 1 }}>
            <Text style={st.b}>{a.nome}{a.nome === aqui ? " · este aparelho" : ""}</Text>
            <Text style={st.m}>{a.plataforma} · desde {fmtDateTime(a.created_at)}{a.status ? ` · ${a.status}` : ""}</Text>
          </View>
          <Pressable onPress={() => remover(a)} style={st.icon} testID={`push-dev-del-${a.id}`} accessibilityLabel="Remover aparelho"><Trash2 size={18} color={C.muted} /></Pressable>
        </View>
      ))}
      {!!pr && <>
        <Text style={st.sec}>PUSH POR TIPO (O SINO SEMPRE RECEBE TUDO)</Text>
        {tipos.map(([k, l]) => <Toggle key={k} label={l} value={!pr.push_off.includes(k)} onChange={(on) => salvar({ ...pr, push_off: on ? pr.push_off.filter((x: string) => x !== k) : [...pr.push_off, k] })} testID={`push-tipo-${k}`} />)}
        <View style={st.lock} testID="push-criticos"><Lock size={15} color={C.muted} /><Text style={st.m}>Críticas sempre chegam e não podem ser desligadas: lead atribuído, oferta da roleta, aprovações pendentes, visita em 2 horas e versão obrigatória do app.</Text></View>
        <Text style={st.sec}>HORÁRIO DE SILÊNCIO</Text>
        <Toggle label="Silenciar push não crítico" value={!!sil.ativo} onChange={(v) => salvar({ ...pr, silencio: { ...sil, ativo: v } })} testID="push-silencio" />
        {sil.ativo && <View style={s.grid2}>
          <TimeInput style={s.half} label="Das" value={sil.inicio} onChange={(v) => { const n = { ...pr, silencio: { ...sil, inicio: v } }; if (/^\d{2}:\d{2}$/.test(v)) salvar(n); else setPr(n); }} testID="push-silencio-inicio" />
          <TimeInput style={s.half} label="Até" value={sil.fim} onChange={(v) => { const n = { ...pr, silencio: { ...sil, fim: v } }; if (/^\d{2}:\d{2}$/.test(v)) salvar(n); else setPr(n); }} testID="push-silencio-fim" />
        </View>}
        <P muted>No silêncio os pushes não críticos ficam só no sino.</P>
        {user?.role === "CORRETOR" && !!pr.horario && <>
          <Text style={st.sec}>HORÁRIO DE RECEBIMENTO DE NOTIFICAÇÕES</Text>
          <View style={s.grid2}>
            <TimeInput style={s.half} label="Das" value={pr.horario.inicio} onChange={(v) => setPr({ ...pr, horario: { ...pr.horario, inicio: v } })} testID="notif-horario-inicio" />
            <TimeInput style={s.half} label="Até" value={pr.horario.fim} onChange={(v) => setPr({ ...pr, horario: { ...pr.horario, fim: v } })} testID="notif-horario-fim" />
          </View>
          <Btn small variant="outline" label="Salvar horário" onPress={() => api.put("/me/notif-horario", pr.horario).then(() => toast.success("Horário salvo")).catch((e: any) => toast.error(errMsg(e)))} testID="notif-horario-salvar" />
          <P muted>Fora do horário (Brasília) o push não chega: fica no sino e, no início da faixa, você recebe um resumo. No plantão você recebe sempre.</P>
        </>}
      </>}
    </Card>
  );
}

const st = StyleSheet.create({
  b: { flex: 1, fontFamily: F.bodyBold, fontSize: 14, color: C.onSurface },
  m: { flex: 1, fontFamily: F.body, fontSize: 12, color: C.muted },
  sec: { fontFamily: F.bodyBold, fontSize: 11, letterSpacing: 0.8, color: C.muted, marginTop: 6 },
  dev: { flexDirection: "row", alignItems: "center", gap: 8, borderBottomWidth: 1, borderBottomColor: C.divider, paddingVertical: 6 },
  icon: { width: 44, height: 44, alignItems: "center", justifyContent: "center" },
  lock: { flexDirection: "row", gap: 8, alignItems: "flex-start", backgroundColor: C.surfaceTertiary, borderRadius: 12, padding: 10 },
});
