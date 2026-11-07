import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";
import { ScanLine, Upload, FileText, Trash2, CheckCircle2, Circle } from "lucide-react";
import { api, errMsg, maskDoc, maskCPF, maskPhone, maskCEP, viaCep, digits, fileUrl, fmtDateTime } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { PageHead, Card, TextField, NativeSelect, Field } from "@/components/Kit";
import { SolicitarOrcamentoBtn } from "@/components/SolicitarOrcamento";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { DateField } from "@/components/Inputs";

const EC = ["Solteiro(a)", "Casado(a)", "União estável", "Divorciado(a)", "Separado(a)", "Viúvo(a)"];
const REGIMES = ["Comunhão parcial de bens", "Comunhão universal de bens", "Separação total de bens", "Participação final nos aquestos"];
const DOCS = ["RG/CNH", "CPF", "Comprovante de residência", "Certidão de casamento", "Declaração de união estável", "Certidão de casamento com averbação", "Certidão de nascimento", "Comprovante de renda"];
const UFS = "AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split(" ");
const FUNIL = ["Novo", "Em atendimento", "Visita agendada", "Proposta", "Fechado", "Perdido"];
const ORIGENS = ["Indicação", "Instagram", "Facebook", "Google", "Placa/Plantão", "Site", "WhatsApp", "Outros"];

const PROP = [
  ["nome", "Nome completo", "sm:col-span-2"], ["doc_numero", "CPF/CNPJ", "", maskDoc], ["rg", "RG"], ["orgao_expedidor", "Órgão expedidor"],
  ["data_nascimento", "Data de nascimento", "", null, "date"], ["sexo", "Sexo", "", null, null, ["Masculino", "Feminino", "Outro"]],
  ["nacionalidade", "Nacionalidade"], ["naturalidade_cidade", "Naturalidade (cidade)"], ["naturalidade_uf", "UF natural.", "", null, null, UFS],
  ["estado_civil", "Estado civil", "", null, null, EC], ["regime_casamento", "Regime de casamento", "", null, null, REGIMES],
  ["profissao", "Profissão"], ["renda", "Renda (R$)", "", null, "number"], ["email", "E-mail", "", null, "email"],
  ["whatsapp", "WhatsApp", "", maskPhone], ["telefone_fixo", "Telefone fixo", "", maskPhone],
  ["recado1_nome", "Recado 1 — nome"], ["recado1_numero", "Recado 1 — número", "", maskPhone], ["recado2_nome", "Recado 2 — nome"], ["recado2_numero", "Recado 2 — número", "", maskPhone],
  ["origem", "Captação/origem", "", null, null, ORIGENS], ["motivo_compra", "Motivo da compra", "", null, null, ["Uso próprio", "Investimento", "Outro"]], ["funil", "Etapa do funil", "", null, null, FUNIL],
];
const CONJ = [
  ["nome", "Nome", "sm:col-span-2"], ["cpf", "CPF", "", maskCPF], ["rg", "RG"], ["orgao_expedidor", "Órgão expedidor"], ["data_nascimento", "Nascimento", "", null, "date"],
  ["sexo", "Sexo", "", null, null, ["Masculino", "Feminino", "Outro"]], ["nacionalidade", "Nacionalidade"], ["naturalidade_cidade", "Naturalidade (cidade)"], ["naturalidade_uf", "UF", "", null, null, UFS],
  ["estado_civil", "Estado civil", "", null, null, EC], ["regime_casamento", "Regime de casamento", "", null, null, REGIMES], ["profissao", "Profissão"], ["renda", "Renda (R$)", "", null, "number"],
  ["email", "E-mail", "", null, "email"], ["whatsapp", "WhatsApp", "", maskPhone],
];
const END = [["cep", "CEP", "", maskCEP], ["logradouro", "Logradouro", "sm:col-span-2"], ["numero", "Número"], ["complemento", "Complemento"], ["bairro", "Bairro"], ["cidade", "Cidade"], ["uf", "UF", "", null, null, UFS]];
const BANC = [["banco", "Banco"], ["agencia", "Agência"], ["conta", "Conta"], ["tipo_conta", "Tipo de conta", "", null, null, ["Corrente", "Poupança"]], ["pix", "Chave Pix", "sm:col-span-2"]];

