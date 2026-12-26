/** Desconto máximo que o corretor pode dar no produto (mesma regra de backend/calc.py limite_corretor). Valor 0 = corretor não dá desconto. */
export const limiteCorretor = (regras: any): { tipo: string; valor: number } => {
  const mx = regras?.desconto_max_corretor;
  if (mx?.tipo === "valor") return { tipo: "valor", valor: Number(mx.valor) || 0 };
  return { tipo: "pct", valor: Number(mx?.valor) || Number(regras?.limite_desconto_corretor_pct) || 0 };
};
