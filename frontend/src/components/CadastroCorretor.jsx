import { useEffect, useState } from "react";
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
});

export function ProdutoResumo({ produto, produtos }) {
  if (!produto || produto.modo !== "focado") return <span data-testid="produto-resumo">Todos os produtos</span>;
  return <span data-testid="produto-resumo">Focado: {produto.itens.map((i) => produtos.find((p) => p.id === i)?.nome || i).join(", ")}</span>;
}

export default function CadastroCorretor({ user, onSave, submitLabel = "Salvar cadastro", sdr = user?.role === "SDR" }) {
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
    try { await onSave({ ...f, cpf: digits(f.cpf), phone: f.phone }); } catch (err) { toast.error(errMsg(err)); }
    setBusy(false);
  };
  return (
    <div className="space-y-5" data-testid="cadastro-corretor-form">
      <div className="grid gap-3 sm:grid-cols-2">
        <TextField className="sm:col-span-2" label="Nome completo" value={f.name} onChange={s("name")} testid="cad-name" />
        <TextField label="CPF" value={f.cpf} onChange={(v) => s("cpf")(maskCPF(v))} testid="cad-cpf" />
        <DateField label="Data de nascimento" value={f.birth_date} onChange={s("birth_date")} max={new Date().toISOString().slice(0, 10)} testid="cad-birth" />
        <TextField label="WhatsApp" value={f.phone} onChange={(v) => s("phone")(maskPhone(v))} testid="cad-phone" />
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
      <Button className="rounded-full" onClick={submit} disabled={busy} data-testid="cad-submit-btn">{busy ? "Salvando…" : submitLabel}</Button>
    </div>
  );
}
