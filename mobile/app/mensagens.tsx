import { useEffect, useState } from "react";
import { Image, Text, View } from "react-native";
import { useLocalSearchParams } from "expo-router";
import { Eye, History, Pencil, Plus, Send, Trash2 } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { useLoad } from "@/src/hooks";
import { C } from "@/src/theme";
import { toast } from "@/src/toast";
import { Btn, Card, Chip, Chips, Empty, Loading, Screen, confirm, s } from "@/src/ui";
import { Editor } from "@/src/components/mensagens/Editor";
import type { Listas } from "@/src/components/mensagens/Destinatarios";
import { Aniversariantes, Historico, Preview, WhatsHoje } from "@/src/components/mensagens/Listas";
import { NOVA, agTxt, fotoUrl } from "@/src/components/mensagens/consts";
import { st } from "@/src/components/mensagens/styles";

const VAZIO: Listas = { pessoas: [], usuarios: [], loteamentos: [], etapas: [], motivos: [], cidades: [] };

function useListas(publico: string) {
  const [l, setL] = useState<Listas>(VAZIO);
  useEffect(() => {
    const set = (k: keyof Listas, v: any) => setL((o) => ({ ...o, [k]: v }));
    api.get("/users/options").then((u: any[]) => { set("usuarios", u); if (publico === "equipe") set("pessoas", u.filter((x) => x.role !== "ADMIN" && x.active !== false).map((x) => ({ id: x.id, nome: x.name }))); }).catch(() => {});
    if (publico !== "clientes") return;
    api.get("/people", { tipo: "cliente" }).then((ps: any[]) => { set("pessoas", ps.map((p) => ({ id: p.id, nome: p.rotulo || p.nome, busca: [p.doc_numero, p.whatsapp, p.telefone].map((x) => (x || "").replace(/\D/g, "")).join(" ") }))); set("cidades", [...new Set(ps.map((p) => p.endereco?.cidade).filter(Boolean))].sort()); }).catch(() => {});
    api.get("/loteamentos").then((x: any[]) => set("loteamentos", x)).catch(() => {});
    api.get("/crm/config").then((c: any) => { set("etapas", c.colunas || []); set("motivos", c.motivos || []); }).catch(() => {});
  }, [publico]);
  return l;
}

