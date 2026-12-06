import { useRef, useState } from "react";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";

const ROT = { leads: "Leads", roletas: "Roletas", locais: "Locais de plantão", corretores: "Corretores com foco nele", links: "Links de captação", mapeamentos: "Mapeamentos de origem", modelos: "Modelos de cadastro" };

// Antes de levar as ligações de um produto em uso para o principal: mostra o que vai junto e pede confirmação.
export function useConfirmarMigracao() {
  const [d, setD] = useState(null);
  const res = useRef(null);
  const pedir = (detail) => new Promise((ok) => { res.current = ok; setD(detail); });
  const fim = (v) => { setD(null); res.current?.(v); };
  const det = d?.detalhes || {};
  const el = (
    <Dialog open={!!d} onOpenChange={(o) => !o && fim(false)}>
      {d && <DialogContent className="max-h-[90vh] w-[calc(100%-1.5rem)] max-w-lg overflow-y-auto rounded-lg" data-testid="migrar-dialog">
        <DialogHeader>
          <DialogTitle>Levar as ligações para o produto principal?</DialogTitle>
          <DialogDescription>{d.message}</DialogDescription>
        </DialogHeader>
        <ul className="space-y-1.5 text-sm" data-testid="migrar-lista">
          {Object.entries(d.ligacoes || {}).filter(([, n]) => n).map(([k, n]) => (
            <li key={k} data-testid={`migrar-item-${k}`}><b>{n} {ROT[k] || k}</b>{det[k]?.length ? <span className="text-muted-foreground">: {det[k].filter(Boolean).join(", ")}</span> : null}</li>
          ))}
        </ul>
        {det.ponto && <p className="rounded-md bg-amber-50 p-2 text-xs text-amber-900" data-testid="migrar-ponto">{det.ponto}</p>}
        <p className="text-xs text-muted-foreground">Tudo fica registrado na auditoria. Os leads guardam de qual produto vieram.</p>
        <div className="flex flex-wrap gap-2">
          <Button className="flex-1" onClick={() => fim(true)} data-testid="migrar-confirmar">Confirmar e levar</Button>
          <Button variant="ghost" className="flex-1" onClick={() => fim(false)} data-testid="migrar-cancelar">Cancelar</Button>
        </div>
      </DialogContent>}
    </Dialog>
  );
  return [el, pedir];
}
