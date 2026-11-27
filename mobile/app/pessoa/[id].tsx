import { PixCampos, pixBloqueia } from "@/src/components/PixCampos";
import { useEffect, useState } from "react";
import { PhoneInput } from "@/src/components/PhoneInput";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import { CheckCircle2, Circle, FileText, Trash2, Upload } from "lucide-react-native";
import { api, errMsg, openFile, upload } from "@/src/api";
import { useAuth } from "@/src/auth";
import { digits, fmtDateTime, maskCEP, maskCPF, maskDoc, maskPhone, viaCep } from "@/src/format";
import { pickFile } from "@/src/pick";
import { C, F } from "@/src/theme";
import { Banner, Btn, Card, Chip, DateInput, H, Input, Loading, P, Screen, Select, Sheet, Toggle, confirm, s, todayISO } from "@/src/ui";
import { AIReader, DOCS } from "@/src/components/AIReader";
import { toast } from "@/src/toast";
import { emitClienteCriado } from "@/src/hooks";
import { AutoLinkBtn } from "@/src/components/AutoLinkBtn";
import { BuscarLead, LeadHistorico } from "@/src/components/LeadCliente";
import { DocsLote } from "@/src/components/DocsLote";

const EC = ["Solteiro(a)", "Casado(a)", "União estável", "Divorciado(a)", "Separado(a)", "Viúvo(a)"];
const REGIMES = ["Comunhão parcial de bens", "Comunhão universal de bens", "Separação total de bens", "Participação final nos aquestos"];
const UFS = "AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split(" ");
const SEXO = ["Feminino", "Masculino", "Prefiro não informar"];
const SEM_MAIUSC = /email|pix|site|link|senha/i;
const up = (k: string, v: any, type?: string) => (type === "email" || SEM_MAIUSC.test(k) ? v : String(v ?? "").toUpperCase());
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
const BANC: Def[] = [["banco", "Banco"], ["agencia", "Agência"], ["conta", "Conta"], ["tipo_conta", "Tipo de conta", undefined, undefined, ["Corrente", "Poupança"]]];
const KB: any = { num: "numeric", phone: "phone-pad", email: "email-address" };

function Fields({ defs, obj, set, prefix }: { defs: Def[]; obj: any; set: (k: string, v: any) => void; prefix: string }) {
  return <>{defs.map(([k, l, mask, type, opts]) => {
    const tid = `${prefix}-${k}`;
    if (opts) return <Select key={k} label={l} value={obj[k]} onChange={(v) => set(k, v)} options={opts} testID={tid} />;
    if (type === "date") return <DateInput key={k} label={l} value={obj[k]} onChange={(v) => set(k, v)} max={todayISO()} testID={tid} />;
    if (type === "phone") return <PhoneInput key={k} label={l} value={obj[k] || ""} onChange={(v) => set(k, v)} testID={tid} />;
    return <Input key={k} label={l} value={mask ? mask(obj[k] || "") : obj[k]} onChange={(v) => set(k, mask ? mask(v) : type ? v : up(k, v, type))} keyboardType={KB[type || ""]} autoCapitalize={type === "email" ? "none" : "characters"} testID={tid} />;
  })}</>;
}

const clean = (o: any) => Object.fromEntries(Object.entries(o || {}).filter(([, v]) => v !== undefined && v !== null && v !== ""));

