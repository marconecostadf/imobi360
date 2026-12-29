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
  return lista.map((x: any, i: number) => (i < s || (x.data_ajustada && !sobrescrever) ? x : { ...x, vencimento: addMes(primeira, i - s, dia), data_ajustada: false, data_seguida: false }));
};

const diaDo = (v: string) => Number((v || "").split("-")[2]);

// Dia das parcelas seguintes à 1ª (que é livre): o mesmo dia; se o produto não permitir, o maior dia permitido antes dele (ou o 1º permitido)
export const diaSeguinte = (v: string, dias: number[]) => {
  const d = diaDo(v);
  return !dias.length || dias.includes(d) ? d : dias.filter((x) => x < d).pop() || dias[0];
};

// Mudou a data da parcela i: as seguintes vão para o mesmo dia nos meses consecutivos (data_seguida = preenchida sozinha)
export const seguirData = (lista: any[], i: number, v: string, dias: number[]) => lista.map((x: any, k: number) => {
  if (k < i) return x;
  return k === i ? { ...x, vencimento: v, data_ajustada: true, data_seguida: false } : { ...x, vencimento: addMes(v, k - i, i ? diaDo(v) : diaSeguinte(v, dias)), data_ajustada: false, data_seguida: true };
});

// Mudou a quantidade com datas já ajustadas: mantém as datas e completa as parcelas novas mês a mês. null = nada ajustado
export const manterDatas = (novas: any[], lista: any[], dias: number[]) => {
  const ref = lista.filter((x: any) => x.data_ajustada).pop();
  if (!ref) return null;
  const n = lista.length;
  const ult = lista[n - 1];
  const base = ult.data_seguida ? ref : ult;
  const dia = base === lista[0] ? diaSeguinte(base.vencimento, dias) : diaDo(base.vencimento);
  return novas.map((x: any, k: number) => (k < n
    ? { ...x, vencimento: lista[k].vencimento, data_ajustada: !!lista[k].data_ajustada, data_seguida: !!lista[k].data_seguida }
    : { ...x, vencimento: addMes(ult.vencimento, k - n + 1, dia), data_ajustada: false, data_seguida: true }));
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
