import { comMarca } from "@/src/marca";
import { useState } from "react";
import { Linking, Pressable, StyleSheet, Text, View } from "react-native";
import { Image } from "expo-image";
import { AlertTriangle, Camera, CheckCircle2, Circle, Copy, FileText, MessageCircle, Plus, Star, Trash2, Upload, X } from "lucide-react-native";
import { api, BASE, errMsg, fileUrl, openFile, upload } from "@/src/api";
import { useAuth } from "@/src/auth";
import { copy, openWhatsApp, useClientes } from "@/src/hooks";
import { brl, digits, fmtDate, maskCEP, todayISO, viaCep } from "@/src/format";
import { pickFile, pickImages } from "@/src/pick";
import { C, F } from "@/src/theme";
import { Banner, Btn, Card, Chip, DateInput, H, Input, P, Select, s } from "@/src/ui";
import { toast } from "@/src/toast";
import { clienteOpts } from "@/src/components/ClienteSelect";
import { ComissaoImovel, EnderecoFields, ProprietarioRapido } from "@/src/components/Rodada11b";

import { useRouter } from "expo-router";

export const ST = { disponivel: "Disponível", reservado: "Reservado", vendido: "Vendido", suspenso: "Suspenso" };
const DOCS = ["Certidão de matrícula", "Certidão de ônus", "Contrato de exclusividade", "Boleto do financiamento"];
type D = [string, string, string?];
const COND: D[] = [["cond_nome", "Condomínio"], ["cond_valor", "Valor do condomínio", "n"], ["cond_portaria", "Portaria"], ["cond_lazer", "Lazer"]];
const CASA: D[] = [["quartos", "Quartos", "n"], ["suites", "Suítes", "n"], ["banheiros", "Banheiros", "n"], ["vagas", "Vagas", "n"], ["area_construida", "Área construída (m²)", "n"]];
const APTO: D[] = [["andar", "Andar", "n"], ["elevador", "Elevador (sim/não)"]];
const LOTE: D[] = [["area", "Área (m²)", "n"], ["frente", "Frente (m)", "n"], ["fundo", "Fundo (m)", "n"], ["posicao", "Esquina/meio"], ["topografia", "Topografia"]];
const SALA: D[] = [["area_util", "Área útil (m²)", "n"], ["banheiros", "Banheiros", "n"], ["vagas", "Vagas", "n"], ["galeria", "Shopping/galeria"]];
const CHACARA: D[] = [["area_m2", "Área (m²)", "n"], ["area_ha", "Área (ha)", "n"], ["agua", "Água"], ["energia", "Energia"], ["benfeitorias", "Benfeitorias"]];
function camposTipo(t = "") {
  const x = String(t || "").toLowerCase();
  let f: D[] = [];
  if (x.includes("condom")) f = f.concat(COND);
  if (x.startsWith("casa") || x.startsWith("apart")) f = f.concat(CASA);
  if (x.startsWith("apart")) f = f.concat(APTO);
  if (x.startsWith("lote")) f = f.concat(LOTE);
  if (x.startsWith("sala") || x.startsWith("loja")) f = f.concat(SALA);
  if (x.startsWith("chác") || x.startsWith("chac")) f = f.concat(CHACARA);
  return f;
}
const END: D[] = [["cep", "CEP", "n"], ["logradouro", "Logradouro"], ["numero", "Número"], ["complemento", "Complemento"], ["bairro", "Bairro"], ["cidade", "Cidade"], ["uf", "UF"], ["quadra", "Quadra"], ["lote", "Lote"], ["conjunto", "Conjunto"], ["condominio", "Condomínio"], ["bloco", "Bloco"], ["unidade", "Unidade"]];
const QUIT: D[] = [["valor_venda", "Valor de venda", "n"], ["iptu", "IPTU", "n"], ["condominio", "Condomínio", "n"]];
const AGIO: D[] = [["valor_agio", "Valor do ágio", "n"], ["valor_parcela", "Valor da parcela", "n"], ["valor_pago", "Valor pago até a captação", "n"], ["saldo_devedor", "Saldo devedor", "n"], ["parcelas_pagas", "Parcelas pagas", "n"], ["parcelas_restantes", "Parcelas restantes", "n"], ["credor", "Banco/loteadora credora"], ["indice", "Índice de correção"], ["condominio", "Condomínio", "n"], ["iptu", "IPTU", "n"]];

