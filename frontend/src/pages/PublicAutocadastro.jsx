import { useEffect, useState } from "react";
import { DateInput } from "@/components/Inputs";
import { PhoneInput } from "@/components/PhoneField";
import { useParams } from "react-router-dom";
import { CheckCircle2, Upload } from "lucide-react";
import { api, errMsg, maskCPF, maskPhone, maskCEP, viaCep, digits } from "@/lib/api";
import { PublicHeader, PublicFooter } from "@/components/PublicMarca";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";

const EC = ["Solteiro(a)", "Casado(a)", "Divorciado(a)", "Viúvo(a)", "União estável"];
const PESSOAIS = [["nome", "Nome completo"], ["doc_numero", "CPF", maskCPF], ["rg", "RG ou CNH"], ["data_nascimento", "Data de nascimento", null, "date"], ["sexo", "Sexo"], ["nacionalidade", "Nacionalidade"],
  ["naturalidade_cidade", "Naturalidade (cidade)"], ["naturalidade_uf", "UF de naturalidade"], ["profissao", "Profissão"], ["renda", "Renda mensal (R$)", null, "number"], ["email", "E-mail", null, "email"],
  ["whatsapp", "WhatsApp", maskPhone], ["recado1_numero", "Telefone de recado", maskPhone]];
const CONJ = [["nome", "Nome do cônjuge/2º proponente"], ["cpf", "CPF", maskCPF], ["data_nascimento", "Nascimento", null, "date"], ["profissao", "Profissão"]];
const END = [["cep", "CEP", maskCEP], ["logradouro", "Endereço"], ["numero", "Número"], ["complemento", "Complemento"], ["bairro", "Bairro"], ["cidade", "Cidade"], ["uf", "UF"]];

const SEXOS = ["Feminino", "Masculino", "Prefiro não informar"];
const up = (k, v, type) => (type === "email" || /email/i.test(k) ? v : String(v ?? "").toUpperCase());

const REGIMES = ["Comunhão parcial de bens", "Comunhão universal de bens", "Separação total de bens", "Participação final nos aquestos"];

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
    <input type={type || "text"} className="h-11 w-full rounded-lg border bg-white px-3" value={obj?.[k] || ""} onChange={(e) => set(k, mask ? mask(e.target.value) : up(k, e.target.value, type))} data-testid={tid} />
  );
  return <div className="block text-sm"><span className="mb-1 block text-xs font-semibold text-slate-600">{l}</span>{campo}</div>;
}

