import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { RefreshCw, X } from "lucide-react";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";

export const WEB_VERSAO_KEY = "luh_web_versao";
export const APP_VERSAO = { numero: "", publicada_em: "" };

export default function AvisoVersao() {
  const [v, setV] = useState(null);
  const [fechado, setFechado] = useState(false);
  useEffect(() => {
    api.get("/app/versao", { params: { plataforma: "web", versao: localStorage.getItem(WEB_VERSAO_KEY) || "" } }).then((r) => {
      if (!localStorage.getItem(WEB_VERSAO_KEY) && r.data.versao) localStorage.setItem(WEB_VERSAO_KEY, r.data.versao);
      APP_VERSAO.numero = r.data.versao;
      APP_VERSAO.publicada_em = r.data.atual?.publicada_em || "";
      setV(r.data);
    }).catch(() => {});
  }, []);
  if (!v?.nova || fechado) return null;
  const n = v.nova;
  return (
    <div className="flex flex-wrap items-center gap-3 bg-amber-100 px-4 py-2 text-sm text-amber-900" data-testid="aviso-versao">
      <b>Nova versão {n.numero} disponível – publicada em {new Date(n.publicada_em).toLocaleDateString("pt-BR")}</b>
      <span className="line-clamp-1 text-amber-800">{n.notas}</span>
      <Button size="sm" onClick={() => { localStorage.setItem(WEB_VERSAO_KEY, n.numero); window.location.reload(); }} data-testid="aviso-versao-atualizar"><RefreshCw className="mr-1 h-4 w-4" />Atualizar agora</Button>
      <Link to="/sobre" className="underline">Detalhes</Link>
      {n.tipo !== "obrigatoria" && <button onClick={() => setFechado(true)} title="Lembrar depois" aria-label="Lembrar depois" className="ml-auto" data-testid="aviso-versao-depois"><X className="h-4 w-4" /></button>}
    </div>
  );
}
