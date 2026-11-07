import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import { CheckCircle2, Circle, FileText, Trash2, Upload } from "lucide-react-native";
import { api, errMsg, openFile, upload } from "@/src/api";
import { useAuth } from "@/src/auth";
import { digits, fmtDateTime, maskCEP, maskCPF, maskDoc, maskPhone, viaCep } from "@/src/format";
import { pickFile } from "@/src/pick";
import { C, F } from "@/src/theme";
import { Banner, Btn, Card, DateInput, H, Input, Loading, P, Screen, Select, Toggle, confirm, s, todayISO } from "@/src/ui";
import { AIReader, DOCS } from "@/src/components/AIReader";
import { toast } from "@/src/toast";

const EC = ["Solteiro(a)", "Casado(a)", "União estável", "Divorciado(a)", "Separado(a)", "Viúvo(a)"];
const REGIMES = ["Comunhão parcial de bens", "Comunhão universal de bens", "Separação total de bens", "Participação final nos aquestos"];
const UFS = "AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split(" ");
const SEXO = ["Masculino", "Feminino", "Outro"];
const ORIGENS_P = ["Indicação", "Instagram", "Facebook", "Google", "Placa/Plantão", "Site", "WhatsApp", "Outros"];
// eslint-disable-next-line import/first
import { SolicitarOrcamentoBtn } from "@/src/components/SolicitarOrcamento";
type Def = [string, string, ((v: any) => string)?, string?, string[]?];
const PROP: Def[] = [["nome", "Nome completo"], ["doc_numero", "CPF/CNPJ", maskDoc, "num"], ["rg", "RG"], ["orgao_expedidor", "Órgão expedidor"], ["data_nascimento", "Data de nascimento", undefined, "date"], ["sexo", "Sexo", undefined, undefined, SEXO],
  ["nacionalidade", "Nacionalidade"], ["naturalidade_cidade", "Naturalidade (cidade)"], ["naturalidade_uf", "UF natural.", undefined, undefined, UFS], ["estado_civil", "Estado civil", undefined, undefined, EC], ["regime_casamento", "Regime de casamento", undefined, undefined, REGIMES],
  ["profissao", "Profissão"], ["renda", "Renda (R$)", undefined, "num"], ["email", "E-mail", undefined, "email"], ["whatsapp", "WhatsApp", maskPhone, "phone"], ["telefone_fixo", "Telefone fixo", maskPhone, "phone"],
  ["recado1_nome", "Recado 1 — nome"], ["recado1_numero", "Recado 1 — número", maskPhone, "phone"], ["recado2_nome", "Recado 2 — nome"], ["recado2_numero", "Recado 2 — número", maskPhone, "phone"],
  ["origem", "Captação/origem", undefined, undefined, ["Indicação", "Instagram", "Facebook", "Google", "Placa/Plantão", "Site", "WhatsApp", "Outros"]], ["motivo_compra", "Motivo da compra", undefined, undefined, ["Uso próprio", "Investimento", "Outro"]],
  ["funil", "Etapa do funil", undefined, undefined, ["Novo", "Em atendimento", "Visita agendada", "Proposta", "Fechado", "Perdido"]]];
const CONJ: Def[] = [["nome", "Nome"], ["cpf", "CPF", maskCPF, "num"], ["rg", "RG"], ["orgao_expedidor", "Órgão expedidor"], ["data_nascimento", "Nascimento", undefined, "date"], ["sexo", "Sexo", undefined, undefined, SEXO], ["nacionalidade", "Nacionalidade"],
  ["naturalidade_cidade", "Naturalidade (cidade)"], ["naturalidade_uf", "UF", undefined, undefined, UFS], ["estado_civil", "Estado civil", undefined, undefined, EC], ["regime_casamento", "Regime de casamento", undefined, undefined, REGIMES], ["profissao", "Profissão"],
  ["renda", "Renda (R$)", undefined, "num"], ["email", "E-mail", undefined, "email"], ["whatsapp", "WhatsApp", maskPhone, "phone"]];
