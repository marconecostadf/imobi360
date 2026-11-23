import { useEffect, useState } from "react";
import { toast } from "sonner";
import { AlertTriangle } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { Button } from "@/components/ui/button";

export const usePendentes = (ativo) => {
  const [l, setL] = useState([]);
  const load = () => { if (ativo) api.get("/escalas-pendentes").then((r) => setL(r.data)).catch(() => setL([])); };
  useEffect(load, [ativo]); // eslint-disable-line
  return [l, load];
};

export const celulasPend = (l) => Object.assign({}, ...l.map((x) => x.celulas || {}));

export function PendentesBanner({ lista, onAplicado }) {
  const aplicar = async (c, confirmar = false) => {
    try { const { data } = await api.post(`/escalas/${c.copia_id}/aplicar`, { confirmar, motivo: "" }); toast.success(`Escala publicada atualizada: ${data.alteracoes} alteração(ões)`); onAplicado?.(); }
    catch (e) {
      const d = e.response?.data?.detail;
      if (d?.code === "confirmar_publicacao" && window.confirm(`Alertas:\n• ${d.alertas.join("\n• ")}\n\nAtualizar a escala publicada mesmo assim?`)) return aplicar(c, true);
      toast.error(errMsg(e));
    }
    return undefined;
  };
  if (!lista.length) return null;
  return (
    <div className="mb-3 space-y-2" data-testid="pendentes-banner">
      {lista.map((c) => (
        <div key={c.copia_id} className="flex flex-wrap items-center gap-3 rounded-lg border-2 border-amber-400 bg-amber-50 p-3 text-sm text-amber-900" data-testid={`pendentes-${c.origem_id}`}>
          <AlertTriangle className="h-5 w-5 shrink-0" />
          <p className="flex-1 font-semibold" data-testid={`pendentes-txt-${c.origem_id}`}>
            Há alterações pendentes ({c.vagas_preenchidas} vaga(s) preenchida(s){c.vagas_abertas ? `, ${c.vagas_abertas} sem corretor` : ""}) – {c.nome}
            <span className="block text-xs font-normal">{c.pode_aplicar ? "Elas só valem na escala publicada (Escala Geral, Minha escala e Roleta do Plantão) depois de aplicar." : "Aguardando o Gerente Administrativo aplicar na escala publicada."}</span>
          </p>
          {c.pode_aplicar && <Button size="sm" onClick={() => aplicar(c)} data-testid={`pendentes-aplicar-${c.origem_id}`}>Aplicar alterações</Button>}
        </div>
      ))}
    </div>
  );
}
