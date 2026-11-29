import { useState } from "react";
import { Smartphone } from "lucide-react";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { ComoInstalar } from "@/components/InstalarApp";

// "Como instalar o Imobi360" (celular e computador): tela de login e Sobre o sistema
export function ComoInstalarLink({ className = "", testid = "como-instalar-link", botao }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button type="button" onClick={() => setOpen(true)} className={botao ? "inline-flex items-center gap-2 rounded-full border px-4 py-2 text-sm font-semibold hover:bg-secondary " + className : "inline-flex items-center gap-1 text-sm font-semibold text-primary hover:underline " + className} data-testid={testid}>
        <Smartphone className="h-4 w-4" />Como instalar o Imobi360
      </button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-h-[90vh] max-w-lg overflow-y-auto" data-testid="como-instalar-dialog">
          <DialogHeader><DialogTitle>Como instalar o Imobi360</DialogTitle></DialogHeader>
          <ComoInstalar />
        </DialogContent>
      </Dialog>
    </>);
}
