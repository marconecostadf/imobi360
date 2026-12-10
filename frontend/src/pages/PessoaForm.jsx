import { PixCampos, pixBloqueia } from "@/components/PixCampos";
import { useEffect, useState } from "react";
import { PhoneField } from "@/components/PhoneField";
import { useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { ScanLine, Upload, FileText, Trash2, CheckCircle2, Circle } from "lucide-react";
import { api, errMsg, maskDoc, maskCPF, maskPhone, maskCEP, viaCep, digits, fileUrl, fmtDateTime } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { PageHead, Card, TextField, NativeSelect, Field } from "@/components/Kit";
import { SolicitarOrcamentoBtn } from "@/components/SolicitarOrcamento";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { LgpdAceite, LgpdTitular } from "@/components/Lgpd";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { DateField } from "@/components/Inputs";
import { MultiDocs, BuscarLead, HistoricoLead } from "@/components/DocsMulti";
import { LinkCadastroBtn } from "@/components/LinkCadastro";
const SEXOS = ["Feminino", "Masculino", "Prefiro não informar"];

const EC = ["Solteiro(a)", "Casado(a)", "União estável", "Separado(a) judicialmente", "Divorciado(a)", "Viúvo(a)"];
const REGIMES = ["Comunhão parcial de bens", "Comunhão universal de bens", "Separação total de bens (convencional)", "Separação obrigatória de bens (legal)", "Participação final nos aquestos"];
const DOCS = ["RG/CNH", "CPF", "Comprovante de residência", "Certidão de casamento", "Declaração de união estável", "Certidão de casamento com averbação", "Certidão de nascimento", "Comprovante de renda"];
const UFS = "AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split(" ");
const FUNIL = ["Novo", "Em atendimento", "Visita agendada", "Proposta", "Fechado", "Perdido"];
const ORIGENS = ["Indicação", "Instagram", "Facebook", "Google", "Placa/Plantão", "Site", "WhatsApp", "Outros"];

const PROP = [
  ["nome", "Nome completo", "sm:col-span-2"], ["doc_numero", "CPF/CNPJ", "", maskDoc], ["rg", "RG"], ["orgao_expedidor", "Órgão expedidor"],
  ["data_nascimento", "Data de nascimento", "", null, "date"], ["sexo", "Sexo", "", null, null, SEXOS],
  ["nacionalidade", "Nacionalidade"], ["naturalidade_cidade", "Naturalidade (cidade)"], ["naturalidade_uf", "UF natural.", "", null, null, UFS],
  ["estado_civil", "Estado civil", "", null, null, EC], ["regime_casamento", "Regime de casamento", "", null, null, REGIMES],
  ["profissao", "Profissão"], ["renda", "Renda (R$)", "", null, "number"], ["email", "E-mail", "", null, "email"],
  ["whatsapp", "WhatsApp", "", maskPhone], ["telefone_fixo", "Telefone fixo", "", maskPhone],
  ["recado1_nome", "Recado 1 — nome"], ["recado1_numero", "Recado 1 — número", "", maskPhone], ["recado2_nome", "Recado 2 — nome"], ["recado2_numero", "Recado 2 — número", "", maskPhone],
  ["origem", "Captação/origem", "", null, null, ORIGENS], ["motivo_compra", "Motivo da compra", "", null, null, ["Uso próprio", "Investimento", "Outro"]], ["funil", "Etapa do funil", "", null, null, FUNIL],
  ["aceita_promocional_txt", "Aceita receber mensagens promocionais (LGPD)", "sm:col-span-2", null, null, ["Sim", "Não"]],
];
const CONJ = [
  ["nome", "Nome", "sm:col-span-2"], ["cpf", "CPF", "", maskCPF], ["rg", "RG"], ["orgao_expedidor", "Órgão expedidor"], ["data_nascimento", "Nascimento", "", null, "date"],
  ["sexo", "Sexo", "", null, null, SEXOS], ["nacionalidade", "Nacionalidade"], ["naturalidade_cidade", "Naturalidade (cidade)"], ["naturalidade_uf", "UF", "", null, null, UFS],
  ["estado_civil", "Estado civil", "", null, null, EC], ["regime_casamento", "Regime de casamento", "", null, null, REGIMES], ["profissao", "Profissão"], ["renda", "Renda (R$)", "", null, "number"],
  ["email", "E-mail", "", null, "email"], ["whatsapp", "WhatsApp", "", maskPhone],
];
const END = [["cep", "CEP", "", maskCEP], ["logradouro", "Logradouro", "sm:col-span-2"], ["numero", "Número"], ["complemento", "Complemento"], ["bairro", "Bairro"], ["cidade", "Cidade"], ["uf", "UF", "", null, null, UFS]];
const BANC = [["banco", "Banco"], ["agencia", "Agência"], ["conta", "Conta"], ["tipo_conta", "Tipo de conta", "", null, null, ["Corrente", "Poupança"]]];

const SEM_MAIUSC = /email|pix|site|link|senha/i;
const up = (k, v, type) => (type === "email" || SEM_MAIUSC.test(k) ? v : String(v ?? "").toUpperCase());
function Fields({ defs, obj, set, prefix }) {
  return defs.map(([k, l, cls, mask, type, opts]) => {
    const tid = `${prefix}-${k}`;
    return opts ? (
      <NativeSelect key={k} className={cls} label={l} value={obj[k]} onChange={(v) => set(k, v)} options={obj[k] && !opts.includes(obj[k]) ? [...opts, obj[k]] : opts} testid={tid} />
    ) : type === "date" ? (
      <DateField key={k} className={cls} label={l} value={obj[k]} onChange={(v) => set(k, v)} max={new Date().toISOString().slice(0, 10)} testid={tid} />
    ) : mask === maskPhone ? (
      <PhoneField key={k} className={cls} label={l} value={obj[k] || ""} onChange={(v) => set(k, v)} testid={tid} />
    ) : (
      <TextField key={k} className={cls} label={l} type={type || "text"} value={mask ? mask(obj[k] || "") : obj[k]} onChange={(v) => set(k, mask ? (["cep"].includes(k) ? maskCEP(v) : mask(v)) : (type ? v : up(k, v, type)))} testid={tid} />
    );
  });
}

const toISO = (s) => (/^\d{2}\/\d{2}\/\d{4}$/.test(s || "") ? `${s.slice(6)}-${s.slice(3, 5)}-${s.slice(0, 2)}` : s);

function mapExtracted(tipo, d) {
  if (tipo === "RG/CNH" || tipo === "CPF") {
    const sexo = d.sexo === "M" ? "Masculino" : d.sexo === "F" ? "Feminino" : undefined;
    return { p: { nome: d.nome, doc_numero: d.cpf, rg: d.rg, orgao_expedidor: d.orgao_expedidor, data_nascimento: toISO(d.data_nascimento), naturalidade_cidade: d.naturalidade_cidade, naturalidade_uf: d.naturalidade_uf, sexo } };
  }
  if (tipo === "Comprovante de residência") return { e: { cep: d.cep, logradouro: d.logradouro, numero: d.numero, complemento: d.complemento, bairro: d.bairro, cidade: d.cidade, uf: d.uf } };
  if (tipo === "Certidão de casamento") return { c: { nome: d.conjuge2_nome, cpf: d.conjuge2_cpf, data_nascimento: toISO(d.conjuge2_data_nascimento), regime_casamento: d.regime_casamento, naturalidade_cidade: d.conjuge2_naturalidade_cidade, naturalidade_uf: d.conjuge2_naturalidade_uf }, p: { regime_casamento: d.regime_casamento, estado_civil: "Casado(a)" } };
  if (tipo === "Comprovante de renda") return { p: { profissao: d.profissao, renda: d.renda_mensal } };
  return {};
}

function AIReader({ onApply }) {
  const [tipo, setTipo] = useState("RG/CNH");
  const [busy, setBusy] = useState(false);
  const [res, setRes] = useState(null);
  const [preview, setPreview] = useState(null);
  const run = async (f) => {
    setPreview(URL.createObjectURL(f));
    const fd = new FormData();
    fd.append("tipo", tipo);
    fd.append("file", f);
    setBusy(true);
    try { const { data } = await api.post("/ai/ler-documento", fd); setRes({ ...data, editable: { ...data.dados } }); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <Card className="border-emerald-200 bg-emerald-50/40">
      <h3 className="mb-1 flex items-center gap-2 font-display font-semibold"><ScanLine className="h-4 w-4 text-emerald-700" /> Leitura de documento por IA</h3>
      <p className="mb-3 text-xs text-muted-foreground">Envie foto ou PDF (no celular, pode tirar a foto na hora). Você confere tudo antes de aplicar.</p>
      <div className="flex flex-wrap items-end gap-2">
        <NativeSelect className="w-56" label="Tipo" value={tipo} onChange={setTipo} options={DOCS} testid="ai-doc-tipo-select" placeholder="Tipo" />
        <label className={`inline-flex h-9 cursor-pointer items-center gap-2 rounded-md bg-primary px-4 text-sm font-semibold text-white ${busy ? "opacity-60" : ""}`}>
          <Upload className="h-4 w-4" /> {busy ? "Lendo…" : "Enviar documento"}
          <input type="file" accept="image/*,application/pdf" capture="environment" className="hidden" disabled={busy} data-testid="ai-doc-upload-input" onChange={(e) => e.target.files[0] && run(e.target.files[0])} />
        </label>
      </div>
      <Dialog open={!!res} onOpenChange={() => setRes(null)}>
        <DialogContent className="max-w-4xl" data-testid="ai-review-dialog">
          <DialogHeader><DialogTitle>Conferência dos dados extraídos — {res?.tipo}</DialogTitle></DialogHeader>
          <div className="grid gap-4 md:grid-cols-2">
            <div className="max-h-[60vh] overflow-auto rounded-lg border bg-secondary">
              {res?.content_type?.startsWith("image/") ? <img src={preview} alt="documento" className="w-full" /> : <iframe title="doc" src={preview} className="h-[60vh] w-full" />}
            </div>
            <div className="max-h-[60vh] space-y-3 overflow-auto">
              {res && Object.entries(res.editable).map(([k, v]) => (
                <TextField key={k} label={k.replaceAll("_", " ")} value={v ?? ""} onChange={(nv) => setRes((r) => ({ ...r, editable: { ...r.editable, [k]: nv } }))} testid={`ai-field-${k}`} />
              ))}
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setRes(null)}>Descartar</Button>
            <Button data-testid="ai-apply-btn" onClick={() => { onApply(mapExtracted(res.tipo, res.editable), res); setRes(null); }}>Aplicar ao cadastro</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </Card>
  );
}

const clean = (o) => Object.fromEntries(Object.entries(o || {}).filter(([, v]) => v !== undefined && v !== null && v !== ""));

function Vinculos({ titulo, itens, fmt, link, testid }) {
  return (
    <div data-testid={testid}>
      <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted-foreground">{titulo} ({itens.length})</p>
      {itens.length === 0 ? <p className="text-xs text-muted-foreground">Nenhum.</p> : itens.map((o) => <a key={o.id} href={link(o)} className="block truncate text-sm text-primary hover:underline">{fmt(o)}</a>)}
    </div>
  );
}

export default function PessoaForm({ tipo: tipoProp }) {
  const { id } = useParams();
  const isNew = id === "novo";
  const nav = useNavigate();
  const { can } = useAuth();
  const tipo = tipoProp || new URLSearchParams(window.location.search).get("papel") || "cliente";
  const [aba, setAba] = useState(tipo);
  const [p, setP] = useState({ tipos: [tipo], nacionalidade: "BRASILEIRA", funil: "Novo", produtos_interesse: [] });
  const [lots, setLots] = useState([]);
  const [vinc, setVinc] = useState(null);
  const [cpfEx, setCpfEx] = useState(null);
  useEffect(() => { api.get("/produtos").then((r) => setLots(r.data.filter((x) => x.id !== "imoveis"))).catch(() => {}); }, []);
  useEffect(() => { setCpfEx(null); }, [id]);
  useEffect(() => { if (!isNew) api.get(`/people/${id}/vinculos`).then((r) => setVinc(r.data)).catch(() => {}); }, [id]); // eslint-disable-line
  const checarCpf = async () => {
    const d = digits(p.doc_numero);
    if (!isNew || (d.length !== 11 && d.length !== 14)) return;
    const { data } = await api.get(`/people-por-doc/${d}`).catch(() => ({ data: {} }));
    if (data.existe) setCpfEx(data);
  };
  const abrirExistente = async (ativar) => {
    const ex = cpfEx; setCpfEx(null);
    if (ex.visivel === false) { toast.error(`${ex.nome} pertence à carteira de outro corretor. Peça ao gerente/ADMINISTRADOR para ativar o papel.`); return; }
    try {
      if (ativar && !ex.tipos.includes(aba)) await api.post(`/people/${ex.id}/papel`, { papel: aba, ativo: true });
      if (p.lead_id) await api.post(`/leads/${p.lead_id}/vincular-cliente`, { cliente_id: ex.id });
      nav(`/pessoas/${ex.id}`, { replace: true });
      toast.success(ativar ? `Cadastro existente aberto e ativado como ${aba === "cliente" ? "Cliente" : "Proprietário"}` : "Cadastro existente aberto");
    } catch (err) { toast.error(errMsg(err)); }
  };
  const [c, setC] = useState({});
  const [e, setE] = useState({});
  const [b, setB] = useState({});
  const [pend, setPend] = useState([]);
  const [docs, setDocs] = useState([]);
  const [hist, setHist] = useState([]);
  const [docTipo, setDocTipo] = useState("RG/CNH");
  const load = async () => {
    const { data } = await api.get(`/people/${id}`);
    const { conjuge, endereco, bancario, documentos, historico, checklist_documentos, ...rest } = data;
    setP({ ...rest, aceita_promocional_txt: rest.aceita_promocional === true ? "Sim" : rest.aceita_promocional === false ? "Não" : "" }); setC(conjuge || {}); setE(endereco || {}); setB(bancario || {}); setDocs(documentos || []); setHist(historico || []);
  };
  useEffect(() => { if (!isNew) load(); }, [id]); // eslint-disable-line
  const leadId = new URLSearchParams(window.location.search).get("lead");
  useEffect(() => {
    if (isNew && leadId) api.get(`/leads/${leadId}`).then(({ data: l }) => setP((x) => ({ ...x, nome: l.nome, email: l.email, whatsapp: l.telefone, origem: ORIGENS.includes(l.origem) ? l.origem : x.origem, funil: "Em atendimento", lead_id: l.id,
      produtos_interesse: l.produto?.id && l.produto.id !== "imoveis" ? [l.produto.id] : x.produtos_interesse, tipo_imovel_interesse: l.tipo_imovel || "", origem_lead: l.origem || "", owner_id: l.corretor_id || undefined,
      observacoes: (l.observacoes || []).map((o) => o.texto).join("\n") }))).catch(() => {});
  }, [leadId]); // eslint-disable-line
  const lerDoc = (r) => {
    const m = mapExtracted(r.tipo, r.dados || {});
    if (r.conjuge && m.p && r.tipo !== "Certidão de casamento") { setC((x) => ({ ...x, ...clean({ nome: m.p.nome, cpf: m.p.doc_numero, rg: m.p.rg, data_nascimento: m.p.data_nascimento }) })); }
    else { if (m.p) setP((x) => ({ ...x, ...clean(m.p) })); if (m.c) setC((x) => ({ ...x, ...clean(m.c) })); if (m.e) setE((x) => ({ ...x, ...clean(m.e) })); }
    toast.success("Dados lidos pela IA aplicados. Confira e salve o cadastro.");
  };
  const [ckl, setCkl] = useState([]);
  const [tiposDoc, setTiposDoc] = useState(DOCS);
  useEffect(() => {
    api.get("/documentos/checklist", { params: { estado_civil: p.estado_civil || "", pessoa_id: isNew ? "" : id, produtos: (p.produtos_interesse || []).join(",") } })
      .then(({ data }) => { setCkl(data.itens); if (data.tipos_documento) setTiposDoc(data.tipos_documento); }).catch(() => {});
  }, [p.estado_civil, id, (p.produtos_interesse || []).join(","), docs.length]); // eslint-disable-line
  const sp = (k, v) => setP((x) => ({ ...x, [k]: v }));
  const casado = ["Casado(a)", "União estável"].includes(p.estado_civil);
  const setEnd = async (k, v) => {
    setE((x) => ({ ...x, [k]: v }));
    if (k === "cep" && digits(v).length === 8) {
      const r = await viaCep(v).catch(() => null);
      if (r) setE((x) => ({ ...x, logradouro: r.logradouro, bairro: r.bairro, cidade: r.localidade, uf: r.uf }));
      else toast.error("CEP não encontrado");
    }
  };
  const toggleTipo = (t) => {
    const novos = p.tipos.includes(t) ? p.tipos.filter((x) => x !== t) : [...p.tipos, t];
    if (!novos.length) { toast.error("Mantenha pelo menos um papel ativo (Cliente ou Proprietário)"); return; }
    sp("tipos", novos);
  };
  const applyAI = (m, res) => {
    if (m.p) setP((x) => ({ ...x, ...clean(m.p) }));
    if (m.c) setC((x) => ({ ...x, ...clean(m.c) }));
    if (m.e) setE((x) => ({ ...x, ...clean(m.e) }));
    setPend((x) => [...x, { file_id: res.file_id, tipo: res.tipo, filename: res.filename, content_type: res.content_type }]);
    toast.success("Dados aplicados. Revise e salve o cadastro.");
  };
  const save = async () => {
    if (isNew && !p.aceite_lgpd) return toast.error("Marque o aceite LGPD do titular");
    if (b.pix && pixBloqueia({ tipo: b.pix_tipo, chave: b.pix, titular: b.pix_titular, titular_doc: b.pix_titular_doc }, p.doc_numero, p.nome, digits(p.doc_numero).length === 14 || !!p.pix_liberado)) return toast.error("O titular do Pix deve ser o próprio cadastrado");
    const body = { ...p, aceita_promocional: p.aceita_promocional_txt ? p.aceita_promocional_txt === "Sim" : p.aceita_promocional, doc_numero: digits(p.doc_numero), whatsapp: digits(p.whatsapp), ...Object.fromEntries(["telefone_fixo", "recado1_numero", "recado2_numero"].filter((k) => p[k]).map((k) => [k, digits(p[k])])), conjuge: { ...c, cpf: digits(c.cpf), ...(c.whatsapp ? { whatsapp: digits(c.whatsapp) } : {}) }, endereco: { ...e, cep: digits(e.cep) }, bancario: b };
    try {
      let pid = id;
      if (isNew) {
        const dup = (await api.get("/people-duplicados", { params: { cpf: digits(p.doc_numero), telefone: digits(p.whatsapp), email: p.email || "" } }).catch(() => ({ data: [] }))).data;
        const ex = dup.find((x) => x.visivel);
        if (ex && window.confirm(`Já existe o cliente ${ex.rotulo}. Abrir o cadastro existente${p.lead_id ? " e vincular este lead a ele" : ""} em vez de criar outro?`)) {
          if (p.lead_id) await api.post(`/leads/${p.lead_id}/vincular-cliente`, { cliente_id: ex.id });
          toast.success(p.lead_id ? "Lead vinculado ao cadastro existente" : "Cadastro existente aberto");
          nav(`/clientes/${ex.id}`, { replace: true }); return;
        }
        if (dup.length && !ex) { toast.error(`${dup[0].nome} já está cadastrado na carteira de outro corretor. Fale com o gerente.`); return; }
      }
      if (isNew) pid = (await api.post("/people", body)).data.id;
      else await api.put(`/people/${id}`, body);
      for (const d of pend) await api.post(`/people/${pid}/documentos/anexar`, d);
      setPend([]);
      toast.success("Cadastro salvo");
      const retorno = new URLSearchParams(window.location.search).get("retorno");
      if (isNew && retorno) nav(`${retorno}${retorno.includes("?") ? "&" : "?"}cli=${pid}`, { replace: true });
      else if (isNew) nav(`/pessoas/${pid}`, { replace: true });
      else load();
    } catch (err) {
      const det = err.response?.data?.detail;
      if (det?.code === "cpf_existente") setCpfEx({ existe: true, id: det.id, nome: det.nome, tipos: det.tipos });
      else toast.error(errMsg(err));
    }
  };
  const upload = async (f) => {
    const fd = new FormData(); fd.append("tipo", docTipo); fd.append("file", f);
    try { const { data } = await api.post(`/people/${id}/documentos`, fd); setDocs((x) => [...x, data]); toast.success("Documento anexado"); } catch (err) { toast.error(errMsg(err)); }
  };
  const delDoc = async (fid) => { await api.delete(`/people/${id}/documentos/${fid}`); setDocs((x) => x.filter((d) => d.id !== fid)); };
  const allDocs = [...docs, ...pend.map((d) => ({ ...d, id: d.file_id, pendente: true }))];
  return (
    <div data-testid="pessoa-form-page">
      {p.documentacao_pendente?.length > 0 && <div className="mb-3 rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm font-semibold text-amber-900" data-testid="pessoa-doc-pendente">Documentação pendente: {p.documentacao_pendente.join(", ")}</div>}
      <PageHead title={isNew ? "Novo cadastro" : p.nome} sub="Proponente, cônjuge/2º proponente, endereço e documentos.">
        {!isNew && p.tipos?.includes("cliente") && <SolicitarOrcamentoBtn clienteId={id} />}
        {can("pessoas.editar") && <Button className="rounded-full" onClick={save} data-testid="pessoa-save-btn">Salvar cadastro</Button>}
      </PageHead>
      {can("pessoas.editar") && <div className="mb-4"><LinkCadastroBtn pessoaId={isNew ? null : id} leadId={isNew ? p.lead_id : null} nome={p.nome} telefone={digits(p.whatsapp)} testid="pessoa-link-cadastro-btn" /></div>}
      {isNew && !leadId && can("pessoas.editar") && <div className="mb-6"><BuscarLead onEscolher={(lid) => { window.location.search = `?lead=${lid}`; }} /></div>}
      {isNew && <LgpdAceite v={!!p.aceite_lgpd} on={(v) => setP({ ...p, aceite_lgpd: v })} />}
      {!isNew && <LgpdTitular pid={id} />}
      {isNew && p.lead_id && <p className="mb-4 rounded-lg bg-emerald-50 p-3 text-sm text-emerald-900" data-testid="pessoa-lead-origem">Dados trazidos do lead. Complete CPF, endereço e estado civil — ao salvar, o lead passa para "Convertido em cliente".</p>}
      <div className="grid gap-6 xl:grid-cols-[1fr_360px]">
        <div className="space-y-6">
          {can("pessoas.ia") && <AIReader onApply={applyAI} />}
          <Card>
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <h3 className="font-display text-lg font-semibold">Dados pessoais</h3>
              <div className="flex rounded-full border p-0.5 text-sm" role="tablist" data-testid="pessoa-abas">
                {[["cliente", "Cliente"], ["proprietario", "Proprietário"]].map(([k, l]) => (
                  <button key={k} role="tab" aria-selected={aba === k} onClick={() => setAba(k)} className={`rounded-full px-4 py-1 ${aba === k ? "bg-primary text-white" : ""}`} data-testid={`pessoa-aba-${k}`}>
                    {l}{p.tipos?.includes(k) && <span className="ml-1 text-[10px]">●</span>}
                  </button>
                ))}
              </div>
            </div>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3" onBlur={(ev) => ev.target?.dataset?.testid === "pessoa-doc_numero" && checarCpf()}><Fields defs={PROP} obj={p} set={sp} prefix="pessoa" /></div>
          </Card>
          <Card className="border-primary/30" data-testid={`pessoa-painel-${aba}`}>
            <label className="mb-3 flex items-center gap-2 text-sm font-semibold">
              <Checkbox checked={p.tipos?.includes(aba)} onCheckedChange={() => toggleTipo(aba)} data-testid={`pessoa-tipo-${aba}`} />
              Ativo como {aba === "cliente" ? "Cliente" : "Proprietário"}
            </label>
            {aba === "cliente" ? (
              <div className="space-y-4">
                <div>
                  <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Loteamento/Produto de interesse</p>
                  <div className="flex flex-wrap gap-2" data-testid="pessoa-produtos-interesse">
                    {lots.map((l) => {
                      const on = (p.produtos_interesse || []).includes(l.id);
                      return <button key={l.id} type="button" onClick={() => sp("produtos_interesse", on ? p.produtos_interesse.filter((x) => x !== l.id) : [...(p.produtos_interesse || []), l.id])}
                        className={`rounded-full border px-3 py-1 text-xs ${on ? "border-primary bg-primary/10 font-semibold text-primary" : ""}`} data-testid={`produto-interesse-${l.id}`}>{l.nome}</button>;
                    })}
                  </div>
                </div>
                {vinc && <Vinculos titulo="Simulações" itens={vinc.orcamentos} fmt={(o) => `#${o.numero} · ${o.loteamento_nome} ${o.simulacao ? "simulação por valor" : `${o.quadra}/${o.lote}`} · ${o.status}`} link={(o) => `/orcamentos/${o.id}`} testid="pessoa-orcamentos" />}
                {vinc && <Vinculos titulo="Propostas" itens={vinc.propostas} fmt={(o) => `#${o.numero || ""} · ${o.loteamento?.nome || ""} ${o.lote?.quadra || ""}/${o.lote?.lote || ""} · ${o.status}`} link={(o) => `/propostas/${o.id}`} testid="pessoa-propostas" />}
                {vinc && <Vinculos titulo="Histórico de compra" itens={vinc.compras} fmt={(o) => `${o.loteamento?.nome || ""} ${o.lote?.quadra || ""}/${o.lote?.lote || ""} · ${o.status}`} link={(o) => `/propostas/${o.id}`} testid="pessoa-compras" />}
              </div>
            ) : (
              <div className="space-y-4">
                <h4 className="text-sm font-semibold">Dados bancários / Pix para repasse</h4>
                <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3"><Fields defs={BANC} obj={b} set={(k, v) => setB((x) => ({ ...x, [k]: v }))} prefix="banco" /></div>
                <h4 className="text-sm font-semibold">Dados do Pix</h4>
                <PixCampos v={{ tipo: b.pix_tipo, chave: b.pix, titular: b.pix_titular, titular_doc: b.pix_titular_doc }} prefix="pessoa-pix"
                  set={(x) => setB((o) => ({ ...o, ...("tipo" in x ? { pix_tipo: x.tipo } : {}), ...("chave" in x ? { pix: x.chave } : {}), ...("titular" in x ? { pix_titular: x.titular } : {}), ...("titular_doc" in x ? { pix_titular_doc: x.titular_doc } : {}) }))}
                  doc={p.doc_numero} nome={p.nome} isento={digits(p.doc_numero).length === 14 || !!p.pix_liberado} />
                {vinc && <Vinculos titulo="Imóveis vinculados" itens={vinc.imoveis} fmt={(o) => `${o.codigo || ""} ${o.titulo || ""} · ${o.status} · ${(o.documentos || []).length} documento(s)`} link={(o) => `/imoveis/${o.id}`} testid="pessoa-imoveis" />}
              </div>
            )}
          </Card>
          <Dialog open={!!cpfEx} onOpenChange={() => setCpfEx(null)}>
            <DialogContent data-testid="cpf-existente-dialog">
              <DialogHeader><DialogTitle>CPF/CNPJ já cadastrado</DialogTitle></DialogHeader>
              <p className="text-sm">{cpfEx?.nome} já está cadastrado como {(cpfEx?.tipos || []).map((t) => (t === "cliente" ? "Cliente" : "Proprietário")).join(" e ") || "—"}.</p>
              <DialogFooter>
                <Button variant="outline" onClick={() => abrirExistente(false)} data-testid="cpf-existente-abrir">Abrir cadastro</Button>
                {!(cpfEx?.tipos || []).includes(aba) && <Button onClick={() => abrirExistente(true)} data-testid="cpf-existente-ativar">Abrir e ativar como {aba === "cliente" ? "Cliente" : "Proprietário"}</Button>}
              </DialogFooter>
            </DialogContent>
          </Dialog>
          <Card className={casado ? "ring-1 ring-amber-300" : ""}>
            <h3 className="mb-1 font-display text-lg font-semibold">Cônjuge / 2º proponente</h3>
            <p className="mb-4 text-xs text-muted-foreground">{casado ? "Obrigatório para Casado(a) ou União estável (nome, CPF e regime)." : "Opcional para este estado civil."}</p>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3"><Fields defs={CONJ} obj={c} set={(k, v) => setC((x) => ({ ...x, [k]: v }))} prefix="conjuge" /></div>
          </Card>
          <Card>
            <h3 className="mb-4 font-display text-lg font-semibold">Endereço</h3>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3"><Fields defs={END} obj={e} set={setEnd} prefix="endereco" /></div>
          </Card>
        </div>
        <div className="space-y-6">
          <Card data-testid="doc-checklist">
            <h3 className="mb-3 font-display font-semibold">Checklist de documentos</h3>
            {ckl.length === 0 && <p className="text-xs text-muted-foreground" data-testid="checklist-vazio">Selecione o produto de interesse para montar o checklist.</p>}
            {ckl.map((d) => {
              const st = allDocs.some((x) => d.aceita.includes(x.tipo)) ? "Anexado" : d.status;
              const ec = d.id === "estado_civil";
              const cor = st === "Anexado" ? "bg-emerald-100 text-emerald-800" : st === "Dispensado" ? "bg-slate-100 text-slate-600" : d.obrigatorio ? "bg-red-100 text-red-800" : "bg-amber-100 text-amber-800";
              return (
                <div key={d.id} className="flex items-start gap-2 py-1 text-sm" data-testid={ec ? "checklist-estado-civil" : `checklist-${d.id}`}>
                  {st !== "Pendente" ? <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" /> : <Circle className="mt-0.5 h-4 w-4 shrink-0 text-slate-300" />}
                  <div className="min-w-0 flex-1">{ec ? <><span className="font-medium">{d.item}</span><span className="block text-xs text-slate-500">{d.descricao}</span></> : d.item}
                    <span className="block text-[11px] text-muted-foreground">{d.obrigatorio ? "Obrigatório" : "Necessário"} · {d.produtos?.join(", ")}</span></div>
                  <span className={`shrink-0 rounded-full px-2 py-0.5 text-[11px] font-semibold ${cor}`} data-testid={`checklist-status-${d.id}`}>{st}</span>
                </div>
              );
            })}
            {!isNew && can("pessoas.editar") ? <MultiDocs pid={id} docs={docs} reload={load} podeIA={can("pessoas.ia")} onLer={lerDoc} /> : (
            <div className="mt-4 space-y-2">
              {allDocs.map((d) => (
                <div key={d.id} className="flex items-center justify-between gap-2 rounded-lg border px-3 py-2 text-sm">
                  <a href={fileUrl(d.id)} target="_blank" rel="noreferrer" className="flex items-center gap-2 truncate hover:underline"><FileText className="h-4 w-4" />{d.tipo}{d.pendente && <span className="text-[10px] text-amber-700">(salvar)</span>}</a>
                </div>
              ))}
              {isNew && <p className="text-xs text-muted-foreground">Salve o cadastro para enviar vários documentos de uma vez.</p>}
            </div>)}
          </Card>
          {!isNew && <HistoricoLead pid={id} />}
          {!isNew && (
            <Card>
              <h3 className="mb-3 font-display font-semibold">Histórico</h3>
              <div className="max-h-96 space-y-3 overflow-auto">
                {[...hist].reverse().map((h, i) => (
                  <div key={i} className="border-l-2 border-amber-400 pl-3 text-sm"><p>{h.descricao}</p><p className="text-xs text-muted-foreground">{fmtDateTime(h.data)} · {h.usuario}</p></div>
                ))}
              </div>
            </Card>
          )}
          <Field label=""><span /></Field>
        </div>
      </div>
    </div>
  );
}
