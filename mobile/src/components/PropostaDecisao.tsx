import { useState } from "react";
import { View } from "react-native";
import { api } from "@/src/api";
import { Btn, Card, H, Input, P, Sheet, s } from "@/src/ui";
import { ParcelasImob, abaixoAtoUrba, difImob } from "@/src/components/ParcelasImob";

type Act = (fn: () => Promise<any>, msg: string) => void;
const MSG: Record<string, string> = { aprovar: "Proposta aprovada e emitida — venda registrada", devolver: "Devolvida para ajuste", recusar: "Proposta recusada — lote disponível" };

/** Gerente/admin/Gerente Administrativo: aprovar (emite = venda), devolver ou recusar com motivo. */
export function Decisao({ id, act }: { id: string; act: Act }) {
  const [modo, setModo] = useState<"" | "devolver" | "recusar">("");
  const [motivo, setMotivo] = useState("");
  const go = (acao: string) => act(() => api.post(`/propostas/${id}/decisao`, { acao, motivo }), MSG[acao]);
  return (
    <View style={{ gap: 8 }} testID="prop-decisao">
      <Btn label="Aprovar e emitir" onPress={() => go("aprovar")} testID="prop-decisao-aprovar" />
      <View style={s.row}>
        <Btn style={s.flex} variant="outline" label="Devolver para ajuste" onPress={() => setModo("devolver")} testID="prop-decisao-devolver" />
        <Btn style={s.flex} variant="danger" label="Recusar" onPress={() => setModo("recusar")} testID="prop-decisao-recusar" />
      </View>
      <Sheet visible={!!modo} onClose={() => setModo("")} title={modo === "devolver" ? "Devolver para ajuste" : "Recusar proposta"} testID="prop-decisao-sheet">
        <Input label="Motivo" multiline value={motivo} onChange={setMotivo} testID="prop-decisao-motivo" />
        <Btn label="Confirmar" disabled={!motivo.trim()} onPress={() => { const m = modo; setModo(""); go(m); setMotivo(""); }} testID="prop-decisao-confirmar" />
      </Sheet>
    </View>
  );
}

/** Corretor com a proposta "Em ajuste": corrige observações/parcelas e reenvia (PUT /propostas/{id}). */
export function Ajuste({ p, act }: { p: any; act: Act }) {
  const [obs, setObs] = useState(p.observacoes || "");
  const [parc, setParc] = useState<any[] | null>(p.params?.parcelas_imob || null);
  const [parcL, setParcL] = useState<any[] | null>(p.params?.parcelas_lot || null);
  const body = { orcamento_id: p.orcamento_id, cliente_id: p.cliente_id, loteamento_id: p.loteamento.id, lote_id: p.lote.id, plano_id: p.plano_id, observacoes: obs,
    params: { ...(p.orcamento_id ? {} : p.params), ...(parc ? { parcelas_imob: parc } : {}), ...(parcL ? { parcelas_lot: parcL } : {}) } };
  return (
    <Card testID="prop-ajuste">
      <H>Corrigir e reenviar</H>
      <P muted testID="prop-ajuste-motivo">Motivo: {p.motivo_ajuste}. Atualize o cadastro do cliente/simulação se preciso, ajuste as parcelas e reenvie.</P>
      <Input label="Observações" multiline value={obs} onChange={setObs} testID="prop-ajuste-obs" />
      <ParcelasImob res={p.resultado} regras={p.loteamento.regras} value={parc} onChange={setParc} />
      <ParcelasImob tipo="lot" res={p.resultado} regras={p.loteamento.regras} value={parcL} onChange={setParcL} />
      <Btn label="Reenviar para aprovação" disabled={Math.abs(difImob(p.resultado, parc, p.loteamento.regras)) >= 0.01 || Math.abs(difImob(p.resultado, parcL, p.loteamento.regras, "lot")) >= 0.01 || abaixoAtoUrba(p.resultado, parcL, p.loteamento.regras)} onPress={() => act(() => api.put(`/propostas/${p.id}`, body), "Reenviada para aprovação")} testID="prop-ajuste-reenviar" />
    </Card>
  );
}