const slug = (x: string) => x.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-zA-Z0-9]+/g, "-").toLowerCase();
// Status do item: Anexado (algum documento aceito), Dispensado (ex.: CPF com CNH/RG) ou Pendente; obrigatório pendente em vermelho.
const COR_ST: any = { Anexado: ["#065F46", "#D1FAE5"], Dispensado: ["#475569", "#F1F5F9"], Obrigatorio: ["#991B1B", "#FEE2E2"], Pendente: ["#92400E", "#FEF3C7"] };
function CheckItem({ d, anexado }: { d: any; anexado: boolean }) {
  const ec = d.id === "estado_civil" || d.item === "Comprovante de estado civil";
  const tid = ec ? "checklist-estado-civil" : `checklist-${d.id || slug(d.item)}`;
  const stt = anexado ? "Anexado" : d.status || (d.ok ? "Anexado" : "Pendente");
  const [fg, bg] = COR_ST[stt === "Pendente" && d.obrigatorio ? "Obrigatorio" : stt] || COR_ST.Pendente;
  return (
    <View style={[s.row, { alignItems: "flex-start" }]} testID={tid}>
      <View style={{ paddingTop: 1 }} testID={`${tid}-${stt !== "Pendente" ? "ok" : "pendente"}`}>{stt !== "Pendente" ? <CheckCircle2 size={18} color={C.success} /> : <Circle size={18} color={C.borderStrong} />}</View>
      <View style={{ flex: 1, gap: 2 }}>
        <Text style={[s.p, ec && s.bold]}>{d.item}</Text>
        {!!d.descricao && d.descricao !== d.item && <Text style={ckS.desc} testID={`${tid}-descricao`}>{d.descricao}</Text>}
        {d.produtos?.length > 0 && <Text style={ckS.desc}>{d.obrigatorio ? "Obrigatório" : "Necessário"} · {d.produtos.join(", ")}</Text>}
        {!!d.nota && <Text style={ckS.nota} testID={`${tid}-nota`}>{d.nota}</Text>}
      </View>
      <Text style={[ckS.st, { color: fg, backgroundColor: bg }]} testID={`checklist-status-${d.id || slug(d.item)}`}>{stt}</Text>
    </View>
  );
}
function Vinculos({ titulo, itens, fmt, link, tid }: { titulo: string; itens: any[]; fmt: (o: any) => string; link?: (o: any) => string; tid: string }) {
  const router = useRouter();
  return (
    <View style={{ gap: 4 }} testID={tid}>
      <Text style={s.label}>{titulo}</Text>
      {!itens?.length ? <Text style={[s.p, s.muted]}>Nenhum.</Text> : itens.map((o) => (
        <Pressable key={o.id} onPress={() => link && router.push(link(o) as any)} style={{ minHeight: 32, justifyContent: "center" }}><Text style={[s.p, link && { color: C.brandPrimary }]}>{fmt(o)}</Text></Pressable>
      ))}
    </View>
  );
}
const ckS = StyleSheet.create({
  desc: { fontFamily: F.body, fontSize: 12, lineHeight: 16, color: C.muted },
  nota: { fontFamily: F.body, fontSize: 11.5, lineHeight: 15, color: "#B45309" },
  st: { fontFamily: F.bodyBold, fontSize: 11, borderRadius: 999, paddingHorizontal: 8, paddingVertical: 2, overflow: "hidden" },
});

