import { useState } from "react";
import { useLocalSearchParams } from "expo-router";
import { Chip, Chips, Screen } from "@/src/ui";
import { Atrasadas, Lancamentos, LoteDia, Lotes } from "@/src/components/financeiro/Contas";

const ABAS: [string, string][] = [["lancamentos", "Lançamentos"], ["lote", "Lote do dia"], ["lotes", "Histórico de lotes"], ["atrasadas", "Comissões em atraso"]];

/** Contas a Pagar – Comissões (todos os participantes). Parâmetros e pagamento do lote ficam no web. */
export default function ContasPagar() {
  const sp = useLocalSearchParams<{ aba?: string }>();
  const [aba, setAba] = useState(sp.aba || "lancamentos");
  const [k, setK] = useState(0);
  return (
    <Screen back title="Contas a Pagar – Comissões" sub="Todos os participantes: corretor, captador, supervisor, gerente e diretor. Prevista → Liberada → Agendada → Paga." testID="contas-pagar-page">
      <Chips>{ABAS.map(([v, l]) => <Chip key={v} label={l} active={aba === v} onPress={() => setAba(v)} testID={`cp-aba-${v}`} />)}</Chips>
      {aba === "lancamentos" && <Lancamentos />}
      {aba === "lote" && <LoteDia key={k} onCriado={() => { setK(k + 1); setAba("lotes"); }} />}
      {aba === "lotes" && <Lotes />}
      {aba === "atrasadas" && <Atrasadas />}
    </Screen>
  );
}
