import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api, fmtDateTime } from "@/lib/api";
import { useAuth } from "@/context/Auth";
import { TROCA_STATUS, TROCA_TIPO } from "@/lib/escala";
import { Card } from "@/components/Kit";
import { Button } from "@/components/ui/button";
import { erroEscala } from "@/components/escala/ErroEscala";

export default function Trocas() {
  const { user, can } = useAuth();
  const [items, setItems] = useState([]);
  const load = () => api.get("/escala/trocas").then((r) => setItems(r.data));
  useEffect(() => { load(); }, []);
  const act = async (url, body) => { try { const r = await api.post(url, body); toast.success(r.data.aguardando_gerente ? "Aceito — aguardando aprovação do gerente" : "Feito"); load(); } catch (e) { erroEscala(e); } };
  return (
    <div className="space-y-3" data-testid="escala-trocas">
      {items.map((t) => {
        const paraMim = t.status === "pendente" && t.de_id !== user.id && (t.para_id === user.id || ["oferta", "vaga"].includes(t.tipo));
        return (
          <Card key={t.id} className={`p-4 ${paraMim ? "border-primary" : ""}`} data-testid={`troca-${t.id}`}>
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div><p className="text-sm font-semibold">{TROCA_TIPO[t.tipo]} · {t.de_nome} <span className="ml-2 rounded-full bg-secondary px-2 py-0.5 text-[11px]" data-testid={`troca-status-${t.id}`}>{TROCA_STATUS[t.status]}</span></p>
                <p className="text-xs">{t.plantao_desc}{t.plantao_contra_desc && <> ⇄ {t.plantao_contra_desc}</>}</p>
                <p className="text-[11px] text-muted-foreground">{fmtDateTime(t.created_at)}</p></div>
              <div className="flex gap-2">
                {paraMim && <><Button size="sm" onClick={() => act(`/escala/trocas/${t.id}/responder`, { aceitar: true })} data-testid={`troca-aceitar-${t.id}`}>Aceitar</Button>
                  {!["oferta", "vaga"].includes(t.tipo) && <Button size="sm" variant="outline" onClick={() => act(`/escala/trocas/${t.id}/responder`, { aceitar: false })} data-testid={`troca-recusar-${t.id}`}>Recusar</Button>}</>}
                {t.status === "aguardando_gerente" && can("escala.gerenciar") && <><Button size="sm" onClick={() => act(`/escala/trocas/${t.id}/aprovar`, { aprovar: true })} data-testid={`troca-aprovar-${t.id}`}>Aprovar</Button>
                  <Button size="sm" variant="outline" onClick={() => act(`/escala/trocas/${t.id}/aprovar`, { aprovar: false })} data-testid={`troca-reprovar-${t.id}`}>Não aprovar</Button></>}
                {["pendente", "aguardando_gerente"].includes(t.status) && t.de_id === user.id && <Button size="sm" variant="ghost" onClick={() => act(`/escala/trocas/${t.id}/cancelar`)} data-testid={`troca-cancelar-${t.id}`}>Cancelar</Button>}
              </div>
            </div>
          </Card>
        );
      })}
      {!items.length && <p className="text-sm text-muted-foreground" data-testid="trocas-vazio">Nenhuma troca ou cessão.</p>}
    </div>
  );
}
