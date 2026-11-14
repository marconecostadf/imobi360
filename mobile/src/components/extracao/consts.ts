import { ORIGENS } from "@/src/leads";

/** Filtros iguais aos do web (Extracao.jsx); a 3ª posição diz de onde vêm as opções: lista fixa, "date", fonte carregada, ou vazio (texto). */
export type Fonte = "corretores" | "loteamentos" | "motivos" | "etapas" | "tipos" | "date";
export type Filtro = [string, string, ([string, string][] | Fonte)?];
const SN: [string, string][] = [["sim", "Sim"], ["nao", "Não"]];
const EC: [string, string][] = ["Solteiro(a)", "Casado(a)", "União estável", "Divorciado(a)", "Separado(a)", "Viúvo(a)"].map((x) => [x, x]);

export const FILTROS: Record<string, Filtro[]> = {
  clientes: [["papel", "Papel", [["cliente", "Cliente"], ["proprietario", "Proprietário"], ["ambos", "Ambos"]]], ["produto", "Produto de interesse", "loteamentos"], ["corretor_id", "Corretor", "corretores"],
    ["cidade", "Cidade"], ["bairro", "Bairro"], ["estado_civil", "Estado civil", EC], ["de", "Cadastro de", "date"], ["ate", "Cadastro até", "date"],
    ["mes_aniversario", "Mês de aniversário", Array.from({ length: 12 }, (_, i) => [String(i + 1), String(i + 1).padStart(2, "0")] as [string, string])],
    ["documentos", "Documentos", [["completo", "Completo"], ["pendente", "Pendente"]]], ["comprou", "Comprou", SN], ["comprou_loteamento", "Comprou o loteamento", "loteamentos"], ["aceita_promocional", "Aceita promocionais", SN]],
  leads: [["status", "Status", [["novo", "Novo"], ["atribuido", "Atribuído"], ["em_atendimento", "Em atendimento"], ["agendado", "Agendado"], ["convertido", "Convertido"], ["perdido", "Perdido/Encerrado"]]],
    ["motivo", "Motivo de encerramento", "motivos"], ["produto", "Produto", "loteamentos"], ["tipo_imovel", "Tipo de imóvel", "tipos"], ["origem", "Origem", ORIGENS.map((o) => [o, o])],
    ["corretor_id", "Corretor", "corretores"], ["sdr_id", "SDR", "corretores"], ["roleta", "Roleta"], ["crm_etapa", "Situação no CRM", "etapas"],
    ["de", "Entrada de", "date"], ["ate", "Entrada até", "date"], ["timer_vencido", "Timer vencido", SN]],
};

export const MIME: Record<string, string> = { xlsx: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", csv: "text/csv", pdf: "application/pdf" };