export default function MensagensScreen() {
  const { publico = "clientes", aba: a0 } = useLocalSearchParams<{ publico?: string; aba?: string }>();
  const { user } = useAuth();
  const proprio = publico === "clientes" && ["CORRETOR", "SDR"].includes(user?.role);
  const [aba, setAba] = useState(a0 || "mensagens");
  const [edit, setEdit] = useState<any>(null);
  const [prev, setPrev] = useState<any>(null);
  const [hist, setHist] = useState<any[] | null>(null);
  const [data, load] = useLoad(() => api.get("/mensagens", { publico }), [publico]);
  const [wa, loadWa] = useLoad(() => api.get("/mensagens-whatsapp", { publico }), [publico]);
  const [aniv] = useLoad(() => api.get("/mensagens-aniversariantes", { publico }), [publico]);
  const listas = useListas(publico);
  const act = async (fn: () => Promise<any>, ok: (d: any) => string) => { try { toast.success(ok(await fn())); load(); loadWa(); } catch (e) { toast.error(errMsg(e)); } };
  const preview = (m: any) => api.post("/mensagens/preview", { msg: { ...NOVA(publico), ...m } }).then(setPrev).catch((e) => toast.error(errMsg(e)));
  const excluir = async (m: any) => { if (await confirm("Excluir mensagem", `Excluir "${m.titulo}"?`)) act(() => api.del(`/mensagens/${m.id}`), () => "Mensagem excluída"); };
  return (
    <Screen back title={publico === "equipe" ? "Mensagens para a Equipe" : "Mensagens para Clientes"} onRefresh={async () => { await Promise.all([load(), loadWa()]); }}
      sub={publico === "equipe" ? "Mensagens automáticas aos corretores no app (sino) e por push." : "Promoções, aniversários e datas comemorativas por e-mail e lista de WhatsApp."} testID={`mensagens-${publico}-page`}>
      <Btn label="Nova mensagem" icon={<Plus size={18} color="#fff" />} onPress={() => setEdit(NOVA(publico))} testID="msg-nova" />
      <Chips>{[["mensagens", "Mensagens"], ["whatsapp", `WhatsApp de hoje (${wa?.length || 0})`], ["aniversariantes", "Aniversariantes"]].map(([k, l]) => <Chip key={k} label={l} active={aba === k} onPress={() => setAba(k)} testID={`msg-aba-${k}`} />)}</Chips>
      {aba === "mensagens" && (!data ? <Loading /> : data.items.length === 0 ? <Empty>Nenhuma mensagem.</Empty> : data.items.map((m: any) => (
        <Card key={m.id} testID={`msg-card-${m.id}`}>
          <View style={s.between}><Text style={[s.bold, s.flex]}>{m.titulo}</Text><Text style={[st.pill, m.status === "ativa" ? st.on : st.off]} testID={`msg-status-${m.id}`}>{m.modelo ? "Modelo · " : ""}{m.status}</Text></View>
          <Text style={[s.p, s.muted]} numberOfLines={3}>{m.texto}</Text>
          <Text style={s.p} testID={`msg-agenda-${m.id}`}>{agTxt(m)}{m.agendamento?.tipo === "unica" && !m.agendamento?.agora ? "" : ` · ${m.horario}`}{m.ultimo_envio?.data ? ` · último envio ${m.ultimo_envio.data.split("-").reverse().join("/")} (${m.ultimo_envio.qtd})` : ""}</Text>
          {m.fotos?.length > 0 && <View style={st.wrap}>{m.fotos.map((f: string) => <Image key={f} source={{ uri: fotoUrl(f) }} style={st.fotoSm} />)}</View>}
          <View style={st.acts}>
            {!(m.modelo && proprio) && <Btn small variant="outline" label="Editar" icon={<Pencil size={14} color={C.onSurface} />} onPress={() => setEdit({ ...NOVA(publico), ...m })} testID={`msg-editar-${m.id}`} />}
            <Btn small variant="outline" label="Pré-visualizar" icon={<Eye size={14} color={C.onSurface} />} onPress={() => preview(m)} testID={`msg-preview-${m.id}`} />
            <Btn small variant="outline" label="Enviar teste para mim" icon={<Send size={14} color={C.onSurface} />} onPress={() => act(() => api.post(`/mensagens/${m.id}/teste`), () => "Teste enviado para você")} testID={`msg-teste-${m.id}`} />
            <Btn small variant="outline" label="Enviar agora" onPress={() => act(() => api.post(`/mensagens/${m.id}/enviar-agora`), (d) => `${d.enviados} envio(s) gerado(s)`)} testID={`msg-agora-${m.id}`} />
            <Btn small variant="outline" label="Histórico" icon={<History size={14} color={C.onSurface} />} onPress={() => api.get(`/mensagens/${m.id}/historico`).then(setHist).catch((e) => toast.error(errMsg(e)))} testID={`msg-hist-${m.id}`} />
            {!m.modelo && <Btn small variant="outline" label="Excluir" icon={<Trash2 size={14} color={C.error} />} onPress={() => excluir(m)} testID={`msg-excluir-${m.id}`} />}
          </View>
        </Card>
      )))}
      {aba === "whatsapp" && <WhatsHoje wa={wa} reload={loadWa} />}
      {aba === "aniversariantes" && <Aniversariantes aniv={aniv} publico={publico} />}
      <Editor m={edit} setM={setEdit} listas={listas} comemorativas={data?.comemorativas || []} proprio={proprio} onPreview={preview} onSaved={() => { setEdit(null); load(); loadWa(); }} />
      <Preview prev={prev} onClose={() => setPrev(null)} />
      <Historico hist={hist} onClose={() => setHist(null)} />
    </Screen>
  );
}
