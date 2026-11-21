import { Text, View } from "react-native";
import { BadgeCheck, AlertTriangle } from "lucide-react-native";
import { digits, maskCPF, maskDoc } from "@/src/format";
import { C } from "@/src/theme";
import { Btn, Input, Select, s } from "@/src/ui";

export const PIX_TIPOS = [["cpf", "CPF"], ["cnpj", "CNPJ"], ["email", "E-mail"], ["telefone", "Telefone"], ["aleatoria", "Aleatória"]].map(([value, label]) => ({ value, label }));
const norm = (x: any) => String(x || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toUpperCase().split(/\s+/).filter(Boolean).join(" ");
const dg = (x: any) => String(digits(x || "")).replace(/\D/g, "");

/** Estado do titular do Pix em relação ao cadastro: "ok" (mesmo titular), "diferente" ou "vazio". */
export function pixStatus(v: any, doc: any, nome: any) {
  const td = dg(v.titular_doc || (v.tipo === "cpf" ? v.chave : ""));
  if (!v.chave && !v.titular && !td) return "vazio";
  const docOk = !!dg(doc) && td === dg(doc) && (v.tipo !== "cpf" || dg(v.chave) === dg(doc));
  const nomeOk = !!norm(nome) && norm(v.titular) === norm(nome);
  return docOk && nomeOk ? "ok" : "diferente";
}
export const pixBloqueia = (v: any, doc: any, nome: any, isento?: boolean) => !isento && pixStatus(v, doc, nome) === "diferente";

const cpfOk = (c: string) => {
  if (c.length !== 11 || /^(\d)\1+$/.test(c)) return false;
  const dv = (n: number) => { let t = 0; for (let i = 0; i < n; i++) t += +c[i] * (n + 1 - i); const r = (t * 10) % 11; return r === 10 ? 0 : r; };
  return dv(9) === +c[9] && dv(10) === +c[10];
};
const cnpjOk = (c: string) => {
  if (c.length !== 14 || /^(\d)\1+$/.test(c)) return false;
  const dv = (n: number) => { let t = 0, p = n - 7; for (let i = 0; i < n; i++) { t += +c[i] * p--; if (p < 2) p = 9; } const r = t % 11; return r < 2 ? 0 : 11 - r; };
  return dv(12) === +c[12] && dv(13) === +c[13];
};
/** Formato da chave conforme o tipo; retorna a mensagem de erro ou "". */
export function pixErro(v: any) {
  const k = String(v.chave || "").trim(), d = dg(k), tel = d.replace(/^55/, "");
  if (!k) return "";
  if (v.tipo === "cpf" && !cpfOk(d)) return "CPF inválido";
  if (v.tipo === "cnpj" && !cnpjOk(d)) return "CNPJ inválido";
  if (v.tipo === "email" && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(k)) return "E-mail inválido";
  if (v.tipo === "telefone" && !(tel.length >= 10 && tel.length <= 11)) return "Telefone inválido (use +55 DDD número)";
  if (v.tipo === "aleatoria" && !/^[0-9a-f]{8}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{12}$/i.test(k)) return "Chave aleatória inválida (32 caracteres, 8-4-4-4-12)";
  return "";
}

/** Campos "Dados do Pix" com "Usar meu CPF" / "Usar meu nome", selo de confirmação e aviso de titular diferente. */
export function PixCampos({ v, set, doc, nome, isento, prefix = "pix" }: { v: any; set: (p: any) => void; doc: any; nome: any; isento?: boolean; prefix?: string }) {
  const st = pixStatus(v, doc, nome);
  const pj = dg(doc).length === 14;
  return (
    <View style={{ gap: 10 }} testID={`${prefix}-campos`}>
      <Select label="Tipo da chave" value={v.tipo || "cpf"} allowEmpty={false} options={PIX_TIPOS} onChange={(x) => set({ tipo: x })} testID={`${prefix}-tipo`} />
      <Input label="Chave Pix" value={(v.tipo || "cpf") === "cpf" ? maskCPF(v.chave || "") : v.chave || ""} onChange={(x) => set({ chave: (v.tipo || "cpf") === "cpf" ? dg(x).slice(0, 11) : x })} keyboardType={(v.tipo || "cpf") === "cpf" ? "number-pad" : "default"} placeholder={(v.tipo || "cpf") === "cpf" ? "000.000.000-00" : undefined} autoCapitalize="none" testID={`${prefix}-chave`} />
      {!!pixErro(v) && <Text style={[s.p, s.bold, { color: C.error }]} testID={`${prefix}-chave-erro`}>{pixErro(v)}</Text>}
      <Btn small variant="outline" label={`Usar meu ${pj ? "CNPJ" : "CPF"}`} disabled={!dg(doc)} onPress={() => set({ tipo: pj ? "cnpj" : "cpf", chave: dg(doc), titular_doc: dg(doc) })} testID={`${prefix}-usar-cpf`} style={{ alignSelf: "flex-start" }} />
      <Input label="Nome do titular" value={v.titular || ""} onChange={(x) => set({ titular: x })} testID={`${prefix}-titular`} />
      <Btn small variant="outline" label="Usar meu nome" disabled={!nome} onPress={() => set({ titular: String(nome || "").trim() })} testID={`${prefix}-usar-nome`} style={{ alignSelf: "flex-start" }} />
      <Input label="CPF/CNPJ do titular" value={maskDoc(v.titular_doc || "")} keyboardType="number-pad" placeholder="000.000.000-00" onChange={(x) => set({ titular_doc: dg(x).slice(0, 14) })} testID={`${prefix}-titular-doc`} />
      {st === "ok" && <View style={s.row} testID={`${prefix}-confirmado`}><BadgeCheck size={16} color={C.success} /><Text style={[s.p, s.bold, { color: C.success }]}>Confirmado – mesmo titular do cadastro</Text></View>}
      {st === "diferente" && <View style={s.row} testID={`${prefix}-aviso-titular`}><AlertTriangle size={16} color={isento ? C.warning : C.error} /><Text style={[s.p, s.flex, { color: isento ? C.warning : C.error }]}>O titular do Pix deve ser o próprio cadastrado{isento ? " (liberado: pessoa jurídica ou autorização do gerente master)" : ""}</Text></View>}
    </View>
  );
}
