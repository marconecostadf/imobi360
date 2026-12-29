import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import { Hourglass } from "lucide-react-native";
import { api } from "@/src/api";
import { fmtDateTime, maskPhone } from "@/src/format";
import { C, F } from "@/src/theme";
import { casaLead } from "@/src/leads";
import { Btn, Card, Empty, Input, Loading } from "@/src/ui";
import { DistribuirBox } from "@/src/components/Distribuir";

// Espelha frontend/src/components/LeadsAguardando.jsx.
export function LeadsAguardando({ tick }: { tick: number }) {
  const router = useRouter();
  const [rows, setRows] = useState<any[] | null>(null);
  const [busca, setBusca] = useState("");
  const [aberto, setAberto] = useState("");
  const load = () => api.get("/leads-aguardando").then(setRows).catch(() => setRows([]));
  useEffect(() => { load(); }, [tick]);
  if (!rows) return <Loading />;
  if (!rows.length) return <Empty>Nenhum lead aguardando distribuição.</Empty>;
  const vis = rows.filter((l) => casaLead(l, busca));
  return (
    <View style={{ gap: 10 }} testID="leads-aguardando">
      <Text style={st.sub}>{rows.length} lead(s) aguardando distribuição</Text>
      <Input value={busca} onChange={setBusca} placeholder="Parte do nome ou do telefone" autoCorrect={false} testID="aguardando-busca" />
      {!vis.length && <Empty>Nenhum lead encontrado para a busca.</Empty>}
      {vis.map((l) => (
        <Card key={l.id} testID={`aguardando-${l.id}`}>
          <Pressable onPress={() => router.push(`/lead/${l.id}`)} testID={`aguardando-abrir-${l.id}`}>
            <Text style={st.n}>{l.nome}</Text>
            <Text style={st.sub}>{maskPhone(l.telefone)} · {l.produto?.nome || "sem empreendimento"} · {l.origem || "-"} · desde {fmtDateTime(l.created_at)}</Text>
            <Text style={[st.sub, { color: "#B45309" }]}>{l.motivo}</Text>
            {l.espera_min != null && <Text style={[st.sub, { color: l.espera_min >= 15 ? "#DC2626" : "#B45309", fontFamily: F.bodyBold }]} testID={`aguardando-espera-${l.id}`}>esperando há {l.espera_min >= 60 ? `${Math.floor(l.espera_min / 60)}h${String(l.espera_min % 60).padStart(2, "0")}` : `${l.espera_min} min`}{l.alarme_espera_em ? " · gerente avisado" : ""}</Text>}
          </Pressable>
          {aberto === l.id ? <DistribuirBox ids={[l.id]} onDone={() => { setAberto(""); load(); }} testID={`aguardando-box-${l.id}`} />
            : <Btn small label="Distribuir" onPress={() => setAberto(l.id)} testID={`aguardando-distribuir-${l.id}`} />}
        </Card>
      ))}
    </View>
  );
}

export function AvisoAguardando() {
  const router = useRouter();
  const [n, setN] = useState(0);
  useEffect(() => { api.get("/leads-aguardando").then((r: any[]) => setN(r.length)).catch(() => {}); }, []);
  if (!n) return null;
  return (
    <Pressable onPress={() => router.push("/leads?tab=aguardando")} style={st.aviso} testID="aviso-leads-aguardando">
      <Hourglass size={18} color="#B45309" />
      <Text style={[st.t, { flex: 1 }]}><Text style={st.n} testID="aviso-leads-aguardando-n">{n}</Text> lead(s) aguardando distribuição — toque para distribuir</Text>
    </Pressable>
  );
}

const st = StyleSheet.create({
  n: { fontFamily: F.bodyBold, fontSize: 15, color: C.onSurface },
  t: { fontFamily: F.body, fontSize: 14, color: C.onSurface },
  sub: { fontFamily: F.body, fontSize: 12, color: C.muted },
  aviso: { flexDirection: "row", alignItems: "center", gap: 10, borderWidth: 2, borderColor: "#FCD34D", backgroundColor: "#FFFBEB", borderRadius: 14, padding: 12 },
});
