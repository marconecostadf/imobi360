import { useEffect, useState } from "react";
import { Linking, Platform, Pressable, StyleSheet, Text, View } from "react-native";
import { Check } from "lucide-react-native";
import { api, BASE, errMsg, upload } from "@/src/api";
import { pickFile } from "@/src/pick";
import { C, F } from "@/src/theme";
import { toast } from "@/src/toast";
import { Btn, Chip, Input, Label, Select, s } from "@/src/ui";

const PIX_TIPOS = [["cpf", "CPF"], ["cnpj", "CNPJ"], ["email", "E-mail"], ["telefone", "Telefone"], ["aleatoria", "Aleatória"]].map(([value, label]) => ({ value, label }));
const abrir = (u: string) => (Platform.OS === "web" ? window.open(u, "_blank") : Linking.openURL(u));

export const extrasDe = (u: any) => ({ email: u.email || "", perfil_atendimento: u.perfil_atendimento || [], aceite_termos: !!u.termos_aceitos_em,
  pix: { tipo: u.pix?.tipo || "cpf", chave: u.pix?.chave || "", titular: u.pix?.titular || u.name || "", titular_doc: u.pix?.titular_doc || u.cpf || "" } });

/** Campos extras do primeiro acesso (web ExtrasPrimeiroAcesso): e-mail, perfil de atendimento, Pix do próprio titular, foto opcional, aceite. */
export function ExtrasPrimeiroAcesso({ f, setF, temFoto, onFoto }: { f: any; setF: (fn: (x: any) => any) => void; temFoto?: boolean; onFoto?: () => void }) {
  const [tipos, setTipos] = useState<string[]>([]);
  useEffect(() => { api.get("/me/cadastro-opcoes").then((r: any) => setTipos(r.tipos_imovel || [])).catch(() => {}); }, []);
  const px = (k: string) => (v: string) => setF((x) => ({ ...x, pix: { ...x.pix, [k]: v } }));
  const tog = (t: string) => setF((x) => ({ ...x, perfil_atendimento: x.perfil_atendimento.includes(t) ? x.perfil_atendimento.filter((i: string) => i !== t) : [...x.perfil_atendimento, t] }));
  const foto = async () => { try { const a = await pickFile({ pdf: false }); if (!a) return; await upload("/me/photo", a); toast.success("Foto enviada"); onFoto?.(); } catch (e) { toast.error(errMsg(e)); } };
  return (
    <View style={{ gap: 12 }}>
      <Input label="E-mail" value={f.email} onChange={(v) => setF((x) => ({ ...x, email: v }))} keyboardType="email-address" autoCapitalize="none" testID="cad-email" />
      <Label>Perfil de atendimento (tipos de imóvel que você atende)</Label>
      <View style={st.wrap} testID="cad-perfil-atendimento">{tipos.map((t) => <Chip key={t} label={t} active={f.perfil_atendimento.includes(t)} onPress={() => tog(t)} testID={`cad-perfil-${t}`} />)}</View>
      <Label>Chave Pix (recebimento de comissões — titular deve ser você)</Label>
      <View style={s.grid2}>
        <Select style={s.half} label="Tipo" value={f.pix.tipo} allowEmpty={false} options={PIX_TIPOS} onChange={px("tipo")} testID="cad-pix-tipo" />
        <Input style={s.half} label="Chave Pix" value={f.pix.chave} onChange={px("chave")} autoCapitalize="none" testID="cad-pix-chave" />
        <Input style={s.half} label="Nome do titular" value={f.pix.titular} onChange={px("titular")} testID="cad-pix-titular" />
        <Input style={s.half} label="CPF/CNPJ do titular" value={f.pix.titular_doc} onChange={px("titular_doc")} keyboardType="number-pad" testID="cad-pix-doc" />
      </View>
      <Btn small variant="outline" label={temFoto ? "Trocar foto (opcional)" : "Enviar foto (opcional)"} onPress={foto} testID="cad-foto-btn" style={{ alignSelf: "flex-start" }} />
      <Pressable style={st.termos} onPress={() => setF((x) => ({ ...x, aceite_termos: !x.aceite_termos }))} accessibilityRole="checkbox" accessibilityState={{ checked: f.aceite_termos }} testID="cad-termos-check">
        <View style={[st.chk, f.aceite_termos && st.chkOn]}>{f.aceite_termos && <Check size={14} color={C.onBrandPrimary} strokeWidth={3} />}</View>
        <Text style={[s.p, s.flex]}>Li e aceito os <Text style={st.link} onPress={() => abrir(`${BASE}/termos`)} testID="cad-termos-link">Termos de Uso</Text> e a <Text style={st.link} onPress={() => abrir(`${BASE}/privacidade`)} testID="cad-privacidade-link">Política de Privacidade (LGPD)</Text>.</Text>
      </Pressable>
    </View>
  );
}

const st = StyleSheet.create({
  wrap: { flexDirection: "row", flexWrap: "wrap", gap: 6 },
  termos: { flexDirection: "row", alignItems: "flex-start", gap: 10, minHeight: 44 },
  chk: { width: 22, height: 22, borderRadius: 6, borderWidth: 1.5, borderColor: C.borderStrong, alignItems: "center", justifyContent: "center", marginTop: 2 },
  chkOn: { backgroundColor: C.brandPrimary, borderColor: C.brandPrimary },
  link: { color: C.brandPrimary, textDecorationLine: "underline", fontFamily: F.bodyMed },
});
