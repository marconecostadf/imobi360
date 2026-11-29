import { useEffect, useState } from "react";
import { CloudOff } from "lucide-react";
import { api } from "@/lib/api";
import { pendentes, sincronizar } from "@/lib/fichaOffline";
import { nomeAparelho } from "@/version";

// Avaliações guardadas no aparelho e ainda não enviadas: alerta fixo, tentativa de envio ao voltar a internet e aviso ao servidor (push enquanto houver pendência)
export function PendenciasOffline() {
  const [ids, setIds] = useState([]);
  useEffect(() => {
    navigator.storage?.persist?.().catch(() => {}); // pede armazenamento PERSISTENTE (o navegador não apaga as fichas guardadas)
    let ultimo = null;
    const checar = async () => {
      let p = await pendentes().catch(() => []);
      if (p.length && navigator.onLine) { for (const id of p) await sincronizar(id).catch(() => null); p = await pendentes().catch(() => p); }
      setIds(p);
      const chave = p.join(",");
      if (navigator.onLine && chave !== ultimo) api.post("/pwa/pendencias", { n: p.length, ids: p, aparelho: nomeAparelho() }).then(() => { ultimo = chave; }).catch(() => {});
    };
    checar();
    const t = setInterval(checar, 60000);
    window.addEventListener("online", checar);
    window.addEventListener("ficha-salva", checar);
    return () => { clearInterval(t); window.removeEventListener("online", checar); window.removeEventListener("ficha-salva", checar); };
  }, []);
  if (!ids.length) return null;
  return (
    <div className="sticky top-16 z-10 flex items-center gap-2 border-b border-amber-300 bg-amber-100 px-4 py-2 text-sm font-semibold text-amber-900 sm:px-8" data-testid="pendencias-offline">
      <CloudOff className="h-4 w-4 shrink-0" />Você tem {ids.length} avaliação(ões) não enviada(s) – conecte-se à internet
    </div>);
}
