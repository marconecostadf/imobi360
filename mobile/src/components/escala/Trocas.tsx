import { useEffect, useState } from "react";
import { Text, View } from "react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { fmtDateTime } from "@/src/format";
import { TROCA_STATUS, TROCA_TIPO } from "@/src/escala";
import { C } from "@/src/theme";
import { Btn, Card, Empty, P, s } from "@/src/ui";
import { toast } from "@/src/toast";
import { erroEscala } from "@/src/components/escala/ErroEscala";

export function Trocas() {
  const { user, can } = useAuth();
  const [items, setItems] = useState<any[]>([]);
  const load = () => api.get("/escala/trocas").then(setItems).catch(() => {});
  useEffect(() => { load(); }, []);
  const act = async (url: string, body?: any) => { try { const r = await api.post(url, body); toast.success(r?.aguardando_gerente ? "Aceito — aguardando aprovação do gerente" : "Feito"); load(); } catch (e) { erroEscala(e); } };
  return (
    <View style={{ gap: 10 }} testID="escala-trocas">
      {items.map((t) => {
        const paraMim = t.status === "pendente" && t.de_id !== user?.id && (t.para_id === user?.id || ["oferta", "vaga"].includes(t.tipo));
        return (
          <Card key={t.id} style={paraMim ? { borderColor: C.brandPrimary, borderWidth: 2 } : undefined} testID={`troca-${t.id}`}>
            <Text style={[s.p, s.bold]}>{TROCA_TIPO[t.tipo]} · {t.de_nome}</Text>
            <Text style={[s.p, { color: C.muted }]} testID={`troca-status-${t.id}`}>{TROCA_STATUS[t.status]}</Text>
            <P>{t.plantao_desc}{t.plantao_contra_desc ? ` ⇄ ${t.plantao_contra_desc}` : ""}</P>
            <P muted>{fmtDateTime(t.created_at)}</P>
            <View style={[s.row, { flexWrap: "wrap" }]}>
              {paraMim && <Btn small label="Aceitar" onPress={() => act(`/escala/trocas/${t.id}/responder`, { aceitar: true })} testID={`troca-aceitar-${t.id}`} />}
              {paraMim && !["oferta", "vaga"].includes(t.tipo) && <Btn small variant="outline" label="Recusar" onPress={() => act(`/escala/trocas/${t.id}/responder`, { aceitar: false })} testID={`troca-recusar-${t.id}`} />}
              {t.status === "aguardando_gerente" && can("escala.gerenciar") && <>
                <Btn small label="Aprovar" onPress={() => act(`/escala/trocas/${t.id}/aprovar`, { aprovar: true })} testID={`troca-aprovar-${t.id}`} />
                <Btn small variant="outline" label="Não aprovar" onPress={() => act(`/escala/trocas/${t.id}/aprovar`, { aprovar: false })} testID={`troca-reprovar-${t.id}`} />
              </>}
              {["pendente", "aguardando_gerente"].includes(t.status) && t.de_id === user?.id && <Btn small variant="outline" label="Cancelar" onPress={() => act(`/escala/trocas/${t.id}/cancelar`)} testID={`troca-cancelar-${t.id}`} />}
            </View>
          </Card>
        );
      })}
      {!items.length && <Empty testID="trocas-vazio">Nenhuma troca ou cessão.</Empty>}
    </View>
  );
}
