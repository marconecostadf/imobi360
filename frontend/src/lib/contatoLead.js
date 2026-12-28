import { api } from "@/lib/api";

// Todo botão que liga ou abre o WhatsApp de um lead passa por aqui: registra o contato e, se for o corretor dono, para o cronômetro (regra no servidor).
// Falha de rede é tentada de novo: no celular o navegador vai para segundo plano assim que o WhatsApp abre.
export async function avisarContato(leadId, tipo, onDone, tentativas = 3) {
  if (!leadId) return;
  for (let i = 1; i <= tentativas; i++) {
    try { await api.post(`/leads/${leadId}/contato`, { tipo }); onDone?.(); return; } catch (e) {
      if (e?.response || i === tentativas) return;
      await new Promise((r) => { setTimeout(r, 2000 * i); });
    }
  }
}
