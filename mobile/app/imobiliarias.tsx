import { useEffect, useState } from "react";
import { Text, View } from "react-native";
import { api, errMsg } from "@/src/api";
import { fmtDateTime } from "@/src/format";
import { toast } from "@/src/toast";
import { C } from "@/src/theme";
import { Btn, Card, Input, P, Screen, Sheet, s } from "@/src/ui";

// Área do dono do Imobi360 (espelho de frontend/src/pages/Imobiliarias.jsx)
export default function Imobiliarias() {
  const [l, setL] = useState<any[]>([]);
  const [sus, setSus] = useState<any>(null);
  const [motivo, setMotivo] = useState("");
  const load = () => api.get("/imobiliarias").then(setL).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { load(); }, []);
  const mudar = async (i: any, status: string, m = "") => { try { await api.post(`/imobiliarias/${i.id}/status`, { status, motivo: m }); toast.success(status === "ativa" ? "Imobiliária ativa" : "Imobiliária suspensa"); setSus(null); setMotivo(""); load(); } catch (e) { toast.error(errMsg(e)); } };
  const cor: any = { ativa: C.success, pendente: C.warning, suspensa: C.error };
  return (
    <Screen title="Imobiliárias" testID="imobiliarias-page">
      {l.map((i) => (
        <Card key={i.id} testID={`imob-${i.id}`}>
          <Text style={[s.p, s.bold]}>{i.nome} <Text style={{ color: cor[i.status] }} testID={`imob-status-${i.id}`}>{i.status.toUpperCase()}</Text></Text>
          <P muted>{i.cnpj || "sem CNPJ"} · {i.usuarios} usuário(s) · {i.produtos} produto(s) · desde {fmtDateTime(i.created_at)}</P>
          {i.responsavel && <P muted>Responsável: {i.responsavel.nome} · {i.responsavel.email}</P>}
          {i.id !== "luh" && <View style={s.row}>
            {i.status !== "ativa" && <Btn small label={i.status === "pendente" ? "Aprovar" : "Reativar"} onPress={() => mudar(i, "ativa")} testID={`imob-ativar-${i.id}`} />}
            {i.status !== "suspensa" && <Btn small variant="outline" label="Suspender" onPress={() => setSus(i)} testID={`imob-suspender-${i.id}`} />}
          </View>}
        </Card>
      ))}
      <Sheet visible={!!sus} onClose={() => setSus(null)} title={`Suspender ${sus?.nome || ""}`} testID="imob-suspender-dialog">
        <P>Os usuários dela deixam de entrar até você reativar. Nenhum dado é apagado.</P>
        <Input label="Motivo" value={motivo} onChange={setMotivo} testID="imob-suspender-motivo" />
        <Btn label="Suspender" onPress={() => mudar(sus, "suspensa", motivo)} testID="imob-suspender-confirmar" />
      </Sheet>
    </Screen>
  );
}