export default function PublicAutocadastro() {
  const { token } = useParams();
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
  const casado = ["Casado(a)", "União estável"].includes(p.estado_civil);
  const subir = async (files) => {
    if (!files.length) return;
    const fd = new FormData(); [...files].forEach((f) => fd.append("files", f));
    setBusy(true);
    try { const { data } = await api.post(`/public/autocadastro/${token}/documentos`, fd); setDocs((x) => [...x, ...data]); } catch (x) { setErro(""); alert(errMsg(x)); } finally { setBusy(false); }
  };
  const enviar = async () => {
    setBusy(true);
    try {
      await api.post(`/public/autocadastro/${token}`, { dados: { ...p, doc_numero: digits(p.doc_numero), whatsapp: digits(p.whatsapp), recado1_numero: digits(p.recado1_numero), conjuge: casado ? { ...c, cpf: digits(c.cpf) } : null, endereco: { ...e, cep: digits(e.cep) } }, aceite_lgpd: lgpd, aceite_mensagens: msgs, site, aberto_em: info.aberto_em });
      setOk(true);
    } catch (x) { alert(errMsg(x)); } finally { setBusy(false); }
  };
  const shell = (children) => <div className="flex min-h-screen flex-col bg-[#f6f5f0]" data-testid="autocadastro-page"><PublicHeader /><main className="mx-auto w-full max-w-xl flex-1 px-4 py-6">{children}</main><PublicFooter /></div>;
  if (erro) return shell(<div className="rounded-2xl border bg-white p-6 text-center" data-testid="autocadastro-expirado"><p className="font-display text-xl font-bold">Link expirado – fale com seu corretor</p></div>);
  if (ok) return shell(<div className="rounded-2xl border bg-white p-6 text-center" data-testid="autocadastro-enviado"><CheckCircle2 className="mx-auto h-12 w-12 text-emerald-600" /><p className="mt-3 font-display text-xl font-bold">Cadastro enviado!</p><p className="text-sm text-muted-foreground">Seu corretor vai conferir e entrar em contato.</p></div>);
  if (!info) return shell(<p className="text-center text-sm">Carregando…</p>);
  return shell(
    <div className="space-y-5">
      <div><h1 className="font-display text-2xl font-bold">Seu cadastro</h1><p className="text-sm text-muted-foreground">Corretor: {info.corretor}</p></div>
      {info.motivo_devolucao && <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900" data-testid="autocadastro-motivo">Ajuste solicitado: {info.motivo_devolucao}</p>}
      <section className="space-y-3 rounded-2xl border bg-white p-4"><h2 className="font-semibold">Dados pessoais</h2>
        {PESSOAIS.map((d) => <Campo key={d[0]} def={d} obj={p} set={sp} prefix="p" />)}
        <label className="block text-sm"><span className="mb-1 block text-xs font-semibold text-slate-600">Estado civil</span>
          <select className="h-11 w-full rounded-lg border bg-white px-3" value={p.estado_civil || ""} onChange={(ev) => sp("estado_civil", ev.target.value)} data-testid="auto-p-estado_civil"><option value="">Selecione…</option>{EC.map((x) => <option key={x}>{x}</option>)}</select></label>
        {casado && <Campo def={["regime_casamento", "Regime de casamento"]} obj={p} set={sp} prefix="p" />}
      </section>
      {casado && <section className="space-y-3 rounded-2xl border bg-white p-4" data-testid="auto-conjuge"><h2 className="font-semibold">Cônjuge / 2º proponente (obrigatório)</h2>{CONJ.map((d) => <Campo key={d[0]} def={d} obj={c} set={(k, v) => setC((x) => ({ ...x, [k]: v }))} prefix="c" />)}</section>}
      <section className="space-y-3 rounded-2xl border bg-white p-4"><h2 className="font-semibold">Endereço</h2>{END.map((d) => <Campo key={d[0]} def={d} obj={e} set={setEnd} prefix="e" />)}</section>
      <section className="space-y-2 rounded-2xl border bg-white p-4"><h2 className="font-semibold">Documentos (opcional)</h2>
        <p className="text-xs text-muted-foreground">Envie fotos ou PDFs (CNH/RG, CPF, comprovante de endereço, certidão). Até 10MB cada.</p>
        <label className={`inline-flex cursor-pointer items-center gap-2 rounded-full bg-primary px-4 py-2 text-sm font-semibold text-white ${busy ? "opacity-60" : ""}`}><Upload className="h-4 w-4" />Enviar arquivos
          <input type="file" multiple accept="image/*,application/pdf" className="hidden" onChange={(ev) => { subir(ev.target.files); ev.target.value = ""; }} data-testid="auto-docs-input" /></label>
        {docs.map((d) => <p key={d.id} className="text-xs" data-testid={`auto-doc-${d.id}`}>✓ {d.filename}</p>)}
      </section>
      <input className="hidden" tabIndex={-1} autoComplete="off" value={site} onChange={(ev) => setSite(ev.target.value)} aria-hidden="true" />
      <label className="flex items-start gap-2 text-sm"><Checkbox checked={lgpd} onCheckedChange={(v) => setLgpd(!!v)} data-testid="auto-lgpd" />Li e aceito a <a href="/privacidade" target="_blank" className="text-primary underline">Política de Privacidade</a> (LGPD).</label>
      <label className="flex items-start gap-2 text-sm"><Checkbox checked={msgs} onCheckedChange={(v) => setMsgs(!!v)} data-testid="auto-mensagens" />Aceito receber mensagens da LUH Imóveis.</label>
      <Button className="h-12 w-full rounded-full" disabled={!lgpd || busy} onClick={enviar} data-testid="auto-enviar-btn">Enviar cadastro</Button>
    </div>
  );
}