const END: Def[] = [["cep", "CEP", maskCEP, "num"], ["logradouro", "Logradouro"], ["numero", "Número"], ["complemento", "Complemento"], ["bairro", "Bairro"], ["cidade", "Cidade"], ["uf", "UF", undefined, undefined, UFS]];
const BANC: Def[] = [["banco", "Banco"], ["agencia", "Agência"], ["conta", "Conta"], ["tipo_conta", "Tipo de conta", undefined, undefined, ["Corrente", "Poupança"]], ["pix", "Chave Pix"]];
const KB: any = { num: "numeric", phone: "phone-pad", email: "email-address" };

function Fields({ defs, obj, set, prefix }: { defs: Def[]; obj: any; set: (k: string, v: any) => void; prefix: string }) {
  return <>{defs.map(([k, l, mask, type, opts]) => {
    const tid = `${prefix}-${k}`;
    if (opts) return <Select key={k} label={l} value={obj[k]} onChange={(v) => set(k, v)} options={opts} testID={tid} />;
    if (type === "date") return <DateInput key={k} label={l} value={obj[k]} onChange={(v) => set(k, v)} max={todayISO()} testID={tid} />;
    return <Input key={k} label={l} value={mask ? mask(obj[k] || "") : obj[k]} onChange={(v) => set(k, mask ? mask(v) : v)} keyboardType={KB[type || ""]} autoCapitalize={type === "email" ? "none" : undefined} testID={tid} />;
  })}</>;
}

const clean = (o: any) => Object.fromEntries(Object.entries(o || {}).filter(([, v]) => v !== undefined && v !== null && v !== ""));

const slug = (x: string) => x.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-zA-Z0-9]+/g, "-").toLowerCase();
function CheckItem({ d, ok }: { d: any; ok: boolean }) {
  const ec = d.item === "Comprovante de estado civil";
  const tid = ec ? "checklist-estado-civil" : `checklist-${slug(d.item)}`;
  return (
    <View style={[s.row, { alignItems: "flex-start" }]} testID={tid}>
      <View style={{ paddingTop: 1 }} testID={`${tid}-${ok ? "ok" : "pendente"}`}>{ok ? <CheckCircle2 size={18} color={C.success} /> : <Circle size={18} color={C.borderStrong} />}</View>
      <View style={{ flex: 1, gap: 2 }}>
        <Text style={[s.p, ec && s.bold]}>{d.item}</Text>
        {!!d.descricao && d.descricao !== d.item && <Text style={ckS.desc} testID={`${tid}-descricao`}>{d.descricao}</Text>}
        {!!d.nota && <Text style={ckS.nota} testID={`${tid}-nota`}>{d.nota}</Text>}
      </View>
    </View>
  );
}
const ckS = StyleSheet.create({
  desc: { fontFamily: F.body, fontSize: 12, lineHeight: 16, color: C.muted },
  nota: { fontFamily: F.body, fontSize: 11.5, lineHeight: 15, color: "#B45309" },
});

