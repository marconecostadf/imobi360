import { useEffect, useState } from "react";
import { api } from "@/lib/api";

// Algum produto usa o espelho de vendas? Se nenhum usa, o menu Espelho e os atalhos para ele somem.
// Começa como "sim" para o menu não piscar; atualiza quando um produto é salvo (evento "espelho-mudou").
let cache = null;
export const avisarEspelhoMudou = () => { cache = null; window.dispatchEvent(new Event("espelho-mudou")); };
export function useEspelhoAtivo(ligado = true) {
  const [ativo, setAtivo] = useState(cache ?? true);
  useEffect(() => {
    if (!ligado) return undefined;
    let vivo = true;
    const ler = () => api.get("/espelho/ativo").then((r) => { cache = !!r.data.ativo; vivo && setAtivo(cache); }).catch(() => {});
    if (cache === null) ler(); else setAtivo(cache);
    const ouvir = () => ler();
    window.addEventListener("espelho-mudou", ouvir);
    return () => { vivo = false; window.removeEventListener("espelho-mudou", ouvir); };
  }, [ligado]);
  return ativo;
}
