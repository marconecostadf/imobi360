import { BadgeCheck, AlertTriangle } from "lucide-react";
import { digits, maskCPF, maskDoc, validCPF } from "@/lib/api";
import { TextField, NativeSelect } from "@/components/Kit";
import { Button } from "@/components/ui/button";

export const PIX_TIPOS = [["cpf", "CPF"], ["cnpj", "CNPJ"], ["email", "E-mail"], ["telefone", "Telefone"], ["aleatoria", "Aleatória"]];
const validCNPJ = (c) => {
  if (c.length !== 14 || /^(\d)\1+$/.test(c)) return false;
  const dv = (n) => { let s = 0, p = n - 7; for (let i = 0; i < n; i++) { s += +c[i] * p--; if (p < 2) p = 9; } const r = s % 11; return r < 2 ? 0 : 11 - r; };
  return dv(12) === +c[12] && dv(13) === +c[13];
};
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

/** Formato da chave conforme o tipo; retorna a mensagem de erro ou "". */
export function pixErro(v) {
  const k = (v.chave || "").trim(), d = digits(k);
  if (!k) return "";
  if (v.tipo === "cpf" && !validCPF(d)) return "CPF inválido";
  if (v.tipo === "cnpj" && !validCNPJ(d)) return "CNPJ inválido";
  if (v.tipo === "email" && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(k)) return "E-mail inválido";
  if (v.tipo === "telefone" && !(d.replace(/^55/, "").length >= 10 && d.replace(/^55/, "").length <= 11)) return "Telefone inválido (use +55 DDD número)";
  if (v.tipo === "aleatoria" && !/^[0-9a-f]{8}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{12}$/i.test(k)) return "Chave aleatória inválida (32 caracteres, 8-4-4-4-12)";
  return "";
}

/** Campos "Dados do Pix" com "Usar meu CPF" / "Usar meu nome", selo de confirmação e aviso de titular diferente. */
export function PixCampos({ v, set, doc, nome, isento, prefix = "pix", docLabel = "CPF" }) {
  const st = pixStatus(v, doc, nome);
  const usarCpf = () => set({ tipo: digits(doc).length === 14 ? "cnpj" : "cpf", chave: digits(doc), titular_doc: digits(doc) });
  return (
    <div className="space-y-3" data-testid={`${prefix}-campos`}>
      <div className="grid gap-3 sm:grid-cols-2 [&>*]:min-w-0 [&_select]:w-full [&_select]:min-w-0">
        <NativeSelect className="self-end" label="Tipo da chave" value={v.tipo || "cpf"} onChange={(x) => set({ tipo: x || "cpf" })} placeholder="Tipo da chave" options={PIX_TIPOS.map(([value, label]) => ({ value, label }))} testid={`${prefix}-tipo`} />
        <div className="flex items-end gap-2">
          <div className="flex-1">
            <TextField label="Chave Pix" value={(v.tipo || "cpf") === "cpf" ? maskCPF(v.chave || "") : v.chave} onChange={(x) => set({ chave: (v.tipo || "cpf") === "cpf" ? digits(x).slice(0, 11) : x })} inputMode={(v.tipo || "cpf") === "cpf" ? "numeric" : undefined} placeholder={(v.tipo || "cpf") === "cpf" ? "000.000.000-00" : undefined} testid={`${prefix}-chave`} />
            {pixErro(v) && <p className="mt-1 text-xs font-semibold text-red-700" data-testid={`${prefix}-chave-erro`}>{pixErro(v)}</p>}
          </div>
          <Button type="button" size="sm" variant="outline" className="mb-0.5 shrink-0" disabled={!digits(doc)} onClick={usarCpf} data-testid={`${prefix}-usar-cpf`}>Usar meu {digits(doc).length === 14 ? "CNPJ" : docLabel}</Button>
        </div>
        <div className="flex items-end gap-2">
          <TextField className="flex-1" label="Nome do titular" value={v.titular} onChange={(x) => set({ titular: x })} testid={`${prefix}-titular`} />
          <Button type="button" size="sm" variant="outline" className="mb-0.5 shrink-0" disabled={!nome} onClick={() => set({ titular: (nome || "").trim() })} data-testid={`${prefix}-usar-nome`}>Usar meu nome</Button>
        </div>
        <TextField label="CPF/CNPJ do titular" value={maskDoc(v.titular_doc || "")} onChange={(x) => set({ titular_doc: digits(x).slice(0, 14) })} inputMode="numeric" placeholder="000.000.000-00" testid={`${prefix}-titular-doc`} />
      </div>
      {st === "ok" && <p className="flex items-center gap-1 text-sm font-semibold text-emerald-700" data-testid={`${prefix}-confirmado`}><BadgeCheck className="h-4 w-4" />Confirmado – mesmo titular do cadastro</p>}
      {st === "diferente" && <p className={`flex items-center gap-1 text-sm ${isento ? "text-amber-700" : "font-semibold text-red-700"}`} data-testid={`${prefix}-aviso-titular`}><AlertTriangle className="h-4 w-4" />O titular do Pix deve ser o próprio cadastrado{isento ? " (liberado: pessoa jurídica ou autorização do gerente master)" : ""}</p>}
    </div>
  );
}