export default function PessoaForm() {
  const { id, tipo = "cliente", lead } = useLocalSearchParams<{ id: string; tipo?: string; lead?: string }>();
  const isNew = id === "novo";
  const router = useRouter();
  const { can } = useAuth();
  const [p, setP] = useState<any>(isNew ? { tipos: [tipo], nacionalidade: "Brasileira", funil: "Novo" } : null);
  // Converter lead em cliente: dados do lead já preenchidos, sem redigitar.
  useEffect(() => {
    if (isNew && lead) api.get(`/leads/${lead}`).then((l: any) => setP((x: any) => ({ ...x, nome: l.nome, email: l.email, whatsapp: maskPhone(l.telefone || ""),
      origem: ORIGENS_P.includes(l.origem) ? l.origem : x.origem, funil: "Em atendimento", lead_id: l.id }))).catch(() => {});
  }, [lead]); // eslint-disable-line
  const [c, setC] = useState<any>({});
  const [e, setE] = useState<any>({});
  const [b, setB] = useState<any>({});
  const [pend, setPend] = useState<any[]>([]);
  const [docs, setDocs] = useState<any[]>([]);
  const [hist, setHist] = useState<any[]>([]);
  const [docTipo, setDocTipo] = useState("RG/CNH");
  const [ckl, setCkl] = useState<any[]>([]);
  const [busy, setBusy] = useState(false);
  const load = async () => {
    // checklist_documentos vem calculado pelo backend: fica só em estado local e nunca volta no salvar.
    const { conjuge, endereco, bancario, documentos, historico, checklist_documentos, ...rest } = await api.get(`/people/${id}`);
    setP(rest); setC(conjuge || {}); setE(endereco || {}); setB(bancario || {}); setDocs(documentos || []); setHist(historico || []);
    if (checklist_documentos) setCkl(checklist_documentos);
  };
  useEffect(() => { if (!isNew) load().catch((x) => toast.error(errMsg(x))); }, [id]); // eslint-disable-line
  // Recalcula o checklist ao mudar o estado civil no formulário (antes de salvar), como no web.
  const ec = p?.estado_civil;
  useEffect(() => {
    if (!p) return;
    api.get("/documentos/checklist", { estado_civil: ec || "", pessoa_id: isNew ? "" : id }).then((d: any) => setCkl(d.itens || [])).catch(() => {});
  }, [ec, id, !!p]); // eslint-disable-line
  if (!p) return <Screen back title="Cadastro"><Loading /></Screen>;
  const sp = (k: string, v: any) => setP((x: any) => ({ ...x, [k]: v }));
  const casado = ["Casado(a)", "União estável"].includes(p.estado_civil);
  const setEnd = async (k: string, v: any) => {
    setE((x: any) => ({ ...x, [k]: v }));
    if (k === "cep" && digits(v).length === 8) {
      const r = await viaCep(v).catch(() => null);
      if (r) setE((x: any) => ({ ...x, logradouro: r.logradouro, bairro: r.bairro, cidade: r.localidade, uf: r.uf }));
      else toast.error("CEP não encontrado");
    }
  };
  const toggleTipo = (t: string) => sp("tipos", p.tipos.includes(t) ? p.tipos.filter((x: string) => x !== t) : [...p.tipos, t]);
  const applyAI = (m: any, res: any) => {
    if (m.p) setP((x: any) => ({ ...x, ...clean(m.p) }));
    if (m.c) setC((x: any) => ({ ...x, ...clean(m.c) }));
    if (m.e) setE((x: any) => ({ ...x, ...clean(m.e) }));
    setPend((x) => [...x, { file_id: res.file_id, tipo: res.tipo, filename: res.filename, content_type: res.content_type }]);
    toast.success("Dados aplicados. Revise e salve o cadastro.");
  };
  const save = async () => {
    const body = { ...p, doc_numero: digits(p.doc_numero), whatsapp: digits(p.whatsapp), conjuge: { ...c, cpf: digits(c.cpf) }, endereco: { ...e, cep: digits(e.cep) }, bancario: b };
    setBusy(true);
    try {
      let pid = id;
      if (isNew) pid = (await api.post("/people", body)).id;
      else await api.put(`/people/${id}`, body);
      for (const d of pend) await api.post(`/people/${pid}/documentos/anexar`, d);
      setPend([]);
      toast.success("Cadastro salvo");
      if (isNew) router.replace(`/pessoa/${pid}?tipo=${tipo}`);
      else load();
    } catch (err) { toast.error(errMsg(err)); } finally { setBusy(false); }
  };
  const anexar = async () => {
    try { const f = await pickFile(); if (!f) return; await upload(`/people/${id}/documentos`, f, { tipo: docTipo }); toast.success("Documento anexado"); load(); } catch (err) { toast.error(errMsg(err)); }
  };
  const delDoc = async (fid: string) => { if (await confirm("Remover documento", "Deseja remover este documento?")) { await api.del(`/people/${id}/documentos/${fid}`).catch((x) => toast.error(errMsg(x))); load(); } };
  const allDocs = [...docs, ...pend.map((d) => ({ ...d, id: d.file_id, pendente: true }))];
  const edit = can("pessoas.editar");
  return (
    <Screen back title={isNew ? "Novo cadastro" : p.nome} sub="Proponente, cônjuge/2º proponente, endereço e documentos." testID="pessoa-form-page"
      footer={edit ? <Btn label="Salvar cadastro" onPress={save} loading={busy} testID="pessoa-save-btn" /> : undefined}>
      {can("pessoas.ia") && <AIReader onApply={applyAI} />}
      <Card>
        <H>Proponente</H>
        <View style={s.row}>
          <View style={s.flex}><Toggle label="Cliente" value={p.tipos?.includes("cliente")} onChange={() => toggleTipo("cliente")} testID="pessoa-tipo-cliente" /></View>
          <View style={s.flex}><Toggle label="Proprietário" value={p.tipos?.includes("proprietario")} onChange={() => toggleTipo("proprietario")} testID="pessoa-tipo-proprietario" /></View>
        </View>
        <Fields defs={PROP} obj={p} set={sp} prefix="pessoa" />
      </Card>
      <Card style={casado ? { borderColor: C.accent } : undefined}>
        <H>Cônjuge / 2º proponente</H>
        <P muted>{casado ? "Obrigatório para Casado(a) ou União estável (nome, CPF e regime)." : "Opcional para este estado civil."}</P>
        <Fields defs={CONJ} obj={c} set={(k, v) => setC((x: any) => ({ ...x, [k]: v }))} prefix="conjuge" />
      </Card>
      <Card><H>Endereço</H><P muted>Digite o CEP para preencher o endereço automaticamente.</P><Fields defs={END} obj={e} set={setEnd} prefix="endereco" /></Card>
      {p.tipos?.includes("proprietario") && <Card><H>Dados bancários / Pix para repasse</H><Fields defs={BANC} obj={b} set={(k, v) => setB((x: any) => ({ ...x, [k]: v }))} prefix="banco" /></Card>}
      <Card testID="doc-checklist">
        <H>Checklist de documentos</H>
        {ckl.map((d) => <CheckItem key={d.item} d={d} ok={!!d.ok || allDocs.some((x) => (d.aceita || []).includes(x.tipo))} />)}
        {allDocs.map((d) => (
          <View key={d.id} style={st.doc}>
            <Pressable style={st.docMain} onPress={() => openFile(`/files/${d.id}`)} testID={`pessoa-doc-${d.id}`}><FileText size={16} color={C.brandPrimary} /><Text style={st.docTxt} numberOfLines={1}>{d.tipo}{d.pendente ? " (salvar)" : ""}</Text></Pressable>
            {!d.pendente && edit && <Pressable style={st.del} onPress={() => delDoc(d.id)} testID={`pessoa-doc-del-${d.id}`}><Trash2 size={16} color={C.muted} /></Pressable>}
          </View>
        ))}
        {!isNew && edit && (
          <View style={{ gap: 8 }}>
            <Select label="Anexar sem IA" value={docTipo} onChange={setDocTipo} options={DOCS} allowEmpty={false} testID="doc-tipo-select" />
            <Btn variant="outline" label="Foto ou arquivo" icon={<Upload size={16} color={C.onSurface} />} onPress={anexar} testID="doc-upload-btn" />
          </View>
        )}
        {isNew && <Banner>Salve o cadastro para anexar documentos sem IA.</Banner>}
        {!isNew && p.tipos?.includes("cliente") && <SolicitarOrcamentoBtn clienteId={id} />}
      </Card>
      {!isNew && (
        <Card>
          <H>Histórico</H>
          {[...hist].reverse().map((h, i) => <View key={i} style={st.hist}><Text style={s.p}>{h.descricao}</Text><Text style={[s.p, s.muted, { fontSize: 12 }]}>{fmtDateTime(h.data)} · {h.usuario}</Text></View>)}
        </Card>
      )}
    </Screen>
  );
}

const st = StyleSheet.create({
  doc: { flexDirection: "row", alignItems: "center", borderWidth: 1, borderColor: C.border, borderRadius: 12 },
  docMain: { flex: 1, flexDirection: "row", alignItems: "center", gap: 8, minHeight: 46, paddingHorizontal: 12 },
  docTxt: { flex: 1, fontFamily: F.bodyMed, fontSize: 14, color: C.onSurface },
  del: { width: 46, height: 46, alignItems: "center", justifyContent: "center" },
  hist: { borderLeftWidth: 2, borderLeftColor: C.accent, paddingLeft: 10 },
});