export default function PessoaForm() {
  const { id, tipo = "cliente", lead, retorno } = useLocalSearchParams<{ id: string; tipo?: string; lead?: string; retorno?: string }>();
  const isNew = id === "novo";
  const router = useRouter();
  const { can } = useAuth();
  const [p, setP] = useState<any>(isNew ? { tipos: [tipo], nacionalidade: "BRASILEIRA", funil: "Novo", produtos_interesse: [] } : null);
  const [aba, setAba] = useState(tipo === "proprietario" ? "proprietario" : "cliente");
  const [lots, setLots] = useState<any[]>([]);
  const [vinc, setVinc] = useState<any>(null);
  const [tiposDoc, setTiposDoc] = useState<string[]>(DOCS);
  const [cpfEx, setCpfEx] = useState<any>(null);
  useEffect(() => { api.get("/produtos").then((r: any[]) => setLots(r.filter((x) => x.id !== "imoveis"))).catch(() => {}); }, []);
  useEffect(() => { if (!isNew) api.get(`/people/${id}/vinculos`).then(setVinc).catch(() => {}); }, [id]); // eslint-disable-line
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
  const [dup, setDup] = useState<any[] | null>(null);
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
  // Checklist pelos produtos de interesse + estado civil (recalcula antes de salvar), como no web.
  const ec = p?.estado_civil;
  const prods = (p?.produtos_interesse || []).join(",");
  useEffect(() => {
    if (!p) return;
    api.get("/documentos/checklist", { estado_civil: ec || "", pessoa_id: isNew ? "" : id, produtos: prods }).then((d: any) => { setCkl(d.itens || []); if (d.tipos_documento?.length) setTiposDoc(d.tipos_documento); }).catch(() => {});
  }, [ec, id, !!p, prods, docs.length]); // eslint-disable-line
  // CPF/CNPJ já cadastrado: abre o cadastro existente e oferece ativar o outro papel (nunca duplica).
  const docDig = digits(p?.doc_numero || "");
  useEffect(() => {
    if (!isNew || (docDig.length !== 11 && docDig.length !== 14)) return;
    const t = setTimeout(() => api.get(`/people-por-doc/${docDig}`).then((d: any) => d?.existe && setCpfEx(d)).catch(() => {}), 400);
    return () => clearTimeout(t);
  }, [docDig]); // eslint-disable-line
  const papelTxt = aba === "cliente" ? "Cliente" : "Proprietário";
  const abrirExistente = async (ativar: boolean) => {
    const ex = cpfEx; setCpfEx(null);
    if (ex.visivel === false) { toast.error(`${ex.nome} pertence à carteira de outro corretor. Peça ao gerente/ADMINISTRADOR para ativar o papel.`); return; }
    try {
      if (ativar && !ex.tipos.includes(aba)) await api.post(`/people/${ex.id}/papel`, { papel: aba, ativo: true });
      router.replace(`/pessoa/${ex.id}?tipo=${aba}` as any);
      toast.success(ativar ? `Cadastro existente aberto e ativado como ${papelTxt}` : "Cadastro existente aberto");
    } catch (err) { toast.error(errMsg(err)); }
  };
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
  const vincular = async (cid: string) => {
    try { if (lead) await api.post(`/leads/${lead}/vincular-cliente`, { cliente_id: cid }); toast.success(lead ? "Lead vinculado ao cadastro existente" : "Abrindo cadastro existente"); setDup(null); router.replace(`/pessoa/${cid}?tipo=${aba}`); } catch (x) { toast.error(errMsg(x)); }
  };
  const save = async (forcar?: boolean) => {
    if (isNew && !p.aceite_lgpd) return toast.error("Marque o aceite LGPD do titular");
    if (b.pix && pixBloqueia({ tipo: b.pix_tipo, chave: b.pix, titular: b.pix_titular, titular_doc: b.pix_titular_doc }, p.doc_numero, p.nome, String(digits(p.doc_numero || "")).length === 14 || !!p.pix_liberado)) return toast.error("O titular do Pix deve ser o próprio cadastrado");
    if (isNew && forcar !== true) {
      const ds = await api.get("/people-duplicados", { cpf: digits(p.doc_numero), telefone: digits(p.whatsapp), email: p.email || "" }).catch(() => []);
      if (ds?.length) { setDup(ds); return; }
    }
    const body = { ...p, doc_numero: digits(p.doc_numero), whatsapp: digits(p.whatsapp), conjuge: { ...c, cpf: digits(c.cpf) }, endereco: { ...e, cep: digits(e.cep) }, bancario: b };
    setBusy(true);
    try {
      let pid = id;
      if (isNew) pid = (await api.post("/people", body)).id;
      else await api.put(`/people/${id}`, body);
      for (const d of pend) await api.post(`/people/${pid}/documentos/anexar`, d);
      setPend([]);
      toast.success("Cadastro salvo");
      // Aberto pelo "Novo cliente" da lista de seleção: volta e já seleciona o cliente criado.
      if (isNew && retorno) { emitClienteCriado(pid); router.back(); }
      else if (isNew) router.replace(`/pessoa/${pid}?tipo=${aba}`);
      else load();
    } catch (err: any) {
      if (err?.detail?.code === "cpf_existente") { setCpfEx({ existe: true, id: err.detail.id, nome: err.detail.nome, tipos: err.detail.tipos || [] }); return; }
      toast.error(errMsg(err));
    } finally { setBusy(false); }
  };
  const anexar = async () => {
    try { const f = await pickFile(); if (!f) return; await upload(`/people/${id}/documentos`, f, { tipo: docTipo }); toast.success("Documento anexado"); load(); } catch (err) { toast.error(errMsg(err)); }
  };
  const delDoc = async (fid: string) => { if (await confirm("Remover documento", "Deseja remover este documento?")) { await api.del(`/people/${id}/documentos/${fid}`).catch((x) => toast.error(errMsg(x))); load(); } };
  const allDocs = [...docs, ...pend.map((d) => ({ ...d, id: d.file_id, pendente: true }))];
  const edit = can("pessoas.editar");
  return (
    <Screen back title={isNew ? "Novo cadastro" : p.nome} sub={p.documentacao_pendente?.length ? `⚠ Documentação pendente: ${p.documentacao_pendente.join(", ")}` : "Proponente, cônjuge/2º proponente, endereço e documentos."} testID="pessoa-form-page"
      footer={edit ? <Btn label="Salvar cadastro" onPress={() => save()} loading={busy} testID="pessoa-save-btn" /> : undefined}>
      {isNew && edit && <Toggle label="Aceite LGPD (obrigatório): o titular autoriza o uso dos dados para cadastro, negociação e contrato com a imobiliária, conforme a LGPD." value={!!p.aceite_lgpd} onChange={(v) => setP({ ...p, aceite_lgpd: v })} testID="pessoa-lgpd-aceite" />}
      {can("pessoas.ia") && <AIReader onApply={applyAI} />}
      {isNew && edit && !lead && <BuscarLead onPick={(lid) => router.setParams({ lead: lid })} />}
      {isNew && !!lead && <Banner tone="success" testID="pessoa-lead-origem">{`Dados trazidos do lead. Ao salvar, o cliente fica vinculado ao lead e ele passa para "Convertido em cliente".`}</Banner>}
      {edit && (isNew ? <AutoLinkBtn leadId={lead || undefined} nome={p.nome} telefone={p.whatsapp} testID="pessoa-autocadastro-btn" /> : <AutoLinkBtn pessoaId={id} testID="pessoa-autocadastro-btn" />)}
      {!isNew && <LeadHistorico pid={id} />}
      <View style={s.row} testID="pessoa-abas">
        {(["cliente", "proprietario"] as const).map((k) => (
          <Pressable key={k} onPress={() => setAba(k)} style={[st.aba, aba === k && st.abaOn]} accessibilityRole="tab" accessibilityState={{ selected: aba === k }} testID={`pessoa-aba-${k}`}>
            <Text style={[st.abaTxt, aba === k && { color: "#fff" }]}>{k === "cliente" ? "Cliente" : "Proprietário"}</Text>
          </Pressable>
        ))}
      </View>
      <Card testID={`pessoa-painel-${aba}`}>
        <Toggle label={`Ativo como ${papelTxt}`} value={!!p.tipos?.includes(aba)} onChange={() => toggleTipo(aba)} testID="pessoa-ativo-papel" />
        {aba === "cliente" ? (
          <>
            <Text style={s.label}>Produtos de interesse</Text>
            <View style={[s.row, { flexWrap: "wrap" }]} testID="pessoa-produtos-interesse">
              {lots.map((l) => {
                const on = (p.produtos_interesse || []).includes(l.id);
                return <Chip key={l.id} label={l.nome} active={on} onPress={() => sp("produtos_interesse", on ? p.produtos_interesse.filter((x: string) => x !== l.id) : [...(p.produtos_interesse || []), l.id])} testID={`produto-interesse-${l.id}`} />;
              })}
            </View>
            {vinc && <Vinculos titulo="Orçamentos" itens={vinc.orcamentos} fmt={(o) => `#${o.numero} · ${o.loteamento_nome} ${o.simulacao ? "simulação por valor" : `${o.quadra}/${o.lote}`} · ${o.status}`} link={(o) => `/orcamento/${o.id}`} tid="pessoa-orcamentos" />}
            {vinc && <Vinculos titulo="Propostas" itens={vinc.propostas} fmt={(o) => `#${o.numero || ""} · ${o.loteamento?.nome || ""} ${o.lote?.quadra || ""}/${o.lote?.lote || ""} · ${o.status}`} link={(o) => `/proposta/${o.id}`} tid="pessoa-propostas" />}
            {vinc && <Vinculos titulo="Histórico de compra" itens={vinc.compras} fmt={(o) => `${o.loteamento?.nome || ""} ${o.lote?.quadra || ""}/${o.lote?.lote || ""} · ${o.status}`} link={(o) => `/proposta/${o.id}`} tid="pessoa-compras" />}
          </>
        ) : (
          <>
            <H>Dados bancários / Pix para repasse</H>
            <Fields defs={BANC} obj={b} set={(k, v) => setB((x: any) => ({ ...x, [k]: v }))} prefix="banco" />
            <H>Dados do Pix</H>
            <PixCampos v={{ tipo: b.pix_tipo, chave: b.pix, titular: b.pix_titular, titular_doc: b.pix_titular_doc }} prefix="pessoa-pix"
              set={(x: any) => setB((o: any) => ({ ...o, ...("tipo" in x ? { pix_tipo: x.tipo } : {}), ...("chave" in x ? { pix: x.chave } : {}), ...("titular" in x ? { pix_titular: x.titular } : {}), ...("titular_doc" in x ? { pix_titular_doc: x.titular_doc } : {}) }))}
              doc={p.doc_numero} nome={p.nome} isento={String(digits(p.doc_numero || "")).length === 14 || !!p.pix_liberado} />
            {vinc && <Vinculos titulo="Imóveis vinculados" itens={vinc.imoveis} fmt={(o) => `${o.codigo || ""} ${o.titulo || ""} · ${o.status} · ${(o.documentos || []).length} documento(s)`} link={(o) => `/imovel/${o.id}`} tid="pessoa-imoveis" />}
          </>
        )}
      </Card>
      <Card>
        <H>Proponente</H>
        <Fields defs={PROP} obj={p} set={sp} prefix="pessoa" />
      </Card>
      <Card style={casado ? { borderColor: C.accent } : undefined}>
        <H>Cônjuge / 2º proponente</H>
        <P muted>{casado ? "Obrigatório para Casado(a) ou União estável (nome, CPF e regime)." : "Opcional para este estado civil."}</P>
        <Fields defs={CONJ} obj={c} set={(k, v) => setC((x: any) => ({ ...x, [k]: v }))} prefix="conjuge" />
      </Card>
      <Card><H>Endereço</H><P muted>Digite o CEP para preencher o endereço automaticamente.</P><Fields defs={END} obj={e} set={setEnd} prefix="endereco" /></Card>
      <Card testID="doc-checklist">
        <H>Checklist de documentos</H>
        {ckl.length === 0 && <P muted testID="checklist-vazio">Selecione o produto de interesse para montar o checklist.</P>}
        {ckl.map((d) => <CheckItem key={d.id || d.item} d={d} anexado={allDocs.some((x) => (d.aceita || []).includes(x.tipo))} />)}
        {allDocs.map((d) => (
          <View key={d.id} style={st.doc}>
            <Pressable style={st.docMain} onPress={() => openFile(`/files/${d.id}`)} testID={`pessoa-doc-${d.id}`}><FileText size={16} color={C.brandPrimary} /><Text style={st.docTxt} numberOfLines={1}>{d.tipo}{d.pendente ? " (salvar)" : ""}</Text></Pressable>
            {!d.pendente && edit && <Pressable style={st.del} onPress={() => delDoc(d.id)} testID={`pessoa-doc-del-${d.id}`}><Trash2 size={16} color={C.muted} /></Pressable>}
          </View>
        ))}
        {!isNew && edit && (
          <View style={{ gap: 8 }}>
            <Select label="Anexar sem IA" value={docTipo} onChange={setDocTipo} options={tiposDoc} allowEmpty={false} testID="doc-tipo-select" />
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
      {!isNew && edit && <DocsLote pid={id} docs={docs} reload={load} />}
      <Sheet visible={!!dup && !cpfEx} onClose={() => setDup(null)} title="Cadastro já existente" testID="pessoa-duplicado-sheet">
        <P muted>Encontramos cadastro com o mesmo CPF, telefone ou e-mail. Abra o existente{lead ? " e vincule o lead a ele" : ""} em vez de criar outro.</P>
        {(dup || []).map((x) => (
          <View key={x.id} style={{ gap: 6 }} testID={`pessoa-duplicado-${x.id}`}>
            <Text style={[s.p, s.bold]}>{x.rotulo}</Text>
            {x.visivel ? <Btn small label={lead ? "Abrir e vincular o lead" : "Abrir cadastro existente"} onPress={() => vincular(x.id)} testID={`pessoa-duplicado-abrir-${x.id}`} />
              : <P muted>Cadastro de outra equipe — fale com o gerente.</P>}
          </View>
        ))}
        <Btn variant="ghost" label="Cancelar" onPress={() => setDup(null)} testID="pessoa-duplicado-cancelar" />
      </Sheet>
      {!!cpfEx && (
        <Sheet visible onClose={() => setCpfEx(null)} title="CPF/CNPJ já cadastrado" testID="cpf-existente-dialog">
          <P>{cpfEx.nome} já está cadastrado como {(cpfEx.tipos || []).map((t: string) => (t === "cliente" ? "Cliente" : "Proprietário")).join(" e ") || "—"}. Um CPF/CNPJ nunca se repete.</P>
          <Btn variant="outline" label="Abrir cadastro existente" onPress={() => abrirExistente(false)} testID="cpf-existente-abrir" />
          {!(cpfEx.tipos || []).includes(aba) && <Btn label={`Abrir e ativar como ${papelTxt}`} onPress={() => abrirExistente(true)} testID="cpf-existente-ativar" />}
        </Sheet>
      )}
    </Screen>
  );
}

const st = StyleSheet.create({
  aba: { flex: 1, minHeight: 44, borderRadius: 999, borderWidth: 1, borderColor: C.border, alignItems: "center", justifyContent: "center" },
  abaOn: { backgroundColor: C.brandPrimary, borderColor: C.brandPrimary },
  abaTxt: { fontFamily: F.bodyBold, fontSize: 14, color: C.onSurface },
  doc: { flexDirection: "row", alignItems: "center", borderWidth: 1, borderColor: C.border, borderRadius: 12 },
  docMain: { flex: 1, flexDirection: "row", alignItems: "center", gap: 8, minHeight: 46, paddingHorizontal: 12 },
  docTxt: { flex: 1, fontFamily: F.bodyMed, fontSize: 14, color: C.onSurface },
  del: { width: 46, height: 46, alignItems: "center", justifyContent: "center" },
  hist: { borderLeftWidth: 2, borderLeftColor: C.accent, paddingLeft: 10 },
});
