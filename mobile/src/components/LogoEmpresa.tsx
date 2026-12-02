import { comMarca } from "@/src/marca";
import { useState } from "react";
import { Alert, Platform, StyleSheet, Text, View } from "react-native";
import { Image } from "expo-image";
import * as ImagePicker from "expo-image-picker";
import * as DocumentPicker from "expo-document-picker";
import { fetch as expoFetch } from "expo/fetch";
import { api, errMsg, fileUrl, upload } from "@/src/api";
import { C } from "@/src/theme";
import { Btn, P, s } from "@/src/ui";
import { toast } from "@/src/toast";

const TIPOS = ["image/png", "image/jpeg", "image/webp"];
const MAX = 3 * 1024 * 1024;
const ERRO = "Formato não aceito. Envie PNG, JPG ou WEBP de até 3 MB.";
const EXT: Record<string, string> = { png: "image/png", jpg: "image/jpeg", jpeg: "image/jpeg", webp: "image/webp" };

type Pick = { uri: string; name: string; mimeType?: string; size?: number };

function origem(): Promise<"gallery" | "file" | null> {
  if (Platform.OS === "web") return Promise.resolve("file");
  return new Promise((res) => Alert.alert(comMarca("Logotipo da LUH Imóveis"), "Escolha de onde vem a imagem", [
    { text: "Galeria", onPress: () => res("gallery") },
    { text: "Arquivo", onPress: () => res("file") },
    { text: "Cancelar", style: "cancel", onPress: () => res(null) },
  ], { cancelable: true, onDismiss: () => res(null) }));
}

async function escolher(): Promise<Pick | null> {
  const src = await origem();
  if (src === "gallery") {
    const r = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ["images"], quality: 1 });
    if (r.canceled) return null;
    const a = r.assets[0];
    return { uri: a.uri, name: a.fileName || `logotipo_${Date.now()}.png`, mimeType: a.mimeType, size: a.fileSize };
  }
  if (src === "file") {
    const r = await DocumentPicker.getDocumentAsync({ type: TIPOS, copyToCacheDirectory: true });
    if (r.canceled) return null;
    const a = r.assets[0];
    return { uri: a.uri, name: a.name, mimeType: a.mimeType || undefined, size: a.size };
  }
  return null;
}

/** PNG/JPG/WEBP até 3 MB (o tipo vem do seletor ou da extensão; o tamanho é medido se o seletor não informar). */
async function valido(f: Pick): Promise<string | null> {
  const mime = (f.mimeType || EXT[(f.name.split(".").pop() || "").toLowerCase()] || "").toLowerCase();
  if (!TIPOS.includes(mime === "image/jpg" ? "image/jpeg" : mime)) return null;
  let size = f.size;
  if (size == null) size = (await (Platform.OS === "web" ? fetch(f.uri) : expoFetch(f.uri)).then((r) => r.blob())).size;
  return size > 0 && size <= MAX ? (mime === "image/jpg" ? "image/jpeg" : mime) : null;
}

export function LogoEmpresa({ logoId, onChange }: { logoId?: string | null; onChange: () => void }) {
  const [busy, setBusy] = useState(false);
  const [erro, setErro] = useState("");
  const enviar = async () => {
    try {
      const f = await escolher();
      if (!f) return;
      const mime = await valido(f);
      if (!mime) { setErro(ERRO); toast.error(ERRO); return; }
      setErro(""); setBusy(true);
      await upload("/settings/company/logo", { uri: f.uri, name: f.name, mimeType: mime });
      toast.success("Logotipo enviado — já sai nas simulações e propostas impressos");
      onChange();
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const remover = async () => {
    setBusy(true);
    try { await api.del("/settings/company/logo"); setErro(""); toast.success("Logotipo removido"); onChange(); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <View style={st.card} testID="company-logo-card">
      <Text style={s.bold}>{comMarca("Logotipo da LUH Imóveis")}</Text>
      <P muted>Sai no topo das simulações impressas (Imprimir/PDF e link do cliente) e dos documentos gerados da proposta (pré-contrato e registro de assinaturas). PNG, JPG ou WEBP, até 3 MB; fundo transparente fica melhor.</P>
      {logoId
        ? <Image key={logoId} source={{ uri: fileUrl(logoId) }} style={st.logo} contentFit="contain" testID="company-logo-preview" accessibilityLabel="Logotipo LUH" />
        : <Text style={st.vazio} testID="company-logo-vazio">Nenhum logotipo enviado</Text>}
      {!!erro && <Text style={st.erro} testID="company-logo-erro">{erro}</Text>}
      <View style={s.row}>
        <Btn small variant="outline" label={logoId ? "Trocar logotipo" : "Enviar logotipo"} onPress={enviar} loading={busy} testID="company-logo-enviar" />
        {!!logoId && <Btn small variant="ghost" label="Remover" onPress={remover} disabled={busy} testID="company-logo-remover" />}
      </View>
    </View>
  );
}

const st = StyleSheet.create({
  card: { gap: 10, padding: 16, borderRadius: 14, borderWidth: 1, borderStyle: "dashed", borderColor: C.borderStrong },
  logo: { width: 220, height: 64, borderRadius: 6, borderWidth: 1, borderColor: C.border, backgroundColor: "#FFFFFF", padding: 4 },
  vazio: { fontSize: 14, color: C.muted },
  erro: { fontSize: 13, color: C.error, backgroundColor: C.errorSoft, padding: 10, borderRadius: 8 },
});
