import { useState } from "react";
import { MapPin } from "lucide-react";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";

export const mapaPonto = (lat, lng) => `https://www.google.com/maps/search/?api=1&query=${lat},${lng}`;

// Antes de gravar um ponto de plantão: o gestor confere no Google Maps e só então salva ("Conferi, salvar ponto").
export function useConferirPonto() {
  const [c, setC] = useState(null);
  const [aberto, setAberto] = useState(false);
  const [busy, setBusy] = useState(false);
  const abrir = (ponto) => { setAberto(false); setC(ponto); };
  const fechar = () => setC(null);
  const salvar = async () => { setBusy(true); try { await c.onSalvar(); setC(null); } finally { setBusy(false); } };
  const el = (
    <Dialog open={!!c} onOpenChange={(o) => !o && fechar()}>
      {c && <DialogContent className="w-[calc(100%-1.5rem)] max-w-md rounded-lg" data-testid="conferir-ponto-dialog">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2"><MapPin className="h-5 w-5 text-primary" />{c.titulo || "Conferir o ponto no Google Maps"}</DialogTitle>
          <DialogDescription>Abra o Google Maps e confira se o ponto está no lugar certo do plantão. O ponto só é gravado depois que você confirmar.</DialogDescription>
        </DialogHeader>
        <p className="text-sm" data-testid="conferir-ponto-coord"><b>{c.lat}, {c.lng}</b>{c.precisao != null ? ` · precisão ±${c.precisao} m` : ""}</p>
        {c.precisao > 50 && <p className="text-xs font-semibold text-red-700" data-testid="conferir-ponto-fraca">Precisão fraca: em computador ou longe do local a posição pode estar errada. O ideal é coletar pelo celular, no local, ao ar livre.</p>}
        {c.detalhe && <p className="text-xs text-muted-foreground">{c.detalhe}</p>}
        <a href={mapaPonto(c.lat, c.lng)} target="_blank" rel="noreferrer" onClick={() => setAberto(true)} data-testid="conferir-ponto-mapa"
          className="inline-flex w-full items-center justify-center rounded-md bg-amber-600 px-3 py-2 text-sm font-semibold text-white transition-colors hover:bg-amber-700">Abrir no Google Maps para conferir</a>
        <Button className="w-full" disabled={!aberto || busy} onClick={salvar} data-testid="conferir-ponto-salvar">{aberto ? (busy ? "Salvando…" : c.rotulo || "Conferi, salvar ponto") : "Abra o mapa primeiro"}</Button>
        <div className="flex flex-wrap gap-2">
          {c.onRecoletar && <Button variant="outline" className="flex-1" disabled={busy} onClick={() => { fechar(); c.onRecoletar(); }} data-testid="conferir-ponto-recoletar">Coletar de novo</Button>}
          <Button variant="ghost" className="flex-1" disabled={busy} onClick={fechar} data-testid="conferir-ponto-cancelar">Cancelar</Button>
        </div>
      </DialogContent>}
    </Dialog>
  );
  return [el, abrir];
}
