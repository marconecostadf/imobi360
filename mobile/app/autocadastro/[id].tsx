import { useEffect, useState } from "react";
import { Text, View } from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import { FileText } from "lucide-react-native";
import { api, errMsg, openFile } from "@/src/api";
import { fmtDateTime } from "@/src/format";
import { C } from "@/src/theme";
import { Banner, Btn, Card, H, Input, Loading, P, Screen, Sheet, s } from "@/src/ui";
import { AUTO_ST, abrirUrl } from "@/src/components/AutoLinkBtn";
import { toast } from "@/src/toast";

const CAMPOS: [string, string][] = [["nome", "Nome completo"], ["doc_numero", "CPF"], ["rg", "RG/CNH"], ["data_nascimento", "Data de nascimento (aaaa-mm-dd)"], ["sexo", "Sexo"], ["nacionalidade", "Nacionalidade"],
  ["estado_civil", "Estado civil"], ["regime_casamento", "Regime de casamento"], ["profissao", "Profissão"], ["renda", "Renda"], ["email", "E-mail"], ["whatsapp", "WhatsApp"]];
const END: [string, string][] = [["cep", "CEP"], ["logradouro", "Logradouro"], ["numero", "Número"], ["bairro", "Bairro"], ["cidade", "Cidade"], ["uf", "UF"]];
const CONJ: [string, string][] = [["nome", "Nome do cônjuge"], ["cpf", "CPF do cônjuge"]];

/** Conferência do autocadastro: corrigir, "Validar e cadastrar" ou "Devolver ao cliente" com o motivo. */
export default function Autocadastro() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const router = useRouter();
  const [a, setA] = useState<any>(null);
  const [d, setD] = useState<any>({});
  const [busy, setBusy] = useState(false);
  const [dev, setDev] = useState(false);
  const [motivo, setMotivo] = useState("");
  const load = () => api.get(`/autocadastros/${id}`).then((r: any) => { setA(r); setD(r.dados || {}); }).catch((e) => toast.error(errMsg(e)));
  useEffect(() => { load(); }, [id]); // eslint-disable-line
  if (!a) return <Screen back title="Autocadastro"><Loading /></Screen>;
  const subObj = (o: string, k: string) => (v: string) => setD((x: any) => ({ ...x, [o]: { ...(x[o] || {}), [k]: v } }));
  const rec = a.status === "recebido";
  const validar = async () => {
    setBusy(true);
    try { const r = await api.post(`/autocadastros/${id}/validar`, { dados: d }); toast.success(r.existente ? "Validado e vinculado ao cadastro existente" : "Cliente validado e cadastrado"); router.replace(`/pessoa/${r.pessoa_id}?tipo=cliente`); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const devolver = async () => {
    setBusy(true);
    try { const r = await api.post(`/autocadastros/${id}/devolver`, { motivo }); toast.success("Devolvido ao cliente — avise pelo WhatsApp"); setDev(false); abrirUrl(r.whatsapp_url); load(); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <Screen back title={d.nome || a.prefill?.nome || "Autocadastro"} sub={`${AUTO_ST[a.status] || a.status} · corretor ${a.corretor_nome}`} testID="autocadastro-page"
      footer={rec ? <View style={s.row}><Btn style={s.flex} variant="outline" label="Devolver ao cliente" onPress={() => setDev(true)} testID="auto-devolver-btn" /><Btn style={s.flex} label="Validar e cadastrar" onPress={validar} loading={busy} testID="auto-validar-btn" /></View> : undefined}>
      {!!a.existente && <Banner testID="auto-existente">{`Já existe cadastro com este CPF (${a.existente.nome}): ao validar, os dados são vinculados ao cliente existente.`}</Banner>}
      {!!a.motivo_devolucao && <Banner tone="error">{`Devolvido: ${a.motivo_devolucao}`}</Banner>}
      {!rec && <P muted>{a.status === "validado" ? "Cadastro já validado." : "Aguardando o cliente preencher o link."} Expira em {fmtDateTime(a.expires_at)}.</P>}
      {a.dados && <>
        <Card><H>Dados pessoais</H>{CAMPOS.map(([k, l]) => <Input key={k} label={l} value={d[k] ?? ""} onChange={(v) => setD((x: any) => ({ ...x, [k]: v }))} editable={rec} testID={`auto-${k}`} />)}</Card>
        <Card><H>Cônjuge / 2º proponente</H>{CONJ.map(([k, l]) => <Input key={k} label={l} value={d.conjuge?.[k] ?? ""} onChange={subObj("conjuge", k)} editable={rec} testID={`auto-conjuge-${k}`} />)}</Card>
        <Card><H>Endereço</H>{END.map(([k, l]) => <Input key={k} label={l} value={d.endereco?.[k] ?? ""} onChange={subObj("endereco", k)} editable={rec} testID={`auto-endereco-${k}`} />)}</Card>
        <Card testID="auto-docs"><H>Documentos enviados ({(a.documentos || []).length})</H>
          {!(a.documentos || []).length && <P muted>O cliente não enviou documentos (opcional).</P>}
          {(a.documentos || []).map((x: any) => <Btn key={x.id} variant="ghost" label={`${x.tipo || x.filename || "Documento"}`} icon={<FileText size={16} color={C.brandPrimary} />} onPress={() => openFile(`/files/${x.id}`)} testID={`auto-doc-${x.id}`} />)}
        </Card>
      </>}
      {(a.historico || []).map((h: any, i: number) => <Text key={i} style={[s.p, s.muted]}>{fmtDateTime(h.data)} — {h.descricao}{h.usuario ? ` (${h.usuario})` : ""}</Text>)}
      <Sheet visible={dev} onClose={() => setDev(false)} title="Devolver ao cliente" testID="auto-devolver-sheet">
        <P muted>O link volta a ficar disponível e o cliente é avisado pelo WhatsApp.</P>
        <Input label="Motivo" value={motivo} onChange={setMotivo} multiline testID="auto-devolver-motivo" />
        <Btn label="Devolver" onPress={devolver} loading={busy} disabled={!motivo.trim()} testID="auto-devolver-confirmar" />
      </Sheet>
    </Screen>
  );
}
