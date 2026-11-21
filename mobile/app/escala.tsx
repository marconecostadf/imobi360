import { useEffect, useState } from "react";
import { useLocalSearchParams } from "expo-router";
import { useAuth } from "@/src/auth";
import { Chip, Chips, Screen } from "@/src/ui";
import { MinhaEscala } from "@/src/components/escala/Minha";
import { EscalaGeral } from "@/src/components/escala/Geral";
import { Trocas } from "@/src/components/escala/Trocas";
import { SolicitacoesEscala } from "@/src/components/escala/Solicitacoes";
import { Montar } from "@/src/components/escala/Montar";
import { Locais } from "@/src/components/escala/Locais";
import { PainelEscala } from "@/src/components/escala/Painel";
import { Conflitos, Restricoes } from "@/src/components/escala/Regras";
import { Preferencias, Excecoes } from "@/src/components/escala/Turnos";
import { ErroEscalaSheet } from "@/src/components/escala/ErroEscala";

// Espelha frontend/src/pages/Escala.jsx — abas conforme permissões escala.ver / escala.equipe / escala.gerenciar.
const COMP: Record<string, (p?: any) => any> = { minha: MinhaEscala, geral: EscalaGeral, trocas: Trocas, solicitacoes: SolicitacoesEscala, montar: Montar, locais: Locais, painel: PainelEscala, conflitos: Conflitos, restricoes: Restricoes, preferencias: Preferencias, quantidades: Excecoes };

export default function Escala() {
  const { can } = useAuth();
  const sp = useLocalSearchParams<{ aba?: string }>();
  const ger = can("escala.gerenciar") || can("escala.montar");
  const abas = ([["minha", "Minha", true], ["geral", "Geral", true], ["trocas", "Trocas", true], ["solicitacoes", "Solicitações", true],
    ["montar", "Montar", ger], ["locais", "Locais e parâmetros", ger], ["painel", "Painel", ger || can("escala.equipe")], ["conflitos", "Conflitos", ger], ["restricoes", "Indisponibilidades", true], ["preferencias", "Preferência de turno", true], ["quantidades", "Exceções de quantidade", ger]] as [string, string, boolean][]).filter((a) => a[2]);
  const [aba, setAba] = useState(sp.aba || "minha");
  useEffect(() => { if (sp.aba) setAba(sp.aba); }, [sp.aba]);
  const atual = abas.some((a) => a[0] === aba) ? aba : "minha";
  const C = COMP[atual];
  return (
    <Screen back title="Escala de plantões" sub="Plantões dos corretores nos empreendimentos" testID="escala-page">
      <Chips>{abas.map(([k, l]) => <Chip key={k} label={l} active={atual === k} onPress={() => setAba(k)} testID={`escala-aba-${k}`} />)}</Chips>
      <C />
      <ErroEscalaSheet />
    </Screen>
  );
}
