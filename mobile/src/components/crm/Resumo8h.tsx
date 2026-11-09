import { useEffect, useState } from "react";
import { StyleSheet, Text, View } from "react-native";
import { api, errMsg } from "@/src/api";
import { pushSupported, registerPush } from "@/src/push";
import { C, F } from "@/src/theme";
import { Btn, Toggle } from "@/src/ui";
import { toast } from "@/src/toast";

/** "Receber este resumo todo dia às HH:MM no celular", aparelhos com avisos e "Enviar teste agora". */
export function Resumo8h({ ver }: { ver?: number }) {
  const [s, setS] = useState<any>(null);
  const [busy, setBusy] = useState("");
  const load = () => api.get("/crm/resumo-8h").then(setS).catch(() => {});
  useEffect(() => { load(); }, [ver]);
  if (!s) return null;
  const disp = (s.dispositivos_web || 0) + (s.dispositivos_app || 0);
  const tog = async (v: boolean) => { try { await api.put("/crm/resumo-8h", { receber: v }); load(); } catch (e) { toast.error(errMsg(e)); } };
  const teste = async () => {
    setBusy("teste");
    try {
      const r: any = await api.post("/crm/resumo-8h/teste");
      const n = (r.dispositivos_web || 0) + (r.dispositivos_app || 0);
      toast.success(n ? `Resumo enviado para ${n} dispositivo(s)` : "Resumo salvo nos avisos do sistema. Ative os avisos neste celular para recebê-lo.");
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(""); }
  };
  const ativar = async () => {
    setBusy("ativar");
    try { await registerPush(true); toast.success("Avisos ativados neste celular"); load(); } catch (e: any) { toast.error(e?.message || errMsg(e)); } finally { setBusy(""); }
  };
  const togGestor = async (v: boolean) => { try { await api.put("/crm/resumo-gestor", { receber: v }); load(); } catch (e) { toast.error(errMsg(e)); } };
  const testeGestor = async () => {
    setBusy("gestor");
    try { await api.post("/crm/resumo-gestor/teste"); toast.success("Resumo da equipe enviado aos seus avisos"); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(""); }
  };
  return (
    <View style={st.box} testID="crm-resumo-8h">
      <Toggle label={`Receber este resumo todo dia às ${s.hora} no celular`} value={!!s.receber} onChange={tog} testID="crm-resumo-8h-toggle" />
      <Text style={[st.txt, { color: disp ? "#047857" : "#B45309" }]} testID="crm-resumo-8h-dispositivos">
        {disp ? `${disp} dispositivo(s) com avisos ativos` : "Nenhum dispositivo com avisos ativos — ative os avisos neste celular (Menu › Ativar avisos no celular)"}
      </Text>
      {!s.ativo_geral && <Text style={[st.txt, { color: C.error }]} testID="crm-resumo-8h-desligado">Envio automático desligado pelo ADMINISTRADOR</Text>}
      <View style={st.row}>
        <Btn small variant="outline" label="Enviar teste agora" onPress={teste} loading={busy === "teste"} testID="crm-resumo-8h-teste" />
        {!disp && pushSupported() && <Btn small variant="ghost" label="Ativar avisos neste celular" onPress={ativar} loading={busy === "ativar"} testID="crm-resumo-8h-ativar" />}
      </View>
      {s.gestor && (
        <View style={st.gestor} testID="crm-resumo-gestor">
          <Toggle label={`Receber às ${s.hora} o resumo da equipe (atrasados e visitas)`} value={!!s.receber_gestor} onChange={togGestor} testID="crm-resumo-gestor-toggle" />
          <View style={st.row}><Btn small variant="outline" label="Testar resumo da equipe" onPress={testeGestor} loading={busy === "gestor"} testID="crm-resumo-gestor-teste" /></View>
        </View>
      )}
    </View>
  );
}

const st = StyleSheet.create({
  box: { borderTopWidth: 1, borderTopColor: C.divider, paddingTop: 12, gap: 8 },
  txt: { fontFamily: F.body, fontSize: 13 },
  row: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  gestor: { borderTopWidth: 1, borderTopColor: C.divider, paddingTop: 10, gap: 8 },
});
