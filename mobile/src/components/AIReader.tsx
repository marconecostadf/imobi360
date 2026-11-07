import { useState } from "react";
import { View } from "react-native";
import { Image } from "expo-image";
import { ScanLine, Upload } from "lucide-react-native";
import { errMsg, upload } from "@/src/api";
import { pickFile } from "@/src/pick";
import { C } from "@/src/theme";
import { Btn, Card, H, Input, P, Select, Sheet, s } from "@/src/ui";
import { toast } from "@/src/toast";

export const DOCS = ["RG/CNH", "CPF", "Comprovante de residência", "Certidão de casamento", "Declaração de união estável", "Certidão de casamento com averbação", "Certidão de nascimento", "Comprovante de renda"];
const toISO = (v: string) => (/^\d{2}\/\d{2}\/\d{4}$/.test(v || "") ? `${v.slice(6)}-${v.slice(3, 5)}-${v.slice(0, 2)}` : v);

export function mapExtracted(tipo: string, d: any) {
  if (tipo === "RG/CNH" || tipo === "CPF") {
    const sexo = d.sexo === "M" ? "Masculino" : d.sexo === "F" ? "Feminino" : undefined;
    return { p: { nome: d.nome, doc_numero: d.cpf, rg: d.rg, orgao_expedidor: d.orgao_expedidor, data_nascimento: toISO(d.data_nascimento), naturalidade_cidade: d.naturalidade_cidade, naturalidade_uf: d.naturalidade_uf, sexo } };
  }
  if (tipo === "Comprovante de residência") return { e: { cep: d.cep, logradouro: d.logradouro, numero: d.numero, complemento: d.complemento, bairro: d.bairro, cidade: d.cidade, uf: d.uf } };
  if (tipo === "Certidão de casamento") return { c: { nome: d.conjuge2_nome, cpf: d.conjuge2_cpf, data_nascimento: toISO(d.conjuge2_data_nascimento), regime_casamento: d.regime_casamento, naturalidade_cidade: d.conjuge2_naturalidade_cidade, naturalidade_uf: d.conjuge2_naturalidade_uf }, p: { regime_casamento: d.regime_casamento, estado_civil: "Casado(a)" } };
  if (tipo === "Comprovante de renda") return { p: { profissao: d.profissao, renda: d.renda_mensal } };
  return {};
}

/** Leitura de documento por IA (Claude) com tela de conferência — nada é aplicado sem confirmação. */
export function AIReader({ onApply }: { onApply: (m: any, res: any) => void }) {
  const [tipo, setTipo] = useState("RG/CNH");
  const [busy, setBusy] = useState(false);
  const [res, setRes] = useState<any>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const run = async () => {
    try {
      const f = await pickFile();
      if (!f) return;
      setPreview(f.uri);
      setBusy(true);
      const data = await upload("/ai/ler-documento", f, { tipo });
      setRes({ ...data, editable: { ...data.dados } });
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <Card style={{ borderColor: "#A7F3D0", backgroundColor: C.brandTertiary }} testID="ai-reader-card">
      <View style={s.row}><ScanLine size={18} color={C.success} /><H>Leitura de documento por IA</H></View>
      <P muted>Tire a foto na hora ou envie um PDF. Você confere tudo antes de aplicar.</P>
      <Select label="Tipo" value={tipo} onChange={setTipo} options={DOCS} allowEmpty={false} testID="ai-doc-tipo-select" />
      <Btn label={busy ? "Lendo…" : "Fotografar / enviar documento"} loading={busy} icon={<Upload size={18} color={C.onBrandPrimary} />} onPress={run} testID="ai-doc-upload-btn" />
      <Sheet visible={!!res} onClose={() => setRes(null)} title={`Conferência — ${res?.tipo || ""}`} testID="ai-review-dialog">
        {res?.content_type?.startsWith("image/") && preview && <Image source={{ uri: preview }} style={{ width: "100%", height: 220, borderRadius: 12, backgroundColor: C.surfaceTertiary }} contentFit="contain" />}
        {res && !res.content_type?.startsWith("image/") && <P muted>Documento PDF enviado: {res.filename}</P>}
        {res && Object.entries(res.editable).map(([k, v]: any) => (
          <Input key={k} label={k.replaceAll("_", " ")} value={v ?? ""} onChange={(nv) => setRes((r: any) => ({ ...r, editable: { ...r.editable, [k]: nv } }))} testID={`ai-field-${k}`} />
        ))}
        <View style={s.row}>
          <Btn style={s.flex} variant="outline" label="Descartar" onPress={() => setRes(null)} testID="ai-discard-btn" />
          <Btn style={s.flex} label="Aplicar ao cadastro" onPress={() => { onApply(mapExtracted(res.tipo, res.editable), res); setRes(null); }} testID="ai-apply-btn" />
        </View>
      </Sheet>
    </Card>
  );
}
