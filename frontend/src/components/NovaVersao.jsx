import { useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { api } from "@/lib/api";
import { BUILD_ID } from "@/version";
import { atualizarWeb } from "@/components/AvisoVersao";
import { Button } from "@/components/ui/button";

// Todos os perfis (navegador e PWA): build novo implantado → "Nova versão disponível – Atualizar" (limpa o cache do service worker antigo e recarrega)
export function NovaVersao() {
  const [nova, setNova] = useState(null);
  useEffect(() => {
    const checar = () => api.get("/version", { params: { t: Date.now() } }).then((r) => { if (r.data.build_id && r.data.build_id !== BUILD_ID) setNova(r.data.versao); }).catch(() => {});
    checar();
    const t = setInterval(checar, 5 * 60000);
    const vis = () => document.visibilityState === "visible" && checar();
    document.addEventListener("visibilitychange", vis);
    return () => { clearInterval(t); document.removeEventListener("visibilitychange", vis); };
  }, []);
  if (!nova) return null;
  return (
    <div className="flex flex-wrap items-center justify-center gap-3 bg-primary px-4 py-2 text-sm text-primary-foreground" data-testid="nova-versao-banner">
      <span>Nova versão disponível <b data-testid="nova-versao-numero">{nova}</b></span>
      <Button size="sm" variant="secondary" onClick={() => atualizarWeb()} data-testid="nova-versao-atualizar"><RefreshCw className="mr-1 h-4 w-4" />Atualizar</Button>
    </div>);
}
