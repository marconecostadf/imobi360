import { api } from "@/lib/api";

let abrir = null;
export const registrarVencidos = (fn) => { abrir = fn; };

// Novo agendamento: se o cliente tiver agendamento vencido ainda "Agendado", abre a janela obrigatória antes de continuar
export async function agendar(body) {
  try { return await api.post("/agenda", body); } catch (e) {
    const d = e.response?.data?.detail;
    if (d?.code !== "agendamento_vencido" || !abrir) throw e;
    const r = await abrir(d);
    if (!r) throw new Error("Novo agendamento não feito: atualize o status do agendamento anterior");
    return api.post("/agenda", { ...body, ...r });
  }
}
