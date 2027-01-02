import { useEffect } from "react";
import { AlertTriangle, Clock, XCircle } from "lucide-react";
import { brl, fmtDateTime } from "@/lib/api";
import { Button } from "@/components/ui/button";

const pct = (v) => `${String(+Number(v || 0).toFixed(2)).replace(".", ",")}%`;
export const PEDIR = "Pedir autorização ao gerente";
const avisosDe = (r) => (r?.avisos_aprovacao?.length ? r.avisos_aprovacao : r?.desconto_aviso ? [r.desconto_aviso] : []);

/** Simulação em edição fora das regras do produto (crítica ou desconto acima do limite): explica o bloqueio e pede a autorização.
    Quem tem a função de autorizar vê o aviso e salva direto. */
export function PedirAprovacao({ cens, nome, onPedir, disabled, busy }) {
  const com = cens.map((x, i) => ({ r: x.res, n: nome(x) || `Cenário ${i + 1}` }));
  const acima = com.filter((x) => x.r?.desconto_requer_aprovacao);
  const minhas = com.filter((x) => !x.r?.desconto_requer_aprovacao && x.r?.criticas?.length);
  const temErro = cens.some((x) => x.res?.erros?.length);
  const linhas = (xs, f) => xs.flatMap((x, i) => f(x.r).map((m) => <p key={`${i}${m}`} className="flex gap-2"><AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" /><span>{cens.length > 1 && <b>{x.n}: </b>}{m}</span></p>));
  if (!acima.length) {
    if (!minhas.length) return null;
    return (
      <div className="space-y-2 rounded-xl border-2 border-amber-400 bg-amber-50 p-4 text-sm text-amber-900" data-testid="critica-autorizada">
        {linhas(minhas, (r) => r.criticas.map((c) => c.msg))}
        <p>Alerta: condição fora do padrão. Você está autorizado(a): ao salvar, a simulação já fica liberada e isso aparece no histórico.</p>
      </div>
    );
  }
  return (
    <div className="space-y-3 rounded-xl border-2 border-red-300 bg-red-50 p-4 text-sm text-red-900" data-testid="desconto-pedir-aprovacao">
      {linhas(acima, avisosDe)}
      <p>{temErro ? "Corrija antes os outros erros mostrados na simulação. Depois é possível pedir a autorização." : "A simulação fica salva como pedido. Copiar, baixar, imprimir e enviar são liberados quando o gerente aprovar."}</p>
      <Button className="min-h-[44px] w-full rounded-xl sm:w-auto" onClick={onPedir} disabled={disabled || busy} data-testid="desconto-pedir-btn">{busy ? "Enviando…" : PEDIR}</Button>
    </div>
  );
}

/** Simulação salva: situação do pedido (aguardando ou recusado) e, para quem aprova, a decisão. */
export function SituacaoDesconto({ o, podeDecidir, onDecidir, recarregar }) {
  const aguardando = o.status === "aguardando_desconto";
  useEffect(() => { // o corretor deixa a tela aberta: ela libera sozinha quando o gerente aprova
    if (!aguardando) return undefined;
    const t = setInterval(() => { if (!document.hidden) recarregar(); }, 20000);
    return () => clearInterval(t);
  }, [aguardando, o.id]); // eslint-disable-line
  const d = o.desconto_pedido, dec = o.desconto_decisao;
  if (!aguardando && o.status !== "desconto_recusado") return null;
  const crit = d?.criticas || [];
  const oque = crit.length ? "Pedido de autorização" : "Desconto";
  return (
    <div className={`mb-4 space-y-2 rounded-xl border-2 p-4 text-sm ${aguardando ? "border-amber-400 bg-amber-50 text-amber-900" : "border-red-300 bg-red-50 text-red-900"}`} data-testid="desconto-situacao">
      <p className="flex items-center gap-2 font-semibold">{aguardando ? <Clock className="h-4 w-4 shrink-0" /> : <XCircle className="h-4 w-4 shrink-0" />}{aguardando ? `${oque} aguardando aprovação do gerente` : `${oque} recusado${dec?.por ? ` por ${dec.por}` : " pelo gerente"}`}</p>
      {crit.length > 0 && <ul className="list-disc space-y-1 pl-6" data-testid="criticas-pedido">{crit.map((c) => <li key={c}>{c}</li>)}</ul>}
      {d?.valor > 0 && <p data-testid="desconto-solicitado">Desconto solicitado: <b>{brl(d.valor)} ({pct(d.pct)})</b>. Limite do corretor: {d.limite}.</p>}
      {d?.valor_calculo > 0 && <p data-testid="desconto-valor-informado">Valor informado: <b>{brl(d.valor_calculo)}</b>. Valor do lote: {brl(d.valor_lote)}.</p>}
      {d && <p>Pedido por {d.por} em {fmtDateTime(d.em)}.</p>}
      {aguardando && podeDecidir ? (
        <div className="flex flex-wrap gap-2">
          <Button size="sm" onClick={() => onDecidir(true)} data-testid="orc-aprovar-desconto">{crit.length ? "Autorizar" : "Aprovar desconto"}</Button>
          <Button size="sm" variant="outline" onClick={() => onDecidir(false)} data-testid="orc-recusar-desconto">Recusar</Button>
        </div>
      ) : <p>{aguardando ? "Copiar, baixar, imprimir e enviar ficam liberados aqui depois da aprovação." : crit.length ? "Clique em Editar e ajuste a simulação para continuar." : "Clique em Editar e informe um desconto menor para continuar."}</p>}
    </div>
  );
}
