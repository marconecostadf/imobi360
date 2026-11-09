import { useEffect, useState } from "react";
import { View } from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { Btn, Chip, Chips, Loading, Screen, s } from "@/src/ui";
import { ImovelDocs, ImovelEnvio, ImovelForm, ImovelFotos } from "@/src/components/Imovel";
import { toast } from "@/src/toast";

const NEW = { titulo: "", tipo: "", status: "disponivel", situacao: { tipo: "quitado" }, comissao: { modo: "pct" }, proprietarios: [], pode_editar: true };

export default function ImovelDetalhe() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const router = useRouter();
  const { can, user } = useAuth();
  const isNew = id === "novo";
  const [i, setI] = useState<any>(isNew ? NEW : null);
  const [tab, setTab] = useState("dados");
  const [tipos, setTipos] = useState<string[]>([]);
  const [pessoas, setPessoas] = useState<any[]>([]);
  const [users, setUsers] = useState<any[]>([]);
  const [busy, setBusy] = useState(false);
  const gestor = ["ADMIN", "GERENTE"].includes(user?.role);
  const load = () => (isNew ? Promise.resolve(setI(NEW)) : api.get(`/imoveis/${id}`).then(setI).catch((e) => toast.error(errMsg(e))));
  useEffect(() => {
    load();
    api.get("/settings/general").then((r) => setTipos(r.imovel_tipos || [])).catch(() => {});
    api.get("/people", { tipo: "proprietario" }).then(setPessoas).catch(() => {});
    api.get("/users/options").then(setUsers).catch(() => {});
  }, [id]); // eslint-disable-line
  if (!i) return <Screen back title="Imóvel"><Loading /></Screen>;
  const save = async () => {
    setBusy(true);
    try {
      if (isNew) { const d = await api.post("/imoveis", i); toast.success(d.publicacao === "pendente" ? "Imóvel cadastrado — aguardando aprovação do gerente" : "Imóvel cadastrado"); router.replace(`/imovel/${d.id}`); }
      else { await api.put(`/imoveis/${id}`, i); toast.success("Imóvel salvo"); load(); }
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const decidir = async (aprovar: boolean) => { try { await api.post(`/imoveis/${id}/publicacao`, { aprovar }); toast.success("Decisão registrada"); load(); } catch (e) { toast.error(errMsg(e)); } };
  const tabs = [["dados", "Dados"], ["docs", "Documentos"], ["fotos", "Fotos"], ["envio", "Card de envio"]];
  return (
    <Screen back title={isNew ? "Captar imóvel" : i.titulo} sub={isNew ? "Você ficará como captador." : `Captador: ${i.captador_name}${i.vendedor_name ? ` · Vendedor: ${i.vendedor_name}` : ""} · Publicação: ${i.publicacao}`} onRefresh={isNew ? undefined : load} testID="imovel-detail-page"
      footer={i.pode_editar && tab === "dados" ? <Btn label="Salvar" onPress={save} loading={busy} testID="imovel-save-btn" /> : undefined}>
      {!isNew && i.publicacao === "pendente" && can("imoveis.aprovar") && (
        <View style={s.row}>
          <Btn style={s.flex} small label="Aprovar publicação" onPress={() => decidir(true)} testID="imovel-aprovar-btn" />
          <Btn style={s.flex} small variant="outline" label="Recusar" onPress={() => decidir(false)} testID="imovel-recusar-btn" />
        </View>
      )}
      {!isNew && <Chips>{tabs.map(([k, l]) => <Chip key={k} label={l} active={tab === k} onPress={() => setTab(k)} testID={`tab-imovel-${k}`} />)}</Chips>}
      {tab === "dados" && <ImovelForm i={i} setI={setI} tipos={tipos} pessoas={pessoas} users={users} gestor={gestor} />}
      {tab === "docs" && <ImovelDocs i={i} reload={load} />}
      {tab === "fotos" && <ImovelFotos i={i} reload={load} />}
      {tab === "envio" && <ImovelEnvio i={i} />}
    </Screen>
  );
}
