import { StyleSheet } from "react-native";
import { C, F } from "@/src/theme";

export const PROP_ST: Record<string, string> = { aguardando_aprovacao: "Aguardando aprovação", em_ajuste: "Em ajuste", emitida: "Venda – proposta emitida", assinada: "Assinada", aprovada: "Aprovada pela loteadora", cancelada: "Cancelada" };
export const PROP_TONE: Record<string, string> = { aguardando_aprovacao: "reservado", em_ajuste: "reservado", emitida: "reservado", assinada: "reservado", aprovada: "vendido", cancelada: "indisponivel" };
export const ST_PARC: Record<string, string> = { aguardando_boleto: "Aguardando geração de boleto", solicitado: "Aguardando aprovação", aprovado: "Aprovado (gera antes do vencimento)", erro: "Erro ao gerar",
  boleto_gerado: "Boleto gerado", vencido: "Vencida", pago: "Paga", cancelado: "Cancelada", estornado: "Estornada", consulta: "Consulta" };
export const FUNC: Record<string, string> = { corretor: "Corretor", captador: "Captador", supervisor: "Supervisor", gerente: "Gerente", diretor: "Diretor" };
export const ST_COM: Record<string, string> = { prevista: "Prevista", liberada: "Liberada", agendada: "Agendada", paga: "Paga", cancelada: "Cancelada/Estornada" };
/** "aaaa-mm-dd" → dd/mm/aaaa; ISO com hora → data local. */
export const dBR = (x?: string | null) => (!x ? "" : x.length > 10 ? new Date(x).toLocaleDateString("pt-BR") : x.split("-").reverse().join("/"));
export const opts = (o: Record<string, string>) => Object.entries(o).map(([value, label]) => ({ value, label }));
export const AGUARDANDO = ["aguardando_boleto", "solicitado", "aprovado", "erro"];

export const fs = StyleSheet.create({
  linha: { borderTopWidth: StyleSheet.hairlineWidth, borderTopColor: C.borderStrong, paddingVertical: 8, gap: 2 },
  pill: { alignSelf: "flex-start", borderRadius: 999, paddingHorizontal: 8, paddingVertical: 2, backgroundColor: C.surfaceTertiary, fontFamily: F.bodyBold, fontSize: 11, color: C.onSurface, overflow: "hidden" },
  tot: { flexDirection: "row", flexWrap: "wrap", gap: 6 },
  totItem: { borderRadius: 999, paddingHorizontal: 10, paddingVertical: 4, backgroundColor: C.surfaceTertiary, fontFamily: F.body, fontSize: 12, color: C.onSurface, overflow: "hidden" },
  grid: { flexDirection: "row", flexWrap: "wrap", marginHorizontal: -4 },
  cell: { width: "50%", paddingHorizontal: 4 },
  full: { width: "100%", paddingHorizontal: 4 },
  valor: { fontFamily: F.bodyBold, fontSize: 15, color: C.onSurface },
  icons: { flexDirection: "row", flexWrap: "wrap", gap: 6, justifyContent: "flex-start" },
  sec: { fontFamily: F.bodyBold, fontSize: 12, letterSpacing: 1, color: C.muted, textTransform: "uppercase", marginTop: 6 },
  red: { color: C.error },
});
