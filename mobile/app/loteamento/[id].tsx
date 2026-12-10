import { useState } from "react";
import { Linking, Pressable, StyleSheet, Text, View } from "react-native";
import * as Location from "expo-location";
import { useLocalSearchParams, useRouter } from "expo-router";
import { Image } from "expo-image";
import { FileText, Star, Trash2, Upload } from "lucide-react-native";
import { api, errMsg, fileUrl, openFile, upload } from "@/src/api";
import { useAuth } from "@/src/auth";
import { useLoad } from "@/src/hooks";
import { pickDocument, pickImages } from "@/src/pick";
import { C, F } from "@/src/theme";
import { Btn, Card, Chip, Chips, H, Input, Loading, P, Screen, Select, confirm, s } from "@/src/ui";
import { MOTORES, RegrasHistorico, RuleEditor } from "@/src/components/RuleEditor";
import { ProdutoAcoes } from "@/src/components/RodadaCrm";
import { PromocaoCard } from "@/src/components/PromocaoCard";
import { DocsExigidos } from "@/src/components/DocsExigidos";
import { CardEnvio } from "@/src/components/CardEnvio";
import { toast } from "@/src/toast";
import { gpsPreciso, precisaoAproximada } from "@/src/gps";

const PASTAS = ["Fotos e vídeos", "Mapa/implantação", "Tabelas de preços", "Modelos de proposta", "Formulários em branco", "Memorial", "Book de vendas", "Regulamento"];
const DADOS = [["nome", "Nome"], ["loteadora", "Loteadora"], ["proprietaria", "Proprietária (na proposta)"], ["coligada", "Coligada"], ["cidade", "Cidade"], ["uf", "UF"], ["endereco", "Endereço"], ["lat", "Latitude"], ["lng", "Longitude"], ["area_total", "Área total"], ["qtd_quadras", "Quadras/Conjuntos"], ["qtd_lotes", "Lotes"], ["registro", "Registro/matrícula"], ["previsao_entrega", "Previsão de entrega"], ["contatos", "Contatos da loteadora"], ["status", "Status"]];
const TEXTOS = [["descricao_curta", "Descrição curta (card)"], ["descricao", "Descrição"], ["diferenciais", "Diferenciais"], ["infraestrutura", "Infraestrutura"]];

function Arquivos({ l, reload, edit }: { l: any; reload: () => void; edit: boolean }) {
  const [pasta, setPasta] = useState(PASTAS[0]);
  const send = async (fotos: boolean) => {
    try {
      const files = fotos ? await pickImages() : [await pickDocument(["*/*"])].filter(Boolean);
      for (const f of files as any[]) await upload(`/loteamentos/${l.id}/arquivos`, f, { pasta });
      if (files.length) { toast.success("Arquivo(s) enviado(s)"); reload(); }
    } catch (e) { toast.error(errMsg(e)); }
  };
  const del = async (fid: string) => { if (await confirm("Remover arquivo", "Deseja remover este arquivo?")) { await api.del(`/loteamentos/${l.id}/arquivos/${fid}`).catch((e) => toast.error(errMsg(e))); reload(); } };
  const principal = async (fid: string) => { await api.put(`/loteamentos/${l.id}/foto-principal/${fid}`).catch((e) => toast.error(errMsg(e))); reload(); };
  return (
    <View style={{ gap: 12 }}>
      {edit && <Card><Select label="Pasta" value={pasta} onChange={setPasta} options={PASTAS} allowEmpty={false} testID="arq-pasta-select" />
        <View style={s.row}><Btn style={s.flex} small label="Fotos" icon={<Upload size={14} color={C.onBrandPrimary} />} onPress={() => send(true)} testID="arq-upload-fotos" /><Btn style={s.flex} small variant="outline" label="Arquivo" onPress={() => send(false)} testID="arq-upload-input" /></View></Card>}
      {PASTAS.map((p) => {
        const fs = (l.arquivos || []).filter((a: any) => a.pasta === p);
        if (!fs.length) return null;
        return (
          <Card key={p}>
            <H>{p}</H>
            <View style={st.grid}>{fs.map((a: any) => (
              <View key={a.id} style={st.file}>
                <Pressable onPress={() => openFile(`/files/${a.id}`)} style={st.fileMain} testID={`arq-${a.id}`}>
                  {a.content_type?.startsWith("image/") ? <Image source={{ uri: fileUrl(a.id) }} style={st.thumb} contentFit="cover" /> : <View style={st.fileIc}><FileText size={22} color={C.muted} /><Text style={st.fname} numberOfLines={2}>{a.filename}</Text></View>}
                </Pressable>
                {l.foto_principal_id === a.id && <Text style={st.princ}>PRINCIPAL</Text>}
                {edit && <View style={st.fileAct}>
                  {a.content_type?.startsWith("image/") && <Pressable onPress={() => principal(a.id)} style={st.mini} testID={`arq-principal-${a.id}`}><Star size={14} color={C.accentDeep} /></Pressable>}
                  <Pressable onPress={() => del(a.id)} style={st.mini} testID={`arq-del-${a.id}`}><Trash2 size={14} color={C.muted} /></Pressable>
                </View>}
              </View>
            ))}</View>
          </Card>
        );
      })}
    </View>
  );
}

