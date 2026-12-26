import { useState } from "react";
import { StyleSheet, Switch, Text, View } from "react-native";
import { BadgePercent } from "lucide-react-native";
import { api, errMsg } from "@/src/api";
import { useAuth } from "@/src/auth";
import { C, F } from "@/src/theme";
import { Btn, Card, Chip, Chips, DateInput, Input, P, s } from "@/src/ui";
import { toast } from "@/src/toast";
import { limiteCorretor } from "@/src/desconto";

// Espelha frontend/src/components/PromocaoCard.jsx.
const hojeISO = () => new Date().toISOString().slice(0, 10);

export function PromocaoCard({ l, reload }: { l: any; reload: () => void }) {
  const { user } = useAuth();
  const pode = ["ADMIN", "GERENTE"].includes(user?.role);
  const r = l.regras || {};
  const [f, setF] = useState<any>(() => ({ ativa: false, nome: "", tipo: "valor", valor: "", inicio: "", fim: "", ...(r.promocao || {}), max_tipo: limiteCorretor(r).tipo, max_valor: limiteCorretor(r).valor || "" }));
  const sv = (k: string) => (v: any) => setF({ ...f, [k]: v });
  const salvar = async () => {
    try {
      await api.put(`/loteamentos/${l.id}/promocao`, { ...f, valor: Number(String(f.valor).replace(",", ".")) || 0, max_valor: Number(String(f.max_valor).replace(",", ".")) || 0 });
      toast.success("Promoção e desconto máximo salvos"); reload();
    } catch (e) { toast.error(errMsg(e)); }
  };
  const vig = !!r.promocao?.ativa && r.promocao.inicio <= hojeISO() && hojeISO() <= r.promocao.fim;
  return (
    <Card testID="promocao-card">
      <View style={s.row}><BadgePercent size={18} color={C.brandPrimary} /><Text style={st.h}>Desconto promocional temporário</Text></View>
      {!!r.promocao?.ativa && <Text style={[st.pill, vig ? st.ok : st.off]} testID="promocao-status">{vig ? `Vigente até ${r.promocao.fim.split("-").reverse().join("/")}` : "Fora do período"}</Text>}
      <View style={s.row}><Switch value={!!f.ativa} onValueChange={sv("ativa")} disabled={!pode} testID="promocao-ativa" /><Text style={st.t}>Promoção ativa</Text></View>
      <Input label="Nome da promoção" value={f.nome} onChange={sv("nome")} editable={pode} testID="promocao-nome" />
      <Chips>{[["valor", "Valor (R$)"], ["pct", "Percentual (%)"]].map(([k, lb]) => <Chip key={k} label={lb} active={f.tipo === k} onPress={() => pode && sv("tipo")(k)} testID={`promocao-tipo-${k}`} />)}</Chips>
      <Input label={f.tipo === "pct" ? "Desconto (%)" : "Desconto (R$)"} keyboardType="decimal-pad" value={String(f.valor ?? "")} onChange={sv("valor")} editable={pode} testID="promocao-valor" />
      <DateInput label="Início" value={f.inicio} onChange={sv("inicio")} testID="promocao-inicio" />
      <DateInput label="Fim" value={f.fim} onChange={sv("fim")} testID="promocao-fim" />
      <P muted>Entra sozinho nas simulações e propostas só entre o início e o fim. Não soma com o desconto do corretor: vale só o maior.</P>
      <Text style={st.h}>Desconto máximo que o corretor pode conceder</Text>
      <Chips>{[["pct", "Percentual (%)"], ["valor", "Valor (R$)"]].map(([k, lb]) => <Chip key={k} label={lb} active={f.max_tipo === k} onPress={() => pode && sv("max_tipo")(k)} testID={`desconto-max-tipo-${k}`} />)}</Chips>
      <Input label={f.max_tipo === "pct" ? "Máximo (%)" : "Máximo (R$)"} keyboardType="decimal-pad" value={String(f.max_valor ?? "")} onChange={sv("max_valor")} editable={pode} testID="desconto-max-valor" />
      <P muted>Acima do máximo a simulação fica bloqueada até o gerente aprovar o desconto pedido. Vazio ou 0 = sem desconto do corretor: o campo de desconto não aparece na simulação.</P>
      {pode ? <Btn label="Salvar promoção e limite" onPress={salvar} testID="promocao-salvar" /> : <P muted>Somente ADMINISTRADOR e GERENTE alteram.</P>}
    </Card>
  );
}

const st = StyleSheet.create({
  h: { fontFamily: F.bodyBold, fontSize: 14, color: C.onSurface },
  t: { fontFamily: F.body, fontSize: 14, color: C.onSurface },
  pill: { alignSelf: "flex-start", fontFamily: F.bodyBold, fontSize: 12, borderRadius: 999, paddingHorizontal: 10, paddingVertical: 3, overflow: "hidden" },
  ok: { backgroundColor: "#D1FAE5", color: "#065F46" },
  off: { backgroundColor: "#E7E5E4", color: "#44403C" },
});
