import { useEffect, useState } from "react";
import { PhoneField } from "@/components/PhoneField";
import { toast } from "sonner";
import { api, errMsg, maskCPF, maskPhone, maskCEP, viaCep, digits, validCPF } from "@/lib/api";
import { TextField, Field } from "@/components/Kit";
import { DateField } from "@/components/Inputs";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";

export const useProdutos = () => {
  const [p, setP] = useState([]);
  useEffect(() => { api.get("/produtos").then((r) => setP(r.data)).catch(() => {}); }, []);
  return p;
};

const fromUser = (u) => ({
  name: u.name || "", cpf: maskCPF(u.cpf || ""), birth_date: u.birth_date || "", phone: maskPhone(u.phone || ""), creci: u.creci || "",
  endereco: { cep: maskCEP(u.endereco?.cep || ""), logradouro: "", numero: "", complemento: "", bairro: "", cidade: "", uf: "", ...(u.endereco || {}) },
  produto: u.produto || { modo: "todos", itens: [] },
  email: u.email || "", perfil_atendimento: u.perfil_atendimento || [], aceite_termos: !!u.termos_aceitos_em,
  pix: { tipo: u.pix?.tipo || "cpf", chave: u.pix?.chave || "", titular: u.pix?.titular || u.name || "", titular_doc: u.pix?.titular_doc || u.cpf || "" },
});
const PIX_TIPOS = [["cpf", "CPF"], ["cnpj", "CNPJ"], ["email", "E-mail"], ["telefone", "Telefone"], ["aleatoria", "Aleatória"]];

