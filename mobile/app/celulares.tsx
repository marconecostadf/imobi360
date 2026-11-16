import { useEffect, useState } from "react";
import { StyleSheet, Text, View } from "react-native";
import { api, errMsg } from "@/src/api";
import { fmtDateTime } from "@/src/format";
import { C, F } from "@/src/theme";
import { Btn, Card, Chip, Chips, Empty, Loading, Screen, confirm } from "@/src/ui";
import { toast } from "@/src/toast";

// Espelha frontend/src/pages/Celulares.jsx.
const ST: Record<string, [string, string, string]> = {
  celular: ["Aceitou no celular", "#D1FAE5", "#065F46"],
  erro_app: ["Erro no app do celular", "#FEE2E2", "#991B1B"],
  so_navegador: ["Só no navegador", "#E0F2FE", "#0C4A6E"],
  bloqueado: ["Bloqueou as notificações", "#FEE2E2", "#991B1B"],
  falta: ["Ainda falta", "#FEF3C7", "#92400E"],
};

export default function Celulares() {
  const [d, setD] = useState<any>(null);
  const [f, setF] = useState("");
  const load = () => api.get("/push/celulares").then(setD).catch((e: any) => toast.error(errMsg(e)));
  useEffect(() => { load(); }, []);
  const pedir = async (ids: string[]) => { try { const r = await api.post("/push/pedir-ativacao", { user_ids: ids }); toast.success(`Pedido de ativação enviado a ${r.enviados}`); load(); } catch (e) { toast.error(errMsg(e)); } };
  const lista = (d?.usuarios || []).filter((u: any) => !f || u.status === f);
  return (
    <Screen back title="Celulares registrados" sub="Quem já aceitou as notificações no celular e quem ainda falta." onRefresh={async () => { await load(); }} testID="celulares-page">
      {!d ? <Loading /> : <>
        <Chips>
          <Chip label={`Todos · ${d.usuarios.length}`} active={!f} onPress={() => setF("")} testID="celulares-filtro-todos" />
          {Object.entries(ST).map(([k, [l]]) => <Chip key={k} label={`${l} · ${d.contagem[k]}`} active={f === k} onPress={() => setF(k)} testID={`celulares-contagem-${k}`} />)}
        </Chips>
        <Btn label="Pedir a quem falta" onPress={async () => { if (await confirm("Pedir ativação", "Enviar o pedido a todos que ainda não aceitaram no celular?")) pedir([]); }} testID="celulares-pedir-todos" />
        {!lista.length ? <Empty>Ninguém neste filtro.</Empty> : lista.map((u: any) => (
          <Card key={u.id} testID={`celular-user-${u.id}`}>
            <Text style={st.n}>{u.nome} <Text style={st.sub}>{u.role}</Text></Text>
            <Text style={[st.pill, { backgroundColor: ST[u.status][1], color: ST[u.status][2] }]} testID={`celular-status-${u.id}`}>{ST[u.status][0]}</Text>
            <Text style={st.sub}>{u.celulares.length ? u.celulares.map((c: any) => `${c.nome}${c.em ? ` · desde ${fmtDateTime(c.em)}` : ""}`).join(" | ") : u.navegadores ? `${u.navegadores} navegador(es), nenhum celular` : "Nenhum aparelho"}{u.pedido_reenviado ? " · pedido enviado" : ""}</Text>
            {!!u.erro && <Text style={[st.sub, { color: "#B91C1C" }]} testID={`celular-erro-${u.id}`}>{u.erro}</Text>}
            {u.status !== "celular" && <Btn small variant="outline" label="Pedir ativação" onPress={() => pedir([u.id])} testID={`celular-pedir-${u.id}`} />}
          </Card>
        ))}
      </>}
    </Screen>
  );
}

const st = StyleSheet.create({
  n: { fontFamily: F.bodyBold, fontSize: 15, color: C.onSurface },
  sub: { fontFamily: F.body, fontSize: 12, color: C.muted },
  pill: { alignSelf: "flex-start", fontFamily: F.bodyBold, fontSize: 12, borderRadius: 999, paddingHorizontal: 10, paddingVertical: 3, overflow: "hidden" },
});
