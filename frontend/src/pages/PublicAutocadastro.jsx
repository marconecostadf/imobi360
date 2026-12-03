import { useEffect, useState } from "react";
import { MarcaTxt } from "@/components/Marca";
import { DateInput } from "@/components/Inputs";
import { PhoneInput } from "@/components/PhoneField";
import { useParams } from "react-router-dom";
import { CheckCircle2, Upload } from "lucide-react";
import { api, errMsg, maskCPF, maskPhone, maskCEP, viaCep, digits, validCPF, toE164, telOk } from "@/lib/api";
import { PublicHeader, PublicFooter, usePublicMarca } from "@/components/PublicMarca";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { FotoAmpliada, Miniatura } from "@/components/FotoAmpliada";

const EC = ["Solteiro(a)", "Casado(a)", "União estável", "Separado(a) judicialmente", "Divorciado(a)", "Viúvo(a)"];
const EC_COM_REGIME = ["Casado(a)", "União estável"];
const ORGAOS = ["SSP", "PC", "DETRAN", "IFP", "IIRGD", "SDS", "SESP", "PM", "CBM", "MD", "Outro"];
const UFS = "AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split(" ");
function DocId({ obj, set, prefix }) {
  const tipo = obj.doc_tipo || "RG";
  const outro = obj.orgao_expedidor && !ORGAOS.includes(obj.orgao_expedidor);
  const sel = "h-11 w-full rounded-lg border bg-white px-3";
  return (
    <div className="grid grid-cols-2 gap-2" data-testid={`auto-${prefix}-docid`}>
      <label className="text-sm"><span className="mb-1 block text-xs font-semibold text-slate-600">Documento</span><select className={sel} value={tipo} onChange={(e) => set("doc_tipo", e.target.value) || (e.target.value === "CNH" && !obj.orgao_expedidor && set("orgao_expedidor", "DETRAN"))} data-testid={`auto-${prefix}-doc_tipo`}><option>RG</option><option>CNH</option></select></label>
      <p className="col-span-2 text-xs text-slate-500" data-testid={`auto-${prefix}-rg-exemplo`}>Exemplo: 123456 SSP/DF (número, órgão emissor e UF)</p>
      <label className="text-sm"><span className="mb-1 block text-xs font-semibold text-slate-600">{tipo === "CNH" ? "Nº de registro da CNH" : "Número do RG"}</span><input className={sel} placeholder="123456" value={obj.rg || ""} onChange={(e) => set("rg", e.target.value.toUpperCase())} data-testid={`auto-${prefix}-rg`} /></label>
      <label className="text-sm"><span className="mb-1 block text-xs font-semibold text-slate-600">Órgão emissor *</span><select className={sel} value={outro ? "Outro" : obj.orgao_expedidor || ""} onChange={(e) => set("orgao_expedidor", e.target.value === "Outro" ? " " : e.target.value)} data-testid={`auto-${prefix}-orgao`}><option value="">Selecione…</option>{ORGAOS.map((o) => <option key={o}>{o}</option>)}</select>
        {outro && <input className={`${sel} mt-1`} placeholder="Qual órgão?" value={obj.orgao_expedidor.trim()} onChange={(e) => set("orgao_expedidor", e.target.value.toUpperCase() || " ")} data-testid={`auto-${prefix}-orgao-outro`} />}</label>
      <label className="text-sm"><span className="mb-1 block text-xs font-semibold text-slate-600">UF *</span><select className={sel} value={obj.rg_uf || ""} onChange={(e) => set("rg_uf", e.target.value)} data-testid={`auto-${prefix}-rg_uf`}><option value="">UF</option>{UFS.map((u) => <option key={u}>{u}</option>)}</select></label>
      {tipo === "RG" && <label className="col-span-2 text-sm"><span className="mb-1 block text-xs font-semibold text-slate-600">Data de emissão (opcional)</span><DateInput value={obj.rg_emissao || ""} onChange={(v) => set("rg_emissao", v)} testid={`auto-${prefix}-rg_emissao`} /></label>}
      {obj.rg && !(String(obj.orgao_expedidor || "").trim() && obj.rg_uf) && <p className="col-span-2 text-xs font-semibold text-red-700" data-testid={`auto-${prefix}-doc-erro`}>Informe o órgão emissor e a UF</p>}
    </div>
  );
}
const docOk = (x) => !x.rg || (String(x.orgao_expedidor || "").trim() && x.rg_uf);