function ExtrasPrimeiroAcesso({ f, setF }) {
  const [tipos, setTipos] = useState([]);
  useEffect(() => { api.get("/me/cadastro-opcoes").then((r) => setTipos(r.data.tipos_imovel)).catch(() => {}); }, []);
  const px = (k) => (v) => setF((x) => ({ ...x, pix: { ...x.pix, [k]: v } }));
  const tog = (t) => setF((x) => ({ ...x, perfil_atendimento: x.perfil_atendimento.includes(t) ? x.perfil_atendimento.filter((i) => i !== t) : [...x.perfil_atendimento, t] }));
  return <>
    <TextField label="E-mail" value={f.email} onChange={(v) => setF((x) => ({ ...x, email: v }))} testid="cad-email" />
    <Field label="Perfil de atendimento (tipos de imóvel que você atende)">
      <div className="flex flex-wrap gap-3" data-testid="cad-perfil-atendimento">{tipos.map((t) => <label key={t} className="flex items-center gap-1 text-sm"><Checkbox checked={f.perfil_atendimento.includes(t)} onCheckedChange={() => tog(t)} data-testid={`cad-perfil-${t}`} />{t}</label>)}</div>
    </Field>
    <div>
      <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Chave Pix (recebimento de comissões — titular deve ser você)</p>
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Tipo<select value={f.pix.tipo} onChange={(e) => px("tipo")(e.target.value)} className="mt-1 block w-full rounded-md border px-2 py-2" data-testid="cad-pix-tipo">{PIX_TIPOS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></label>
        <TextField label="Chave Pix" value={f.pix.chave} onChange={px("chave")} testid="cad-pix-chave" />
        <TextField label="Nome do titular" value={f.pix.titular} onChange={px("titular")} testid="cad-pix-titular" />
        <TextField label="CPF/CNPJ do titular" value={f.pix.titular_doc} onChange={px("titular_doc")} testid="cad-pix-doc" />
      </div>
    </div>
    <label className="flex items-start gap-2 text-sm" data-testid="cad-termos">
      <Checkbox checked={f.aceite_termos} onCheckedChange={(v) => setF((x) => ({ ...x, aceite_termos: !!v }))} data-testid="cad-termos-check" />
      <span>Li e aceito os <a href="/termos" target="_blank" className="text-primary underline">Termos de Uso</a> e a <a href="/privacidade" target="_blank" className="text-primary underline">Política de Privacidade (LGPD)</a>.</span>
    </label>
  </>;
}

export function ProdutoResumo({ produto, produtos }) {
  if (!produto || produto.modo !== "focado") return <span data-testid="produto-resumo">Todos os produtos</span>;
  return <span data-testid="produto-resumo">Focado: {produto.itens.map((i) => produtos.find((p) => p.id === i)?.nome || i).join(", ")}</span>;
}

export default function CadastroCorretor({ user, onSave, submitLabel = "Salvar cadastro", sdr = user?.role === "SDR", primeiroAcesso = false }) {
  const produtos = useProdutos();
  const [f, setF] = useState(fromUser(user));
  const [busy, setBusy] = useState(false);
  const s = (k) => (v) => setF((x) => ({ ...x, [k]: v }));
  const e = (k) => async (v) => {
    const val = k === "cep" ? maskCEP(v) : v;
    setF((x) => ({ ...x, endereco: { ...x.endereco, [k]: val } }));
    if (k === "cep" && digits(val).length === 8) {
      const r = await viaCep(val).catch(() => null);
      if (r && !r.erro) setF((x) => ({ ...x, endereco: { ...x.endereco, logradouro: r.logradouro, bairro: r.bairro, cidade: r.localidade, uf: r.uf } }));
      else toast.error("CEP não encontrado");
    }
  };
  const toggle = (id) => setF((x) => ({ ...x, produto: { ...x.produto, itens: x.produto.itens.includes(id) ? x.produto.itens.filter((i) => i !== id) : [...x.produto.itens, id] } }));
  const submit = async () => {
    if (!validCPF(f.cpf)) return toast.error("CPF inválido");
    setBusy(true);
    const { email, perfil_atendimento, pix, aceite_termos, ...base } = f;
    try { await onSave({ ...base, cpf: digits(f.cpf), phone: f.phone, ...(primeiroAcesso ? { email, perfil_atendimento, pix, aceite_termos } : {}) }); } catch (err) { toast.error(errMsg(err)); }
    setBusy(false);
  };
  return (
    <div className="space-y-5" data-testid="cadastro-corretor-form">
      <div className="grid gap-3 sm:grid-cols-2">
        <TextField className="sm:col-span-2" label="Nome completo" value={f.name} onChange={s("name")} testid="cad-name" />
        <TextField label="CPF" value={f.cpf} onChange={(v) => s("cpf")(maskCPF(v))} testid="cad-cpf" />
        <DateField label="Data de nascimento" value={f.birth_date} onChange={s("birth_date")} max={new Date().toISOString().slice(0, 10)} testid="cad-birth" />
        <PhoneField label="WhatsApp" value={f.phone} onChange={s("phone")} testid="cad-phone" />
        {!sdr && <TextField label="CRECI" value={f.creci} onChange={s("creci")} testid="cad-creci" />}
      </div>
      <div>
        <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Endereço (CEP preenche automaticamente)</p>
        <div className="grid gap-3 sm:grid-cols-3">
          <TextField label="CEP" value={f.endereco.cep} onChange={e("cep")} testid="cad-cep" />
          <TextField className="sm:col-span-2" label="Logradouro" value={f.endereco.logradouro} onChange={e("logradouro")} testid="cad-logradouro" />
          <TextField label="Número" value={f.endereco.numero} onChange={e("numero")} testid="cad-numero" />
          <TextField label="Complemento" value={f.endereco.complemento} onChange={e("complemento")} testid="cad-complemento" />
          <TextField label="Bairro" value={f.endereco.bairro} onChange={e("bairro")} testid="cad-bairro" />
          <TextField label="Cidade" value={f.endereco.cidade} onChange={e("cidade")} testid="cad-cidade" />
          <TextField label="UF" value={f.endereco.uf} onChange={e("uf")} testid="cad-uf" />
        </div>
      </div>
      <Field label="Produto">
        <div className="flex gap-2">
          {[["todos", "Todos"], ["focado", "Focado"]].map(([k, l]) => (
            <button key={k} type="button" onClick={() => setF((x) => ({ ...x, produto: { ...x.produto, modo: k } }))} data-testid={`cad-produto-${k}`}
              className={`rounded-full border px-4 py-1.5 text-sm font-semibold transition-colors ${f.produto.modo === k ? "bg-primary text-white" : "bg-card hover:bg-secondary"}`}>{l}</button>
          ))}
        </div>
        {f.produto.modo === "focado" && (
          <div className="mt-3 grid gap-2 rounded-lg border p-3 sm:grid-cols-2" data-testid="cad-produtos-lista">
            {produtos.map((p) => (
              <label key={p.id} className="flex items-center gap-2 text-sm">
                <Checkbox checked={f.produto.itens.includes(p.id)} onCheckedChange={() => toggle(p.id)} data-testid={`cad-produto-item-${p.id}`} />{p.nome}
              </label>
            ))}
          </div>
        )}
      </Field>
      {primeiroAcesso && <ExtrasPrimeiroAcesso f={f} setF={setF} />}
      <Button className="rounded-full" onClick={submit} disabled={busy} data-testid="cad-submit-btn">{busy ? "Salvando…" : submitLabel}</Button>
    </div>
  );
}
