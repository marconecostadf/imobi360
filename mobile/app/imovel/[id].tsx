import { useEffect, useState } from "react";
import { View } from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { Banner, Btn, Chip, Chips, Input, Loading, P, Screen, Sheet, s } from "@/src/ui";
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
  const [err, setErr] = useState("");
  const [dec, setDec] = useState<string | null>(null);
  const [motivo, setMotivo] = useState("");
  const gestor = ["ADMIN", "GERENTE"].includes(user?.role);
  const load = () => (isNew ? Promise.resolve(setI(NEW)) : api.get(`/imoveis/${id}`).then(setI).catch((e) => toast.error(errMsg(e))));
  useEffect(() => {
    load();
    api.get("/settings/general").then((r) => setTipos(r.imovel_tipos || [])).catch(() => {});
    api.get("/people", { tipo: "proprietario" }).then(setPessoas).catch(() => {});
    api.get("/users/options").then(setUsers).catch(() => {});
  }, [id]); // eslint-disable-line
  if (!i) return <Screen back title="Imóvel"><Loading /></Screen>;
  const reenvio = !isNew && ["ajuste", "recusado"].includes(i.publicacao) && i.captador_id === user?.id;
  const save = async () => {
    setBusy(true); setErr("");
    try {
      if (isNew) { const d = await api.post("/imoveis", i); toast.success(d.publicacao === "pendente" ? "Imóvel cadastrado — aguardando aprovação do gerente" : "Imóvel cadastrado"); router.replace(`/imovel/${d.id}`); }
      else { await api.put(`/imoveis/${id}`, i); toast.success(reenvio ? "Imóvel salvo e reenviado para aprovação do gerente" : "Imóvel salvo"); load(); }
    } catch (e) { setErr(`Não foi possível salvar o imóvel: ${errMsg(e)}`); toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const decidir = async (decisao: string) => {
    setBusy(true);
    try {
      await api.post(`/imoveis/${id}/publicacao`, { decisao, motivo });
      toast.success(({ aprovar: "Imóvel aprovado — disponível na carteira", devolver: "Devolvido ao captador para ajuste", recusar: "Imóvel recusado" } as any)[decisao]);
      setDec(null); setMotivo(""); load();
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const tabs = [["dados", "Dados"], ["docs", "Documentos"], ["fotos", "Fotos"], ["envio", "Card de envio"]];
  return (
    <Screen back title={isNew ? "Captar imóvel" : i.titulo} sub={isNew ? "Você ficará como captador." : `Captador: ${i.captador_name}${i.vendedor_name ? ` · Vendedor: ${i.vendedor_name}` : ""} · ${i.publicacao_label || i.publicacao}`} onRefresh={isNew ? undefined : load} testID="imovel-detail-page"
      footer={i.pode_editar && tab === "dados" ? <Btn label={reenvio ? "Salvar e reenviar" : "Salvar"} onPress={save} loading={busy} testID="imovel-save-btn" /> : undefined}>
      {!!err && <Banner tone="error" testID="imovel-save-error">{err}</Banner>}
      {!isNew && i.publicacao !== "aprovado" && (
        <Banner tone={i.publicacao === "pendente" ? "warning" : "error"} testID="imovel-publicacao-aviso">
          {`${i.publicacao_label || i.publicacao}${i.publicacao_motivo ? ` — motivo: ${i.publicacao_motivo} (${i.publicacao_por})` : ""}${i.publicacao === "pendente" ? ` · aguardando ${i.gerente_nome || "o gerente master"}` : ""}${reenvio ? " · corrija e salve para reenviar à aprovação." : ""}`}
        </Banner>
      )}
      {!isNew && i.publicacao === "pendente" && can("imoveis.aprovar") && (
        <View style={{ gap: 8 }}>
          <Btn small label="Aprovar" onPress={() => decidir("aprovar")} loading={busy && !dec} testID="imovel-aprovar-btn" />
          <View style={s.row}>
            <Btn style={s.flex} small variant="outline" label="Devolver para ajuste" onPress={() => setDec("devolver")} testID="imovel-devolver-btn" />
            <Btn style={s.flex} small variant="danger" label="Recusar" onPress={() => setDec("recusar")} testID="imovel-recusar-btn" />
          </View>
        </View>
      )}
      <Sheet visible={!!dec} onClose={() => setDec(null)} title={dec === "devolver" ? "Devolver para ajuste" : "Recusar imóvel"} testID="imovel-decisao-dialog">
        <P muted>{dec === "devolver" ? "O imóvel volta ao captador para correção." : "O captador é avisado da recusa."}</P>
        <Input label="Motivo" value={motivo} onChange={setMotivo} multiline testID="imovel-decisao-motivo" />
        <Btn label="Confirmar" onPress={() => dec && decidir(dec)} loading={busy} disabled={!motivo.trim()} testID="imovel-decisao-confirmar" />
      </Sheet>
      {!isNew && <Chips>{tabs.map(([k, l]) => <Chip key={k} label={l} active={tab === k} onPress={() => setTab(k)} testID={`tab-imovel-${k}`} />)}</Chips>}
      {tab === "dados" && <ImovelForm i={i} setI={setI} tipos={tipos} pessoas={pessoas} setPessoas={setPessoas} users={users} gestor={gestor} reload={load} />}
      {tab === "docs" && <ImovelDocs i={i} reload={load} />}
      {tab === "fotos" && <ImovelFotos i={i} reload={load} />}
      {tab === "envio" && <ImovelEnvio i={i} />}
    </Screen>
  );
}
