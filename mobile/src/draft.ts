// Rascunho do orçamento/proposta enquanto o usuário escolhe o lote no espelho (equivale ao sessionStorage do web).
const store: Record<string, any> = {};
export type Para = "orcamento" | "proposta";
export const salvarRascunho = (para: Para, d: any) => { store[para] = d; };
export const lerRascunho = (para: Para) => store[para] || null;
export const AVISO_ESPELHO = "Ao trocar o loteamento, as condições do orçamento serão reiniciadas e você escolherá o lote no espelho. Deseja continuar?";
/** URL do espelho no modo "escolher lote" (t força reaplicar o loteamento mesmo se a aba já estava nele). */
export const urlEspelho = (lid: string, para: Para, cli?: string) => `/espelho?l=${lid}&para=${para}&cli=${cli || ""}&t=${Date.now()}`;
/** Sai do orçamento/proposta para o espelho sem deixar a tela antiga empilhada (evita telas duplicadas ao voltar). */
export function irAoEspelho(router: any, lid: string, para: Para, cli?: string) {
  const url = urlEspelho(lid, para, cli);
  if (router.canDismiss()) { router.dismissAll(); router.navigate(url); } else router.replace(url);
}
