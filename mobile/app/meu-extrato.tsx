import { Linking, Platform, Text, View } from "react-native";
import { api } from "@/src/api";
import { useLoad } from "@/src/hooks";
import { brl } from "@/src/format";
import { C } from "@/src/theme";
import { Card, Empty, Loading, Screen, s } from "@/src/ui";
import { FUNC, ST_COM, ST_PARC, dBR, fs } from "@/src/components/financeiro/consts";

const abrir = (u: string) => (Platform.OS === "web" ? window.open(u, "_blank") : Linking.openURL(u));

/** Extrato de comissões do próprio usuário (corretor, supervisor, gerente, diretor). */
export default function MeuExtrato() {
  const [d, load] = useLoad(() => api.get("/meu-extrato"), []);
  return (
    <Screen back title="Meus Boletos e Comissões" sub={d ? `Extrato de comissões. Próximo dia de pagamento: ${dBR(d.proximo_pagamento)}.` : "Extrato de comissões."} onRefresh={load} testID="meu-extrato-page">
      {!d ? <Loading /> : <>
        <View style={fs.grid} testID="extrato-totais">
          {Object.keys(ST_COM).map((k) => (
            <View key={k} style={[fs.cell, { marginBottom: 8 }]}>
              <Card><Text style={fs.sec}>{ST_COM[k]}</Text><Text style={fs.valor} testID={`extrato-total-${k}`}>{brl(d.por_status[k] || 0)}</Text></Card>
            </View>
          ))}
        </View>
        {!d.items.length ? <Empty testID="extrato-vazio">Nenhuma comissão ainda.</Empty> : (
          <Card testID="extrato-lista">
            {d.items.map((c: any) => (
              <View key={c.id} style={fs.linha} testID={`extrato-item-${c.id}`}>
                <View style={s.between}><Text style={[s.bold, s.flex]}>Venda #{c.venda_numero} · {c.produto}</Text><Text style={[fs.valor, c.tipo === "debito" && fs.red]}>{brl(c.valor)}</Text></View>
                <Text style={[s.p, s.muted]}>{c.cliente_nome} · {FUNC[c.funcao]}{c.tipo === "debito" ? " (débito)" : ""}</Text>
                <Text style={s.p}>Boleto de origem: parcela {c.parcela_n}/{c.parcela_qtd || ""} · {ST_PARC[c.boleto?.status] || "—"}{c.boleto?.invoice_url ? "  " : ""}
                  {!!c.boleto?.invoice_url && <Text style={{ color: C.brandPrimary, textDecorationLine: "underline" }} onPress={() => abrir(c.boleto.invoice_url)} testID={`extrato-boleto-${c.id}`}>ver</Text>}</Text>
                <View style={s.between}><Text style={fs.pill}>{ST_COM[c.status]}</Text><Text style={[s.p, s.muted]}>{c.status === "paga" ? `pago ${dBR(c.pago_em)}` : c.data_prevista ? `previsto ${dBR(c.data_prevista)}` : "aguarda o pagamento do boleto"}</Text></View>
              </View>
            ))}
          </Card>
        )}
      </>}
    </Screen>
  );
}
