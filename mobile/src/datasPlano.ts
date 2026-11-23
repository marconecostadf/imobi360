// Datas do plano de pagamento na emissão da proposta: mesmo dia em todas as parcelas (mês a mês), datas ajustadas manualmente preservadas.
export const pad = (n: number) => String(n).padStart(2, "0");
export const hojeISO = () => { const d = new Date(); return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`; };
export const toISO = (br: string) => (br && br.includes("/") ? br.split("/").reverse().join("-") : br || "");

export const addMes = (iso: string, k: number, dia?: number) => {
  const [y, m, d] = iso.split("-").map(Number);
  const t = new Date(y, m - 1 + k, 1);
  const ult = new Date(t.getFullYear(), t.getMonth() + 1, 0).getDate();
  return `${t.getFullYear()}-${pad(t.getMonth() + 1)}-${pad(Math.min(dia || d, ult))}`;
};

export const diasDe = (regras: any) => (regras?.dias_vencimento || []).map(Number).filter(Boolean).sort((a: number, b: number) => a - b);

// 1º dia permitido depois da data da proposta
export const proxPermitido = (hoje: string, dias: number[]) => {
  if (!dias.length) return addMes(hoje, 1);
  const [y, m, d] = hoje.split("-").map(Number);
  for (let k = 1; k <= 62; k += 1) {
    const t = new Date(y, m - 1, d + k);
    if (dias.includes(t.getDate())) return `${t.getFullYear()}-${pad(t.getMonth() + 1)}-${pad(t.getDate())}`;
  }
  return addMes(hoje, 1);
};

// Data no mês da base com o dia escolhido (último dia se o mês não tiver); se cair antes da proposta, mês seguinte
export const comDia = (base: string, dia: number, hoje: string) => { const v = addMes(base, 0, dia); return v <= hoje ? addMes(base, 1, dia) : v; };

export const inicioParcelas = (lista: any[], hoje: string) => (lista[0] && (lista[0].vencimento || "") <= hoje ? 1 : 0);

export const aplicarDia = (lista: any[], { dia, primeira, hoje, sobrescrever }: any) => {
  const s = inicioParcelas(lista, hoje);
  return lista.map((x: any, i: number) => (i < s || (x.data_ajustada && !sobrescrever) ? x : { ...x, vencimento: addMes(primeira, i - s, dia), data_ajustada: false }));
};

export const erroData = (v: string, i: number, dias: number[], hoje: string, ant?: string) => {
  if (!v) return "";
  if (v < hoje) return "Data não pode ser anterior à data da proposta";
  if (ant && v <= ant) return "Cada vencimento deve ser posterior ao anterior";
  const d = Number(v.split("-")[2]);
  if (i > 0 && dias.length && !dias.includes(d)) return `Dia não permitido para este produto – dias permitidos: ${dias.map(pad).join(", ")}`;
  return "";
};


/** Espelha frontend/src/lib/datasPlano.js */

// "Parcelar em N x": novas parcelas no dia escolhido (ou no 1º dia permitido)
export const noDia = (lista: any[], dia: number | undefined, dias: number[], hoje: string) => {
  if (!dia && !dias.length) return lista;
  const d = dia || Number(proxPermitido(hoje, dias).split("-")[2]);
  const s = inicioParcelas(lista, hoje);
  return aplicarDia(lista, { dia: d, primeira: comDia(lista[s]?.vencimento || hoje, d, hoje), hoje, sobrescrever: true });
};
