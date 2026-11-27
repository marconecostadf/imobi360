import { useEffect, useState } from "react";
import { Pin, PinOff, PanelTopOpen } from "lucide-react";

// Fixar kanban: salvo por usuário neste dispositivo
export function useFixoKanban(uid) {
  const k = `kanban_fixo_${uid}`;
  const [f, setF] = useState(() => localStorage.getItem(k) === "1");
  return [f, (v) => { setF(v); localStorage.setItem(k, v ? "1" : "0"); }];
}

// Título da tela ao lado da data no cabeçalho (Layout escuta o evento)
export function useTituloTela(t) {
  useEffect(() => {
    window.__tituloTela = t;
    window.dispatchEvent(new CustomEvent("titulo-tela", { detail: t }));
    return () => { window.__tituloTela = ""; window.dispatchEvent(new CustomEvent("titulo-tela", { detail: "" })); };
  }, [t]);
}

export function FixarBtns({ fixo, setFixo, resumo, setResumo }) {
  const cls = "flex h-8 items-center gap-1 rounded-full border px-3 text-xs font-bold transition-colors";
  return (
    <div className="flex items-center gap-2">
      {fixo && <button type="button" onClick={(e) => { e.stopPropagation(); setResumo(!resumo); }} className={`${cls} ${resumo ? "bg-amber-500 text-white" : "bg-card hover:bg-secondary"}`} data-testid="crm-resumo-btn" aria-pressed={resumo}><PanelTopOpen className="h-3.5 w-3.5" />RESUMO</button>}
      <button type="button" onClick={() => { setFixo(!fixo); setResumo(false); }} className={`${cls} ${fixo ? "bg-primary text-primary-foreground" : "bg-card hover:bg-secondary"}`} data-testid="crm-fixar-btn" aria-pressed={fixo} title={fixo ? "Desafixar kanban" : "Fixar kanban no topo"}>
        {fixo ? <PinOff className="h-3.5 w-3.5" /> : <Pin className="h-3.5 w-3.5" />}{fixo ? "DESAFIXAR" : "FIXAR KANBAN"}
      </button>
    </div>
  );
}
