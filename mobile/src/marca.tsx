import { useEffect, useState } from "react";
import { AppState, Image, StyleSheet, Text, View } from "react-native";
import { BASE, api } from "@/src/api";
import { C, F } from "@/src/theme";

/** Identidade visual (Configurações): logo principal, logo para fundo escuro e ícone — cache único como no web Marca.jsx. */
let cache: any = null;
let lidoEm = 0;
const subs = new Set<(d: any) => void>();
let imob = "";
export const setImobMarca = (tid?: string) => { if (tid && tid !== imob) { imob = tid; recarregarIdentidade().catch(() => {}); } };
const qImob = () => (imob ? `&imob=${imob}` : "");
export const recarregarIdentidade = () => api.get(`/public/identidade?t=${Date.now()}${qImob()}`).then((d: any) => { cache = d; lidoEm = Date.now(); subs.forEach((f) => f(d)); return d; });
// Renova a logo ao voltar para o app (o Android mantém o app em memória por dias)
AppState.addEventListener("change", (s) => { if (s === "active" && Date.now() - lidoEm > 30000) recarregarIdentidade().catch(() => {}); });
export const marcaNome = () => cache?.nome || "LUH Imóveis";
export const comMarca = (txt: string, nome?: string) => { const n = nome || marcaNome(); return txt.replace(/LUH IM[ÓO]VEIS/g, n.toUpperCase()).replace(/LUH Im[óo]veis/g, n).replace(/\bLUH\b/g, n.split(" ")[0].toUpperCase()); };
export const publicFile = (id?: string | null) => (id ? `${BASE}/api/public/files/${id}` : undefined);

export function useIdentidade() {
  const [d, setD] = useState<any>(cache);
  useEffect(() => { subs.add(setD); if (!cache || Date.now() - lidoEm > 30000) recarregarIdentidade().catch(() => {}); return () => { subs.delete(setD); }; }, []);
  return d || {};
}

/** Logo configurada; sem logo, o selo "L" do app. */
export function Logo({ escuro, icone, size = 44, width, testID = "marca-logo" }: { escuro?: boolean; icone?: boolean; size?: number; width?: number; testID?: string }) {
  const d = useIdentidade();
  const id = icone ? d.icone_id || d.logo_id : escuro ? d.logo_escuro_id : d.logo_id;
  const [falhou, setFalhou] = useState(false);
  if (id) return <Image source={{ uri: publicFile(id) }} style={{ height: size, width: width ?? size * 2.5 }} resizeMode="contain" testID={testID} accessibilityLabel={d.nome || "Logo"} />;
  // Sem logo configurada aqui: usa a logo pública oficial (/api/public/logo); se não houver, o selo "L".
  if (!falhou) return <Image source={{ uri: `${BASE}/api/public/${icone ? "icone" : "logo"}?escuro=${!!escuro}&v=${d.versao || lidoEm}${qImob()}` }} onError={() => setFalhou(true)} style={{ height: size, width: width ?? size * 2.5 }} resizeMode="contain" testID={`${testID}-publica`} accessibilityLabel={d.nome || "Logo"} />;
  return <View style={[st.selo, { width: size, height: size, borderRadius: size / 4 }]} testID={`${testID}-fallback`}><Text style={[st.seloTxt, { fontSize: size * 0.55 }]}>L</Text></View>;
}

const st = StyleSheet.create({
  selo: { backgroundColor: C.accent, alignItems: "center", justifyContent: "center" },
  seloTxt: { fontFamily: F.display, color: C.brand },
});
