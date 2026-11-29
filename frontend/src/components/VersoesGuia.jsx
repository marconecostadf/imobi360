import { useState } from "react";
import { toast } from "sonner";
import { CheckCircle2, Circle } from "lucide-react";
import { api, errMsg } from "@/lib/api";
import { Card } from "@/components/Kit";
import { Button } from "@/components/ui/button";

// Publicação só web/PWA (APK encerrado na Etapa 4 da migração para PWA): a versão é a do build implantado
const PL = { pwa: "App instalado (PWA)", web: "Navegador" };
const nomes = (xs) => xs.filter((x) => x !== "android").map((x) => PL[x] || x).join(", ");

// Motivo (sempre visível) de o botão "Nova versão" estar desabilitado; null = habilitado
export function motivoNova(info) {
  if (!info) return "Carregando a versão do build implantado…";
  if (!info.build_web) return "Não foi possível ler a versão do build implantado (/version.json). Faça o Deploy de novo ou recarregue a página.";
  if (info.registro_build?.status === "publicada" && !info.faltam?.length) return `A versão ${info.build_web} já foi publicada. Faça um novo Deploy para gerar uma nova versão.`;
  if (info.registro_build) return `A versão ${info.build_web} do build implantado já está cadastrada. Use o passo a passo abaixo para publicá-la (não é preciso criar outra).`;
  return null;
}

// Passo 2: o que publicar agora, com o motivo quando não houver nada a fazer
function plano(info) {
  const bw = info.build_web, r = info.registro_build;
  if (!bw) return { motivo: motivoNova(info) };
  if (!r) return { acao: "criar", pls: ["pwa", "web"], rotulo: `Cadastrar e publicar ${bw} para: ${nomes(["pwa", "web"])}` };
  if (r.status !== "publicada") return { acao: "publicar", rotulo: `Publicar ${bw} para: ${nomes(r.plataformas || ["pwa", "web"])}` };
  const pls = (info.faltam || []).filter((x) => x !== "android");
  if (!pls.length) return { motivo: `A versão ${bw} já foi publicada. Faça um novo Deploy para gerar uma nova versão.`, feito: true };
  return { acao: "faltantes", pls, rotulo: `Publicar ${bw} também para: ${nomes(pls)}` };
}

function Passo({ n, titulo, ok, children, testid }) {
  return (
    <div className="flex gap-3" data-testid={testid}>
      {ok ? <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" /> : <Circle className="mt-0.5 h-5 w-5 shrink-0 text-muted-foreground" />}
      <div className="min-w-0 flex-1 space-y-1 text-sm"><p className="font-semibold">{n}. {titulo}</p>{children}</div>
    </div>);
}

export function VersoesGuia({ info, onAvisar, onDone }) {
  const [busy, setBusy] = useState(false);
  const [conf, setConf] = useState(false);
  if (!info) return null;
  const bw = info.build_web, r = info.registro_build, pl = plano(info);
  const run = async () => {
    if (!conf) { setConf(true); return; } // 2º clique confirma (publica de verdade para os usuários)
    setConf(false); setBusy(true);
    try {
      if (pl.acao === "faltantes") await api.post(`/app-versoes/${r.id}/publicar-faltantes`, { plataformas: pl.pls });
      else {
        const id = pl.acao === "criar" ? (await api.post("/app-versoes", { numero: bw, notas: `Versão ${bw}`, plataformas: pl.pls })).data.id : r.id;
        await api.post(`/app-versoes/${id}/publicar`);
      }
      toast.success(`Versão ${bw} publicada`);
      onDone();
    } catch (e) { toast.error(e.response ? errMsg(e) : e.message); onDone(); } finally { setBusy(false); }
  };
  const publicada = r?.status === "publicada";
  return (
    <Card className="mb-4 space-y-4 p-4" data-testid="versoes-guia">
      <h3 className="font-display text-lg font-semibold">Passo a passo da publicação</h3>
      <Passo n={1} titulo="Conferir" ok={!!bw} testid="guia-conferir">
        <p>Build implantado (site/PWA): <b data-testid="guia-build">{bw || "não identificado"}</b></p>
        <p>Publicada em: <b data-testid="guia-plataformas">{publicada ? nomes(info.publicada_em_plataformas || []) : "nenhuma plataforma"}</b></p>
        {info.alteracoes_nao_implantadas && <p className="text-sky-800" data-testid="guia-nao-implantadas">Há alterações ainda não implantadas. Faça o Deploy no Emergent para publicá-las.</p>}
      </Passo>
      <Passo n={2} titulo="Publicar" ok={pl.feito} testid="guia-publicar">
        {pl.acao && <Button size="sm" variant={conf ? "destructive" : "default"} disabled={busy} onClick={run} data-testid="guia-publicar-btn">{busy ? "Publicando…" : conf ? `Confirmar: publicar ${bw} para todos os usuários` : pl.rotulo}</Button>}
        {conf && <button type="button" className="ml-2 text-xs underline" onClick={() => setConf(false)} data-testid="guia-publicar-cancelar">Cancelar</button>}
        {pl.motivo && <p className={pl.feito ? "text-emerald-800" : "text-amber-800"} data-testid="guia-publicar-motivo">{pl.motivo}</p>}
      </Passo>
      <Passo n={3} titulo="Avisar usuários" ok={false} testid="guia-avisar">
        {publicada ? <Button size="sm" variant="outline" onClick={() => onAvisar(r)} data-testid="guia-avisar-btn">Avisar usuários sobre a {bw}</Button>
          : <p className="text-muted-foreground" data-testid="guia-avisar-motivo">Disponível depois de publicar (passo 2).</p>}
      </Passo>
    </Card>);
}
