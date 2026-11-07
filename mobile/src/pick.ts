import { Alert, Platform } from "react-native";
import * as ImagePicker from "expo-image-picker";
import * as DocumentPicker from "expo-document-picker";
import type { LocalFile } from "@/src/utils/upload";

type Src = "camera" | "gallery" | "file";

function chooseSource(allowPdf: boolean): Promise<Src | null> {
  if (Platform.OS === "web") return Promise.resolve(allowPdf ? "file" : "gallery");
  return new Promise((res) => {
    const btns: any[] = [
      { text: "Tirar foto", onPress: () => res("camera") },
      { text: "Galeria", onPress: () => res("gallery") },
    ];
    if (allowPdf) btns.push({ text: "Arquivo (PDF)", onPress: () => res("file") });
    btns.push({ text: "Cancelar", style: "cancel", onPress: () => res(null) });
    Alert.alert("Enviar documento", "Escolha de onde vem o arquivo", btns, { cancelable: true, onDismiss: () => res(null) });
  });
}

const fromAsset = (a: ImagePicker.ImagePickerAsset): LocalFile => ({ uri: a.uri, name: a.fileName || `foto_${Date.now()}.jpg`, mimeType: a.mimeType || "image/jpeg" });

/** Câmera, galeria ou arquivo (PDF). Retorna null se cancelado. */
export async function pickFile(opts: { pdf?: boolean; accept?: string[] } = {}): Promise<LocalFile | null> {
  const src = await chooseSource(opts.pdf !== false);
  if (!src) return null;
  if (src === "camera") {
    const p = await ImagePicker.requestCameraPermissionsAsync();
    if (!p.granted) throw new Error("Permissão da câmera negada");
    const r = await ImagePicker.launchCameraAsync({ quality: 0.7, mediaTypes: ["images"] });
    return r.canceled ? null : fromAsset(r.assets[0]);
  }
  if (src === "gallery") {
    const r = await ImagePicker.launchImageLibraryAsync({ quality: 0.7, mediaTypes: ["images"] });
    return r.canceled ? null : fromAsset(r.assets[0]);
  }
  const r = await DocumentPicker.getDocumentAsync({ type: opts.accept || ["application/pdf", "image/*"], copyToCacheDirectory: true });
  if (r.canceled) return null;
  const a = r.assets[0];
  return { uri: a.uri, name: a.name, mimeType: a.mimeType || undefined };
}

export async function pickImages(): Promise<LocalFile[]> {
  const r = await ImagePicker.launchImageLibraryAsync({ quality: 0.7, mediaTypes: ["images"], allowsMultipleSelection: true });
  return r.canceled ? [] : r.assets.map(fromAsset);
}

export async function pickDocument(accept: string[]): Promise<LocalFile | null> {
  const r = await DocumentPicker.getDocumentAsync({ type: accept, copyToCacheDirectory: true });
  if (r.canceled) return null;
  const a = r.assets[0];
  return { uri: a.uri, name: a.name, mimeType: a.mimeType || undefined };
}

export async function takePhoto(): Promise<LocalFile | null> {
  const p = await ImagePicker.requestCameraPermissionsAsync();
  if (!p.granted) throw new Error("Permissão da câmera negada");
  const r = await ImagePicker.launchCameraAsync({ quality: 0.7, mediaTypes: ["images"] });
  return r.canceled ? null : fromAsset(r.assets[0]);
}

export async function pickDocuments(accept: string[]): Promise<LocalFile[]> {
  const r = await DocumentPicker.getDocumentAsync({ type: accept, copyToCacheDirectory: true, multiple: true });
  return r.canceled ? [] : r.assets.map((a) => ({ uri: a.uri, name: a.name, mimeType: a.mimeType || undefined }));
}
