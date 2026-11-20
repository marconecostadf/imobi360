import { useEffect, useState } from "react";
import { Text, View } from "react-native";
import { api } from "@/src/api";
import { C } from "@/src/theme";
import { Btn, P, s } from "@/src/ui";

// Contas vinculadas (mesmo CPF/telefone) — espelha frontend/src/components/ContaVinculada.jsx
export function VinculoAviso({ f }: { f: any }) {
  const [r, setR] = useState<any>(null);
  const cpf = (f.cpf || "").replace(/\D/g, ""), phone = (f.phone || "").replace(/\D/g, "");
  useEffect(() => {
    if (cpf.length !== 11 && phone.length < 10) { setR(null); return; }
    const q = `cpf=${cpf}&phone=${phone}&email=${encodeURIComponent(f.email || "")}&role=${f.role || ""}&uid=${f.id || ""}`;
    const t = setTimeout(() => api.get(`/users/vinculo-check?${q}`).then(setR).catch(() => setR(null)), 400);
    return () => clearTimeout(t);
  }, [cpf, phone, f.email, f.role, f.id]);
  if (!r?.erro && !r?.aviso) return null;
  return <Text style={[s.p, { color: r.erro ? C.error : C.warning, fontWeight: "600" }]} testID={r.erro ? "vinculo-erro" : "vinculo-aviso"}>{r.erro || r.aviso}</Text>;
}

export function ContaVinculada({ uid, onAbrir }: { uid: string; onAbrir?: (id: string) => void }) {
  const [l, setL] = useState<any[]>([]);
  useEffect(() => { if (uid) api.get(`/users/${uid}/vinculadas`).then(setL).catch(() => setL([])); }, [uid]);
  if (!l.length) return null;
  return (
    <View style={{ gap: 4, borderWidth: 1, borderColor: C.border, borderRadius: 10, padding: 8 }} testID="conta-vinculada">
      <Text style={[s.p, s.bold]}>Conta vinculada (mesmo CPF)</Text>
      {l.map((o) => (
        <View key={o.id} style={{ gap: 2 }} testID={`conta-vinculada-${o.id}`}>
          <P>{o.name} · {o.cargo} · {o.email} · {o.pending ? "Aguardando aprovação" : o.active ? "Ativo" : "Inativo"}</P>
          {onAbrir && <Btn small variant="ghost" label="Abrir" onPress={() => onAbrir(o.id)} testID={`conta-vinculada-abrir-${o.id}`} />}
        </View>))}
    </View>
  );
}
