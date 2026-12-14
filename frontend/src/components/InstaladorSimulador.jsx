import { useState } from "react";
import { toast } from "sonner";
import { Calculator, Download } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { salvarSim } from "@/lib/session";
import { Button } from "@/components/ui/button";

const OCULTO = "sim_card_oculto";

/** Painel: instalador do simulador independente. Gera a chave do aparelho com a sessão atual e abre o /simulador para instalar. */
export function InstaladorSimulador() {
  const [oculto, setOculto] = useState(localStorage.getItem(OCULTO) === "1");
  const [busy, setBusy] = useState(false);
  if (oculto) return null;
  const instalar = async () => {
    const win = window.open("about:blank", "_blank");
    setBusy(true);
    try {
      const { data } = await api.post("/simulador/chave");
      salvarSim(data);
      if (win) win.location.href = "/simulador?instalar=1"; else window.location.href = "/simulador?instalar=1";
    } catch (e) { win?.close(); toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  const ocultar = () => { localStorage.setItem(OCULTO, "1"); setOculto(true); };
  return (
    <div className="mb-6 flex flex-col gap-3 rounded-2xl border-2 border-primary/30 bg-primary/5 p-4 sm:flex-row sm:items-center" data-testid="dash-instalar-simulador">
      <div className="flex min-w-0 flex-1 items-center gap-3">
        <span className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-primary text-primary-foreground"><Calculator className="h-5 w-5" /></span>
        <div className="min-w-0">
          <p className="font-semibold">Simulador no celular e no PC</p>
          <p className="text-xs text-muted-foreground">Instale o simulador como um app separado: abre direto na simulação, sem passar pelo sistema. Tudo o que salvar fica no sistema.</p>
        </div>
      </div>
      <div className="flex items-center gap-3">
        <Button className="flex-1 rounded-full sm:flex-none" onClick={instalar} disabled={busy} data-testid="dash-instalar-simulador-btn"><Download className="mr-1 h-4 w-4" />{busy ? "Preparando…" : "Instalar simulador"}</Button>
        <button type="button" onClick={ocultar} className="shrink-0 text-xs text-muted-foreground underline" title="Não mostrar mais no painel" data-testid="dash-instalar-simulador-ocultar">Já instalei</button>
      </div>
    </div>
  );
}
