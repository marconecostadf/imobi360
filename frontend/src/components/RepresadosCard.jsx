import { useEffect, useState } from "react";
import { toast } from "sonner";
import { AlertOctagon } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { Card } from "@/components/Kit";
import { Button } from "@/components/ui/button";

// Gerentes: leads REPRESADOS (turno sem presença) com as decisões LIBERAR PARA A ROLETA / CONTINUAR REPRESANDO
export function RepresadosCard() {
  const [ls, setLs] = useState([]);
  const load = () => api.get("/roletas/represados").then((r) => setLs(r.data)).catch(() => {});
  useEffect(() => { load(); const t = setInterval(load, 60000); return () => clearInterval(t); }, []);
  const decidir = async (rid, acao) => {
    try { const { data } = await api.post(`/roletas/${rid}/represados`, { acao }); toast[data.aviso ? "warning" : "success"](data.aviso || (acao === "liberar" ? `${data.distribuidos} lead(s) liberado(s) para a roleta` : "Leads continuam represados")); load(); }
    catch (e) { toast.error(errMsg(e)); }
  };
  if (!ls.length) return null;
  return (
    <div className="mb-6 space-y-3" data-testid="represados">
      {ls.map((r) => (
        <Card key={r.roleta_id} className="space-y-2 border-2 border-red-400 bg-red-50 p-4" data-testid={`represados-${r.roleta_id}`}>
          <p className="flex items-center gap-2 font-bold text-red-800"><AlertOctagon className="h-5 w-5" />{r.titulo}</p>
          <p className="text-sm text-red-900" data-testid={`represados-info-${r.roleta_id}`}><b>{r.quantidade}</b> lead(s) parado(s) – o mais antigo há <b>{r.mais_antigo_min} min</b>. Ninguém do plantão pode receber agora (sem presença marcada ou sem notificações ativas).</p>
          <p className="text-xs text-red-900">{r.leads.slice(0, 5).map((x) => x.nome).join(" · ")}{r.leads.length > 5 ? ` e mais ${r.leads.length - 5}` : ""}</p>
          <div className="flex flex-wrap gap-2">
            <Button className="bg-red-600 text-white hover:bg-red-700" onClick={() => decidir(r.roleta_id, "liberar")} data-testid={`represados-liberar-${r.roleta_id}`}>LIBERAR PARA A ROLETA</Button>
            <Button variant="outline" onClick={() => decidir(r.roleta_id, "continuar")} data-testid={`represados-continuar-${r.roleta_id}`}>CONTINUAR REPRESANDO</Button>
          </div>
          <p className="text-[11px] text-red-900/80">Liberar: distribui pela ordem da roleta, sem os escalados que não marcaram presença (e os próximos que chegarem neste turno). Continuar: os leads ficam parados até alguém do plantão marcar presença.</p>
        </Card>))}
    </div>);
}
