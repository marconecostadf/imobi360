import { useEffect, useState } from "react";
import { Pressable, Text, TextInput, View } from "react-native";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { Search, X } from "lucide-react-native";
import { api } from "@/src/api";
import { C } from "@/src/theme";

// "BUSCAR CLIENTE (nome ou telefone)" no kanban do app: busca no servidor com a visibilidade do kanban
export function useBuscaCliente(corr: string) {
  const [q, setQ] = useState("");
  const [res, setRes] = useState<any>(null);
  const [rev, setRev] = useState(0);
  useEffect(() => {
    if (q.trim().length < 2) { setRes(null); return undefined; }
    let vivo = true;
    const t = setTimeout(() => api.get(`/crm/buscar?q=${encodeURIComponent(q)}${corr ? `&corretor_id=${corr}` : ""}`).then((r: any) => { if (vivo) setRes({ q, ...r }); }).catch(() => { if (vivo) setRes({ q, leads: [], total: 0 }); }), 250);
    return () => { vivo = false; clearTimeout(t); };
  }, [q, corr, rev]);
  return { q, setQ, res, ativa: q.trim().length >= 2, refresh: () => setRev((x) => x + 1) };
}

export function BuscaCliente({ b }: { b: ReturnType<typeof useBuscaCliente> }) {
  return (
    <View style={{ gap: 4 }}>
      <View style={{ flexDirection: "row", alignItems: "center", gap: 8, borderWidth: 1, borderColor: C.border, borderRadius: 999, paddingHorizontal: 12, backgroundColor: C.surface }} testID="crm-busca-cliente">
        <Search size={16} color={C.muted} />
        <TextInput value={b.q} onChangeText={b.setQ} placeholder="BUSCAR CLIENTE (nome ou telefone)" placeholderTextColor={C.muted} style={{ flex: 1, height: 40, color: C.onSurface }} testID="crm-busca-cliente-input" />
        {!!b.q && <Pressable onPress={() => b.setQ("")} testID="crm-busca-cliente-limpar"><X size={18} color={C.onSurface} /></Pressable>}
      </View>
      {b.ativa && !!b.res && <Text style={{ fontWeight: "700", color: C.onSurface }} testID="crm-busca-total">{b.res.total ? `${b.res.total} cliente${b.res.total > 1 ? "s" : ""} encontrado${b.res.total > 1 ? "s" : ""}` : `Nenhum cliente encontrado para '${b.res.q}'`}</Text>}
    </View>);
}

// Zoom SOMENTE do kanban (50%–100%), salvo neste celular para o usuário
export function useZoomKanban(uid?: string): [number, (v: number) => void] {
  const k = `kanban_zoom_${uid}`;
  const [z, setZ] = useState(100);
  useEffect(() => { AsyncStorage.getItem(k).then((v) => v && setZ(Number(v))); }, [k]);
  const set = (v: number) => { const x = Math.max(50, Math.min(100, Math.round(v / 10) * 10)); setZ(x); AsyncStorage.setItem(k, String(x)); };
  return [z, set];
}

const Bt = ({ label, onPress, disabled, testID }: any) => (
  <Pressable onPress={onPress} disabled={disabled} testID={testID} style={{ opacity: disabled ? 0.35 : 1, borderWidth: 1, borderColor: C.border, borderRadius: 999, paddingHorizontal: 12, paddingVertical: 6 }}>
    <Text style={{ fontWeight: "700", color: C.onSurface }}>{label}</Text></Pressable>);

export function ZoomKanban({ z, setZ }: { z: number; setZ: (v: number) => void }) {
  return (
    <View style={{ flexDirection: "row", alignItems: "center", gap: 6 }} testID="crm-zoom">
      <Bt label="–" disabled={z <= 50} onPress={() => setZ(z - 10)} testID="crm-zoom-menos" />
      <Text style={{ width: 44, textAlign: "center", color: C.onSurface }} testID="crm-zoom-valor">{z}%</Text>
      <Bt label="+" disabled={z >= 100} onPress={() => setZ(z + 10)} testID="crm-zoom-mais" />
      <Bt label="RESTAURAR" disabled={z === 100} onPress={() => setZ(100)} testID="crm-zoom-restaurar" />
    </View>);
}

const nrm = (s: string) => String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

// Destaca no card o trecho encontrado (tokens do nome ou final do telefone)
export function realce(texto: string, busca: any, campo: string): any {
  if (!busca || busca.campo !== campo || !texto) return texto;
  const marc = new Array(texto.length).fill(false);
  if (campo === "telefone") {
    const pos: number[] = [];
    [...texto].forEach((c, k) => { if (/\d/.test(c)) pos.push(k); });
    const i = pos.map((k) => texto[k]).join("").lastIndexOf(busca.trecho);
    if (i >= 0) for (let j = pos[i]; j <= pos[i + busca.trecho.length - 1]; j += 1) marc[j] = true;
  } else {
    const n = nrm(texto);
    busca.trecho.forEach((t: string) => { let i = n.indexOf(t); while (i >= 0) { for (let k = i; k < i + t.length; k += 1) marc[k] = true; i = n.indexOf(t, i + t.length); } });
  }
  const partes: { t: string; m: boolean }[] = [];
  [...texto].forEach((c, k) => { const u = partes[partes.length - 1]; if (u && u.m === marc[k]) u.t += c; else partes.push({ t: c, m: marc[k] }); });
  return partes.map((p, k) => <Text key={k} style={p.m ? { backgroundColor: "#FEF08A" } : undefined}>{p.t}</Text>);
}