function Fields({ defs, obj, set, prefix }) {
  return defs.map(([k, l, cls, mask, type, opts]) => {
    const tid = `${prefix}-${k}`;
    return opts ? (
      <NativeSelect key={k} className={cls} label={l} value={obj[k]} onChange={(v) => set(k, v)} options={opts} testid={tid} />
    ) : type === "date" ? (
      <DateField key={k} className={cls} label={l} value={obj[k]} onChange={(v) => set(k, v)} max={new Date().toISOString().slice(0, 10)} testid={tid} />
    ) : (
      <TextField key={k} className={cls} label={l} type={type || "text"} value={mask ? mask(obj[k] || "") : obj[k]} onChange={(v) => set(k, mask ? (["cep"].includes(k) ? maskCEP(v) : mask(v)) : v)} testid={tid} />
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

export default function PessoaForm({ tipo }) {
  const { id } = useParams();
  const isNew = id === "novo";
  const nav = useNavigate();
  const { can } = useAuth();
  const [p, setP] = useState({ tipos: [tipo], nacionalidade: "Brasileira", funil: "Novo" });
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
    setP(rest); setC(conjuge || {}); setE(endereco || {}); setB(bancario || {}); setDocs(documentos || []); setHist(historico || []);
  };
  useEffect(() => { if (!isNew) load(); }, [id]); // eslint-disable-line
  const leadId = new URLSearchParams(window.location.search).get("lead");
  useEffect(() => {
    if (isNew && leadId) api.get(`/leads/${leadId}`).then(({ data: l }) => setP((x) => ({ ...x, nome: l.nome, email: l.email, whatsapp: l.telefone, origem: ORIGENS.includes(l.origem) ? l.origem : x.origem, funil: "Em atendimento", lead_id: l.id }))).catch(() => {});
  }, [leadId]); // eslint-disable-line
  const [ckl, setCkl] = useState([]);
  useEffect(() => {
    api.get("/documentos/checklist", { params: { estado_civil: p.estado_civil || "", pessoa_id: isNew ? "" : id } }).then(({ data }) => setCkl(data.itens)).catch(() => {});
  }, [p.estado_civil, id]); // eslint-disable-line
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
  const toggleTipo = (t) => sp("tipos", p.tipos.includes(t) ? p.tipos.filter((x) => x !== t) : [...p.tipos, t]);
  const applyAI = (m, res) => {
    if (m.p) setP((x) => ({ ...x, ...clean(m.p) }));
    if (m.c) setC((x) => ({ ...x, ...clean(m.c) }));
    if (m.e) setE((x) => ({ ...x, ...clean(m.e) }));
    setPend((x) => [...x, { file_id: res.file_id, tipo: res.tipo, filename: res.filename, content_type: res.content_type }]);
    toast.success("Dados aplicados. Revise e salve o cadastro.");
  };
  const save = async () => {
    const body = { ...p, doc_numero: digits(p.doc_numero), whatsapp: digits(p.whatsapp), conjuge: { ...c, cpf: digits(c.cpf) }, endereco: { ...e, cep: digits(e.cep) }, bancario: b };
    try {
      let pid = id;
      if (isNew) pid = (await api.post("/people", body)).data.id;
      else await api.put(`/people/${id}`, body);
      for (const d of pend) await api.post(`/people/${pid}/documentos/anexar`, d);
      setPend([]);
      toast.success("Cadastro salvo");
      if (isNew) nav(`/${tipo === "cliente" ? "clientes" : "proprietarios"}/${pid}`, { replace: true });
      else load();
    } catch (err) { toast.error(errMsg(err)); }
  };
  const upload = async (f) => {
    const fd = new FormData(); fd.append("tipo", docTipo); fd.append("file", f);
    try { const { data } = await api.post(`/people/${id}/documentos`, fd); setDocs((x) => [...x, data]); toast.success("Documento anexado"); } catch (err) { toast.error(errMsg(err)); }
  };
  const delDoc = async (fid) => { await api.delete(`/people/${id}/documentos/${fid}`); setDocs((x) => x.filter((d) => d.id !== fid)); };
  const allDocs = [...docs, ...pend.map((d) => ({ ...d, id: d.file_id, pendente: true }))];
  return (
    <div data-testid="pessoa-form-page">
      <PageHead title={isNew ? "Novo cadastro" : p.nome} sub="Proponente, cônjuge/2º proponente, endereço e documentos.">
        {!isNew && p.tipos?.includes("cliente") && <SolicitarOrcamentoBtn clienteId={id} />}
        {can("pessoas.editar") && <Button className="rounded-full" onClick={save} data-testid="pessoa-save-btn">Salvar cadastro</Button>}
      </PageHead>
      <div className="grid gap-6 xl:grid-cols-[1fr_360px]">
        <div className="space-y-6">
          {can("pessoas.ia") && <AIReader onApply={applyAI} />}
          <Card>
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <h3 className="font-display text-lg font-semibold">Proponente</h3>
              <div className="flex gap-4 text-sm">
                {[["cliente", "Cliente"], ["proprietario", "Proprietário"]].map(([k, l]) => (
                  <label key={k} className="flex items-center gap-2"><Checkbox checked={p.tipos?.includes(k)} onCheckedChange={() => toggleTipo(k)} data-testid={`pessoa-tipo-${k}`} />{l}</label>
                ))}
              </div>
            </div>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3"><Fields defs={PROP} obj={p} set={sp} prefix="pessoa" /></div>
          </Card>
          <Card className={casado ? "ring-1 ring-amber-300" : ""}>
            <h3 className="mb-1 font-display text-lg font-semibold">Cônjuge / 2º proponente</h3>
            <p className="mb-4 text-xs text-muted-foreground">{casado ? "Obrigatório para Casado(a) ou União estável (nome, CPF e regime)." : "Opcional para este estado civil."}</p>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3"><Fields defs={CONJ} obj={c} set={(k, v) => setC((x) => ({ ...x, [k]: v }))} prefix="conjuge" /></div>
          </Card>
          <Card>
            <h3 className="mb-4 font-display text-lg font-semibold">Endereço</h3>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3"><Fields defs={END} obj={e} set={setEnd} prefix="endereco" /></div>
          </Card>
          {p.tipos?.includes("proprietario") && (
            <Card>
              <h3 className="mb-4 font-display text-lg font-semibold">Dados bancários / Pix para repasse</h3>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3"><Fields defs={BANC} obj={b} set={(k, v) => setB((x) => ({ ...x, [k]: v }))} prefix="banco" /></div>
            </Card>
          )}
        </div>
        <div className="space-y-6">
          <Card data-testid="doc-checklist">
            <h3 className="mb-3 font-display font-semibold">Checklist de documentos</h3>
            {ckl.map((d) => {
              const ok = allDocs.some((x) => d.aceita.includes(x.tipo));
              const ec = d.item === "Comprovante de estado civil";
              return (
                <div key={d.item} className="flex items-start gap-2 py-1 text-sm" data-testid={ec ? "checklist-estado-civil" : `checklist-${d.item.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-zA-Z0-9]+/g, "-").toLowerCase()}`}>
                  {ok ? <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" /> : <Circle className="mt-0.5 h-4 w-4 shrink-0 text-slate-300" />}
                  <div>{ec ? <><span className="font-medium">Comprovante de estado civil</span><span className="block text-xs text-slate-500">{d.descricao}</span></> : d.item}
                    {d.nota && <span className="block text-[11px] text-amber-700" data-testid="checklist-estado-civil-nota">{d.nota}</span>}</div>
                </div>
              );
            })}
            <div className="mt-4 space-y-2">
              {allDocs.map((d) => (
                <div key={d.id} className="flex items-center justify-between gap-2 rounded-lg border px-3 py-2 text-sm">
                  <a href={fileUrl(d.id)} target="_blank" rel="noreferrer" className="flex items-center gap-2 truncate hover:underline"><FileText className="h-4 w-4" />{d.tipo}{d.pendente && <span className="text-[10px] text-amber-700">(salvar)</span>}</a>
                  {!d.pendente && can("pessoas.editar") && <button onClick={() => delDoc(d.id)}><Trash2 className="h-4 w-4 text-muted-foreground" /></button>}
                </div>
              ))}
            </div>
            {!isNew && can("pessoas.editar") && (
              <div className="mt-4 flex items-end gap-2">
                <NativeSelect className="flex-1" label="Anexar sem IA" value={docTipo} onChange={setDocTipo} options={DOCS} placeholder="Tipo" testid="doc-tipo-select" />
                <label className="inline-flex h-9 cursor-pointer items-center rounded-md border px-3 text-sm"><Upload className="h-4 w-4" /><input type="file" accept="image/*,application/pdf" capture="environment" className="hidden" onChange={(ev) => { const f = ev.target.files[0]; ev.target.value = ""; if (f) upload(f); }} data-testid="doc-upload-input" /></label>
              </div>
            )}
          </Card>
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
