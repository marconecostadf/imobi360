import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Inbox } from "lucide-react";
import { api } from "@/lib/api";
import { Card } from "@/components/Kit";
import { Button } from "@/components/ui/button";

// Dashboard do SDR e dos gerentes: fila da Triagem com contador e tempo de espera
export function TriagemCard() {
  const [d, setD] = useState(null);
  useEffect(() => { const l = () => api.get("/triagem").then((r) => setD(r.data)).catch(() => {}); l(); const t = setInterval(l, 60000); return () => clearInterval(t); }, []);
  if (!d?.quantidade) return null;
  return (
    <Card className="mb-6 flex flex-wrap items-center justify-between gap-2 border-2 border-sky-400 bg-sky-50 p-4" data-testid="triagem-card">
      <p className="flex items-center gap-2 text-sm text-sky-900"><Inbox className="h-5 w-5" /><b>TRIAGEM SDR:</b> <span data-testid="triagem-card-qtd">{d.quantidade}</span> lead(s) aguardando · mais antigo há {d.mais_antigo_min} min</p>
      <Button asChild size="sm" data-testid="triagem-card-abrir"><Link to="/triagem">Fazer triagem</Link></Button>
    </Card>);
}
