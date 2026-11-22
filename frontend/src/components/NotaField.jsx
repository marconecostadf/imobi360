import { useEffect, useRef, useState } from "react";
import { Maximize2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";

export const MAX_NOTA = 5000;

// Campo de anotação: 6 linhas, cresce até 15, "Expandir" em tela cheia, limite 5.000 com contador.
export function NotaField({ label, value, onChange, testid, placeholder }) {
  const ref = useRef(null);
  const [cheio, setCheio] = useState(null);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const lh = parseFloat(getComputedStyle(el).lineHeight) || 20;
    el.style.height = "auto";
    el.style.height = `${Math.min(Math.max(el.scrollHeight, lh * 6 + 16), lh * 15 + 16)}px`;
  }, [value]);
  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between">
        {label && <label className="text-xs font-semibold text-muted-foreground">{label}</label>}
        <button type="button" className="flex items-center gap-1 text-xs text-primary" onClick={() => setCheio(value || "")} data-testid={`${testid}-expandir`}><Maximize2 className="h-3 w-3" />Expandir</button>
      </div>
      <textarea ref={ref} rows={6} maxLength={MAX_NOTA} placeholder={placeholder} value={value} onChange={(e) => onChange(e.target.value)}
        className="w-full resize-none overflow-y-auto rounded-md border bg-background p-2 text-sm leading-5" data-testid={testid} />
      <p className="text-right text-[11px] text-muted-foreground" data-testid={`${testid}-contador`}>{(value || "").length}/{MAX_NOTA}</p>
      {cheio != null && <Dialog open onOpenChange={() => setCheio(null)}>
        <DialogContent className="flex h-[92vh] max-w-4xl flex-col" data-testid={`${testid}-tela-cheia`}>
          <DialogHeader><DialogTitle>{label || "Anotação"}</DialogTitle></DialogHeader>
          <textarea autoFocus maxLength={MAX_NOTA} value={cheio} onChange={(e) => setCheio(e.target.value)} className="flex-1 resize-none rounded-md border p-3 text-sm leading-5" data-testid={`${testid}-cheio-texto`} />
          <p className="text-right text-[11px] text-muted-foreground">{cheio.length}/{MAX_NOTA}</p>
          <DialogFooter><Button variant="outline" onClick={() => setCheio(null)} data-testid={`${testid}-cheio-cancelar`}>Cancelar</Button>
            <Button onClick={() => { onChange(cheio); setCheio(null); }} data-testid={`${testid}-cheio-salvar`}>Salvar</Button></DialogFooter>
        </DialogContent></Dialog>}
    </div>
  );
}

// Texto de anotação no histórico: quebras de linha preservadas, "ver mais / ver menos" para textos longos.
export function TextoLongo({ texto, testid, limite = 400 }) {
  const [aberto, setAberto] = useState(false);
  const longo = (texto || "").length > limite;
  return (
    <span className="whitespace-pre-wrap break-words" data-testid={testid}>
      {longo && !aberto ? `${texto.slice(0, limite)}…` : texto}
      {longo && <button type="button" className="ml-1 text-xs font-semibold text-primary" onClick={() => setAberto(!aberto)} data-testid={testid && `${testid}-ver`}>{aberto ? "ver menos" : "ver mais"}</button>}
    </span>
  );
}