const PESSOAIS = [["nome", "Nome completo"], ["doc_numero", "CPF", maskCPF], ["data_nascimento", "Data de nascimento", null, "date"], ["sexo", "Sexo"], ["nacionalidade", "Nacionalidade"],
  ["naturalidade_cidade", "Naturalidade (cidade)"], ["naturalidade_uf", "UF de naturalidade"], ["profissao", "Profissão"], ["renda", "Renda mensal (R$)", null, "number"], ["email", "E-mail", null, "email"],
  ["whatsapp", "WhatsApp", maskPhone], ["recado1_numero", "Telefone de recado", maskPhone]];
const CONJ = [["nome", "Nome do cônjuge/2º proponente"], ["cpf", "CPF", maskCPF], ["data_nascimento", "Nascimento", null, "date"], ["profissao", "Profissão"], ["whatsapp", "WhatsApp do cônjuge", maskPhone]];
const END = [["cep", "CEP", maskCEP], ["logradouro", "Endereço"], ["numero", "Número"], ["complemento", "Complemento"], ["bairro", "Bairro"], ["cidade", "Cidade"], ["uf", "UF"]];

const SEXOS = ["Feminino", "Masculino", "Prefiro não informar"];
const up = (k, v, type) => (type === "email" || /email/i.test(k) ? v : String(v ?? "").toUpperCase());

const REGIMES = ["Comunhão parcial de bens", "Comunhão universal de bens", "Separação total de bens (convencional)", "Separação obrigatória de bens (legal)", "Participação final nos aquestos"];

function Campo({ def: [k, l, mask, type], obj, set, prefix }) {
  const tid = `auto-${prefix}-${k}`;
  const opts = k === "sexo" ? SEXOS : k === "regime_casamento" ? REGIMES : null;
  const campo = opts ? (
    <select className="h-11 w-full rounded-lg border bg-white px-3" value={obj?.[k] || ""} onChange={(e) => set(k, e.target.value)} data-testid={tid}><option value="">Selecione…</option>{opts.map((x) => <option key={x}>{x}</option>)}</select>
  ) : type === "date" ? (
    <DateInput value={obj?.[k] || ""} onChange={(v) => set(k, v)} max={new Date().toISOString().slice(0, 10)} testid={tid} />
  ) : mask === maskPhone ? (
    <PhoneInput value={obj?.[k] || ""} onChange={(v) => set(k, v)} testid={tid} />
  ) : (
    <input type={type || "text"} className="h-11 w-full rounded-lg border bg-white px-3" {...(mask === maskCPF ? { inputMode: "numeric", placeholder: "000.000.000-00", maxLength: 14, autoComplete: "off" } : {})} value={obj?.[k] || ""} onChange={(e) => set(k, mask ? mask(e.target.value) : up(k, e.target.value, type))} data-testid={tid} />
  );
  return <div className="block text-sm"><span className="mb-1 block text-xs font-semibold text-slate-600">{l}</span>{campo}</div>;
}

