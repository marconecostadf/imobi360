import { Text, View } from "react-native";
import { BadgeCheck, AlertTriangle } from "lucide-react-native";
import { digits } from "@/src/format";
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

/** Campos "Dados do Pix" com "Usar meu CPF" / "Usar meu nome", selo de confirmação e aviso de titular diferente. */
export function PixCampos({ v, set, doc, nome, isento, prefix = "pix" }: { v: any; set: (p: any) => void; doc: any; nome: any; isento?: boolean; prefix?: string }) {
  const st = pixStatus(v, doc, nome);
  const pj = dg(doc).length === 14;
  return (
    <View style={{ gap: 10 }} testID={`${prefix}-campos`}>
      <Select label="Tipo da chave" value={v.tipo || "cpf"} allowEmpty={false} options={PIX_TIPOS} onChange={(x) => set({ tipo: x })} testID={`${prefix}-tipo`} />
      <Input label="Chave Pix" value={v.chave || ""} onChange={(x) => set({ chave: x })} autoCapitalize="none" testID={`${prefix}-chave`} />
      <Btn small variant="outline" label={`Usar meu ${pj ? "CNPJ" : "CPF"}`} disabled={!dg(doc)} onPress={() => set({ tipo: pj ? "cnpj" : "cpf", chave: dg(doc), titular_doc: dg(doc) })} testID={`${prefix}-usar-cpf`} style={{ alignSelf: "flex-start" }} />
      <Input label="Nome do titular" value={v.titular || ""} onChange={(x) => set({ titular: x })} testID={`${prefix}-titular`} />
      <Btn small variant="outline" label="Usar meu nome" disabled={!nome} onPress={() => set({ titular: String(nome || "").trim() })} testID={`${prefix}-usar-nome`} style={{ alignSelf: "flex-start" }} />
      <Input label="CPF/CNPJ do titular" value={v.titular_doc || ""} keyboardType="number-pad" onChange={(x) => set({ titular_doc: x })} testID={`${prefix}-titular-doc`} />
      {st === "ok" && <View style={s.row} testID={`${prefix}-confirmado`}><BadgeCheck size={16} color={C.success} /><Text style={[s.p, s.bold, { color: C.success }]}>Confirmado – mesmo titular do cadastro</Text></View>}
      {st === "diferente" && <View style={s.row} testID={`${prefix}-aviso-titular`}><AlertTriangle size={16} color={isento ? C.warning : C.error} /><Text style={[s.p, s.flex, { color: isento ? C.warning : C.error }]}>O titular do Pix deve ser o próprio cadastrado{isento ? " (liberado: pessoa jurídica ou autorização do gerente master)" : ""}</Text></View>}
    </View>
  );
}
