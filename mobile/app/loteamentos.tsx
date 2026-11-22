import { useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter, useLocalSearchParams } from "expo-router";
import { LeadsMantidos } from "@/src/components/RodadaCrm";
import { Image } from "expo-image";
import { MapPin, Plus } from "lucide-react-native";
import { api, errMsg, fileUrl } from "@/src/api";
import { useAuth } from "@/src/auth";
import { useLoad } from "@/src/hooks";
import { brl } from "@/src/format";
import { C, F, STATUS_COLORS } from "@/src/theme";
import { Btn, Chip, Chips, H, Input, Loading, Screen, Select, Sheet } from "@/src/ui";
import { toast } from "@/src/toast";
import { MOTORES } from "@/src/components/RuleEditor";


const Pill = ({ k, n }: { k: string; n: number }) => <View style={[st.pill, { backgroundColor: STATUS_COLORS[k].bg, borderColor: STATUS_COLORS[k].border }]}><Text style={[st.pillTxt, { color: STATUS_COLORS[k].text }]}>{n} {k.slice(0, 4)}.</Text></View>;

function LotCard({ l, subs, onPress }: { l: any; subs: any[]; onPress: () => void }) {
  const stt = l.stats || {};
  return (
    <Pressable onPress={onPress} testID={`loteamento-card-${l.id}`} style={({ pressed }) => [st.card, pressed && { opacity: 0.85 }]}>
      <View style={st.img}>
        {l.foto_principal_id && <Image source={{ uri: fileUrl(l.foto_principal_id) }} style={StyleSheet.absoluteFill} contentFit="cover" />}
        <Text style={st.org}>{l.organizacao}</Text>
      </View>
      <View style={st.body}>
        <Text style={st.name}>{l.nome}</Text>
        <View style={st.loc}><MapPin size={12} color={C.muted} /><Text style={st.small}>{l.cidade}/{l.uf} · {l.loteadora || l.proprietaria || "—"}</Text></View>
        {subs.length > 0 ? <Text style={st.txt}>Subdivisões: {subs.map((x) => x.nome).join(", ")}</Text> : l.tabela_vigente ? (
          <>
            <Text style={st.txt}>a partir de <Text style={st.b}>{brl(l.minimos?.a_partir_de)}</Text></Text>
            <View style={st.pills}><Pill k="disponivel" n={stt.disponivel || 0} /><Pill k="reservado" n={stt.reservado || 0} /><Pill k="vendido" n={stt.vendido || 0} /></View>
          </>
        ) : <Text style={[st.txt, { color: C.muted }]}>Sem lotes disponíveis no momento.</Text>}
      </View>
    </Pressable>
  );
}

export default function Loteamentos() {
  const { can } = useAuth();
  const router = useRouter();
  const sp = useLocalSearchParams<{ mantidos?: string }>();
  const [desat, setDesat] = useState(false);
  const [items, load] = useLoad(() => api.get("/loteamentos", desat ? { desativados: true } : {}), [desat]);
  const [dlg, setDlg] = useState(false);
  const [f, setF] = useState({ nome: "", motor: "padrao", organizacao: "Quadra", parent_id: "" });
  const roots = (items || []).filter((l: any) => !l.parent_id);
  const create = async () => { try { await api.post("/loteamentos", { ...f, parent_id: f.parent_id || null }); toast.success("Produto salvo com sucesso"); setDlg(false); load(); } catch (e) { toast.error(errMsg(e)); } };
  const go = (id: string) => router.push(`/loteamento/${id}`);
  return (
    <Screen back title="Produtos" sub="Produtos (empreendimentos parceiros), subdivisões e regras comerciais." onRefresh={load} testID="loteamentos-page">
      {can("loteamentos.gerenciar") && <Btn label="Novo produto" icon={<Plus size={18} color={C.onBrandPrimary} />} onPress={() => setDlg(true)} testID="loteamento-new-btn" />}
      {!!sp.mantidos && <LeadsMantidos eid={sp.mantidos} />}
      <Chips><Chip label="Produtos ativos" active={!desat} onPress={() => setDesat(false)} testID="produtos-aba-ativos" /><Chip label="Produtos desativados" active={desat} onPress={() => setDesat(true)} testID="produtos-aba-desativados" /></Chips>
      {!items ? <Loading /> : (
        <>
          {roots.map((l: any) => <LotCard key={l.id} l={l} subs={items.filter((x: any) => x.parent_id === l.id)} onPress={() => go(l.id)} />)}
          {roots.filter((r: any) => items.some((x: any) => x.parent_id === r.id)).map((r: any) => (
            <View key={r.id} style={{ gap: 12 }}>
              <H style={{ marginTop: 12 }}>{r.nome} — subdivisões</H>
              {items.filter((x: any) => x.parent_id === r.id).map((x: any) => <LotCard key={x.id} l={x} subs={[]} onPress={() => go(x.id)} />)}
            </View>
          ))}
        </>
      )}
      <Sheet visible={dlg} onClose={() => setDlg(false)} title="Novo produto / subdivisão" testID="new-lot-sheet">
        <Input label="Nome" value={f.nome} onChange={(v) => setF({ ...f, nome: v })} testID="new-lot-nome" />
        <Select label="Motor de cálculo" value={f.motor} onChange={(v) => setF({ ...f, motor: v })} options={MOTORES} allowEmpty={false} testID="new-lot-motor" />
        <Select label="Organização" value={f.organizacao} onChange={(v) => setF({ ...f, organizacao: v })} options={["Quadra", "Conjunto", "Condomínio"]} allowEmpty={false} testID="new-lot-org" />
        <Select label="Subdivisão de" value={f.parent_id} onChange={(v) => setF({ ...f, parent_id: v })} options={roots.map((r: any) => ({ value: r.id, label: r.nome }))} placeholder="(nenhum — loteamento principal)" testID="new-lot-parent" />
        <Btn label="Criar" onPress={create} disabled={!f.nome} testID="new-lot-save" />
      </Sheet>
    </Screen>
  );
}

const st = StyleSheet.create({
  card: { backgroundColor: C.surfaceSecondary, borderRadius: 20, borderWidth: 1, borderColor: C.border, overflow: "hidden" },
  img: { height: 140, backgroundColor: C.brand },
  org: { position: "absolute", top: 12, left: 12, backgroundColor: "rgba(0,0,0,0.45)", color: "#FFFFFF", fontFamily: F.bodyBold, fontSize: 11, paddingHorizontal: 10, paddingVertical: 4, borderRadius: 999, overflow: "hidden" },
  body: { padding: 14, gap: 4 },
  name: { fontFamily: F.displaySemi, fontSize: 18, color: C.onSurface },
  loc: { flexDirection: "row", alignItems: "center", gap: 4 },
  small: { fontFamily: F.body, fontSize: 12, color: C.muted },
  txt: { fontFamily: F.body, fontSize: 14, color: C.onSurfaceSecondary, marginTop: 4 },
  b: { fontFamily: F.bodyBold, color: C.onSurface },
  pills: { flexDirection: "row", gap: 6, marginTop: 4 },
  pill: { borderRadius: 999, borderWidth: 1, paddingHorizontal: 8, paddingVertical: 3 },
  pillTxt: { fontFamily: F.bodyBold, fontSize: 11 },
});
