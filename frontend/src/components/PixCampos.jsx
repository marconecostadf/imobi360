import { BadgeCheck, AlertTriangle } from "lucide-react";
import { digits } from "@/lib/api";
import { TextField, NativeSelect } from "@/components/Kit";
import { Button } from "@/components/ui/button";

export const PIX_TIPOS = [["cpf", "CPF"], ["cnpj", "CNPJ"], ["email", "E-mail"], ["telefone", "Telefone"], ["aleatoria", "Aleatória"]];
const norm = (x) => (x || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toUpperCase().split(/\s+/).filter(Boolean).join(" ");

/** Estado do titular do Pix em relação ao cadastro: "ok" (mesmo titular), "diferente" ou "vazio". */
export function pixStatus(v, doc, nome) {
  const td = digits(v.titular_doc || (v.tipo === "cpf" ? v.chave : ""));
  if (!v.chave && !v.titular && !td) return "vazio";
  const docOk = !!digits(doc) && td === digits(doc) && (v.tipo !== "cpf" || digits(v.chave) === digits(doc));
  const nomeOk = !!norm(nome) && norm(v.titular) === norm(nome);
  return docOk && nomeOk ? "ok" : "diferente";
}
export const pixBloqueia = (v, doc, nome, isento) => !isento && pixStatus(v, doc, nome) === "diferente";

/** Campos "Dados do Pix" com "Usar meu CPF" / "Usar meu nome", selo de confirmação e aviso de titular diferente. */
export function PixCampos({ v, set, doc, nome, isento, prefix = "pix", docLabel = "CPF" }) {
  const st = pixStatus(v, doc, nome);
  const usarCpf = () => set({ tipo: digits(doc).length === 14 ? "cnpj" : "cpf", chave: digits(doc), titular_doc: digits(doc) });
  return (
    <div className="space-y-3" data-testid={`${prefix}-campos`}>
      <div className="grid gap-3 sm:grid-cols-2">
        <NativeSelect className="self-end" label="Tipo da chave" value={v.tipo || "cpf"} onChange={(x) => set({ tipo: x || "cpf" })} placeholder="Tipo da chave" options={PIX_TIPOS.map(([value, label]) => ({ value, label }))} testid={`${prefix}-tipo`} />
        <div className="flex items-end gap-2">
          <TextField className="flex-1" label="Chave Pix" value={v.chave} onChange={(x) => set({ chave: x })} testid={`${prefix}-chave`} />
          <Button type="button" size="sm" variant="outline" className="mb-0.5 shrink-0" disabled={!digits(doc)} onClick={usarCpf} data-testid={`${prefix}-usar-cpf`}>Usar meu {digits(doc).length === 14 ? "CNPJ" : docLabel}</Button>
        </div>
        <div className="flex items-end gap-2">
          <TextField className="flex-1" label="Nome do titular" value={v.titular} onChange={(x) => set({ titular: x })} testid={`${prefix}-titular`} />
          <Button type="button" size="sm" variant="outline" className="mb-0.5 shrink-0" disabled={!nome} onClick={() => set({ titular: (nome || "").trim() })} data-testid={`${prefix}-usar-nome`}>Usar meu nome</Button>
        </div>
        <TextField label="CPF/CNPJ do titular" value={v.titular_doc} onChange={(x) => set({ titular_doc: x })} testid={`${prefix}-titular-doc`} />
      </div>
      {st === "ok" && <p className="flex items-center gap-1 text-sm font-semibold text-emerald-700" data-testid={`${prefix}-confirmado`}><BadgeCheck className="h-4 w-4" />Confirmado – mesmo titular do cadastro</p>}
      {st === "diferente" && <p className={`flex items-center gap-1 text-sm ${isento ? "text-amber-700" : "font-semibold text-red-700"}`} data-testid={`${prefix}-aviso-titular`}><AlertTriangle className="h-4 w-4" />O titular do Pix deve ser o próprio cadastrado{isento ? " (liberado: pessoa jurídica ou autorização do gerente master)" : ""}</p>}
    </div>
  );
}
