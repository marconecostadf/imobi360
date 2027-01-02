import { ArrowLeftRight, CalendarCheck, CalendarDays, CalendarOff, BellRing, Gauge, Hammer, ListPlus, MapPin, MessageSquareText, PencilRuler, Shuffle, Sun, TriangleAlert } from "lucide-react";

// Botões de navegação da tela Escala — espelhado em mobile/src/components/escala/Aba.tsx
const ICONES = { minha: CalendarCheck, geral: CalendarDays, trocas: ArrowLeftRight, solicitacoes: MessageSquareText, montar: Hammer, editar: PencilRuler, avisos: BellRing, locais: MapPin, painel: Gauge,
  conflitos: TriangleAlert, restricoes: CalendarOff, preferencias: Sun, roleta: Shuffle, quantidades: ListPlus };

export function AbaBtn({ chave, label, ativa, onClick, aviso }) {
  const Icone = ICONES[chave] || CalendarDays;
  return (
    <button type="button" onClick={onClick} aria-current={ativa ? "page" : undefined} data-testid={`escala-aba-${chave}`}
      className={`relative flex min-h-14 items-center gap-2 rounded-xl border-2 px-2.5 sm:gap-2.5 sm:px-3 py-2 text-left text-sm font-semibold leading-tight shadow-sm transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 active:scale-[0.98] ${ativa ? "border-primary bg-primary text-primary-foreground shadow-md" : "bg-card text-foreground hover:border-primary/50 hover:shadow-md"}`}>
      <span className={`grid h-9 w-9 shrink-0 place-items-center rounded-lg ${ativa ? "bg-white/20" : "bg-primary/10 text-primary"}`}><Icone className="h-5 w-5" /></span>
      <span className="min-w-0">{label.replace("disponibil", "disponi\u00adbil")}</span>
      {aviso > 0 && <span className="absolute -right-2 -top-2 grid h-6 min-w-6 place-items-center rounded-full bg-red-600 px-1.5 text-xs font-bold text-white" data-testid={`escala-aba-${chave}-aviso`}>{aviso}</span>}
    </button>
  );
}
