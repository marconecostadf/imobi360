import { api } from "@/src/api";

// Mesmo comportamento do web (lib/contatoLead.js): todo botão que liga ou abre o WhatsApp de um lead registra o contato e, se for o corretor dono, para o cronômetro.
// Falha de rede é tentada de novo: o app vai para segundo plano assim que o WhatsApp ou o telefone abre.
export async function avisarContato(leadId: string | undefined, tipo: "whatsapp" | "ligacao", onDone?: () => void, tentativas = 3) {
  if (!leadId) return;
  for (let i = 1; i <= tentativas; i++) {
    try { await api.post(`/leads/${leadId}/contato`, { tipo }); onDone?.(); return; } catch (e: any) {
      if (e?.status || i === tentativas) return;
      await new Promise((r) => setTimeout(r, 2000 * i));
    }
  }
}
