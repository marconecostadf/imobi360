import { Screen } from "@/src/ui";
import { AvaliacoesTela } from "@/src/components/RodadaAval";

export default function Avaliacoes() {
  return <Screen back title="Avaliações" sub="Agendamentos de avaliação de imóvel" testID="avaliacoes-page"><AvaliacoesTela /></Screen>;
}