const Grid = ({ defs, obj, set, prefix }: { defs: D[]; obj: any; set: (k: string, v: string) => void; prefix: string }) => (
  <View style={s.grid2}>{defs.map(([k, l, t]) => <Input key={k} style={s.half} label={l} keyboardType={t === "n" ? "numeric" : "default"} value={obj?.[k] == null ? "" : String(obj[k])} onChange={(v) => set(k, v)} testID={`${prefix}-${k}`} />)}</View>
);

export function ImovelForm({ i, setI, tipos, pessoas, setPessoas, users, gestor, reload }: any) {
  const router = useRouter();
  const linkProp = async (pid: string) => { try { const d = await api.post("/autocadastros", { pessoa_id: pid, tipo: "proprietario" }); await Linking.openURL(d.whatsapp_url); } catch (e) { toast.error(errMsg(e)); } };
  const sv = (k: string) => (v: any) => setI({ ...i, [k]: v });
  const sub = (k: string) => (f: string, v: any) => setI({ ...i, [k]: { ...(i[k] || {}), [f]: v } });
  const setEnd = async (f: string, v: string) => {
    if (f === "cep") v = maskCEP(v);
    setI((x: any) => ({ ...x, endereco: { ...(x.endereco || {}), [f]: v } }));
    if (f === "cep" && digits(v).length === 8) { const r = await viaCep(v).catch(() => null); if (r) setI((x: any) => ({ ...x, endereco: { ...x.endereco, logradouro: r.logradouro, bairro: r.bairro, cidade: r.localidade, uf: r.uf } })); }
  };
  const sit = i.situacao || {};
  const total = sit.tipo === "agio" ? Number(sit.valor_agio || 0) + Number(sit.saldo_devedor || 0) : Number(sit.valor_venda || 0);
  const props = i.proprietarios || [];
  const setProp = (k: number, patch: any) => sv("proprietarios")(props.map((x: any, j: number) => (j === k ? { ...x, ...patch } : x)));
  return (
    <View style={{ gap: 14 }}>
      <Card>
        <Input label="Título" value={i.titulo} onChange={sv("titulo")} testID="imovel-titulo" />
        <Select label="Tipo" value={i.tipo} onChange={sv("tipo")} options={tipos} testID="imovel-tipo" />
        <Select label="Status" value={i.status} onChange={sv("status")} options={Object.entries(ST).map(([value, label]) => ({ value, label }))} allowEmpty={false} testID="imovel-status" />
        <Input label="Descrição" multiline value={i.descricao || ""} onChange={sv("descricao")} testID="imovel-descricao" />
      </Card>
      {camposTipo(i.tipo).length > 0 && <Card><H>Características — {i.tipo}</H><Grid defs={camposTipo(i.tipo)} obj={i.dados} set={sub("dados")} prefix="dados" /></Card>}
      <Card><H>Endereço</H><EnderecoFields v={i.endereco || {}} set={(e) => setI((x: any) => ({ ...x, endereco: e }))} testID="imovel-end" /><Grid defs={END.slice(7)} obj={i.endereco} set={setEnd} prefix="imovel-end" /></Card>
      <Card>
        <View style={s.row}><H>Situação</H>{["quitado", "agio"].map((t) => <Chip key={t} label={t === "agio" ? "Ágio" : "Quitado"} active={(sit.tipo || "quitado") === t} onPress={() => sub("situacao")("tipo", t)} testID={`situacao-${t}`} />)}</View>
        <Grid defs={sit.tipo === "agio" ? AGIO : QUIT} obj={sit} set={sub("situacao")} prefix="sit" />
        <P>Valor total do negócio{sit.tipo === "agio" ? " (ágio + saldo devedor)" : ""}: <Text style={s.bold} testID="imovel-valor-total">{brl(total)}</Text></P>
      </Card>
      <Card>
        <H>Proprietário(s)</H>
        {props.map((p: any, k: number) => (
          <View key={k} style={[s.row, { alignItems: "flex-end" }]}>
            <Select style={s.flex} label="Pessoa" value={p.pessoa_id} onChange={(v) => setProp(k, { pessoa_id: v })} options={clienteOpts(pessoas)} searchable searchPlaceholder="Buscar por nome, CPF ou telefone" testID={`prop-pessoa-${k}`} />
            <Input style={{ width: 72 }} label="%" keyboardType="numeric" value={String(p.pct ?? "")} onChange={(v) => setProp(k, { pct: v })} testID={`prop-pct-${k}`} />
            <Pressable style={st.x} onPress={() => sv("proprietarios")(props.filter((_: any, j: number) => j !== k))} testID={`prop-remove-${k}`}><X size={18} color={C.muted} /></Pressable>
          </View>
        ))}
        <Btn small variant="outline" label="Proprietário" icon={<Plus size={14} color={C.onSurface} />} onPress={() => sv("proprietarios")([...props, { pessoa_id: "", pct: props.length ? 0 : 100 }])} testID="prop-add" />
        <ProprietarioRapido onCriado={(p) => { setPessoas?.((ps: any[]) => (ps.some((x) => x.id === p.id) ? ps : [...ps, { id: p.id, nome: p.nome }])); setI((x: any) => { const pr = (x.proprietarios || []).filter((y: any) => y.pessoa_id); return { ...x, proprietarios: [...pr, { pessoa_id: p.id, nome: p.nome, pct: pr.length ? 0 : 100, cadastro_incompleto: p.cadastro_incompleto }] }; }); }} />
        <P muted>Escolha da base de pessoas ou use o cadastro rápido. A soma deve ser 100%.</P>
        {props.filter((p: any) => p.cadastro_incompleto && i.id).map((p: any) => (
          <View key={p.pessoa_id} style={{ gap: 6, backgroundColor: C.accentSoft, padding: 10, borderRadius: 12 }} testID={`prop-completar-${p.pessoa_id}`}>
            <P><Text style={s.bold}>{p.nome}</Text>: cadastro incompleto</P>
            <Btn small variant="outline" label="Completar cadastro do proprietário" onPress={() => router.push(`/pessoa/${p.pessoa_id}?tipo=proprietario` as any)} testID={`prop-completar-btn-${p.pessoa_id}`} />
            <Btn small variant="outline" label="Enviar link de autocadastro" onPress={() => linkProp(p.pessoa_id)} testID={`prop-link-${p.pessoa_id}`} />
          </View>))}
      </Card>
      <ComissaoImovel i={i} setI={setI} reload={reload} />
      {gestor && i.id && <Card><GestaoBox i={i} users={users} /></Card>}
    </View>
  );
}