/** Percentual mínimo de entrada: editável só por Gerente e ADMINISTRADOR; no Unique é a referência do Ato Urba (obrigatório). */
function PctMin({ l, onSaved }: { l: any; onSaved: (v: number | null) => void }) {
  const { user } = useAuth();
  const pode = ["ADMIN", "GERENTE"].includes(user?.role);
  const fmt = (x: any) => (x == null || x === "" ? "" : Number(x).toFixed(2).replace(".", ","));
  const [v, setV] = useState(fmt(l.percentual_minimo_entrada));
  const salvar = async () => {
    const t = v.trim().replace(",", ".");
    const n = t === "" ? null : Math.round(Number(t) * 100) / 100;
    if (n !== null && (!isFinite(n) || n <= 0 || n > 100)) { toast.error("Percentual mínimo de entrada deve ser entre 0,01 e 100"); return; }
    if (n === null && l.motor === "unique") { toast.error("No Residencial Unique o percentual mínimo de entrada é obrigatório (é a referência do Ato Urba)"); return; }
    try {
      const r: any = await api.put(`/loteamentos/${l.id}/percentual-minimo-entrada`, { percentual: n });
      setV(fmt(r.percentual_minimo_entrada));
      onSaved(r.percentual_minimo_entrada);
      toast.success("Percentual mínimo de entrada salvo");
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <View style={{ gap: 6 }} testID="lot-pct-min">
      <View style={[s.row, { alignItems: "flex-end" }]}>
        <Input style={s.flex} label="Percentual mínimo de entrada (%)" keyboardType="decimal-pad" value={v} editable={pode} onChange={(x) => setV(x.replace(/[^0-9.,]/g, ""))} onBlur={() => setV(fmt(v.replace(",", ".")))} placeholder={l.motor === "unique" ? "obrigatório" : "em branco"} testID="lot-pct-min-input" />
        {pode && <Btn variant="outline" label="Salvar %" onPress={salvar} testID="lot-pct-min-salvar" />}
      </View>
      {l.motor === "unique" && <Text style={[s.p, s.muted]} testID="lot-pct-min-hint">Referência do Ato Urba na simulação</Text>}
      {!pode && <Text style={[s.p, s.muted]} testID="lot-pct-min-readonly">Somente Gerente ou ADMINISTRADOR altera este percentual</Text>}
    </View>
  );
}

/** Localização do produto: Gerente e acima coletam pelo GPS do celular, no próprio local, quantas vezes precisarem. */
const GESTAO_LOCAL = ["GERENTE", "GERENTE_ADM", "DIRETOR", "ADMIN"];
function LocalizacaoProduto({ l, reload }: { l: any; reload: () => void }) {
  const { user, can } = useAuth();
  const pode = GESTAO_LOCAL.includes(user?.role) || GESTAO_LOCAL.includes(user?.perfil) || can("loteamentos.gerenciar") || can("escala.gerenciar");
  const [busy, setBusy] = useState(false);
  const lat = l.lat === "" || l.lat == null ? NaN : Number(l.lat);
  const lng = l.lng === "" || l.lng == null ? NaN : Number(l.lng);
  const tem = !isNaN(lat) && !isNaN(lng);
  const [lido, setLido] = useState<{ lat: number; lng: number; precisao: number | null; aberto: boolean } | null>(null);
  const quando = l.localizacao_em ? new Date(l.localizacao_em).toLocaleString("pt-BR", { timeZone: "America/Sao_Paulo", day: "2-digit", month: "2-digit", year: "2-digit", hour: "2-digit", minute: "2-digit" }) : "";
  const coletar = async () => {
    setBusy(true);
    try {
      const perm = await Location.requestForegroundPermissionsAsync();
      if (!perm.granted) { toast.error("Permita a localização para o app nas configurações do celular"); return; }
      if (await precisaoAproximada(perm)) { toast.error("Ligue \"Usar localização precisa\" para o app nas configurações do celular"); Linking.openSettings().catch(() => {}); return; }
      const f = await gpsPreciso({ alvo: 10, maxMs: 25000 });  // espera o GPS travar, sem usar posição do cache
      const g = { lat: Number(f.lat.toFixed(6)), lng: Number(f.lng.toFixed(6)), precisao: f.precisao };
      setLido({ ...g, aberto: false });  // só grava depois de conferir no Google Maps
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const salvarLido = async () => {
    if (!lido) return;
    setBusy(true);
    try { await api.put(`/loteamentos/${l.id}/localizacao`, { lat: lido.lat, lng: lido.lng, precisao: lido.precisao }); toast.success("Localização do produto atualizada"); setLido(null); reload(); }
    catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <View style={st.loc} testID="lot-localizacao">
      {tem ? <Text style={s.p} testID="lot-localizacao-coord">📍 {lat}, {lng}{quando ? `\ncoletada em ${quando}${l.localizacao_por ? ` por ${l.localizacao_por}` : ""}${l.localizacao_precisao_m != null ? ` (±${l.localizacao_precisao_m} m)` : ""}` : ""}</Text>
        : <Text style={[s.p, { color: C.error, fontFamily: F.bodyBold }]} testID="lot-sem-localizacao">📍 Produto sem localização cadastrada</Text>}
      {lido && <View style={{ gap: 6, marginTop: 6 }} testID="conferir-ponto">
        <Text style={s.p}>Confira no Google Maps antes de salvar: <Text style={{ fontFamily: F.bodyBold }}>{lido.lat}, {lido.lng}</Text>{lido.precisao != null ? ` (±${lido.precisao} m)` : ""}</Text>
        {lido.precisao != null && lido.precisao > 50 && <Text style={[s.p, { color: C.error }]}>Precisão fraca: o ideal é coletar no local, ao ar livre.</Text>}
        <Btn small label="Abrir no Google Maps para conferir" onPress={() => { setLido({ ...lido, aberto: true }); Linking.openURL(`https://www.google.com/maps/search/?api=1&query=${lido.lat},${lido.lng}`); }} testID="conferir-ponto-mapa" />
        <Btn small label={lido.aberto ? "Conferi, salvar ponto" : "Abra o mapa primeiro"} disabled={!lido.aberto || busy} onPress={salvarLido} testID="conferir-ponto-salvar" />
        <View style={s.row}>
          <Btn style={s.flex} small variant="outline" label="Coletar de novo" disabled={busy} onPress={coletar} testID="conferir-ponto-recoletar" />
          <Btn style={s.flex} small variant="outline" label="Cancelar" disabled={busy} onPress={() => setLido(null)} testID="conferir-ponto-cancelar" />
        </View>
      </View>}
      <View style={s.row}>
        {tem && <Btn style={s.flex} small variant="outline" label="Ver no mapa" onPress={() => Linking.openURL(`https://www.google.com/maps?q=${lat},${lng}`)} testID="lot-localizacao-mapa" />}
        {pode && <Btn style={s.flex} small label={busy ? "Obtendo localização…" : tem ? "Coletar de novo" : "Coletar localização (estou no local)"} disabled={busy} loading={busy} onPress={coletar} testID="lot-coletar-localizacao" />}
      </View>
      {pode && <Text style={[s.p, s.muted]}>Colete pelo celular, no próprio produto (de preferência na entrada ou no stand), ao ar livre. Pode coletar de novo sempre que precisar.</Text>}
    </View>
  );
}

export default function LoteamentoDetail() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { can } = useAuth();
  const router = useRouter();
  const [tab, setTab] = useState("dados");
  const [l, setL] = useState<any>(null);
  const [regras, setRegras] = useState<any>(null);
  const [, load] = useLoad(async () => { const d = await api.get(`/loteamentos/${id}`); setL(d); setRegras(d.regras); return d; }, [id]);
  const edit = can("loteamentos.gerenciar");
  if (!l) return <Screen back title="Editar produto"><Loading /></Screen>;
  const save = async (body = l) => { try { await api.put(`/loteamentos/${id}`, body); toast.success("Produto salvo com sucesso"); load(); } catch (e) { toast.error(errMsg(e)); } };
  const saveRegras = async () => { try { await api.put(`/loteamentos/${id}/regras`, regras); toast.success("Regras salvas"); load(); } catch (e) { toast.error(errMsg(e)); } };
  const leaf = !l.subdivisoes?.length;
  const tabs = [["dados", "Dados"], ...(leaf ? [["regras", "Regras comerciais"]] : []), ...(leaf && can("config.gerenciar") ? [["docs", "Documentos exigidos"]] : []), ["arquivos", "Arquivos"], ...(leaf && can("card.enviar") ? [["card", "Card de apresentação"]] : [])];
  return (
    <Screen back title={l.nome} sub={`Editar produto · ${l.cidade || ""}/${l.uf || ""} · ${l.organizacao} · ${l.loteadora || l.proprietaria || ""}`} onRefresh={load} testID="loteamento-detail-page">
      {leaf && <Btn variant="outline" label="Ver espelho" onPress={() => router.push(`/espelho?l=${l.id}`)} testID="lot-ver-espelho" />}
      {!l.parent_id && <ProdutoAcoes l={l} onDone={(r: any) => (r?.produto_id ? router.replace("/loteamentos") : load())} />}
      {!!l.desativado && <P testID="produto-desativado-aviso">Produto desativado por {l.desativado.por}{l.desativado.motivo ? ` – ${l.desativado.motivo}` : ""}</P>}
      {l.subdivisoes?.length > 0 && <Chips>{l.subdivisoes.map((x: any) => <Chip key={x.id} label={`${x.nome} — ${x.proprietaria || ""}`} onPress={() => router.push(`/loteamento/${x.id}`)} testID={`lot-sub-${x.id}`} />)}</Chips>}
      <LocalizacaoProduto l={l} reload={load} />
      <Chips>{tabs.map(([k, lb]) => <Chip key={k} label={lb} active={tab === k} onPress={() => setTab(k)} testID={`tab-${k}`} />)}</Chips>
      {tab === "dados" && (
        <Card>
          <PctMin key={l.id} l={l} onSaved={(v) => { setL({ ...l, percentual_minimo_entrada: v }); load(); }} />
          {DADOS.map(([k, lb]) => <Input key={k} label={lb} value={l[k] == null ? "" : String(l[k])} editable={edit} onChange={(v) => setL({ ...l, [k]: v })} testID={`lot-${k}-input`} />)}
          <Select label="Motor de cálculo" value={l.motor} onChange={(v) => edit && setL({ ...l, motor: v })} options={MOTORES} allowEmpty={false} testID="lot-motor-select" />
          <Select label="Organização" value={l.organizacao} onChange={(v) => edit && setL({ ...l, organizacao: v })} options={["Quadra", "Conjunto", "Condomínio"]} allowEmpty={false} testID="lot-org-select" />
          {TEXTOS.map(([k, lb]) => <Input key={k} label={lb} multiline value={l[k] || ""} editable={edit} onChange={(v) => setL({ ...l, [k]: v })} testID={`lot-${k}-input`} />)}
          {edit && <Btn label="Salvar dados" onPress={() => save()} testID="lot-save-btn" />}
          {!!l.regras && <PromocaoCard key={`promo-${l.id}`} l={l} reload={load} />}
        </Card>
      )}
      {tab === "regras" && regras && (
        <Card>
          <P muted>Todos os percentuais, prazos, limites, taxas e faixas são parâmetros deste produto/subdivisão.</P>
          <RuleEditor regras={regras} onChange={setRegras} edit={edit} />
          {edit && <Btn label="Salvar regras" onPress={saveRegras} testID="regras-save-btn" />}
          {edit && <RegrasHistorico key={JSON.stringify(l?.regras)} lid={id as string} />}
        </Card>
      )}
      {tab === "docs" && <DocsExigidos lid={l.id} />}
      {tab === "arquivos" && <Arquivos l={l} reload={load} edit={edit} />}
      {tab === "card" && <CardEnvio l={l} edit={edit} onSaveMsg={(m) => save({ ...l, mensagem_card: m })} />}
    </Screen>
  );
}

const st = StyleSheet.create({
  loc: { gap: 8, padding: 10, borderRadius: 12, borderWidth: 1, borderColor: C.border, backgroundColor: C.surfaceTertiary },
  grid: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  file: { width: "31.5%", borderRadius: 12, borderWidth: 1, borderColor: C.border, overflow: "hidden", backgroundColor: C.surfaceTertiary },
  fileMain: { height: 96 },
  thumb: { width: "100%", height: "100%" },
  fileIc: { flex: 1, alignItems: "center", justifyContent: "center", padding: 6, gap: 4 },
  fname: { fontFamily: F.body, fontSize: 10, color: C.onSurfaceSecondary, textAlign: "center" },
  princ: { position: "absolute", top: 4, left: 4, backgroundColor: C.accent, color: "#FFFFFF", fontFamily: F.bodyBold, fontSize: 9, paddingHorizontal: 5, borderRadius: 4, overflow: "hidden" },
  fileAct: { flexDirection: "row", justifyContent: "flex-end" },
  mini: { width: 40, height: 36, alignItems: "center", justifyContent: "center" },
});
