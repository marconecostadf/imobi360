import { useEffect } from "react";
import { AlertTriangle, Clock, XCircle } from "lucide-react";
import { brl, fmtDateTime } from "@/lib/api";
import { Button } from "@/components/ui/button";

const pct = (v) => `${String(+Number(v || 0).toFixed(2)).replace(".", ",")}%`;
export const PEDIR = "Pedir aprovação ao gerente";

/** Simulação em edição com desconto do corretor acima do limite: explica o bloqueio e pede a aprovação. */
export function PedirAprovacao({ cens, nome, onPedir, disabled, busy }) {
  const acima = cens.map((x, i) => ({ r: x.res, n: nome(x) || `Cenário ${i + 1}` })).filter((x) => x.r?.desconto_requer_aprovacao);
  if (!acima.length) return null;
  return (
    <div className="space-y-3 rounded-xl border-2 border-red-300 bg-red-50 p-4 text-sm text-red-900" data-testid="desconto-pedir-aprovacao">
      {acima.map((x, i) => <p key={i} className="flex gap-2"><AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" /><span>{cens.length > 1 && <b>{x.n}: </b>}{x.r.desconto_aviso}</span></p>)}
      <p>Copiar, baixar, imprimir e enviar ficam bloqueados até o gerente aprovar.</p>
      <Button className="min-h-[44px] w-full rounded-xl sm:w-auto" onClick={onPedir} disabled={disabled || busy} data-testid="desconto-pedir-btn">{busy ? "Enviando…" : PEDIR}</Button>
    </div>
  );
}

/** Simulação salva: situação do pedido de desconto (aguardando ou recusado) e, para quem aprova, a decisão. */
export function SituacaoDesconto({ o, podeDecidir, onDecidir, recarregar }) {
  const aguardando = o.status === "aguardando_desconto";
  useEffect(() => { // o corretor deixa a tela aberta: ela libera sozinha quando o gerente aprova
    if (!aguardando) return undefined;
    const t = setInterval(() => { if (!document.hidden) recarregar(); }, 20000);
    return () => clearInterval(t);
  }, [aguardando, o.id]); // eslint-disable-line
  const d = o.desconto_pedido, dec = o.desconto_decisao;
  if (!aguardando && o.status !== "desconto_recusado") return null;
  return (
    <div className={`mb-4 space-y-2 rounded-xl border-2 p-4 text-sm ${aguardando ? "border-amber-400 bg-amber-50 text-amber-900" : "border-red-300 bg-red-50 text-red-900"}`} data-testid="desconto-situacao">
      <p className="flex items-center gap-2 font-semibold">{aguardando ? <Clock className="h-4 w-4 shrink-0" /> : <XCircle className="h-4 w-4 shrink-0" />}{aguardando ? "Desconto aguardando aprovação do gerente" : `Desconto recusado${dec?.por ? ` por ${dec.por}` : " pelo gerente"}`}</p>
      {d && <p data-testid="desconto-solicitado">Desconto solicitado: <b>{brl(d.valor)} ({pct(d.pct)})</b>. Limite do corretor: {d.limite}. Pedido por {d.por} em {fmtDateTime(d.em)}.</p>}
      {aguardando && podeDecidir ? (
        <div className="flex flex-wrap gap-2">
          <Button size="sm" onClick={() => onDecidir(true)} data-testid="orc-aprovar-desconto">Aprovar desconto</Button>
          <Button size="sm" variant="outline" onClick={() => onDecidir(false)} data-testid="orc-recusar-desconto">Recusar</Button>
        </div>
      ) : <p>{aguardando ? "Copiar, baixar, imprimir e enviar ficam liberados aqui depois da aprovação." : "Clique em Editar e informe um desconto menor para continuar."}</p>}
    </div>
  );
}