function GestaoBox({ i, users }: any) {
  const [cap, setCap] = useState(i.captador_id);
  const [vend, setVend] = useState(i.vendedor_id || "");
  const save = async () => { try { await api.post(`/imoveis/${i.id}/gestao`, { captador_id: cap, vendedor_id: vend }); toast.success("Gestão salva"); } catch (e) { toast.error(errMsg(e)); } };
  const opts = users.filter((u: any) => u.active !== false).map((u: any) => ({ value: u.id, label: u.name }));
  return (
    <View style={{ gap: 10 }}>
      <Select label="Captador (transferir)" value={cap} onChange={setCap} options={opts} testID="gestao-captador" />
      <Select label="Vendedor" value={vend} onChange={setVend} options={opts} placeholder="(nenhum)" testID="gestao-vendedor" />
      <Btn small label="Salvar captador/vendedor" onPress={save} testID="gestao-save" />
    </View>
  );
}

export function ImovelDocs({ i, reload }: any) {
  const [tipo, setTipo] = useState(DOCS[0]);
  const [val, setVal] = useState("");
  const [busy, setBusy] = useState(false);
  const up = async () => {
    try {
      const f = await pickFile();
      if (!f) return;
      setBusy(true);
      const data = await upload(`/imoveis/${i.id}/documentos`, f, { tipo, validade: val, ler_ia: tipo === "Boleto do financiamento" ? "true" : "false" });
      if (data.extraido) {
        const sit = { ...(i.situacao || {}), tipo: "agio", valor_parcela: data.extraido.valor || i.situacao?.valor_parcela, credor: data.extraido.credor || i.situacao?.credor };
        await api.put(`/imoveis/${i.id}`, { ...i, situacao: sit });
        toast.success(`IA leu o boleto: parcela ${brl(data.extraido.valor)} · ${data.extraido.credor || ""}`);
      } else toast.success("Documento anexado");
      reload();
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const hoje = todayISO();
  const lim = new Date(Date.now() + 15 * 864e5).toISOString().slice(0, 10);
  return (
    <Card>
      {DOCS.map((d) => <View key={d} style={s.row}>{(i.documentos || []).some((x: any) => x.tipo === d) ? <CheckCircle2 size={18} color={C.success} /> : <Circle size={18} color={C.borderStrong} />}<Text style={s.p}>{d}</Text></View>)}
      {(i.documentos || []).map((d: any) => {
        const venc = d.validade && d.validade <= lim;
        return (
          <View key={d.id} style={st.doc}>
            <Pressable style={st.docMain} onPress={() => openFile(`/files/${d.id}`)} testID={`imovel-doc-${d.id}`}><FileText size={16} color={C.brandPrimary} /><Text style={st.docTxt} numberOfLines={1}>{d.tipo} · {d.filename}</Text></Pressable>
            {!!d.validade && <View style={[s.row, { gap: 3 }]}>{venc && <AlertTriangle size={12} color={C.error} />}<Text style={[st.val, venc && { color: C.error }]} testID={`doc-validade-${d.tipo}`}>{d.validade < hoje ? "vencido" : "vence"} {fmtDate(d.validade)}</Text></View>}
            {i.pode_editar && <Pressable style={st.del} onPress={async () => { await api.del(`/imoveis/${i.id}/documentos/${d.id}`).catch((e) => toast.error(errMsg(e))); reload(); }} testID={`imovel-doc-del-${d.id}`}><Trash2 size={16} color={C.muted} /></Pressable>}
          </View>
        );
      })}
      {i.pode_editar && (
        <View style={{ gap: 10 }}>
          <Select label="Tipo" value={tipo} onChange={setTipo} options={DOCS} allowEmpty={false} testID="imovel-doc-tipo" />
          {["Certidão de ônus", "Contrato de exclusividade"].includes(tipo) && <DateInput label="Validade" value={val} onChange={setVal} min={todayISO()} testID="imovel-doc-validade" />}
          <Btn label={busy ? "Enviando…" : tipo === "Boleto do financiamento" ? "Enviar (IA lê o boleto)" : "Foto ou arquivo"} loading={busy} icon={<Upload size={16} color={C.onBrandPrimary} />} onPress={up} testID="imovel-doc-upload" />
        </View>
      )}
    </Card>
  );
}

export function ImovelFotos({ i, reload }: any) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const up = async () => {
    const fs = await pickImages().catch((e) => { setErr(errMsg(e)); return []; });
    if (!fs.length) return;
    setBusy(true); setErr("");
    const falhas: string[] = [];
    for (const f of fs) await upload(`/imoveis/${i.id}/fotos`, f).catch((e) => { falhas.push(`${f.name || "foto"}: ${errMsg(e)}`); });
    setBusy(false);
    if (falhas.length) { setErr(`${falhas.length} de ${fs.length} foto(s) não foram enviadas. O imóvel continua salvo — tente enviar de novo.\n${falhas.join("\n")}`); toast.error("Falha ao enviar foto(s)"); }
    else toast.success(fs.length > 1 ? `${fs.length} fotos enviadas` : "Foto enviada");
    reload();
  };
  return (
    <Card>
      {i.pode_editar && <Btn iconOnly style={{ alignSelf: "flex-start" }} label="Enviar fotos" loading={busy} icon={<Camera size={18} color={C.onBrandPrimary} />} onPress={up} testID="imovel-foto-upload" />}
      {!!err && <Banner tone="error" testID="imovel-foto-erro">{err}</Banner>}
      <View style={st.grid}>
        {(i.fotos || []).map((f: string) => (
          <View key={f} style={st.photo}>
            <Image source={{ uri: fileUrl(f) }} style={StyleSheet.absoluteFill} contentFit="cover" />
            {i.foto_principal_id === f && <Text style={st.princ}>PRINCIPAL</Text>}
            {i.pode_editar && <Pressable style={st.star} onPress={async () => { await api.put(`/imoveis/${i.id}/foto-principal/${f}`).catch(() => {}); reload(); }} testID={`imovel-foto-principal-${f}`}><Star size={14} color={C.accentDeep} /></Pressable>}
          </View>
        ))}
      </View>
      {!(i.fotos || []).length && <P muted>Nenhuma foto enviada.</P>}
    </Card>
  );
}

export function ImovelEnvio({ i }: any) {
  const { user } = useAuth();
  const pessoas = useClientes();
  const [cid, setCid] = useState("");
  const cli = pessoas.find((p) => p.id === cid);
  const link = `${BASE}/p/i/${i.id}?c=${user?.id}`;
  const msg = `Olá, ${cli?.nome?.split(" ")[0] || "tudo bem"}! Sou ${user?.primeiro_nome}, ${user?.cargo} da ${comMarca("LUH Imóveis")}. Separei este imóvel que pode te interessar (${i.tipo?.toLowerCase()}): ${i.titulo}, por ${brl(i.valor_negocio || i.comissao_calc?.valor_negocio)}. Veja fotos e detalhes: ${link}`;
  const reg = (canal: string) => cid && api.post(`/people/${cid}/historico`, { tipo: "card", descricao: `Imóvel ${i.titulo} enviado via ${canal}` }).catch(() => {});
  return (
    <Card>
      {i.publicacao !== "aprovado" && <Banner>A página pública fica disponível após a aprovação da publicação.</Banner>}
      <Select label="Cliente" value={cid} onChange={setCid} options={clienteOpts(pessoas)} searchable searchPlaceholder="Buscar por nome, CPF ou telefone" placeholder="(sem cliente)" testID="imovel-card-cliente" />
      <Input label="Mensagem" multiline editable={false} value={msg} testID="imovel-card-msg" />
      <Btn variant="whatsapp" label="WhatsApp" icon={<MessageCircle size={18} color="#FFFFFF" />} onPress={() => { openWhatsApp(cli?.whatsapp, msg); reg("WhatsApp"); }} testID="imovel-card-whatsapp" />
      <Btn variant="outline" label="Copiar" icon={<Copy size={16} color={C.onSurface} />} onPress={() => { copy(msg); reg("cópia"); }} testID="imovel-card-copy" />
    </Card>
  );
}

const st = StyleSheet.create({
  x: { width: 44, height: 48, alignItems: "center", justifyContent: "center" },
  doc: { flexDirection: "row", alignItems: "center", borderWidth: 1, borderColor: C.border, borderRadius: 12, gap: 4 },
  docMain: { flex: 1, flexDirection: "row", alignItems: "center", gap: 8, minHeight: 46, paddingHorizontal: 12 },
  docTxt: { flex: 1, fontFamily: F.bodyMed, fontSize: 13, color: C.onSurface },
  val: { fontFamily: F.body, fontSize: 11, color: C.muted },
  del: { width: 44, height: 46, alignItems: "center", justifyContent: "center" },
  grid: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  photo: { width: "48.5%", height: 120, borderRadius: 12, overflow: "hidden", backgroundColor: C.surfaceTertiary },
  princ: { position: "absolute", top: 6, left: 6, backgroundColor: C.accent, color: "#FFFFFF", fontFamily: F.bodyBold, fontSize: 9, paddingHorizontal: 5, borderRadius: 4, overflow: "hidden" },
  star: { position: "absolute", top: 4, right: 4, width: 36, height: 36, borderRadius: 18, backgroundColor: "rgba(255,255,255,0.9)", alignItems: "center", justifyContent: "center" },
});
