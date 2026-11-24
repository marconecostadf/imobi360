// Regras puras de escolha do WhatsApp no app Android (sem dependências nativas)
export const PKG: Record<string, string> = { whatsapp: "com.whatsapp", business: "com.whatsapp.w4b" };
export const NOME: Record<string, string> = { whatsapp: "WhatsApp", business: "WhatsApp Business" };

// Decisão pura (testável): qual app abrir no Android
export function decidir(pref: string | undefined, instalados: string[]) {
  const tem = Object.keys(PKG).filter((k) => instalados.includes(PKG[k]));
  if (!tem.length) return { acao: "web" as const, aviso: "WhatsApp não encontrado neste celular" };
  const sumiu = (pref === "whatsapp" || pref === "business") && !tem.includes(pref);
  if (!sumiu && (pref === "whatsapp" || pref === "business")) return { acao: "abrir" as const, app: pref };
  if (pref === "perguntar" && tem.length === 2) return { acao: "perguntar" as const, opcoes: tem, gravar: false };
  if (tem.length === 1) return { acao: "abrir" as const, app: tem[0], gravar: pref !== "perguntar", aviso: sumiu ? `${NOME[pref!]} não está mais instalado – passando a usar o ${NOME[tem[0]]}` : undefined };
  return { acao: "perguntar" as const, opcoes: tem, gravar: true, aviso: sumiu ? `${NOME[pref!]} não está mais instalado` : undefined };
}