export default function PublicAutocadastro() {
  const { token } = useParams();
  usePublicMarca("Cadastro");
  const [info, setInfo] = useState(null);
  const [erro, setErro] = useState("");
  const [p, setP] = useState({});
  const [c, setC] = useState({});
  const [e, setE] = useState({});
  const [lgpd, setLgpd] = useState(false);
  const [msgs, setMsgs] = useState(false);
  const [site, setSite] = useState("");
  const [docs, setDocs] = useState([]);
  const [busy, setBusy] = useState(false);
  const [ok, setOk] = useState(false);
  const [pend, setPend] = useState(null);
  const [tipoDoc, setTipoDoc] = useState("");
  const [foto, setFoto] = useState(null);
  useEffect(() => {
    api.get(`/public/autocadastro/${token}`).then(({ data }) => {
      const { conjuge, endereco, ...rest } = data.prefill;
      setInfo(data); setP({ nacionalidade: "BRASILEIRA", ...rest, doc_numero: maskCPF(rest.doc_numero || ""), whatsapp: maskPhone(rest.whatsapp || "") }); setC(conjuge || {}); setE(endereco || {}); setDocs(data.documentos || []);
    }).catch((x) => setErro(errMsg(x)));
  }, [token]);
  const sp = (k, v) => setP((x) => ({ ...x, [k]: v }));
  const setEnd = async (k, v) => {
    setE((x) => ({ ...x, [k]: v }));
    if (k === "cep" && digits(v).length === 8) { const r = await viaCep(v).catch(() => null); if (r) setE((x) => ({ ...x, logradouro: r.logradouro, bairro: r.bairro, cidade: r.localidade, uf: r.uf })); }
  };
  const cp = info?.campos || {};
  const tem = (k) => !!cp[k];
  const comRegime = EC_COM_REGIME.includes(p.estado_civil);  // regime de bens só para Casado(a) e União estável
  const casado = comRegime && tem("conjuge");
  const MAPA = { naturalidade_cidade: "naturalidade", naturalidade_uf: "naturalidade" };
  const rot = (d) => [d[0], `${d[1]}${cp[MAPA[d[0]] || d[0]] === "obrigatorio" ? " *" : ""}`, d[2], d[3]];
  const subir = async (files) => {
    const arr = [...files];  // o input é limpo logo depois: guarda os arquivos para as miniaturas
    if (!arr.length) return;
    const fd = new FormData(); arr.forEach((f) => fd.append("files", f));
    setBusy(true);
    try { const { data } = await api.post(`/public/autocadastro/${token}/documentos`, fd); setDocs((x) => [...x, ...data.map((d, i) => { const f = arr[i]; return { ...d, tipo_check: tipoDoc, imagem: f?.type?.startsWith("image/"), url: f ? URL.createObjectURL(f) : null }; })]); } catch (x) { setErro(""); alert(errMsg(x)); } finally { setBusy(false); }
  };
  const cpfErro = p.doc_numero && digits(p.doc_numero).length === 11 && !validCPF(p.doc_numero) ? "CPF inválido" : "";
  const DOCS = [["doc_rg", "Documento de identificação (RG/CNH)"], ["doc_cpf", "CPF"], ["doc_endereco", "Comprovante de endereço"], ["doc_renda", "Comprovante de renda"], ["doc_casamento", "Certidão de casamento"]];
  const CHECK = [...DOCS.filter(([k]) => tem(k) && (k !== "doc_casamento" || casado)).map(([, l]) => l), ...(casado ? ["Documento do cônjuge/2º proponente"] : [])];
  const obrigDoc = (k) => (DOCS.find(([, l]) => l === k) ? cp[DOCS.find(([, l]) => l === k)[0]] === "obrigatorio" : true);
  const anexado = (k) => docs.some((d) => d.tipo_check === k);
  const faltando = CHECK.filter((k) => !anexado(k));  // qualquer documento faltando pede confirmação antes de enviar
  const faltaCampo = Object.entries(cp).filter(([k, v]) => v === "obrigatorio" && !k.startsWith("doc_") && k !== "conjuge" && !(k === "naturalidade" ? p.naturalidade_cidade : k === "endereco" ? e.logradouro : p[k])).map(([k]) => k);
  const tentar = () => {
    if (cpfErro || (casado && c.cpf && !validCPF(c.cpf))) return alert("CPF inválido");
    if (!docOk(p) || (casado && !docOk(c))) return alert("Informe o órgão emissor e a UF");
    if (!telOk(p.whatsapp) || !telOk(p.recado1_numero) || (casado && !telOk(c.whatsapp))) return alert("Telefone inválido");
    if (faltaCampo.length) return alert("Preencha os campos obrigatórios (*)");
    if (comRegime && cp.estado_civil === "obrigatorio" && !p.regime_casamento) return alert("Selecione o regime de bens");
    if (faltando.length) return setPend(faltando);
    enviar([]);
  };
  const enviar = async (pendentes) => {
    setBusy(true); setPend(null);
    try {
      await api.post(`/public/autocadastro/${token}`, { docs_pendentes: pendentes, dados: { ...p, regime_casamento: comRegime ? p.regime_casamento || "" : "", doc_numero: digits(p.doc_numero), whatsapp: toE164(p.whatsapp), recado1_numero: toE164(p.recado1_numero), conjuge: casado ? { ...c, cpf: digits(c.cpf), whatsapp: toE164(c.whatsapp) } : null, endereco: { ...e, cep: digits(e.cep) } }, aceite_lgpd: lgpd, aceite_mensagens: msgs, site, aberto_em: info.aberto_em });
      setOk(true);
    } catch (x) { alert(errMsg(x)); } finally { setBusy(false); }
  };
  const shell = (children) => <div className="flex min-h-screen flex-col bg-[#f6f5f0]" data-testid="autocadastro-page"><PublicHeader /><main className="mx-auto w-full max-w-xl flex-1 px-4 py-6">{children}</main><PublicFooter /></div>;
  if (erro) return shell(<div className="rounded-2xl border bg-white p-6 text-center" data-testid="autocadastro-expirado"><p className="font-display text-xl font-bold">Este link expirou. Solicite um novo link ao seu corretor.</p></div>);
  if (ok) return shell(<div className="rounded-2xl border bg-white p-6 text-center" data-testid="autocadastro-enviado"><CheckCircle2 className="mx-auto h-12 w-12 text-emerald-600" /><p className="mt-3 font-display text-xl font-bold">Cadastro enviado!</p><p className="text-sm text-muted-foreground">Seu corretor vai conferir e entrar em contato.</p></div>);
  if (!info) return shell(<p className="text-center text-sm">Carregando…</p>);
  return shell(
    <div className="space-y-5">
      <div><h1 className="font-display text-2xl font-bold">Seu cadastro</h1><p className="text-sm text-muted-foreground">Corretor: {info.corretor}</p>{info.expires_at && <p className="text-xs text-muted-foreground" data-testid="autocadastro-validade">Link válido até {new Date(info.expires_at).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })}</p>}</div>
      {info.motivo_devolucao && <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900" data-testid="autocadastro-motivo">Ajuste solicitado: {info.motivo_devolucao}</p>}
      {CHECK.length > 0 && <div className="rounded-2xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-950" data-testid="auto-aviso-docs">
        <p className="font-semibold">Documentos necessários</p>
        <p className="mb-2 text-xs">Tenha em mãos fotos ou PDFs destes documentos para anexar no fim do formulário:</p>
        <ul className="space-y-0.5">{CHECK.map((k) => <li key={k}>{anexado(k) ? "✓" : "○"} {k}{obrigDoc(k) ? " *" : ""}</li>)}</ul>
      </div>}
      <section className="space-y-3 rounded-2xl border bg-white p-4"><h2 className="font-semibold">Dados pessoais</h2>
        {PESSOAIS.filter((d) => tem(MAPA[d[0]] || d[0])).map((d) => <Campo key={d[0]} def={rot(d)} obj={p} set={sp} prefix="p" />)}
        {cpfErro && <p className="text-xs font-semibold text-red-700" data-testid="auto-cpf-erro">{cpfErro}</p>}
        {tem("rg") && <DocId obj={p} set={sp} prefix="p" />}
        {tem("estado_civil") && <label className="block text-sm"><span className="mb-1 block text-xs font-semibold text-slate-600">Estado civil{cp.estado_civil === "obrigatorio" ? " *" : ""}</span>
          <select className="h-11 w-full rounded-lg border bg-white px-3" value={p.estado_civil || ""} onChange={(ev) => sp("estado_civil", ev.target.value)} data-testid="auto-p-estado_civil"><option value="">Selecione…</option>{EC.map((x) => <option key={x}>{x}</option>)}</select></label>}
        {comRegime && <Campo def={["regime_casamento", `Regime de bens${cp.estado_civil === "obrigatorio" ? " *" : ""}`]} obj={p} set={sp} prefix="p" />}
      </section>
      {casado && <section className="space-y-3 rounded-2xl border bg-white p-4" data-testid="auto-conjuge"><h2 className="font-semibold">Cônjuge / 2º proponente (obrigatório)</h2>{CONJ.map((d) => <Campo key={d[0]} def={d} obj={c} set={(k, v) => setC((x) => ({ ...x, [k]: v }))} prefix="c" />)}<DocId obj={c} set={(k, v) => setC((x) => ({ ...x, [k]: v }))} prefix="c" /></section>}
      {tem("endereco") && <section className="space-y-3 rounded-2xl border bg-white p-4"><h2 className="font-semibold">Endereço</h2>{END.map((d) => <Campo key={d[0]} def={d} obj={e} set={setEnd} prefix="e" />)}</section>}
      {CHECK.length > 0 && <section className="space-y-2 rounded-2xl border bg-white p-4" id="auto-docs"><h2 className="font-semibold">Documentos</h2>
        <select className="h-11 w-full rounded-lg border bg-white px-3" value={tipoDoc} onChange={(ev) => setTipoDoc(ev.target.value)} data-testid="auto-doc-tipo"><option value="">Qual documento vai anexar?</option>{CHECK.map((k) => <option key={k}>{k}</option>)}</select>
        <ul className="text-xs" data-testid="auto-checklist">{CHECK.map((k) => <li key={k}>{docs.some((d) => d.tipo_check === k) ? "✓" : "○"} {k}</li>)}</ul>
        <p className="text-xs text-muted-foreground">Envie fotos ou PDFs (CNH/RG, CPF, comprovante de endereço, certidão). Até 10MB cada.</p>
        <label className={`inline-flex cursor-pointer items-center gap-2 rounded-full bg-primary px-4 py-2 text-sm font-semibold text-white ${busy ? "opacity-60" : ""}`}><Upload className="h-4 w-4" />Enviar arquivos
          <input type="file" multiple accept="image/*,application/pdf" className="hidden" onChange={(ev) => { subir(ev.target.files); ev.target.value = ""; }} data-testid="auto-docs-input" /></label>
        <div className="flex flex-wrap gap-2">{docs.map((d) => (d.url ? <Miniatura key={d.id} src={d.url} nome={d.filename} imagem={d.imagem} onAbrir={() => setFoto(d)} testid={`auto-doc-${d.id}`} />
          : <p key={d.id} className="text-xs" data-testid={`auto-doc-${d.id}`}>✓ {d.filename}</p>))}</div>
        {foto && <FotoAmpliada src={foto.url} alt={foto.filename} onClose={() => setFoto(null)} />}
      </section>}
      <input className="hidden" tabIndex={-1} autoComplete="off" value={site} onChange={(ev) => setSite(ev.target.value)} aria-hidden="true" />
      <label className="flex items-start gap-2 text-sm"><Checkbox checked={lgpd} onCheckedChange={(v) => setLgpd(!!v)} data-testid="auto-lgpd" /><span>{info.lgpd_texto || "Autorizo o uso dos meus dados conforme a LGPD."} <a href="/privacidade" target="_blank" className="text-primary underline">Política de Privacidade</a></span></label>
      <label className="flex items-start gap-2 text-sm"><Checkbox checked={msgs} onCheckedChange={(v) => setMsgs(!!v)} data-testid="auto-mensagens" />Aceito receber mensagens da <MarcaTxt luh="LUH Imóveis" up={false} />.</label>
      <Button className="h-12 w-full rounded-full" disabled={!lgpd || busy} onClick={tentar} data-testid="auto-enviar-btn">Enviar cadastro</Button>
      {pend && <div className="fixed inset-0 z-50 grid place-items-center bg-black/40 p-4" data-testid="auto-pendentes-modal"><div className="w-full max-w-md space-y-3 rounded-2xl bg-white p-5">
        <p className="font-display text-lg font-bold">Faltam documentos</p>
        <p className="text-sm text-muted-foreground">Os documentos abaixo ainda não foram anexados. Deseja enviar o cadastro mesmo assim? Seu corretor poderá pedir depois.</p>
        {pend.map((k) => <div key={k} className="flex items-center justify-between gap-2 text-sm"><span>{k}</span><button className="text-xs font-semibold text-primary underline" onClick={() => { setTipoDoc(k); setPend(null); document.getElementById("auto-docs")?.scrollIntoView({ behavior: "smooth" }); }} data-testid={`auto-anexar-${k}`}>Anexar agora</button></div>)}
        <div className="flex flex-wrap gap-2"><Button onClick={() => { setTipoDoc(pend[0]); setPend(null); document.getElementById("auto-docs")?.scrollIntoView({ behavior: "smooth" }); }} data-testid="auto-anexar-docs">Anexar documentos</Button>
          <Button variant="outline" onClick={() => enviar(pend)} data-testid="auto-enviar-assim">ENVIAR ASSIM MESMO</Button></div>
      </div></div>}
    </div>
  );
}
